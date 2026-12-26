"""Validate the search trajectories against every stored baseline decision."""

from pathlib import Path
from hashlib import sha256
import json, sys
import numpy as np
from relation_results import read, check
from soft_record import decode


def pairs():
    q = list(range(12))
    for _ in range(3):
        for j in range(6):
            yield [q[j], q[11 - j]]
        q.insert(1, q.pop())


def run(folder):
    meta = read("shd_rev_index.json")
    y = decode(meta["labels"])
    sp = decode(meta["people"])
    hold = np.isin(sp, [4, 5])
    assert hold.sum() == 1840 and len(y) == 2264
    source = {"orbit_results.py": sha256(Path(__file__).read_bytes()).hexdigest()}
    results = {}
    for k in ["pca", "weighted"]:
        ref = read(f"time_rank_{k}_0.json")["rows"]
        for a in ["warm", "lowpass", "sigmoid"]:
            name = f"orbit_{k}_{a}.json"
            u = read(folder / name)
            source[name] = sha256((folder / name).read_bytes()).hexdigest()
            check(u["source"])
            r = u["record"]
            assert u["start"] == k and r["trial"] == a
            ids = r["history"]
            assert (
                len(ids) == 4
                and ids[0]["valid"] == ref[a]["valid"]
                and ids[0]["test"] == ref[a]["test"]
            )
            idx = max(range(4), key=lambda j: ids[j]["valid"])
            assert r["selected"] == idx
            val = ids[0]["loss"]
            errs = []
            choices = []
            for t, (s, p) in enumerate(zip(r["steps"], pairs(), strict=True)):
                assert s["pair"] == p and len(s["values"]) == 8
                v = [x for x, b in s["values"]]
                assert max(b for x, b in s["values"]) < 1e-9 and abs(v[0] - val) < 1e-9
                j = v.index(min(v)) if v[0] - min(v) > 1e-10 else 0
                assert j == s["chosen"] and len(s["dense"]) == (8 if t == 0 else 0)
                errs.extend(s["dense"])
                choices.append(j)
                val = v[j]
                if t % 6 == 5:
                    row = ids[t // 6 + 1]
                    assert (
                        abs(row["loss"] - val) < 1e-8
                        and max(
                            row[q]
                            for q in ("feature_drift", "weight_drift", "geometry")
                        )
                        < 1e-8
                    )
            compare = []
            for j, row in enumerate(ids):
                test = row["test"]
                hit = decode(test["pred"]) == y
                if j == 0:
                    origin = hit
                assert int(hit.sum()) == test["all"] and test["held"] == [
                    int(hit[sp == i].sum()) for i in (4, 5)
                ]
                compare.append(
                    dict(
                        all=int(hit.sum()),
                        held=int(hit[hold].sum()),
                        by_speaker=test["held"],
                        gained=int((hold & hit & ~origin).sum()),
                        lost=int((hold & ~hit & origin).sum()),
                        valid=row["valid"],
                        loss=row["loss"],
                    )
                )
            clock = r["clock"]
            results[k + "_" + a] = dict(
                best=idx,
                rows=compare,
                choices=choices,
                changed=sum(j != 0 for j in choices),
                max_dense=np.max(errs, 0).tolist(),
                geometry=max(h["geometry"] for h in ids[1:]),
                train=sum(t["cpu"] for p, t in clock.items() if p != "test"),
                search=sum(t["cpu"] for p, t in clock.items() if p.startswith("sweep")),
            )
    return dict(
        source=source, speakers=[int((sp == i).sum()) for i in (4, 5)], results=results
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")),
            allow_nan=False,
            separators=(",", ":"),
        )
    )
