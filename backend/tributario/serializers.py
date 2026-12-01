import hashlib
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import pymupdf
from rest_framework import serializers


class Metadata(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    identifier = serializers.CharField(max_length=100)
    kind = serializers.ChoiceField(choices=["Ley", "RND", "Decreto", "Guía", "Otro"])


class Source(serializers.Serializer):
    label = serializers.CharField(max_length=80)
    edition_date = serializers.RegexField(
        r"^\d{4}(?:-\d{2}(?:-\d{2})?)?$", required=False, allow_blank=True, default=""
    )
    official_url = serializers.URLField(max_length=800)

    def validate_edition_date(self, value):
        if value:
            try:
                date.fromisoformat((value + "-01-01")[:10])
            except ValueError:
                raise serializers.ValidationError("Indica una fecha real, un mes o un año.")
        return value

    def validate_official_url(self, value):
        url = urlsplit(value)
        try:
            port = url.port
        except ValueError:
            raise serializers.ValidationError("La URL de la fuente tiene un puerto inválido.")
        if (
            url.scheme != "https"
            or url.username
            or url.password
            or port not in (443, None)
            or not (
                url.hostname == "impuestos.gob.bo"
                or url.hostname.endswith(".impuestos.gob.bo")
                or url.hostname == "gacetaoficialdebolivia.gob.bo"
                or url.hostname.endswith(".gacetaoficialdebolivia.gob.bo")
            )
        ):
            raise serializers.ValidationError(
                "Indica una URL HTTPS oficial del SIN o la Gaceta Oficial de Bolivia."
            )
        return value


class Upload(Source):
    file = serializers.FileField()

    def validate_file(self, file):
        if Path(file.name).suffix.lower() != ".pdf" or file.size > 24 * 1024 * 1024:
            raise serializers.ValidationError("Selecciona un PDF de hasta 24 MiB.")
        data = file.read()
        file.seek(0)
        try:
            with pymupdf.open(stream=data) as pdf:
                if not pdf.is_pdf or pdf.needs_pass or not 1 <= pdf.page_count <= 3000:
                    raise ValueError
        except Exception:
            raise serializers.ValidationError("El archivo debe ser un PDF legible y sin contraseña.")
        self.checksum = hashlib.sha256(data).hexdigest()
        return file


class History(serializers.Serializer):
    question = serializers.CharField(max_length=1600)
    subject = serializers.CharField(max_length=220, required=False, allow_blank=True)
    mode = serializers.ChoiceField(
        choices=["extractivo", "generado", "sin_evidencia", "aclaracion", "fuera_de_alcance"]
    )


class Question(serializers.Serializer):
    question = serializers.CharField(max_length=1600, min_length=2)
    history = serializers.ListField(child=History(), max_length=4, default=list)
