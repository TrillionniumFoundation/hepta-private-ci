"""Speech production and a separate observation pass on completed waveforms."""
import hashlib
import json
import re
import subprocess
import sys
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

from corpus import ROOT, inputs
from slots import template, words

FPS = 12
RATE = 16000
BASE = "137c40403d78fd54d454da0f9bd998f78703390c"


def lines(part):
    if part == "diction":
        return [s.replace("Rwanda", "Ruwanda") for s in lines("location")]
    if part == "location":
        # Exploratory wording study. Do not pool with independently delivered films.
        from corpus import facts
        def revised(row):
            place, topic = row["place"], row["measure"]
            if place in {"United States", "United Kingdom", "Netherlands", "Philippines", "Bahamas", "Dominican Republic"}:
                place = "the " + place
            y, z = row["years"]
            verb, amount = facts(row)
            return f"In {place}, the estimated {topic} {verb} by {amount}% between {y} and {z}."
        return [revised(r) for r in inputs()]
    if part == "patch":
        from slots import patch
        return [patch(row, s) for row, s in zip(inputs(), lines("draft"), strict=True)]
    if part in ("event", "exact"):
        from event import captions
        return captions(part)
    if part == "template":
        return [template(r) for r in inputs()]
    assert part in ("draft", "edit")
    with open(ROOT / (part + "s.jsonl")) as fp:
        _ = next(fp)
        replies = [json.loads(line) for line in fp]
    if [k for k, _ in replies] != list(range(len(inputs()))):
        raise ValueError("missing or reordered replies")
    return [reply[0] for _, reply in replies]


def spoken(s):
    s = s.replace("%", " percent").replace("’", "'")
    def expand(m):
        try:
            return words(int(m.group()))
        except ValueError:
            return m.group()
    return re.sub(r"(?<![\d.,])\b\d+\b(?![.,]\d)", expand, s)


def wav(path, s, voice="slt"):
    if voice not in {"slt", "rms", "awb", "kal", "kal16"}:
        raise ValueError("unknown voice")
    with TemporaryDirectory(dir=path.parent) as d:
        Path(d, "line.txt").write_text(spoken(s))
        samples = subprocess.check_output(
            ["ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-filter_threads", "1",
             "-f", "lavfi", "-i", f"flite=textfile=line.txt:voice={voice}",
             "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"], cwd=d)
    samples = bytes(6400) + samples + bytes(14400)
    frames = (len(samples) // 2 * FPS + RATE - 1) // RATE
    samples += bytes(2 * round(frames * RATE / FPS) - len(samples))
    with wave.open(str(path), "wb") as fp:
        fp.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        fp.writeframes(samples)
    return frames


def transcribe(cli, weights, parts):
    if hashlib.sha1(weights.read_bytes()).hexdigest() != BASE:
        raise ValueError("wrong recognizer weights")
    out = ROOT / "recognition"
    out.mkdir(exist_ok=False)
    args = [str(cli), "-m", str(weights), "-t", "4", "-l", "en", "-nt", "-otxt", "-np", "-nf",
            "-bs", "1", "-bo", "1"]
    print(json.dumps({"whisper_base_sha1": BASE, "voice": "slt",
                      "cli_sha256": hashlib.sha256(cli.read_bytes()).hexdigest()}), flush=True)
    for part in parts:
        clips = []
        for i, line in enumerate(lines(part)):
            f = out / f"{part}{i}.wav"
            wav(f, line)
            clips.append(f)
        with (out / f"{part}.log").open("wb") as fd:
            subprocess.run(args + list(map(str, clips)), stdout=fd, stderr=subprocess.STDOUT, check=True)
        for i, path in enumerate(clips):
            heard = path.with_suffix(".wav.txt").read_text().strip()
            row = [part, i, heard, hashlib.sha256(path.read_bytes()).hexdigest()]
            print(json.dumps(row, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    transcribe(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:])
