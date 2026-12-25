"""Joint adjudication on the same people and frozen score matrices, no fitting."""
from itertools import product
import os
from pathlib import Path
import sys

import numpy as np
from av_data import dump, digest
import boundary_eval
import exchange_eval
import switching_eval
import cushion_live
from filtered_eval import summaries
from nine import ARMS, contrasts, decision
from syntax_compare import masks
from syntax_data import BODIES, MODES, load
from syntax_eval import LABELS, SEEDS, summarize
from verify_spoken import read, require, sources


def observations(root, stage):
    r = read(f"syntax-{stage}-eval.json")
    b = read(f"syntax-{stage}-base.json")
    sources(r)
    sources(b)
    d = load(root, stage)
    ids = d["ids"]
    parts = masks(load(root, "train"), d)
    result = {}
    for name, keep in parts.items():
        people = np.unique(ids[keep])
        result[name] = dict(n=int(keep.sum()), people=len(people), average={})
    scores = {}
    for key in ("uniform", "counts", *r["models"]):
        path = root/"structured"/(stage+"-"+key+".npy")
        a = np.load(path, allow_pickle=False)
        if key in r["models"]:
            ref = r["models"][key]
            require(ref["rows"] == digest(path) and ref["error"] < 1.e-10)
        else:
            ref = b["baselines"][key]
        require(summarize(d, a)["means"] == ref["means"])
        for part, keep in parts.items():
            if result[part]["people"]:
                v = np.stack([a[keep & (ids == person)].mean((0, 1)) for person in np.unique(ids[keep])])
                scores[key, part] = v.mean(0)
    for part, block in result.items():
        if not block["people"]:
            continue
        for body, mode in product(BODIES, MODES):
            key = body+"_"+mode
            row = np.mean([scores[key+"_"+str(i), part] for i in SEEDS], 0)
            block["average"][key] = dict(zip(LABELS, row.tolist(), strict=True))
        for key in ("uniform", "counts"):
            block["average"][key] = dict(zip(LABELS, scores[key, part].tolist(), strict=True))
    return result


def tables(root, stage):
    ex, ids, p, _ = exchange_eval.load(root, stage)
    sw, i, pref = switching_eval.table(root, stage)
    require(np.array_equal(i, ids) and np.array_equal(p, pref))
    co = read(f"cushion-{stage}-live.json")
    sources(co)
    cu = cushion_live.load_rows(root, stage, co["models"], ids, p)
    bd, i, pref, _, _, _ = boundary_eval.table(root, stage)
    require(np.array_equal(i, ids) and np.array_equal(p, pref))
    records = dict(**ex, **sw, **cu, **bd)
    people = np.unique(ids)
    require(people.tolist() == (list(range(22, 26)) if stage == "dev" else list(range(26, 35))))
    require(np.array_equal(ex[ARMS["O"]], sw["centered_disabled"]) and
            np.array_equal(ex[ARMS["D"]], sw["centered_enabled"]))
    records = {k: records[v] for k, v in ARMS.items()}
    require(len(set(digest_key(a) for a in records.values())) == len(ARMS))
    scores, people_values = {}, [{} for _ in people]
    for key, a in records.items():
        scores[key], d = summaries(a, ids, p)
        for row, x in zip(people_values, d[:, 0], strict=True):
            row[key] = float(x)
    paid = {k: bool(np.max(abs(records[k][:, 4]-records["O"][:, 4])) < 1.e-12) for k in ("P", "F", "D")}
    require(all(paid.values()))
    st = read(f"switching-{stage}-scores.json")
    sources(st)
    risk = {"P": st["effects"]["centered_protected"], "F": co["risk"]["centered"]}
    r = contrasts({k: v["ce"] for k, v in scores.items()}, people_values)
    floor = read("cushion-plans.json")["schedules"]["centered"]["second"]["floor"]
    return dict(scores=scores, stress=risk, paid=paid, decisions=decision(r, risk, floor, paid),
                family=r, people=len(people), n=len(ids))


def digest_key(a):
    from hashlib import sha256
    return sha256(a.tobytes()).digest()


def run(root, stage):
    from nine_lock import check
    check()
    table = tables(root, stage)
    forecast = observations(root, stage)
    check()
    files = ["nine-lock.json", "nine_eval.py", "nine.py", "NINE.md", *[f"{name}-{stage}-{kind}.json"
             for name, kinds in (("syntax", ("eval", "base")), ("filtered", ("live", "scores")),
             ("shield", ("live",)), ("exchange", ("live", "scores", "margins")), ("switching", ("live", "scores")),
             ("cushion", ("live",)), ("boundary", ("live", "scores"))) for kind in kinds]]
    return dict(**table, stage=stage, overlap=forecast, sources={k: digest(k) for k in files})


if __name__ == "__main__":
    s = sys.argv[1]
    require(s in ("dev", "test"))
    dump(Path(f"nine-{s}.json"), run(Path(os.environ["GRID_ROOT"]), s))
