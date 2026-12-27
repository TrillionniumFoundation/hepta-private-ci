"""Paired media realization and two independent, same-grammar Sphinx streams."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import wave

from trial import ARMS, inputs, caption

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from film import produce
from inspect_media import inspect
import secondary
from slots import words


def adapt():
    secondary.inputs = inputs
    original = secondary.grammar
    old = " | ".join(words(i) for i in range(1950, 2010, 5))
    new = " | ".join(words(i) for i in range(1952, 2008, 5))
    grammar = original()
    assert grammar.count(old) == 1
    fixed = grammar.replace(old, new)
    secondary.grammar = lambda: fixed


def render(root, model, arm, jobs):
    if arm not in ARMS:
        raise ValueError("unknown arm")
    adapt()
    raw, movie = secondary.Decoder(model), secondary.Decoder(model)
    def one(row):
        folder = root / arm / f'{row["id"]:03}'
        produce(folder, row, caption(row, arm))
        return folder, inspect(row, folder)
    try:
        with ThreadPoolExecutor(jobs) as pool:
            for p, r in pool.map(one, inputs()):
                with wave.open(str(p / "speech.wav"), "rb") as fp:
                    pcm = fp.readframes(fp.getnframes())
                encoded = secondary.decode_audio(p / "motion.mp4")
                responses = {"same_wav": raw.recognize(pcm), "aac": movie.recognize(encoded)}
                print(json.dumps(dict(arm=arm, **r, **responses), separators=(",", ":")), flush=True)
    finally:
        raw.close()
        movie.close()


if __name__ == "__main__":
    render(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]))
