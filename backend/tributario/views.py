from datetime import timedelta

from django.contrib.auth import authenticate, login, logout
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.cache import never_cache
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from . import gateway, rag, vectors
from .models import Audit, Document, IndexJob, Version
from .serializers import Metadata, Question, Source, Upload
from .tasks import process


def health(request):
    return JsonResponse({"status": "ok"})


@never_cache
@api_view(["GET"])
@permission_classes([AllowAny])
def session(request):
    return Response(
        {
            "admin": bool(request.user and request.user.is_staff),
            "csrf": get_token(request),
            "stt": gateway.enabled("STT"),
            "chat": gateway.enabled("CHAT"),
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
@csrf_protect
def sign_in(request):
    email = request.data.get("email")
    password = request.data.get("password")
    if not isinstance(email, str) or not isinstance(password, str):
        return Response({"detail": "Introduce correo y contraseña."}, status=400)
    user = authenticate(request, username=email.strip().lower(), password=password)
    if not user or not user.is_staff:
        return Response({"detail": "Correo o contraseña incorrectos."}, status=403)
    login(request, user)
    Audit.objects.create(actor=user, action="Inicio de sesión")
    return Response({"csrf": get_token(request), "admin": True})


@api_view(["POST"])
def sign_out(request):
    Audit.objects.create(actor=request.user, action="Cierre de sesión")
    logout(request)
    return Response({"admin": False})


@never_cache
@api_view(["POST"])
@permission_classes([AllowAny])
def ask(request):
    form = Question(data=request.data)
    form.is_valid(raise_exception=True)
    try:
        return Response(rag.orient(**form.validated_data))
    except Exception:
        return Response(
            {
                "detail": "La búsqueda documental no está disponible. Comprueba el índice y el modelo local."
            },
            status=503,
        )


@never_cache
@api_view(["POST"])
@permission_classes([AllowAny])
def transcribe(request):
    if not gateway.enabled("STT"):
        return Response(
            {"detail": "Transcripción no configurada. Puedes escribir la consulta."}, status=503
        )
    file = request.FILES.get("audio")
    if (
        not file
        or file.size > 8 * 1024 * 1024
        or file.content_type.split(";")[0] not in ("audio/webm", "audio/ogg", "audio/mp4", "video/webm")
    ):
        return Response({"detail": "Se admite audio WebM, Ogg o MP4 de hasta 8 MiB."}, status=400)
    mime = file.content_type.split(";")[0]
    try:
        data = gateway.request(
            "audio/transcriptions",
            data={"model": "tributario-transcription", "language": "es"},
            files={"file": ("consulta." + mime.split("/")[1], file.read(), mime)},
        )
        if not isinstance(data.get("text"), str):
            raise gateway.ProviderUnavailable
        return Response({"text": data["text"][:1600]})
    except gateway.ProviderUnavailable:
        return Response({"detail": "No se pudo transcribir el audio."}, status=503)


def audit(user, action, detail):
    Audit.objects.create(actor=user, action=action, detail=detail)


def version_row(v):
    jobs = list(v.jobs.all())
    latest = max(jobs, key=lambda j: j.id, default=None)
    return {
        "id": v.pk,
        "label": v.label,
        "edition_date": v.edition_date,
        "official_url": v.official_url,
        "current": v.current,
        "status": latest.status if latest else "sin procesar",
        "error": latest.error if latest else "",
        "attempts": len(jobs),
        "model_changed": bool(latest and latest.collection != vectors.collection()),
        "updated": latest.updated if latest else v.created,
    }


@api_view(["GET", "POST"])
def documents(request):
    if request.method == "GET":
        return Response(
            [
                {
                    "id": d.pk,
                    "title": d.title,
                    "identifier": d.identifier,
                    "kind": d.kind,
                    "versions": [version_row(v) for v in sorted(d.versions.all(), key=lambda v: -v.pk)],
                }
                for d in Document.objects.prefetch_related("versions__jobs").order_by("title")
            ]
        )
    return upload(request)


def upload(request, document_id=None):
    form = Upload(data=request.data)
    form.is_valid(raise_exception=True)
    if document_id is None:
        meta = Metadata(data=request.data)
        meta.is_valid(raise_exception=True)
    stored = None
    try:
        with transaction.atomic():
            doc = (
                Document.objects.create(**meta.validated_data)
                if document_id is None
                else get_object_or_404(Document.objects.select_for_update(), pk=document_id)
            )
            version = Version(document=doc, checksum=form.checksum, **form.validated_data)
            if (
                Version.objects.filter(checksum=form.checksum).exists()
                or doc.versions.filter(label=version.label).exists()
            ):
                raise IntegrityError("Archivo o versión duplicada")
            stored = version.file
            version.save()
            audit(
                request.user,
                "Carga de versión",
                f"{doc.identifier} · {version.label} · sin vigencia confirmada",
            )
        return Response({"id": version.pk, "document_id": doc.pk}, status=201)
    except IntegrityError:
        if stored and stored._committed:
            stored.storage.delete(stored.name)
        return Response({"detail": "El identificador, la versión o el archivo ya existe."}, status=409)


@api_view(["POST"])
def add_version(request, doc):
    return upload(request, doc)


@api_view(["PATCH"])
def edit_document(request, doc):
    form = Metadata(data=request.data)
    form.is_valid(raise_exception=True)
    try:
        with transaction.atomic():
            obj = get_object_or_404(Document.objects.select_for_update(), pk=doc)
            before = f"{obj.identifier} · {obj.title} · {obj.kind}"
            for k, value in form.validated_data.items():
                setattr(obj, k, value)
            obj.save()
            audit(
                request.user,
                "Edición de metadatos",
                f"{before} → {obj.identifier} · {obj.title} · {obj.kind}",
            )
    except IntegrityError:
        return Response({"detail": "Identificador duplicado."}, status=409)
    return Response({"id": obj.pk})


@api_view(["PATCH"])
def edit_version(request, pk):
    v = get_object_or_404(Version, pk=pk)
    start_index = False
    try:
        with transaction.atomic():
            Document.objects.select_for_update().get(pk=v.document_id)
            v.refresh_from_db()
            if "current" in request.data:
                current = request.data["current"]
                if type(current) is not bool:
                    return Response({"detail": "La vigencia debe ser booleana."}, status=400)
                if current:
                    Version.objects.filter(document_id=v.document_id, current=True).exclude(
                        pk=v.pk
                    ).update(current=False)
                    start_index = (
                        not v.current
                        and not v.jobs.filter(
                            collection=vectors.collection(),
                            status__in=["pendiente", "procesando", "completado"],
                        ).exists()
                    )
                v.current = current
                action = "Confirmación de vigencia" if current else "Retiro de vigencia"
            else:
                form = Source(data=request.data)
                form.is_valid(raise_exception=True)
                v.label = form.validated_data["label"]
                v.edition_date = form.validated_data["edition_date"]
                v.official_url = form.validated_data["official_url"]
                action = "Edición de versión"
            v.save()
            audit(request.user, action, f"{v.document.identifier} · {v.label} · versión {v.pk}")
    except IntegrityError:
        return Response({"detail": "La etiqueta de versión ya existe."}, status=409)
    if start_index:
        return queue_version(v.pk, request.user)
    return Response(version_row(v))


@api_view(["POST"])
def enqueue(request, pk):
    return queue_version(pk, request.user)


def queue_version(pk, actor):
    with transaction.atomic():
        v = get_object_or_404(Version.objects.select_for_update(), pk=pk)
        if not v.current:
            return Response({"detail": "Confirma primero la vigencia."}, status=409)
        latest = v.jobs.select_for_update().order_by("-id").first()
        if (
            latest
            and latest.status in ("pendiente", "procesando")
            and latest.updated < timezone.now() - timedelta(hours=2)
        ):
            latest.status, latest.error = "fallido", "El intento caducó sin confirmación del trabajador."
            latest.save()
        if (
            latest
            and latest.status != "fallido"
            and (
                latest.collection == vectors.collection() or latest.status in ("pendiente", "procesando")
            )
        ):
            return Response({"detail": "Ya hay un intento activo o un índice completo."}, status=409)
        job = IndexJob.objects.create(version=v, collection=vectors.collection())
        audit(
            actor,
            "Reintento de indexación" if latest else "Solicitud de indexación",
            f"{v.document.identifier} · {v.label} · intento {job.pk}",
        )
    try:
        process.delay(job.pk)
    except Exception:
        IndexJob.objects.filter(pk=job.pk, status="pendiente").update(
            status="fallido", error="No se pudo contactar con Redis."
        )
        return Response({"detail": "No se pudo encolar el trabajo. Puedes reintentarlo."}, status=503)
    return Response({"job": job.pk}, status=202)


@api_view(["GET"])
def supervision(request):
    events = Audit.objects.select_related("actor").all()[:200]
    jobs = IndexJob.objects.select_related("version__document").order_by("-id")[:200]
    return Response(
        {
            "events": [
                {
                    "action": e.action,
                    "actor": e.actor.username if e.actor else "Worker",
                    "detail": e.detail,
                    "created": e.created,
                }
                for e in events
            ],
            "jobs": [
                {
                    "id": j.pk,
                    "title": j.version.document.title,
                    "version": j.version.label,
                    "version_id": j.version_id,
                    "status": j.status,
                    "error": j.error,
                    "updated": j.updated,
                }
                for j in jobs
            ],
        }
    )
