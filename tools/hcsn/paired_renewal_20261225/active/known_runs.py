"""Replay the original six arms before adding the subject conditions."""

import json
from pathlib import Path
import sys
import torch

from external_select import load, SHA
from external_suite import ARMS, atomic, array_hash, example
from vocab_model import Backbone, DIGESTS, timer


def run(folder, path, dest):
    torch.set_num_threads(1)
    torch.manual_seed(621383)
    ids = Path("known_cases.json")
    selection = json.loads(ids.read_text())
    if selection["data"] != SHA or selection["model"] != DIGESTS:
        raise ValueError("selection")
    dest.mkdir(exist_ok=True)
    start = {}
    with timer(start, "startup"):
        cases = load(path)
        m = Backbone(folder)
    subjects = set()
    for name in ["known", "fresh"]:
        group = selection[name]
        target = dest / (name + "_raw.json")
        base = dict(
            panel=name,
            inputs=DIGESTS,
            selection=array_hash(ids),
            data=SHA,
            arms=ARMS,
            torch=str(torch.__version__),
            source={
                k: array_hash(Path(k + ".py"))
                for k in [
                    "known_runs",
                    "external_suite",
                    "external_select",
                    "vocab_model",
                    "vocab_experiment",
                    "vocab_math",
                    "vocab_cone",
                ]
            },
        )
        batch = (
            json.loads(target.read_text())
            if target.exists()
            else {**base, "rows": [], "starts": []}
        )
        if not all(batch[k] == v for k, v in base.items()):
            raise ValueError("source changed")
        records = batch["rows"]
        assert [r["id"] for r in records] == [r["id"] for r in group[: len(records)]]
        batch["starts"].append(dict(resume=len(records), startup=start))
        for j, r in enumerate(group):
            data = cases[r["id"]]
            s = data["requested_rewrite"]["subject"]
            assert s not in subjects
            subjects.add(s)
            if j < len(records):
                continue
            row = example(m, data, r, j)
            if name == "known":
                assert r["top"] == r["old"] and row["original"]["pair"][0] < 0
            records.append(row)
            atomic(target, batch)
            print(name, j, r["id"], row["calls"], flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
