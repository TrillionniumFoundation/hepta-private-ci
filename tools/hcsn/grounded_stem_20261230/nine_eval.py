"""Offline transfer protocol. Predict from the image file alone before obtaining labels."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
from hashlib import sha256
import json
from pathlib import Path
import struct
import numpy as np
import optical_eval as legacy
import nine_cell as cell
from tools.hcsn.grounded_stem_20261230 import organ

HERE = Path(__file__).resolve().parent
MNIST = "https://storage.googleapis.com/cvdf-datasets/mnist/"
IMAGES = ("t10k-images-idx3-ubyte.gz", 1648877, "8d422c7b0a1c1c79245a5bcf07fe86e33eeafee792b84584aec276f5a2dbc4e6")
LABELS = ("t10k-labels-idx1-ubyte.gz", 4542, "f7ae60f92e00ec6debd23a6088c31dbd2371eca3ffa0defaefb259924204aec6")
DEV = ("optdigits.tes", 264712, "6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8")
KEYS = [k+"."+e for k in cell.BASE for e in cell.EDITS]
N = {"mnist": 10000, "uci": 1797}


def digest(x):
    return sha256(x).hexdigest()


def seal(data):
    return digest(json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def lock():
    legacy.lock()
    top = HERE/"nine_frozen.sha256"
    for row in top.read_text().splitlines():
        expected, name = row.split()
        src = Path(organ.__file__).resolve().parent/name[4:] if name.startswith("act/") else HERE/name
        if digest(src.read_bytes()) != expected:
            raise ValueError("source changed: "+name)
    return digest(top.read_bytes())


def read(folder, spec):
    name, size, h = spec
    data = (folder/name).read_bytes()
    if len(data) != size or digest(data) != h:
        raise ValueError("bad file "+name)
    return data


def idx(data, header):
    raw = gzip.decompress(data)
    n = 4*len(header)
    if struct.unpack(">"+"I"*len(header), raw[:n]) != header:
        raise ValueError("bad IDX header")
    return np.frombuffer(raw[n:], "u1").reshape(header[1:])


def inputs(name, folder):
    if name == "uci":
        return legacy.pixels(read(folder, DEV).splitlines())
    x = idx(read(folder, IMAGES), (2051, 10000, 28, 28))
    return np.stack([cell.tile(z) for z in x])


def targets(name, folder):
    if name == "uci":
        return np.array([int(r.rsplit(b",", 1)[1]) for r in read(folder, DEV).splitlines()])
    return idx(read(folder, LABELS), (2049, 10000))


def action_table():
    """Exhaust the 20 x 11 finite offline domain and test invalid controls."""
    model = organ.ax.open_model("0.1B")
    orders = [[(offset+sign*i)%10 for i in range(10)]
              for sign in (1, -1) for offset in range(10)]
    table, malformed = [], 0
    for order in orders:
        nodes = [(str(v), 32+64*(i%5), 32+64*(i//5)) for i, v in enumerate(order)]
        answers = []
        for d in range(-1, 10):
            p = organ.point(model, d, nodes)
            if p < -1 or p >= len(nodes):
                raise ValueError("invalid point")
            answers.append(-1 if p < 0 else int(nodes[p][0]))
        table.append(answers)
        for bad in (nodes[:-1], [nodes[0]]+nodes[:-1]):
            for d in range(10):
                if organ.point(model, d, bad) != -1:
                    raise ValueError("invalid layout accepted")
                malformed += 1
    a = np.array(table, "i1")
    return a, dict(queries=int(a.size), disagreed_with_logical=int((a != np.arange(-1, 10)).sum()),
                   malformed_rejected=malformed, table_sha256=digest(a.tobytes()))


def predict(name, folder, private, workers):
    pin = lock()
    x = inputs(name, folder)
    blocks = [x[i:i+240] for i in range(0, len(x), 240)]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        runs = list(pool.map(cell.predict_many, blocks))
    preds = {k: np.concatenate([r[0][k] for r in runs]).astype("i1") for k in KEYS}
    hashes = {k: digest(v.tobytes()) for k, v in preds.items()}
    hist = json.loads((HERE/"optical_results.json").read_bytes())
    if name == "uci":
        for k in cell.BASE:
            if hashes[k+".base"] != hist["prediction_i8_sha256"][k]:
                raise ValueError("UCI prediction drift "+k)
    vm = [r[1] for r in runs]
    if any(r["program_sha256"] != hist["vm"]["program_sha256"] for r in vm):
        raise ValueError("HIA program drift")
    table, act = action_table()
    actions = {k: table[np.arange(len(x))%len(table), v+1] for k, v in preds.items()}
    data = dict(name=name, n=len(x), freeze_sha256=pin,
                source_sha256=(DEV if name == "uci" else IMAGES)[2],
                tile_sha256=digest(x.tobytes()), new_templates=len(cell.additions()[0]),
                template_sha256=digest(cell.additions()[0].tobytes()),
                prediction_sha256=hashes, actuated_sha256={k: digest(v.tobytes()) for k, v in actions.items()},
                hia_calls=sum(r["hia_calls"] for r in vm),
                checked_integers=sum(r["checked_output_integers"] for r in vm),
                program_sha256=vm[0]["program_sha256"], receipts_sha256=seal(vm), act=act)
    if data["hia_calls"] != N[name]:
        raise ValueError("count")
    payload = dict(meta=data, predictions={k: v.tolist() for k, v in preds.items()},
                   actions={k: v.tolist() for k, v in actions.items()})
    token = seal(payload)
    with private.open("x") as f:
        json.dump(payload, f, sort_keys=True, separators=(",", ":"))
    print(name, token)


def arm(y, v, b):
    m = np.zeros((10, 11), dtype=int)
    np.add.at(m, (y, v), 1)
    ok, before, changed = y == v, y == b, v != b
    n, accepted = len(y), int((v >= 0).sum())
    cp, selected = int(ok.sum()), int((v == 9).sum())
    pos = int(m[9, 9])
    def count(a):
        return int(a.sum())
    return dict(n=n, correct=cp, wrong=accepted-cp, abstained=n-accepted,
                accuracy=cp/n, accuracy_if_accepted=cp/accepted if accepted else None,
                precision9=pos/selected if selected else None, recall9=pos/count(y == 9),
                changed=count(changed), gained=count(~before & ok), lost=count(before & ~ok),
                wrong_to_wrong=count(changed & ~before & ~ok & (v >= 0) & (b >= 0)),
                suppressed_wrong=count(changed & ~before & (v < 0)),
                suppressed_correct=count(changed & before & (v < 0)),
                changed_by_truth=np.bincount(y[changed], minlength=10).tolist(),
                true_by_pred_then_reject=m.tolist())


def score(name, folder, private, token):
    data = json.loads(private.read_bytes())
    meta = data["meta"]
    if (seal(data) != token or meta["name"] != name or meta["n"] != N[name]
            or meta["freeze_sha256"] != lock()):
        raise ValueError("seal")
    parts = []
    for cat, alias in (("predictions", "prediction_sha256"), ("actions", "actuated_sha256")):
        z = {k: np.asarray(data[cat][k], dtype="i1") for k in KEYS}
        for k, v in z.items():
            if (v.shape != (N[name],) or v.min() < -1 or v.max() > 9 or
                    digest(v.tobytes()) != meta[alias][k]):
                raise ValueError("payload "+k)
        parts.append(z)
    pred, act = parts
    y = targets(name, folder).astype(int)
    if y.shape != (N[name],) or y.min() != 0 or y.max() != 9:
        raise ValueError("targets")
    def compare(outputs):
        return {k: arm(y, v, outputs[k.split(".")[0]+".base"]) for k, v in outputs.items()}
    stats = compare(pred)
    base, patch = stats["scan_theta.base"], stats["scan_theta.patch"]
    same = all(np.array_equal(pred[k], act[k]) for k in KEYS)
    return dict(meta=meta, seal=token, labels_sha256=(DEV if name == "uci" else LABELS)[2],
                primary_improved=patch["correct"] > base["correct"] and patch["recall9"] > base["recall9"],
                arms=stats, logical_action_identity=same,
                act_if_different=None if same else compare(act))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=("predict", "score"))
    p.add_argument("source", choices=N)
    p.add_argument("directory", type=Path)
    p.add_argument("private", type=Path)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--seal")
    a = p.parse_args()
    if a.stage == "predict":
        predict(a.source, a.directory, a.private, a.workers)
    else:
        print(json.dumps(score(a.source, a.directory, a.private, a.seal),
                         sort_keys=True, indent=2, allow_nan=False))
