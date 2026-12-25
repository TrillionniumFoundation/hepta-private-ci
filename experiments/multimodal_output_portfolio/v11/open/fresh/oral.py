"""Whisper pass on the two unseen-panel WAV series, using the original synthesizer."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from trial import ARMS, inputs, caption

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from speech import BASE, wav


def recognize(cli, model, arm):
    if arm not in ARMS or hashlib.sha1(model.read_bytes()).hexdigest() != BASE:
        raise ValueError("invalid recognition run")
    dest = Path("readback-" + arm)
    dest.mkdir()
    audio = []
    for r in inputs():
        filename = dest / ("%03d.wav" % r["id"])
        wav(filename, caption(r, arm))
        audio.append(filename)
    args = [str(cli), "-m", str(model), "-t", "4", "-l", "en", "-nt", "-otxt", "-np", "-nf",
            "-bs", "1", "-bo", "1"]
    with (dest / "recognition.log").open("wb") as fp:
        subprocess.run(args + list(map(str, audio)), stdout=fp, stderr=subprocess.STDOUT, check=True)
    output = [dict(whisper_base_sha1=BASE, cli_sha256=hashlib.sha256(cli.read_bytes()).hexdigest())]
    for i, path in enumerate(audio):
        output.append([arm, i, path.with_suffix(".wav.txt").read_text().strip(),
                       hashlib.sha256(path.read_bytes()).hexdigest()])
    data = "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in output)
    (dest / "transcripts.jsonl").write_text(data)
    print(data, end="", flush=True)


if __name__ == "__main__":
    recognize(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
