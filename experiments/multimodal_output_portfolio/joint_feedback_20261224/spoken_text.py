"""Decode six lexical tokens independently of the video. Cross-check the released naming grammar."""
from pathlib import Path
from zipfile import ZipFile
import os
import re
import numpy as np
from av_data import digest, dump, identity
from ewt_data import matrix
from rav_reader import verify
from resource_opt import require
from spoken_source import references

WORDS = ("bin lay place set", "blue green red white", "at by in with", "",
         "zero one two three four five six seven eight nine", "again now please soon")


def alignment(key, raw):
    rows = [line.split() for line in raw.decode("ascii").splitlines()]
    start = 0
    text = []
    for a, b, w in rows:
        require(int(a) == start and int(b) >= start, "word timing")
        if w not in ("sil", "sp"):
            text.append(w)
        start = int(b)
    require(len(text) == 6 and start == 74500, "word count and duration")
    for i, (w, c) in enumerate(zip(text, key, strict=True)):
        expected = w[0]
        if i != 3:
            words = WORDS[i].split()
            require(w in words, "word")
            if i == 4 and w != "zero":
                expected = str(words.index(w))
        else:
            require(len(w) == 1 and "a" <= w <= "z" and w != "w", "letter")
        require(c == expected, "alignment-video key")
    compiled = " ".join(text)
    require(len(compiled) >= 16, "horizon")
    return compiled


def build(root):
    refs = references(root)
    path = root/"alignments.zip"
    verify(path, *refs["alignments.zip"])
    panel = {}
    lengths = []
    with ZipFile(path) as z:
        for item in z.infolist():
            match = re.fullmatch(r"alignments/s([0-9]{1,2})/([a-z0-9]{6})[.]align", item.filename)
            if not match:
                continue
            i, k = int(match[1]), match[2]
            require(item.file_size < 2000 and (i, k) not in panel, "unique")
            s = alignment(k, z.read(item))
            panel[i, k] = s[:16]
            lengths.append(len(s))
        n = sum(a.filename.endswith(".align") for a in z.infolist())
    keys = sorted(panel)
    people = np.array([i for i, _ in keys])
    require(np.array_equal(np.bincount(people), [0]+[1000]*34), "published panel")
    arr = matrix([panel[item] for item in keys]).reshape(-1, 16)
    p = dict(ids=people, names=np.array([v for _, v in keys]), chars=arr)
    np.savez_compressed(root/"spoken-text.npz", **p)
    return dict(assigned=len(panel), excluded_metadata=n-len(panel), min_chars=min(lengths),
                max_chars=max(lengths), arrays=identity(p), release=refs["alignments.zip"],
                source=digest(__file__), protocol=digest("SPOKEN.md"))


def load(root, i):
    import json
    info = json.loads(Path("spoken-text.json").read_bytes())
    with np.load(root/"spoken-text.npz", allow_pickle=False) as z:
        d = dict(z)
    require(identity(d) == info["arrays"] and info["source"] == digest(__file__), "word data")
    take = d["ids"] == i
    return d["names"][take], d["chars"][take]


if __name__ == "__main__":
    print(dump(Path("spoken-text.json"), build(Path(os.environ["GRID_ROOT"]))))
