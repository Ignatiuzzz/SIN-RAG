from getpass import getpass
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email


class Command(BaseCommand):
    help = "Crear la cuenta administrativa mediante correo y contraseña."

    def add_arguments(self, parser):
        parser.add_argument("email")

    def handle(self, email, **options):
        email = email.strip().lower()
        try:
            validate_email(email)
            if get_user_model().objects.filter(username=email).exists():
                raise CommandError("Ya existe una cuenta con ese correo.")
            password = getpass("Contraseña: ")
            password_validation.validate_password(password)
            if password != getpass("Repite la contraseña: "):
                raise CommandError("Las contraseñas difieren.")
            get_user_model().objects.create_user(
                username=email, email=email, password=password, is_staff=True
            )
        except ValidationError as err:
            raise CommandError(" ".join(err.messages)) from err
        self.stdout.write("Cuenta administrativa creada.")
