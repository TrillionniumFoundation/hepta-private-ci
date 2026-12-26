"""Independent checks of direct and BP speech prediction counts and pairing errors."""

from pathlib import Path
from hashlib import sha256
import json
import numpy as np
from relation_results import read, check
from soft_record import decode


def main():
    paths = ["hit_scores.py", "shd_rev_index.json", "hit_direct.json"]
    index = read(paths[1])
    y = decode(index["labels"])
    sp = decode(index["people"])
    keep = (sp == 4) | (sp == 5)
    assert (len(y), keep.sum()) == (2264, 1840)
    d = read(paths[2])
    check(d["source"])
    initial = decode(d["initial"])
    ix = d["direct"]["rows"][0]["weight"]
    assert initial.shape == (1121, 20) and sha256(initial.tobytes()).hexdigest() == ix
    plain = d["direct"]["plain"]
    ref = decode(plain["test"]["first"])

    def one(row):
        test = row["test"]
        z = decode(test["first"])
        hit = y == z
        assert y.shape == z.shape and z.max() < 20 and test["hits"] == hit.sum()
        assert test["people"] == [int(hit[sp == i].sum()) for i in (4, 5)]
        assert test["rounding"] == 0 and row["valid"]["rounding"] == 0
        old = ref == y
        return dict(
            valid=row["valid"]["hits"],
            test=int(hit.sum()),
            held=int(hit[keep].sum()),
            speakers=test["people"],
            gain=int((hit & ~old & keep).sum()),
            loss=int((~hit & old & keep).sum()),
            train={k: v["cpu"] for k, v in row["seconds"].items()},
        )

    info = one(plain)
    direct = []
    for r in d["direct"]["rows"]:
        assert r["equivalence"] < 1e-9 and r["normal"] < 1e-10
        panel = one(r)
        z = decode(r["test"]["first"])
        pi = np.asarray(r["order"]).argsort() // 2
        delta = keep & (z != ref)
        direct.append(
            dict(
                **panel,
                kind=r["kind"],
                group=r["group"],
                changed=int(delta.sum()),
                same_pair=int((delta & (pi[z] == pi[ref])).sum()),
                max_coeff=r["equivalence"],
                rank=r["calibration"]["rank"],
            )
        )
    bp = {}
    for seed in (431, 773, 991):
        f = f"hit_bp_{seed}.json"
        paths.append(f)
        a = read(f)
        assert a["source"] == d["source"] and a["input_hash"] == d["input_hash"]
        assert sha256(Path(paths[2]).read_bytes()).hexdigest() == a["direct_hash"]
        for r in a["records"]:
            if r["arm"] == "write_bp":
                assert (
                    sha256(initial.astype("float32").tobytes()).hexdigest() == r["init"]
                )
            else:
                assert (
                    sha256(
                        np.zeros(initial.shape, dtype="float32").tobytes()
                    ).hexdigest()
                    == r["init"]
                )
            bp.setdefault(r["arm"], []).append(
                dict(seed=seed, **one(r), fast=r["test"]["fast"])
            )
    return dict(
        source={f: sha256(Path(f).read_bytes()).hexdigest() for f in paths},
        plain=info,
        direct=direct,
        bp=bp,
    )


if __name__ == "__main__":
    print(json.dumps(main(), allow_nan=False, separators=(",", ":")))
