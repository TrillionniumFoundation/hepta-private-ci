"""Explicitly separated image and label stages for UCI, MNIST and USPS."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from hashlib import md5
import argparse
import bz2
import json
import numpy as np

import morph_cell as cell
import nine_eval as prior

HERE = Path(__file__).resolve().parent
URL = "https://www.csie.ntu.edu.tw/~cjlin/libsvmtools/datasets/multiclass/usps.t.bz2"
UPSTREAM = "8ea070ee2aca1ac39742fdd1ef5ed118"
COUNT = {"uci": 1797, "mnist": 10000, "usps": 2007}
BASE = "scan_theta.base"
MAIN = cell.MAIN


def lock():
    prior.lock()
    top = HERE/"morph_frozen.sha256"
    for line in top.read_text().splitlines():
        h, path = line.split()
        if prior.digest((HERE/path).read_bytes()) != h:
            raise ValueError("source changed "+path)
    return prior.digest(top.read_bytes())


def usps(folder):
    raw = (folder/"usps.t.bz2").read_bytes()
    if md5(raw, usedforsecurity=False).hexdigest() != UPSTREAM:
        raise ValueError("different USPS split")
    lines = bz2.decompress(raw).splitlines()
    if len(lines) != COUNT["usps"]:
        raise ValueError("different USPS size")
    return prior.digest(raw), lines


def usps_image(line):
    # Drop the leading field before parsing the 256 indexed values.
    cols = line.split(None, 1)[1].split()
    if len(cols) != 256:
        raise ValueError("USPS feature count")
    values = []
    for idx, token in enumerate(cols, 1):
        pos, v = token.split(b":")
        if int(pos) != idx:
            raise ValueError("USPS feature order")
        values.append(v)
    x = np.asarray(values, dtype=np.float32).reshape(16, 16)
    if not np.isfinite(x).all() or x.min() < -1 or x.max() > 1:
        raise ValueError("USPS feature range")
    return ((x+1)/2*255).astype("u1")


def inputs(name, folder):
    if name == "usps":
        h, lines = usps(folder)
        return h, np.stack([usps_image(r) for r in lines])
    if name == "uci":
        return prior.DEV[2], cell.ink8(prior.inputs(name, folder))
    return prior.IMAGES[2], prior.idx(prior.read(folder, prior.IMAGES), (2051, 10000, 28, 28))


def targets(name, folder, source):
    if name != "usps":
        return prior.targets(name, folder)
    h, lines = usps(folder)
    if h != source:
        raise ValueError("USPS changed")
    return np.array([int(r.split(None, 1)[0])-1 for r in lines])


def predict(name, folder, private, workers):
    pin = lock()
    source, images = inputs(name, folder)
    blocks = [images[i:i+48] for i in range(0, len(images), 48)]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        runs = list(pool.map(cell.run, blocks))
    pred = {k: np.concatenate([z[0][k] for z in runs]).astype("i1") for k in cell.KEYS}
    summary = np.concatenate([z[1] for z in runs])
    receipts = [z[2] for z in runs]
    hashes = {k: prior.digest(v.tobytes()) for k, v in pred.items()}
    if name != "usps":
        legacy = json.loads((HERE/f"nine_{name}_results.json").read_bytes())["meta"]["prediction_sha256"]
        for k in cell.HEADS:
            if legacy[k+".base"] != hashes[k+".base"]:
                raise ArithmeticError("legacy drift "+k)
    table, info = prior.action_table()
    if info["disagreed_with_logical"] or any(not np.array_equal(
            table[np.arange(len(images))%len(table), v+1], v) for v in pred.values()):
        raise ArithmeticError("unexpected offline action")
    if len({r["program"] for r in receipts}) != 1 or sum(r["calls"] for r in receipts) != COUNT[name]:
        raise ArithmeticError("HIA")
    data = dict(name=name, n=len(images), freeze=pin, source_sha256=source,
                pixels_sha256=prior.digest(images.tobytes()), predictions_sha256=hashes,
                responses=info, hia_calls=len(images), hia_program_sha256=receipts[0]["program"],
                receipts_sha256=prior.seal(receipts))
    payload = dict(meta=data, proposals={k: v.tolist() for k, v in pred.items()}, shape=summary.tolist())
    token = prior.seal(payload)
    with private.open("x") as f:
        json.dump(payload, f, sort_keys=True, separators=(",", ":"))
    print(name, token)


def arm(y, v, b, main):
    m = np.zeros((10, 11), dtype=int)
    np.add.at(m, (y, v), 1)
    out = prior.legacy.report(y, v, main)
    ok, before = y == v, y == b
    out.update(gained_vs_base=int((ok & ~before).sum()), lost_vs_base=int((~ok & before).sum()),
               delta_by_class=(np.bincount(y[ok], minlength=10)-
                               np.bincount(y[before], minlength=10)).tolist())
    if out["true_by_pred_then_reject"] != m.tolist():
        raise ArithmeticError("matrix")
    return out


def diagnostics(y, pred, evidence):
    """Count positive native/pooled votes per class pair, without per-user records."""
    groups = []
    for truth, base in ((9, 7), (9, 1), (9, 9), (9, 3), (9, 5), (7, 7), (1, 1),
                        (4, 9), (4, 4), (8, 9), (8, 8), (3, 5), (5, 6)):
        sel = (y == truth) & (pred[BASE] == base)
        item = dict(truth=truth, old=base, n=int(sel.sum()))
        for method in cell.MODES:
            item[method] = int((pred["scan_theta."+method][sel] == truth).sum())
        for i, key in enumerate(("native", "pooled")):
            f = evidence[sel, i, :]
            row = {k: int((f[:, j] >= 2).sum()) for j, k in enumerate(cell.TYPES)}
            row.update(narrow=int(f[:, -2].sum()), wide=int(f[:, -1].sum()))
            item[key+"_majority"] = row
        groups.append(item)
    return groups


def score(name, folder, private, token):
    payload = json.loads(private.read_bytes())
    meta = payload["meta"]
    if (prior.seal(payload) != token or meta["name"] != name
            or meta["n"] != COUNT[name] or meta["freeze"] != lock()):
        raise ValueError("prediction seal")
    pred = {k: np.asarray(payload["proposals"][k], dtype="i1") for k in cell.KEYS}
    for k, v in pred.items():
        if (v.shape != (COUNT[name],) or v.min() < -1 or v.max() > 9
                or prior.digest(v.tobytes()) != meta["predictions_sha256"][k]):
            raise ValueError("column "+k)
    shape = np.asarray(payload["shape"])
    if shape.shape != (COUNT[name], 2, 7):
        raise ValueError("shape")
    y = targets(name, folder, meta["source_sha256"]).astype(int)
    if y.shape != (COUNT[name],) or len(np.unique(y)) != 10 or y.min() != 0 or y.max() != 9:
        raise ValueError("label range")
    arms = {k: arm(y, v, pred[BASE], pred[MAIN]) for k, v in pred.items()}
    def read_nine(v):
        return int(np.count_nonzero((y == 9) & (v == 9)))
    return dict(meta=meta, seal=token, arms=arms, diagnostics=diagnostics(y, pred, shape),
                improved=arms[MAIN]["correct"] > arms[BASE]["correct"]
                         and read_nine(pred[MAIN]) >= read_nine(pred[BASE]),
                main=MAIN, reference=BASE)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("predict","score"))
    parser.add_argument("name", choices=COUNT)
    parser.add_argument("folder", type=Path)
    parser.add_argument("private", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seal")
    args = parser.parse_args()
    if args.stage == "predict":
        predict(args.name, args.folder, args.private, args.workers)
    else:
        print(json.dumps(score(args.name, args.folder, args.private, args.seal),
                         sort_keys=True, indent=2, allow_nan=False))
