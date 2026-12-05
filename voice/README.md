# A Piper voice from a short sample

Piper speaks fast enough for the voice assistant but only in voices it was trained on. Voice-cloning
models copy a voice from a few seconds of audio but are too slow to answer live on a Mac. So: clone
once, offline, to record a training set, then fine-tune a Piper voice on it.

1. **Sample.** 10–30 s of the voice, as 24 kHz mono WAV, plus its transcript in a text file (any
   speech-to-text works, e.g. `mlx_audio.stt.generate --model mlx-community/parakeet-tdt-0.6b-v3`).
2. **Sentences.** `python3 voice/sentences.py work/arctic.data work/sentences.txt` writes about 1,450
   sentences: the CMU Arctic set (`http://festvox.org/cmu_arctic/cmuarctic.data`) and the kinds of
   things the assistant says, with numbers in words.
3. **Record.** Make a venv with `mlx-audio==0.6.9 soundfile scipy` at `voice/.venv` (Apple Silicon), then
   `voice/.venv/bin/python -I voice/record.py <sample.wav> <sample.txt> work/sentences.txt work/data`.
   It clones the voice with Qwen3-TTS 0.6B Base, transcribes every clip with Parakeet and retries any
   that don't match the text, and writes `work/data/wav/*.wav` plus `work/data/metadata.csv`.
   About 2 hours on an M4; resumable.
4. **Train.** Set up [piper1-gpl](https://github.com/OHF-voice/piper1-gpl) under
   `voice/work/src/piper1-gpl` with its `.venv` as in its `docs/TRAINING.md`, plus `cmake ninja
   scikit-build` in that venv for the build. Use `torch==2.11.0 torchaudio==2.11.1`: torchaudio ends at
   2.11, and without it the training can't score its test clips (`val_mos`) and stops after the first
   epoch. Put the en_US lessac medium checkpoint and its `config.json` from `rhasspy/piper-checkpoints` in
   `voice/work/base/` as `lessac-medium.ckpt`, then run
   `voice/train.sh work/data <name> <epochs>`. Run it again to resume. The voice lands in
   `work/runs/<name>/<name>.onnx` (+ `.onnx.json`).
5. **Use it.** Copy both files into wyoming-piper's data folder and set the Assist pipeline's voice
   to `<name>`. The old voice stays there to switch back to.

Training runs on the Mac's GPU (MPS); `PYTORCH_ENABLE_MPS_FALLBACK=1` covers the ops MPS lacks. It
competes with the assistant's LLM for the GPU while it runs.
