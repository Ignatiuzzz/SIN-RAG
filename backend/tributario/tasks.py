import uuid
from itertools import batched
from django.db import transaction
from django.utils import timezone
from celery import shared_task

from .models import Audit, Chunk, IndexJob, Version
from .processing import segments
from . import vectors


@shared_task(ignore_result=True)
def process(job_id):
    with transaction.atomic():
        job = IndexJob.objects.select_for_update().select_related("version").get(pk=job_id)
        if job.status != "pendiente":
            return
        job.status = "procesando"
        job.save(update_fields=["status", "updated"])
    try:
        if not job.version.current or job.collection != vectors.collection():
            raise ValueError("La versión o la configuración de embeddings cambió.")
        failed = list(
            job.version.jobs.filter(collection=job.collection, status="fallido").values_list(
                "id", flat=True
            )
        )
        vectors.discard_attempts(job.collection, failed)
        Chunk.objects.filter(job_id__in=failed).delete()
        count = 0
        for batch in batched(segments(job.version.file.path), 24):
            if not IndexJob.objects.filter(pk=job.pk, status="procesando").update(
                updated=timezone.now()
            ):
                return
            chunks = [
                Chunk(
                    id=uuid.uuid5(uuid.NAMESPACE_URL, f"tributario:{job.pk}:{page}:{ordinal}"),
                    job=job,
                    page=page,
                    ordinal=ordinal,
                    text=text,
                    article=article,
                )
                for page, ordinal, text, article in batch
            ]
            vectors.index(job.collection, chunks)
            Chunk.objects.bulk_create(chunks, ignore_conflicts=True)
            count += len(chunks)
        if not count:
            raise ValueError("El PDF carece de texto extraíble. Se requiere una edición con texto.")
        with transaction.atomic():
            version = Version.objects.select_for_update().get(pk=job.version_id)
            job.refresh_from_db()
            if job.status != "procesando":
                return
            if not version.current:
                raise ValueError("Se retiró la vigencia durante el procesamiento.")
            job.status = "completado"
            job.save(update_fields=["status", "updated"])
            Audit.objects.create(
                action="Indexación completada",
                detail=f"Versión {version.pk} · intento {job.pk} · {count} fragmentos",
            )
    except Exception as exc:
        safe = (
            str(exc)
            if type(exc) is ValueError and str(exc).startswith(("El PDF", "Se retiró", "La versión"))
            else "Revise el modelo de embeddings, el PDF y la conexión a Qdrant."
        )
        with transaction.atomic():
            job = IndexJob.objects.select_for_update().get(pk=job_id)
            if job.status in ("pendiente", "procesando"):
                job.status, job.error = "fallido", safe
                job.save(update_fields=["status", "error", "updated"])
                Audit.objects.create(action="Indexación fallida", detail=f"Intento {job.pk} · {safe}")
