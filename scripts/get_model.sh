#!/bin/bash
# Downloads the fine-tuned model (7.4 GB) from Hugging Face and adds it to Ollama as moose-qwen-r3.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
HF_REPO="${HF_REPO:-gwest-eng/moose-qwen-r3-GGUF}"
FILE="moose-qwen-r3-q6_k.gguf"
command -v ollama >/dev/null || { echo "Ollama is not installed. Get it from https://ollama.com, then run this again."; exit 1; }
cd "$REPO/model"
if [ ! -f "$FILE" ]; then
  echo "Downloading $FILE (7.4 GB) from huggingface.co/$HF_REPO"
  curl -L --fail -C - -o "$FILE.part" "https://huggingface.co/$HF_REPO/resolve/main/$FILE"
  mv "$FILE.part" "$FILE"
fi
curl -sL --fail -o "$FILE.sha256" "https://huggingface.co/$HF_REPO/resolve/main/$FILE.sha256" && \
  { (command -v sha256sum >/dev/null && sha256sum -c "$FILE.sha256") || shasum -a 256 -c "$FILE.sha256"; }
ollama create moose-qwen-r3 -f Modelfile
echo "Installed. You can delete model/$FILE now to save space; Ollama keeps its own copy."
