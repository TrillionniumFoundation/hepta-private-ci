"""Cross-check the validation lock and aggregate actual rank decisions from all 270 paths."""

from pathlib import Path
from hashlib import sha256
import json
from relation_results import read, check
from soft_record import decode


def run():
    files = [
        "hit_order_results.py",
        "hit_order_valid.json",
        "hit_order_test.json",
        "hit_scores.json",
        "shd_rev_index.json",
    ]
    lock, test, base, meta = [read(s) for s in files[1:]]
    assert test["source"] == lock["source"]
    check(test["source"])
    check(base["source"])
    assert test["lock"] == sha256(Path(files[1]).read_bytes()).hexdigest()
    y = decode(meta["labels"])
    sp = decode(meta["people"])
    held = (sp == 4) | (sp == 5)
    assert len(lock["models"]) == len(test["models"]) == 10
    assert len(lock["ridge"]["path"]) == 12
    best = max(lock["ridge"]["path"], key=lambda u: (u[1], u[0]))
    assert best == [lock["ridge"]["winner"], lock["ridge"]["correct"]]
    rows = []
    totals = {
        k: dict(disagreed=0, ties=0, held_gains=0, held_losses=0)
        for k in ("None", "16", "24")
    }
    for a, b in zip(lock["models"], test["models"], strict=True):
        assert all(a[k] == b[k] for k in ("mode", "group", "chosen"))
        r = b["test"]
        m = r["reference"]
        z = decode(m["first"])
        assert len(z) == len(y) == m["n"]
        assert (
            int((z == y).sum()) == m["correct"]
            and int(((z == y) & held).sum()) == m["held"]
        )
        if a["mode"] == "fixed":
            assert m["held"] == base["plain"]["held"]
        assert m["margin"] > 0
        packed = {}
        for key, l in a["valid"]["results"].items():
            assert len(l) == 9
            j = min(l, key=lambda q: (q["different"], -q["j"]))["j"]
            assert j == b["chosen"][key]
            values = r["results"][key]
            assert len(values) == 9 and [x["j"] for x in values] == [x["j"] for x in l]
            for v in values:
                assert v["held"] == m["held"] + v["gain"] - v["loss"]
                assert (
                    0 <= v["gain"] + v["loss"] <= v["different"] <= len(y)
                    and v["paired"] <= v["different"]
                )
                assert 0 <= v["tied"] <= len(y)
                if v["different"] == 0:
                    assert v["first"] == sha256(z.astype("<i8").tobytes()).hexdigest()
            p = next(v for v in values if v["j"] == j)
            packed[key] = [
                p[k]
                for k in ("j", "different", "tied", "held", "correct", "gain", "loss")
            ]
            for k, f in zip(
                totals[key], ["different", "tied", "gain", "loss"], strict=True
            ):
                totals[key][k] += p[f]
        rows.append(
            dict(
                mode=b["mode"],
                group=b["group"],
                held=m["held"],
                official=m["correct"],
                margin=m["margin"],
                picks=packed,
            )
        )
    return dict(
        source={s: sha256(Path(s).read_bytes()).hexdigest() for s in files},
        winners=rows,
        totals=totals,
    )


if __name__ == "__main__":
    print(json.dumps(run(), allow_nan=False, separators=(",", ":")))
