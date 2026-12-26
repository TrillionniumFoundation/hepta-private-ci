"""A separate instance of the pinned CREMA-D decoder for the 21-slot task."""

import argparse
import hashlib
import importlib.util
import os
from pathlib import Path

import numpy as np
import segments
from select_rule import sha

from roster import PEOPLE, TEXT, manifest

HERE = Path(__file__).resolve().parent
SLOTS = 21


def clock():
    # Keep the original 25-slot study module untouched in this process.
    spec = importlib.util.spec_from_file_location("recourse_clock", segments.__file__)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.SLOTS = SLOTS
    module.SCRIPTS = {k: v.encode() for k, v in TEXT.items()}
    if segments.SLOTS != 25 or len(segments.SCRIPTS) != 2:
        raise ValueError("legacy decoder changed")
    return module


DECODE = clock()


def cache(directory):
    bundle = [
        HERE / "ROSTER_ZH.md",
        HERE / "screen.py",
        HERE / "roster.py",
        Path(segments.__file__),
    ]
    version = hashlib.sha256("".join(map(sha, bundle)).encode()).hexdigest()
    return directory / version


def groups(repo):
    bank = manifest(repo)
    named = {actor: {} for actor in PEOPLE}
    for name in sorted(bank):
        named[int(name[:4])][name] = bank[name]
    return named


def load(directory, split, index):
    place = cache(directory)
    for i in DECODE.GROUP[split]:
        with np.load(place / f"{i}.npz", allow_pickle=False) as f:
            if f["id"].tolist() != [ref[0] for ref in index[i].values()]:
                raise ValueError("media commitment mismatch")
            letters = [
                list(TEXT).index(name.split("_")[1])
                for name, reason in zip(index[i], f["reason"], strict=True)
                if reason == "included"
            ]
            if letters and letters != f["script"].tolist():
                raise ValueError("wrong labels")
    data, stats = DECODE.load(place, split)
    stats["scripts"] = np.bincount(data["script"], minlength=len(TEXT)).tolist()
    stats["decoder"] = place.name
    return data, stats


def run(repo, directory, strict):
    place = cache(directory)
    place.mkdir(mode=0o700, parents=True, exist_ok=True)
    index = groups(repo)
    completed = set()
    for i, bank in index.items():
        if DECODE.extract((i, bank, directory / "sources", place)):
            completed.add(i)
            if len(completed) % 10 == 0:
                print("actors", len(completed), flush=True)
    for stage, actors in DECODE.GROUP.items():
        if set(actors).issubset(completed):
            print(stage, load(directory, stage, index)[1], flush=True)
    print("complete", len(completed), len(PEOPLE), flush=True)
    if strict and completed != set(PEOPLE):
        raise ValueError("sources not complete")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("repo", type=Path)
    p.add_argument("directory", type=Path)
    p.add_argument("--strict", action="store_true")
    os.umask(0o077)
    run(**vars(p.parse_args()))
