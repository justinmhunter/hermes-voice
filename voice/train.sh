#!/usr/bin/env bash
# Fine-tune Piper's en_US lessac medium voice on the recorded set (record.py), then export
# <out>/<name>.onnx and <name>.onnx.json for wyoming-piper.
# Usage: voice/train.sh <data dir> <name> <epochs> [extra piper_tts.train fit args]
# Resume an interrupted run by running it again: it continues from the newest checkpoint.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
DATA="$(cd "$1" && pwd)"; NAME="$2"; EPOCHS="$3"; shift 3
W="$HERE/work"
PIPER="$W/src/piper1-gpl"
PY="$PIPER/.venv/bin/python"
RUN="$W/runs/$NAME"
mkdir -p "$RUN"
LAST="$(ls -t "$RUN"/lightning_logs/version_*/checkpoints/*.ckpt 2>/dev/null | head -1 || true)"
if [ -n "$LAST" ]; then START=(--ckpt_path "$LAST"); else START=(--model.warmstart_ckpt "$W/base/lessac-medium.ckpt"); fi
cd "$RUN"
PYTORCH_ENABLE_MPS_FALLBACK=1 "$PY" -m piper_tts.train fit \
  --data.voice_name "$NAME" \
  --data.csv_path "$DATA/metadata.csv" \
  --data.audio_dir "$DATA/wav" \
  --model.sample_rate 22050 \
  --data.espeak_voice en-us \
  --data.cache_dir "$RUN/cache" \
  --data.config_path "$RUN/$NAME.onnx.json" \
  --data.batch_size "${BATCH:-16}" \
  --trainer.max_epochs "$EPOCHS" \
  --trainer.default_root_dir "$RUN" \
  "${START[@]}" "$@"
CKPT="$(ls -t "$RUN"/lightning_logs/version_*/checkpoints/*.ckpt | head -1)"
"$PY" -m piper_tts.train.export_onnx --checkpoint "$CKPT" --output-file "$RUN/$NAME.onnx"
# wyoming-piper lists a custom voice under its config's language code (else the espeak voice, "en-us",
# which Home Assistant's en_US voice list leaves out) and names it after "dataset" and "quality".
"$PY" - "$RUN/$NAME.onnx.json" "$NAME" <<'EOF'
import json, sys
path, name = sys.argv[1:]
c = json.load(open(path))
c["dataset"] = name
c.setdefault("audio", {})["quality"] = "medium"
c["language"] = {"code": "en_US", "family": "en", "region": "US", "name_native": "English", "name_english": "English", "country_english": "United States"}
json.dump(c, open(path, "w"), ensure_ascii=False, indent=2)
EOF
echo "Voice: $RUN/$NAME.onnx (+ .onnx.json)"
