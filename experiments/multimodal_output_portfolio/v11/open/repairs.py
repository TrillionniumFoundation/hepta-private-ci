"""Post-hoc intervention on three observed failures. No original records are overwritten."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from corpus import inputs, ROOT
from film import produce
from inspect_media import inspect
from score import records
from secondary import Decoder, decode_audio
from slots import normalize, parse
from speech import lines, BASE


def render(root, model):
    root.mkdir(parents=True, exist_ok=False)
    dec = Decoder(model)
    try:
        for i in (2, 4, 47):
            row = inputs()[i]
            label = row if i == 2 else dict(row, place=row["place"].upper())
            folder = root / f"{i:03}"
            produce(folder, label, lines("location")[i], lines("diction")[i])
            receipt = inspect(row, folder)
            heard = dec.recognize(decode_audio(folder / "motion.mp4"))
            print(json.dumps(dict(**receipt, aac=heard), separators=(",", ":")))
    finally:
        dec.close()


def evaluate():
    media = {r["row"]: r for r in records("repair_media.jsonl")}
    original = records("location_media.jsonl")
    raw, *wav = records("diction_asr.jsonl")
    old = records("location_asr.jsonl")[1:]
    compressed = records("location_aac.jsonl")
    if set(media) != {2, 4, 47} or raw["whisper_base_sha1"] != BASE:
        raise ValueError("unexpected recordings")
    changed = []
    primary, secondary, extras = [], [], []
    names = sorted([re.escape(normalize(r["place"])) for r in inputs()], key=len, reverse=True)
    gazetteer = re.compile(r"\b(?:" + "|".join(names) + r")\b")
    for row, r, t, u, c, text in zip(inputs(), original, wav, old, compressed, lines("location"), strict=True):
        i = row["id"]
        assert r["row"] == i and t[:2] == ["diction", i]
        if t[3] != u[3]:
            changed.append(i)
        clip = media.get(i, r)
        assert clip["hashes"]["speech.wav"] == t[3]
        assert clip["hashes"]["text.txt"] == hashlib.sha256((text + "\n").encode()).hexdigest()
        frame = all(clip["read"]) and clip["geometry"] and clip["sync"] and all(parse(row, text))
        primary.append(frame and all(parse(row, t[2])))
        heard = clip.get("aac", c[2])
        secondary.append(frame and all(parse(row, heard)))
        if primary[-1] and secondary[-1] and any(len(gazetteer.findall(normalize(s))) != 1
                                                for s in (heard, t[2])):
            extras.append(i)
    assert changed == [2]
    return dict(changed_audio=changed, extra_places=extras,
                primary_fail=[i for i, ok in enumerate(primary) if not ok],
                secondary_fail=[i for i, ok in enumerate(secondary) if not ok],
                both=sum(x and y for x, y in zip(primary, secondary, strict=True)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--render", nargs=2, type=Path)
    action = parser.parse_args().render
    if action:
        render(*action)
    else:
        print(json.dumps(evaluate(), separators=(",", ":")))
