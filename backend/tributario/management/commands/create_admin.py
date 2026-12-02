from getpass import getpass
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email


class Command(BaseCommand):
    help = "Crear la cuenta administrativa mediante correo y contraseña."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument(
            "--restablecer",
            action="store_true",
            help="Cambiar la contraseña de una cuenta administrativa existente.",
        )

    def handle(self, email, **options):
        email = email.strip().lower()
        try:
            validate_email(email)
            user = get_user_model().objects.filter(username=email).first()
            if options["restablecer"] and (not user or not user.is_staff):
                raise CommandError("El correo no corresponde a una cuenta administrativa existente.")
            if user and not options["restablecer"]:
                raise CommandError("Ya existe una cuenta con ese correo.")
            # Windows pipes can send CRLF to a Linux container running without a TTY.
            password = getpass("Contraseña: ").rstrip("\r\n")
            password_validation.validate_password(password)
            if password != getpass("Repite la contraseña: ").rstrip("\r\n"):
                raise CommandError("Las contraseñas difieren.")
            if user:
                user.set_password(password)
                user.save(update_fields=["password"])
            else:
                get_user_model().objects.create_user(
                    username=email, email=email, password=password, is_staff=True
                )
        except ValidationError as err:
            raise CommandError(" ".join(err.messages)) from err
        self.stdout.write("Credencial administrativa guardada.")
