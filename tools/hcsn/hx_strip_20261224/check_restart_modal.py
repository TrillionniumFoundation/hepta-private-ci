"""Verify the shared four-view fits, feature splits and optionally the complete local weights."""

import argparse
from pathlib import Path
import json
from hashlib import sha256
from statistics import median
import random
import numpy as np
import torch
import restart_modal as m


def read(i):
    doc = json.loads(Path(f"restart_modal_{i}.json").read_text())
    assert doc["index"] == i and doc["seed"] == m.SEEDS[i]
    assert [len(v) for v in doc["people"]] == [56, 8, 27, 27, 24]
    p, q, r, t, _ = map(set, doc["people"])
    assert not (p & q or p & r or q & r) and r == t
    order = m.RUNS.copy()
    random.Random(doc["seed"] + 91718).shuffle(order)
    assert list(doc["results"]) == doc["order"] == order
    for k, v in doc["results"].items():
        assert v["parameters"] == {"bp_attention": 7580, "raw": 20264}.get(k, 7576)
        assert len(v["checks"]) == 7 and max(v["checks"]) < 1e-4
        assert v["validation"] > 0 and v["cpu"] > 0
        if k.startswith("bp_"):
            assert len(v["history"]) == 12 and np.isfinite(v["history"]).all()
        else:
            assert len(v["history"]) == (0 if k == "raw" else 2)
            for q in v["history"]:
                assert 0.0 < q["retained"] <= 1 + 1e-10 and q["defect"] < 1e-7
        for field, (a, b) in v["stat"].items():
            assert 0 <= v["scale"][field] <= 1
            assert v["scale"][field] == (max(0.0, min(1.0, a / b)) if b else 0.0)
        for name, tasks in v["scores"].items():
            assert list(tasks) == list(m.TRAIN[:2] if name == "transfer" else m.TRAIN + m.TEST)
            for name2, e in tasks.items():
                assert len(e["pred"]) == 64 and e["cpu"] > 0
                assert len(e["error"]) == 3 and all(np.isfinite(z) and z > 0 for z in e["error"])
                assert e["error"][0] == doc["results"]["raw"]["scores"][name][name2]["error"][0]
                if v["scale"][name2[-1]] == 1:
                    assert e["error"][2] == e["error"][1]
                if v["scale"][name2[-1]] == 0:
                    assert e["error"][2] == e["error"][0]
    return doc


def model(root, i, k, v):
    net = m.network(k, m.SEEDS[i])
    with np.load(root / "modal_models" / f"{i}_{k}.npz", allow_pickle=False) as w:
        assert (
            sha256(
                b"".join(s.encode() + b"\0" + w[s].tobytes() for s in sorted(w.files))
            ).hexdigest()
            == v["model"]
        )
        net.load_state_dict({s: torch.from_numpy(w[s]) for s in w.files})
    return net.eval()


def replay(path, docs):
    data, hashes, mu = m.load(path)
    for i, d in enumerate(docs):
        assert hashes == d["inputs"] and d["mean"] == {k: m.digest(v) for k, v in mu.items()}
        for k, v in d["results"].items():
            out = m.predict(model(path, i, k, v), data)
            assert v["scale"] == out["scale"] and v["checks"] == out["checks"]
            for split, values in v["scores"].items():
                for task, e in values.items():
                    for name in ("error", "pred"):
                        assert out["scores"][split][task][name] == e[name]
        print("replayed", i, len(d["results"]), flush=True)


def ratios(d, split, tasks, col):
    return np.array(
        [
            100 * (1 - d["scores"][split][k]["error"][col] / d["scores"][split][k]["error"][0])
            for k in tasks
        ]
    )


def summarize(docs):
    for tag in sorted(m.RUNS):
        values = [d["results"][tag] for d in docs]
        for col in (1, 2):
            metrics = []
            for split in ("known", "novel", "transfer"):
                for t in ((m.TRAIN[:2],) if split == "transfer" else (m.TRAIN, m.TEST)):
                    result = np.stack([ratios(v, split, t, col) for v in values])
                    metrics.append(result.mean())
                    if split == "transfer":
                        metrics.extend(result.mean(0))
            print(tag, col, *np.round([median(v["cpu"] for v in values), *metrics], 5))
    for tag in ("bp_z", "bp_q", "write_z", "write_q"):
        other = tag + "t"
        differences = []
        for item in docs:
            for s in ("known", "novel", "transfer"):
                t = m.TRAIN[:2] if s == "transfer" else m.TRAIN + m.TEST
                a, b = (ratios(item["results"][k], s, t, 2) for k in (tag, other))
                differences.extend(a - b)
        print("linearization", tag, np.mean(differences), np.max(np.abs(differences)))
    for k in ("z", "q"):
        print(
            "speed",
            k,
            median(
                d["results"]["bp_" + k]["cpu"] / d["results"]["write_" + k]["cpu"] for d in docs
            ),
        )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--replay", type=Path)
    args = ap.parse_args()
    m.setup()
    docs = [read(i) for i in range(5)]
    assert all(d["inputs"] == docs[0]["inputs"] and d["people"] == docs[0]["people"] for d in docs)
    assert len(set(d["results"]["raw"]["model"] for d in docs)) == 1
    summarize(docs)
    if args.replay:
        replay(args.replay, docs)
