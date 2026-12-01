import json
import time
import uuid
from pathlib import Path

import pymupdf
import pytest
from celery.contrib.testing.worker import start_worker
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from config.celery import app
from tributario import vectors
from tributario.models import Audit, Chunk, Document, IndexJob, Version

CORPUS = Path("/corpus")


@pytest.mark.django_db(transaction=True)
def test_official_pdf_through_redis_qdrant_and_api(monkeypatch, settings, tmp_path):
    spec = json.loads((CORPUS / "demo.json").read_text())[0]
    pdf = CORPUS / spec["file"]
    data = pdf.read_bytes()
    form = {k: spec[k] for k in ("title", "kind", "identifier", "label", "official_url")}
    settings.MEDIA_ROOT = tmp_path
    # A private queue and a unique vector space keep this run apart from demonstration data.
    marker = "test-" + uuid.uuid4().hex
    monkeypatch.setenv("EMBEDDING_REVISION", marker)
    monkeypatch.setenv("EMBEDDING_MODE", "local")
    monkeypatch.setenv("CHAT_ENABLED", "0")
    settings.CELERY_TASK_DEFAULT_QUEUE = marker
    api = APIClient()
    admin = get_user_model().objects.create_user("corpus@example.test", is_staff=True)
    api.force_authenticate(admin)

    def upload(payload, content=data, path="/api/documents/"):
        return api.post(
            path,
            {**payload, "file": SimpleUploadedFile("fuente.pdf", content, "application/pdf")},
            format="multipart",
        )

    try:
        assert upload(form, b"Archivo de control sin PDF").status_code == 400
        assert upload({**form, "official_url": "https://example.test/documento"}).status_code == 400
        result = upload(form)
        assert result.status_code == 201, result.content
        pk, doc = result.json()["id"], result.json()["document_id"]
        assert upload({**form, "identifier": "Otro identificador"}).status_code == 409
        assert Document.objects.count() == 1
        assert not Version.objects.get(pk=pk).current
        base = f"/api/versions/{pk}/"
        assert api.post(base + "process/").status_code == 409
        # Force a broker publication error only; the subsequent retry uses real Redis and Celery.
        with monkeypatch.context() as m:

            def unavailable(*args):
                raise ConnectionError

            m.setattr("tributario.views.process.delay", unavailable)
            assert api.patch(base, {"current": True}, format="json").status_code == 503
        assert IndexJob.objects.get().status == "fallido"
        with start_worker(
            app,
            pool="solo",
            concurrency=1,
            queues=[marker],
            perform_ping_check=False,
            shutdown_timeout=30,
        ):
            result = api.post(base + "process/")
            assert result.status_code == 202, result.content
            job = IndexJob.objects.get(pk=result.json()["job"])
            deadline = time.monotonic() + 210
            while time.monotonic() < deadline and job.status in ("pendiente", "procesando"):
                time.sleep(0.4)
                job.refresh_from_db()
            assert job.status == "completado", (job.status, job.error)
        assert api.post(base + "process/").status_code == 409
        assert Chunk.objects.filter(job=job).exists()

        public = APIClient()
        answer = public.post("/api/query/", {"question": spec["question"]}, format="json")
        assert answer.status_code == 200, answer.content
        result = answer.json()
        assert result["mode"] == "extractivo" and result["sources"]
        with pymupdf.open(pdf) as original:
            for source in result["sources"]:
                stored = Chunk.objects.get(pk=source["id"])
                assert stored.text == source["text"] and stored.job.version_id == pk
                assert source["url"] == form["official_url"] and 1 <= source["page"] <= len(original)
        assert set(spec["pages"]).intersection(s["page"] for s in result["sources"])
        assert any(
            "venta de combustibles en las modalidades de facturación manual y computarizada SFV"
            in s["text"]
            for s in result["sources"]
        )
        # Bridge the isolated official-PDF run to the offline React presentation test.
        exchange = Path(".pytest_cache/official-query.json")
        exchange.parent.mkdir(exist_ok=True)
        exchange.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        assert (
            api.patch(
                f"/api/documents/{doc}/",
                {**form, "title": form["title"] + " (revisión de metadatos)"},
                format="json",
            ).status_code
            == 200
        )
        # A distinct PDF in the test represents a later version, never a normative source.
        with pymupdf.open() as draft:
            draft.new_page().insert_text((40, 50), "Archivo de prueba de versiones.")
            second = upload(
                {**form, "label": "borrador de prueba"},
                draft.tobytes(),
                f"/api/documents/{doc}/versions/",
            )
        assert second.status_code == 201
        assert Version.objects.get(pk=pk).current
        with start_worker(app, pool="solo", concurrency=1, queues=[marker], perform_ping_check=False):
            assert (
                api.patch(
                    f"/api/versions/{second.json()['id']}/", {"current": True}, format="json"
                ).status_code
                == 202
            )
            assert not public.post("/api/query/", {"question": spec["question"]}, format="json").json()[
                "sources"
            ]
        assert not Version.objects.get(pk=pk).current
        assert (
            public.post("/api/query/", {"question": spec["question"]}, format="json").json()["mode"]
            == "sin_evidencia"
        )
        assert Audit.objects.filter(action="Reintento de indexación").exists()
        assert any(
            j["id"] == job.pk and j["status"] == "completado"
            for j in api.get("/api/supervision/").json()["jobs"]
        )
    finally:
        # Only the collection created specifically by this test can be removed.
        name = vectors.collection()
        if vectors.client().collection_exists(name):
            vectors.client().delete_collection(name)
