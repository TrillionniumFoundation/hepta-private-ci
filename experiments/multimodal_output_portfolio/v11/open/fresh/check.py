"""Score a fixed holdout. Years, grammar and all known place aliases are fixed before any decoding."""
import hashlib
import json
import sys
import re
from pathlib import Path

import numpy as np
from trial import ARMS, ROOT, caption, inputs

sys.path.insert(0, str(ROOT.parent))
from inspect_media import visible
import slots
from speech import BASE

PANEL = inputs()
PREVIOUS = json.loads((ROOT.parent / "inputs.json").read_text())
for k in range(1952, 2008, 5):
    slots.NUMBERS[slots.words(k)] = str(k)
slots.NUMBERS["two thousand and seven"] = "2007"
slots.NUMBERS["two thousand and two"] = "2002"
slots.LONGEST = re.compile(r"\b(?:" + "|".join(sorted(slots.NUMBERS, key=len, reverse=True)) + r")\b")
NAMES = sorted({re.escape(slots.normalize(r["place"])) for r in PANEL + PREVIOUS}, key=len, reverse=True)
PLACES = re.compile(r"\b(?:" + "|".join(NAMES) + r")\b")
KEYS = ["text", "picture", "whisper", "sphinx_raw", "sphinx_aac", "primary", "same_pcm", "compressed",
        "strict"]


def records(name):
    return list(map(json.loads, (ROOT / name).read_text().splitlines()))


def digest(x):
    return hashlib.sha256(x.encode()).hexdigest()


def summarize(arm):
    media = records(arm + "_media.jsonl")
    meta, *whisper = records(arm + "_asr.jsonl")
    assert meta["whisper_base_sha1"] == BASE
    bits = []
    names = []
    slots_by_row = []
    for row, item, observed in zip(PANEL, media, whisper, strict=True):
        i = row["id"]
        assert observed[:2] == [arm, i] and (item["arm"], item["row"]) == (arm, i)
        assert observed[3] == item["hashes"]["speech.wav"]
        text = caption(row, arm)
        assert digest(text + "\n") == item["hashes"]["text.txt"]
        assert item["read"] == [visible(row, s) for s in item["ocr"]] and len(item["read"]) == 2
        picture = item["sync"] and item["geometry"] and all(item["read"])
        heard = [observed[2], item["same_wav"], item["aac"]]
        unique = [PLACES.findall(slots.normalize(s)) == [slots.normalize(row["place"])] for s in heard]
        parsed = [slots.parse(row, s) for s in [text] + heard]
        good, wav, plain, aac = map(all, parsed)
        primary = good and picture and wav
        bits.append([good, picture, wav, plain, aac, primary, primary and plain,
                     primary and aac, primary and plain and aac and all(unique)])
        names.append(unique)
        slots_by_row.append(parsed)
    flags = np.array(bits, int)
    pairs = {}
    for left, right in ((2, 3), (3, 4), (2, 4)):
        pairs[KEYS[left] + "_vs_" + KEYS[right]] = [
            int(((flags[:, left] == x) & (flags[:, right] == y)).sum())
            for x, y in ((1, 1), (1, 0), (0, 1), (0, 0))]
    totals = dict(zip(KEYS, flags.sum(0).tolist(), strict=True))
    return flags, dict(hits=totals, frames=sum(v["frames"] for v in media),
                       min_correlation=min(v["corr"] for v in media), pairs=pairs,
                       slot_hits=np.sum(slots_by_row, 0).tolist(), names=np.sum(names, 0).tolist(),
                       failures={k: np.where(flags[:, i] == 0)[0].tolist() for i, k in enumerate(KEYS)})


def run():
    assert len(PANEL) == len({x["place"] for x in PANEL}) == 60
    assert not ({x["place"] for x in PANEL} & {x["place"] for x in PREVIOUS})
    assert not ({k for x in PANEL for k in x["years"]} & {k for x in PREVIOUS for k in x["years"]})
    assert hashlib.sha256((ROOT / "holdout.json").read_bytes()).hexdigest() == \
        "39a892e8d21810ec5a402cbcfa3a09bf1722e403ceb79197e5b9e39271d53d0b"
    (a, first), (b, second) = map(summarize, ARMS)
    # Matched countries. The ten fixed date windows are held in equal proportions.
    rng = np.random.default_rng(31415)
    ix = rng.integers(0, 6, size=(9999, 6, 10)) * 10 + np.arange(10)
    result = {}
    for name in ("primary", "same_pcm", "compressed", "strict"):
        k = KEYS.index(name)
        diff = b[:, k] - a[:, k]
        interval = np.quantile(diff[ix].mean((1, 2)), [.025, .975]).tolist()
        result[name] = dict(delta=float(diff.mean()), interval=interval,
                            gains=np.where(diff == 1)[0].tolist(), losses=np.where(diff == -1)[0].tolist())
    return dict(year=first, place=second, place_minus_year=result)


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":"), allow_nan=False))
