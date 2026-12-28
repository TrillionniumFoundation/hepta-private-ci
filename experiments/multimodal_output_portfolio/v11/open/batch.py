"""Render, verify and transcribe. Reuse only byte-identical same-item clips."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import json
import shutil

from corpus import inputs
from speech import lines
from film import produce
from inspect_media import inspect, digest
from secondary import Decoder, decode_audio


def same_clip(src, receipt, text):
    return ((src / "text.txt").read_text() == text + "\n"
            and all(digest(src / key) == val for key, val in receipt["hashes"].items()))


def load_cache(root, cache):
    seen = {}
    for part in cache:
        with open(f"{part}_media.jsonl") as fp, open(f"{part}_aac.jsonl") as af:
            for row, line in zip(map(json.loads, fp), map(json.loads, af), strict=True):
                i = row["row"]
                src = root / part / f"{i:03}"
                caption = (src / "text.txt").read_text().rstrip("\n")
                if [part, i] != line[:2] or row["hashes"]["motion.mp4"] != line[3]:
                    raise ValueError("inconsistent acoustic or media record")
                seen[(i, caption)] = src, row, line
    return seen


def process(root, part, model, seen, jobs):
    def deliver(pair):
        row, text = pair
        i = row["id"]
        path = root / part / f"{i:03}"
        if (i, text) in seen:
            src, d, sound = seen[i, text]
            if not same_clip(src, d, text):
                raise ValueError("invalid cache")
            shutil.copytree(src, path)
            return dict(d, part=part), [part] + sound[1:], path, text
        produce(path, row, text)
        return dict(part=part, **inspect(row, path)), None, path, text

    # Newly synthesized clips are decoded independently. Cached files carry
    # transcripts from an earlier identical bitstream and full-file verification.
    dec = Decoder(model)
    try:
        with open(f"{part}_media.jsonl", "x") as out, open(f"{part}_aac.jsonl", "x") as speech:
            with ThreadPoolExecutor(jobs) as pool:
                for d, snd, path, line in pool.map(deliver, zip(inputs(), lines(part), strict=True)):
                    if snd is None:
                        raw = decode_audio(path / "motion.mp4")
                        snd = [part, d["row"], dec.recognize(raw), d["hashes"]["motion.mp4"]]
                    print(json.dumps(d, separators=(",", ":")), file=out, flush=True)
                    print(json.dumps(snd, separators=(",", ":")), file=speech, flush=True)
    finally:
        dec.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("model", type=Path)
    ap.add_argument("parts", nargs="+")
    ap.add_argument("--cache", nargs="*", default=[])
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args()
    for part in a.parts:
        process(a.root, part, a.model, load_cache(a.root, a.cache), a.jobs)
        a.cache.append(part)
