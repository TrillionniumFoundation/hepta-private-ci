"""Reconstruct held retention masks from both train arms and all evaluation tables."""

from pathlib import Path
from hashlib import sha256
import json, zlib, base64
import numpy as np
from relation_results import read, check
from soft_record import decode
from t4_relation_results import context, proof, scores


def main():
    c, splits = context()
    meta = read("relation_t4_meta.json")
    incoming = proof(meta)
    paths = [
        "contact_scores.py",
        "t4_relation_results.py",
        "relation_t4_meta.json",
        "t4_context.json",
        "contact_210.json",
        "contact_214.json",
        "edges210.json",
        "edges214.json",
    ]
    new = read("contact_214.json")
    for path in paths[4:]:
        check(read(path)["source"])
    assert new["rows"]["legacy"]["hash"] == meta["tables"]
    groups = {}
    allrows = []
    for mode in ["full", "half"]:
        file = f"contact_train_{mode}.json"
        paths.append(file)
        r = read(file)
        check(r["source"])
        assert r["mode"] == mode and r["steps"] == 192 and r["torch"] == new["version"]
        assert r["input"] == meta["inputs"] and r["tables"]["legacy"] == meta["tables"]
        assert (
            r["tables"]["analytic"]
            == r["tables"]["two_cells"]
            == new["rows"]["analytic"]["hash"]
        )
        originals = {(row["model"], row["seed"]): row for row in incoming[mode]}
        inv, seen = splits[mode]
        assert len(r["records"]) == 12
        for row in r["records"]:
            key = mode + "_" + row["arm"] + "_" + row["kind"]
            k = groups.setdefault(
                key,
                dict(
                    test=[],
                    legacy=[],
                    fixed=[],
                    other=[],
                    same=[],
                    target=[],
                    repairs=[],
                    t4=[],
                    max_gap=[0.0, 0.0],
                    n=0,
                ),
            )
            old = originals[(row["arm"], row["seed"])]
            assert old["stream"] == row["stream"]
            raw = sha256(zlib.decompress(base64.b64decode(old["raw"]))).hexdigest()
            panel = row["panel"]
            assert panel["analytic"] == panel["two_cells"]
            truth = decode(row["physical"])
            assert len(truth) == len(old["first"])
            k["n"] += len(truth)
            strict = {}
            for j, name in enumerate(("legacy", "analytic", "physical")):
                p = truth if name == "physical" else decode(panel[name]["first"])
                if j < 2:
                    changes = np.flatnonzero(p != truth).tolist()
                    assert changes == panel[name]["changed"]
                    k["max_gap"][j] = max(k["max_gap"][j], panel[name]["gap"])
                    k["repairs" if j else "target"].append(len(changes))
                mask = c.route(p[inv])
                detail = c.measure(mask, seen)["test"]
                strict[name] = scores(c, mask)
                assert int(strict[name].sum()) == detail["both"]
                k[("legacy", "fixed", "test")[j]].append(detail["both"])
                if name == "physical":
                    k["other"].append(detail["other"])
            k["t4"].append(
                int(
                    (
                        decode(panel[row["kind"]]["first"]) != np.asarray(old["first"])
                    ).sum()
                )
            )
            k["same"].append(raw == panel[row["kind"]]["digest"])
            allrows.append(
                [
                    key,
                    row["seed"],
                    int((strict["legacy"] != strict["physical"]).sum()),
                    int((strict["analytic"] != strict["physical"]).sum()),
                ]
            )
    assert len(groups) == 8 and all(len(v["test"]) == 3 for v in groups.values())
    return dict(
        source={p: sha256(Path(p).read_bytes()).hexdigest() for p in paths},
        groups=groups,
        strict_flip=allrows,
    )


if __name__ == "__main__":
    print(json.dumps(main(), separators=(",", ":"), allow_nan=False))
