"""Record every sentence in the cloned voice (Qwen3-TTS from a short sample), check each clip with
speech-to-text, and write a Piper training set: <out>/wav/NNNN.wav (22.05 kHz mono) and
<out>/metadata.csv ("NNNN.wav|text"). Resumable: sentences already recorded are skipped.

Usage: record.py <sample.wav> <sample transcript.txt> <sentences.txt> <out dir>
"""

import difflib
from pathlib import Path
import re
import sys
import time

from mlx_audio.stt.utils import load_model as load_stt
from mlx_audio.tts.utils import load_model as load_tts
import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

TTS = "mlx-community/Qwen3-TTS-12Hz-0.6B-Base-bf16"
STT = "mlx-community/parakeet-tdt-0.6b-v3"
RATE = 22050
TRIES = 3
MATCH = 0.85  # share of words the transcript must agree on

sys.path.insert(0, str(Path(__file__).parent))
from sentences import words  # noqa: E402


def norm(text: str) -> list[str]:
    text = re.sub(
        r"\d+", lambda m: words(int(m.group())) if int(m.group()) < 1000 else m.group(), text.lower()
    )
    return re.sub(r"[^a-z' ]", " ", text.replace("-", " ")).split()


def main() -> None:
    sample, sample_text, sentences, out = sys.argv[1:5]
    out = Path(out)
    (out / "wav").mkdir(parents=True, exist_ok=True)
    meta = out / "metadata.csv"
    rejected = out / "rejected.txt"
    done = {
        line.split("|", 1)[0] for f in (meta, rejected) if f.exists() for line in f.read_text().splitlines()
    }
    lines = [s.strip() for s in Path(sentences).read_text().splitlines() if s.strip()]
    ref_text = Path(sample_text).read_text().strip()
    tts, stt = load_tts(TTS), load_stt(STT)
    start, made = time.time(), 0
    for i, line in enumerate(lines):
        name = f"{i:04d}.wav"
        if name in done:
            continue
        best = None
        for _ in range(TRIES):
            audio, sr = [], 24000
            for r in tts.generate(text=line, ref_audio=sample, ref_text=ref_text):
                audio.append(np.array(r.audio))
                sr = r.sample_rate
            wav = resample_poly(np.concatenate(audio), RATE, sr).astype(np.float32)
            sf.write(out / "wav" / name, wav, RATE)
            heard = stt.generate(str(out / "wav" / name)).text
            score = difflib.SequenceMatcher(None, norm(line), norm(heard)).ratio()
            if best is None or score > best[0]:
                best = (score, wav, heard)
            if score >= MATCH:
                break
        score, wav, heard = best
        if score < MATCH:
            (out / "wav" / name).unlink()
            with rejected.open("a") as f:
                f.write(f"{name}|{score:.2f}|{line}|{heard}\n")
        else:
            sf.write(out / "wav" / name, wav, RATE)
            with meta.open("a") as f:
                f.write(f"{name}|{line}\n")
        made += 1
        left = len(lines) - i - 1
        rate = (time.time() - start) / made
        print(f"{i + 1}/{len(lines)} {score:.2f} ~{left * rate / 60:.0f} min left", flush=True)


if __name__ == "__main__":
    main()
