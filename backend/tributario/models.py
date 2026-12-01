import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q


def pdf_path(instance, filename):
    return f"pdf/{uuid.uuid4()}.pdf"


class Document(models.Model):
    title = models.CharField(max_length=200)
    identifier = models.CharField(max_length=100, unique=True)
    kind = models.CharField(max_length=32)


class Version(models.Model):
    document = models.ForeignKey(Document, related_name="versions", on_delete=models.PROTECT)
    label = models.CharField(max_length=80)
    edition_date = models.CharField(max_length=10, blank=True)
    official_url = models.URLField(max_length=800)
    file = models.FileField(upload_to=pdf_path)
    checksum = models.CharField(max_length=64, unique=True)
    current = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["document", "label"], name="distinct_version"),
            models.UniqueConstraint(fields=["document"], condition=Q(current=True), name="one_current"),
        ]


class IndexJob(models.Model):
    version = models.ForeignKey(Version, related_name="jobs", on_delete=models.PROTECT)
    status = models.CharField(max_length=16, default="pendiente")
    collection = models.CharField(max_length=80)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    error = models.CharField(max_length=240, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["version"],
                condition=Q(status__in=["pendiente", "procesando"]),
                name="one_active_job",
            )
        ]


class Chunk(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey(IndexJob, related_name="chunks", on_delete=models.CASCADE)
    page = models.PositiveIntegerField()
    ordinal = models.PositiveIntegerField()
    text = models.TextField()
    article = models.CharField(max_length=45, blank=True)


class Audit(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    action = models.CharField(max_length=70)
    detail = models.TextField(blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
