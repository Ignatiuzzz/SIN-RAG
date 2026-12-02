#!/bin/sh
set -eu
: "${LLAMA_API_KEY:?Ejecute python init_env.py y configure CHAT_API_KEY}"
file=/models/qwen2.5-1.5b-instruct-q4_k_m.gguf
revision=91cad51170dc346986eccefdc2dd33a9da36ead9
sha256=6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e
if [ ! -s "$file" ]; then
    curl --fail --location --retry 3 --connect-timeout 15 --silent --show-error \
        "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/$revision/${file##*/}?download=true" \
        --output "$file.part"
    echo "$sha256  $file.part" | sha256sum --check
    mv "$file.part" "$file"
fi
exec /app/llama-server --model "$file" "$@"
