"""Match ordered future characters and complete anonymous vote histograms to private prefixes."""
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
from av_data import digest, dump, identity, load
from av_extract import scripts
from bank_data import raw
from bank_source import source
from clips import COMMIT, assignments
from media import DEFECTS
from resource_opt import require

VOTES = ("FaceVote", "VoiceVote", "MultiModalVote")
KEYS = "ADFHNS"
SIZES = {"train": (56, 1008), "cal": (8, 512), "outer": (27, 883)}


def dates():
    return (4, 5, 6, 8)


def vote_index(repo):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args])
    require(git("rev-parse", "HEAD").decode().strip() == COMMIT, "source revision")
    blobs = {"summaryTable": "77b40b6c688687800348320c784e4c387c7731ab",
             "tabulatedVotes": "d7c352529eefc856cc99f1ddba6346faf54d2703"}
    def read(name):
        path = "HEAD:processedResults/"+name+".csv"
        require(git("rev-parse", path).decode().strip() == blobs[name], "source blob")
        return list(csv.DictReader(git("show", path).decode("utf-8").splitlines()))
    summary, rows = read("summaryTable"), read("tabulatedVotes")
    size = len(summary)
    require(size == 7442 and len(rows) == 3*size, "vote panel")
    values = {}
    info = {}
    for j, key in enumerate(("VoiceVote", "FaceVote", "MultiModalVote"), 1):
        count, ties = [], 0
        for i, parent in enumerate(summary):
            item = rows[(j-1)*size+i]
            name = parent["FileName"]+".flv"
            require(item["fileName"]+".flv" == name and int(item[""]) == j*100000+i+1, "condition")
            freq = np.array([int(item[k]) for k in KEYS])
            chosen = {k for k, v in zip(KEYS, freq) if v == freq.max()}
            total = int(freq.sum())
            require(total == int(item["numResponses"]) and total > 0 and freq.min() >= 0 and
                    set(item["emoVote"].split(":")) == chosen and item["emoVote"] == parent[key],
                    "published votes")
            count.append(total)
            ties += int(len(chosen) > 1)
            record = values.setdefault(name, {})
            require(key not in record, "unique")
            record[key] = freq
        info[key] = dict(ties=ties, total=sum(count), lower=min(count), upper=max(count))
    require(len(values) == size and all(len(v) == 3 for v in values.values()), "all channels")
    return {k: np.stack([a[label] for label in VOTES]) for k, a in values.items()}, dict(
        commit=COMMIT, blobs=blobs, rows=len(rows), recordings=size, counts=info)


def labels(root, stage):
    if stage == "train":
        ids, x, y = load(root, 0)
        keys = [f"{who}_{script}_{label}_XX.flv" for group, who, script, label in assignments()
                if group == "train" and f"{who}_{script}_{label}_XX.flv" not in DEFECTS]
        with np.load(root/"prefix.npz", allow_pickle=False) as old:
            codes = old["script"]
            ref = json.loads(Path("av-prefix.json").read_bytes())
            require(sha256(codes.tobytes()).hexdigest() == ref["digests"]["script"] and
                    codes[old["group"] == 0].tolist() == [k.split("_")[1] for k in keys],
                    "training order")
    else:
        d = raw(root, stage)
        ids, x, y = d["ids"], d["x"], d["y"]
        keys = list(source(stage))
    require(len(keys) == len(set(keys)) == len(ids) and
            np.array_equal([int(k[:4]) for k in keys], ids), "actor and row")
    return keys, ids, x, y


def sources(stage):
    files = ["audience_data.py", "AUDIENCE.md", "av-prefix.json", "av_data.py", "av_extract.py",
             "bank_source.py", "bank_data.py"]
    if stage != "train":
        files.append("bank-"+stage+".json")
    return {k: digest(k) for k in files}


def prepare(root, stage):
    tables, review = vote_index(os.environ["CREMA"])
    keys, ids, x, y = labels(root, stage)
    require((len(np.unique(ids)), len(ids)) == SIZES[stage], "population")
    codes = [k.split("_")[1] for k in keys]
    lookup = scripts(os.environ["CREMA"], set(codes))
    raw_text = np.stack([lookup[k][:16] for k in codes])
    require(np.array_equal(raw_text[:, :8], x[:, :, :27]) and
            np.array_equal(raw_text[:, 8:].mean(1), y[:, :27]), "positions")
    votes = np.stack([tables[k] for k in keys])
    if stage != "train":
        for other in (("train",) if stage == "cal" else ("train", "cal")):
            ref = read(root, other)
            require(set(ref["ids"]).isdisjoint(ids), "exclusive actors")
    pack = dict(ids=ids, x=x, order=raw_text[:, 8:], physical=y[:, 27:], votes=votes)
    out = root/"audience"
    out.mkdir(mode=0o700, exist_ok=True)
    np.savez(out/(stage+".npz"), **pack)
    return dict(data=identity(pack), sources=sources(stage), stage=stage, source=review,
                rows=len(x), actors=len(np.unique(ids)), scripts=len(lookup),
                dimensions={k: list(v.shape) for k, v in pack.items()},
                rating_totals=votes.sum((0, 2)).tolist(), order=list(VOTES))


def read(root, stage):
    ref = json.loads(Path("audience-"+stage+".json").read_bytes())
    with np.load(root/"audience"/(stage+".npz"), allow_pickle=False) as z:
        pack = dict(z)
    require(identity(pack) == ref["data"] and ref["sources"] == sources(stage), "data")
    return pack


if __name__ == "__main__":
    os.umask(0o077)
    stage = sys.argv[1]
    require(stage in SIZES, "stage")
    result = prepare(Path(os.environ["AV_CACHE"]), stage)
    dump(Path("audience-"+stage+".json"), result)
    print(result["source"], result["rating_totals"])
