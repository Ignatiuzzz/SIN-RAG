"""Genera secretos locales y conserva cualquier configuración existente."""

import secrets
from pathlib import Path

root = Path(__file__).resolve().parent
template = (root / ".env.example").read_text(encoding="utf-8")
for name in ("DJANGO_SECRET_KEY", "POSTGRES_PASSWORD", "LITELLM_MASTER_KEY", "CHAT_API_KEY"):
    template = template.replace(f"{name}=\n", f"{name}=sk-{secrets.token_hex(32)}\n")
try:
    with (root / ".env").open("x", encoding="utf-8") as output:
        output.write(template)
    print("Configuración local creada.")
except FileExistsError:
    print("Se conserva el archivo .env existente.")
