"""Keep identities outside the forward pass and validate the prospective split."""

import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

import numpy as np

import catalogue as c
import extract_grid as x
import witness

HERE = Path(__file__).resolve().parent


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def roster(home, work, who):
    seen = set()
    ids = []
    failed = Counter()
    video = []
    audio = []
    command = []
    names = []
    totals = []
    for n in who:
        count = 0
        for i, group in enumerate(c.selected(home, n)):
            f = work / f"speaker{n:02d}" / f"batch{i:02d}.npz"
            with np.load(f, allow_pickle=False) as block:
                if block["version"].item() != x.code():
                    raise ValueError("capture code mismatch")
                if not np.array_equal([e.CRC for e in group], block["crc"]):
                    raise ValueError("wrong media")
                if list(block["names"]) != [
                    Path(e.filename).stem.lower() for e in group
                ]:
                    raise ValueError("roster names")
                for t in block["sha"]:
                    if t in seen:
                        raise ValueError("duplicate MPEG")
                    seen.add(str(t))
                sel = block["good"]
                failed.update(block["reason"][~sel].tolist())
                if (block["reason"][sel] != "").any():
                    raise ValueError("incomplete admission")
                entries = int(sel.sum())
                if entries:
                    video.append(block["frames"][sel])
                    audio.append(block["wav"][sel])
                    command.extend([divmod(i, 4)] * entries)
                    ids.extend([n] * entries)
                    count += entries
                names.extend(block["names"].tolist())
        totals.append(count)
    if not all(totals) or len(seen) != len(names) or len(set(names)) != len(seen):
        raise ValueError("coverage")
    data = {
        "video": np.concatenate(video),
        "audio": np.concatenate(audio),
        "labels": np.asarray(command),
        "actor": np.asarray(ids),
    }
    k = len(ids)
    if data["video"].shape != (k, 14, 5, 32, 32, 3) or data["audio"].shape != (
        k,
        14,
        1600,
    ):
        raise ValueError("shape")
    inventory = {
        "people": len(who),
        "chosen": len(seen),
        "usable": k,
        "omitted": dict(failed),
        "min": min(totals),
        "max": max(totals),
        "sources": hashlib.sha256("".join(sorted(seen)).encode()).hexdigest(),
        "arrays": {
            name: hashlib.sha256(memoryview(d).cast("B")).hexdigest()
            for name, d in data.items()
        },
    }
    return data, inventory, seen


def signature():
    return {
        p.name: sha(p)
        for p in (
            Path(__file__),
            Path(x.__file__),
            Path(c.__file__),
            Path(witness.__file__),
            c.PLAN,
        )
    }


def audit(home, work):
    _urls, _total, audio = witness.directory(home)
    maps, dates = witness.catalog(home, audio)
    matches = witness.correlate_all(home, work)
    if len(matches) != 33:
        raise ValueError("speaker waveform coverage")
    split = {}
    used = set()
    for stage, who in c.GROUPS.items():
        data, info, seen = roster(home, work, who)
        if used & seen:
            raise ValueError("recording leakage")
        used |= seen
        split[stage] = info
        del data
    evidence = {
        "code": signature(),
        "record": "10.5281/zenodo.3625687",
        "alignment_index": maps,
        "train_quantiles": dates,
        "actors": len(matches),
        "min_correlation": min(abs(t[2]) for t in matches),
        "max_correlation": max(abs(t[2]) for t in matches),
        "min_abs_lag": min(abs(t[1]) for t in matches),
        "max_abs_lag": max(abs(t[1]) for t in matches),
        "distinct_mpeg": len(used),
        "split": split,
    }
    print(evidence)
    with (HERE / "sources_v1.json").open("x") as f:
        print(json.dumps(evidence, sort_keys=True, indent=2), file=f)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("home", type=Path)
    p.add_argument("work", type=Path)
    os.umask(0o077)
    audit(**vars(p.parse_args()))
