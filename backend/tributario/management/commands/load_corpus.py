import json
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from tributario.models import Audit, Document, Version
from tributario.serializers import Metadata, Upload


class Command(BaseCommand):
    help = "Incorpora las ediciones del manifiesto sin modificar su vigencia."

    def add_arguments(self, parser):
        parser.add_argument("--manifest", default="/corpus/demo.json")

    def handle(self, manifest, **options):
        path = Path(manifest)
        for entry in json.loads(path.read_text(encoding="utf-8")):
            with (path.parent / entry["file"]).open("rb") as stream:
                meta = Metadata(data=entry)
                form = Upload(data={**entry, "file": File(stream, name=entry["file"])})
                meta.is_valid(raise_exception=True)
                form.is_valid(raise_exception=True)
                with transaction.atomic():
                    existing = Version.objects.filter(checksum=form.checksum).first()
                    if existing:
                        if not existing.edition_date and form.validated_data["edition_date"]:
                            existing.edition_date = form.validated_data["edition_date"]
                            existing.save(update_fields=["edition_date"])
                            Audit.objects.create(
                                action="Fecha de edición incorporada",
                                detail=f"{existing.document.identifier} · {existing.edition_date}",
                            )
                        self.stdout.write(f"Ya registrado: {entry['file']}")
                        continue
                    document, _ = Document.objects.get_or_create(
                        identifier=entry["identifier"], defaults=meta.validated_data
                    )
                    if document.versions.filter(label=entry["label"]).exists():
                        raise CommandError("La etiqueta ya corresponde a un archivo distinto.")
                    version = Version.objects.create(
                        document=document, checksum=form.checksum, **form.validated_data
                    )
                    Audit.objects.create(
                        action="Incorporación del corpus inicial",
                        detail=f"{document.identifier} · versión {version.pk} · pendiente de vigencia",
                    )
                    self.stdout.write(
                        f"Cargado: {document.title} · versión {version.pk} · pendiente de vigencia"
                    )
