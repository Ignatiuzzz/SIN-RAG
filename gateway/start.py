"""Select one OpenAI-compatible chat endpoint before LiteLLM loads config.yaml."""

import os
import sys
from urllib.parse import urlsplit


def configure(env):
    provider = env.get("AI_PROVIDER", "").strip()
    if not provider:  # Existing local and custom installations.
        return
    endpoints = {
        "nvidia_nim": ("https://integrate.api.nvidia.com/v1", "NVIDIA_NIM_API_KEY"),
        "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
        "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
        "xai": ("https://api.x.ai/v1", "XAI_API_KEY"),
        "ollama": (env.get("OLLAMA_API_BASE") or "http://host.docker.internal:11434", None),
    }
    if provider not in endpoints:
        raise ValueError("AI_PROVIDER debe ser nvidia_nim, openai, groq, xai u ollama.")
    base, key_name = endpoints[provider]
    model = env.get("AI_MODEL", "").strip()
    if not model:
        raise ValueError("Falta AI_MODEL para el proveedor seleccionado.")
    key = env.get(key_name, "").strip() if key_name else "ollama"
    if not key:
        raise ValueError(f"Falta {key_name} en .env.")
    base = (env.get("AI_API_BASE") or base).rstrip("/")
    url = urlsplit(base)
    if not url.hostname or url.username or url.password or url.query or url.fragment or (
        url.scheme != "https" and not (provider == "ollama" and url.scheme == "http")
    ):
        raise ValueError("Revisa la URL del proveedor seleccionado en .env.")
    if provider == "ollama" and not base.endswith("/v1"):
        base += "/v1"
    env.update(REMOTE_CHAT_MODEL="openai/" + model, CHAT_API_BASE=base, CHAT_API_KEY=key)


if __name__ == "__main__":
    try:
        configure(os.environ)
    except ValueError as exc:
        sys.exit(str(exc))
    os.execvp("litellm", ["litellm", *sys.argv[1:]])
