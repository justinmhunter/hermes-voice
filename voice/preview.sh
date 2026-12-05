#!/usr/bin/env bash
# Export a training run's latest checkpoint while it keeps training, and speak a few sentences with
# it. Usage: voice/preview.sh <name>  ->  work/runs/<name>/preview/epoch<N>.wav
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
NAME="$1"
RUN="$HERE/work/runs/$NAME"
PY="$HERE/work/src/piper1-gpl/.venv/bin/python"
CKPT="$(ls "$RUN"/lightning_logs/version_*/checkpoints/last.ckpt | tail -1)"
OUT="$RUN/preview"; mkdir -p "$OUT"
cp "$CKPT" "$OUT/snap.ckpt"   # the trainer rewrites last.ckpt every epoch
EPOCH="$("$PY" -c "import torch,sys; print(torch.load(sys.argv[1], map_location='cpu', weights_only=False)['epoch'])" "$OUT/snap.ckpt")"
"$PY" -m piper_tts.train.export_onnx --checkpoint "$OUT/snap.ckpt" --output-file "$OUT/$NAME.onnx" >/dev/null 2>&1
cp "$RUN/$NAME.onnx.json" "$OUT/$NAME.onnx.json"
rm "$OUT/snap.ckpt"
"$PY" -m piper -m "$OUT/$NAME.onnx" --length-scale 1.2 --sentence-silence 0.25 -f "$OUT/epoch$EPOCH.wav" <<'EOF'
Hello there. The shopping list has milk, eggs and coffee.
It's forty-two degrees and cloudy right now, with a high of fifty this afternoon.
The Knicks beat the Celtics one hundred twelve to one hundred eight. You have a dentist appointment on Thursday, December third, at two thirty in the afternoon.
EOF
echo "$OUT/epoch$EPOCH.wav"
