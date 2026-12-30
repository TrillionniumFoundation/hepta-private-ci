"""Locked evaluation against UJI digits. Keep only aggregates, no human coordinates."""
import argparse
from collections import Counter
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

import numpy as np

if __package__:
    from . import pen_repair as model
else:
    import pen_repair as model
from tools.hcsn.grounded_stem_20261230 import pen_motion_reader as native


HERE = Path(__file__).resolve().parent
URL = "https://archive.ics.uci.edu/static/public/177/uji+pen+characters+version+2.zip"
PRIMARY = "h4"


def verify():
    lock = (HERE / "PEN_REPAIR_FROZEN.sha256").read_bytes()
    for line in lock.decode().splitlines():
        sha, name = line.split("  ")
        root = model.old.HERE if name.startswith("parent/") else HERE
        if model.digest((root / name.removeprefix("parent/")).read_bytes()) != sha:
            raise ValueError("changed file "+name)
    model.old.verify_lock()
    return model.digest(lock)


def resample(strokes):
    # Resample only ink motion. The right side of a stroke boundary wins ties.
    base, delta = [], []
    for stroke in strokes:
        points = np.asarray(stroke, dtype=float)*[1., -1.]
        d = np.diff(points, axis=0)
        moving = (d != 0).any(axis=1)
        base.extend(points[:-1][moving])
        delta.extend(d[moving])
    if not delta:
        return None
    v = np.asarray(delta)
    arc = np.r_[0., np.cumsum(np.linalg.norm(v, axis=1))]
    s = np.linspace(0., arc[-1], 8)
    ix = np.minimum(arc.searchsorted(s, "right")-1, len(delta)-1)
    xy = np.asarray(base)[ix] + v[ix]*((s-arc[ix])/np.diff(arc)[ix])[:, None]
    return model.packet(xy)


def records(raw):
    lines = iter(line.strip() for line in raw.decode("utf-8-sig").splitlines()
                 if line.strip() and not line.lstrip().startswith("//"))
    for header in lines:
        keyword, label, session = header.split()
        if keyword != "WORD":
            raise ValueError("bad header")
        writer, repeat = session.rsplit("-", 1)
        if not re.fullmatch(r"(trn|tst)_(UJI|UPV)_W[0-9]+", writer) or repeat not in ("01", "02"):
            raise ValueError("session")
        key, count = next(lines).split()
        if key != "NUMSTROKES" or not 1 <= int(count) <= 5:
            raise ValueError("strokes")
        strokes = []
        for _ in range(int(count)):
            word, n, mark, *values = next(lines).split()
            if word != "POINTS" or mark != "#" or 2*int(n) != len(values) or int(n) < 1:
                raise ValueError("points")
            strokes.append(np.asarray(values, dtype="i8").reshape(-1, 2))
        if label in "0123456789" and len(label) == 1:
            yield label, writer, repeat, resample(strokes)


def corpus(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = [x for x in z.infolist() if Path(x.filename).name.lower()=="ujipenchars2.txt"]
        if len(names)!=1 or names[0].file_size > 16_000_000:
            raise ValueError("archive")
        data = z.read(names[0])
    rows = list(records(data))
    if len(rows)!=1200 or len({r[:3] for r in rows})!=1200:
        raise ValueError("digit cohort")
    writers = Counter(r[1] for r in rows)
    if len(writers)!=60 or set(writers.values())!={20} or sum(w.startswith("tst") for w in writers)!=20:
        raise ValueError("writers")
    held = np.asarray([w.startswith("tst") for _,w,_,_ in rows])
    return rows, held, dict(zip_sha256=model.digest(raw), data_sha256=model.digest(data),
                            writers=len(writers), zero_arc=sum(r[3] is None for r in rows))


def memory_controls(episodes, versions):
    chosen = [(r.label, r.center) for r in versions["h"][-1]]
    pool = sum(episodes, [])
    byte_count = len(chosen)*model.SLOT.size // 17
    augmented = list(chosen)
    for p in pool:
        if len(augmented)==byte_count:
            break
        if p not in augmented:
            augmented.append(p)
    result = dict(same=chosen, equal_bytes=augmented)
    for seed in range(model.SEEDS):
        rng = np.random.Generator(np.random.PCG64(47029+seed))
        picked = []
        for g, batch in enumerate(episodes):
            for label, _ in chosen[g*model.LIMIT:(g+1)*model.LIMIT]:
                choices = [(c,x) for c,x in batch if c == label and (c,x) not in picked]
                picked.append(choices[int(rng.integers(len(choices)))])
        result[f"random_{seed}"] = picked
    return result


def classify(packets, versions, fixed, memories, reader):
    f = model.features(packets)
    minima = model.nearest(f)
    out = {}
    for mode, lineage in versions.items():
        base = -(minima @ model.WEIGHT[mode])
        for i, rows in enumerate(lineage):
            out[mode+str(i)] = model.decide(model.logits(f, base, rows, mode))
    hbase = -(minima @ model.WEIGHT["h"])
    out["static_field"] = model.decide(model.logits(f, hbase, fixed, "h"))
    for name, memory in memories.items():
        extra = model.features([x for _,x in memory])
        distance = model.distances(f, extra)
        scores = minima.copy()
        for col, (digit, _) in enumerate(memory):
            scores[:, digit] = np.minimum(scores[:, digit], distance[:, col])
        out[name] = model.decide(-(scores @ model.WEIGHT["h"]))
    # DTW with the same archived additions and with no additions.
    old = np.minimum.reduceat(np.rint(model.dtw(f[0], model.BASE)*model.SCALES[0]), model.START, axis=1)
    out["dtw0"] = model.decide(-old)
    extra = model.features([x for _,x in memories["same"]])
    d = np.rint(model.dtw(f[0], extra[0])*model.SCALES[0])
    for col, (digit, _) in enumerate(memories["same"]):
        old[:, digit] = np.minimum(old[:, digit], d[:, col])
    out["dtw_same"] = model.decide(-old)
    out["rust"] = np.array([r[0] for r in reader.read(packets)])
    return out


def predictions(packets, versions, fixed, memories, reader):
    # Constant packets stand in for zero-arc inputs, forced to abstain for every arm.
    a = [bytes(16) if x is None else x for x in packets]
    invalid = np.array([x is None for x in packets])
    pieces = [classify(a[i:i+96], versions, fixed, memories, reader) for i in range(0, len(a), 96)]
    pred = {k: np.concatenate([part[k] for part in pieces]).astype("i1") for k in pieces[0]}
    for values in pred.values():
        values[invalid] = -1
    return pred, {k: model.digest(v.tobytes()) for k,v in pred.items()}


def measures(pred, y, writers=None):
    right = {k: v == y for k,v in pred.items()}
    active, baseline = right[PRIMARY], right["h0"]
    report = {}
    for k,hit in right.items():
        report[k] = dict(correct=int(hit.sum()), abstained=int((pred[k]<0).sum()),
                         only_h4=int((active & ~hit).sum()), only_this=int((hit & ~active).sum()),
                         gained_from_h0=int((~baseline & hit).sum()), lost_from_h0=int((baseline & ~hit).sum()))
    details = {}
    for key in ("h0", PRIMARY, "static_field", "same", "plain4", "dtw_same", "rust"):
        details[key] = [int(right[key][y==i].sum()) for i in range(10)]
    generations = {}
    for mode in model.WEIGHT:
        stages = [right[mode+str(i)] for i in range(model.GENERATIONS+1)]
        generations[mode] = [dict(gain=int((b & ~a).sum()), loss=int((a & ~b).sum()))
                             for a,b in zip(stages, stages[1:])]
    extra = {}
    if writers is not None:
        delta = [int(active[writers==w].sum()-baseline[writers==w].sum()) for w in sorted(set(writers))]
        extra["writers"] = dict(better=sum(d>0 for d in delta), same=sum(d==0 for d in delta),
                                worse=sum(d<0 for d in delta))
    random = [v["correct"] for k,v in report.items() if k.startswith("random_")]
    rivals = ["same", "equal_bytes", "static_field", "plain4", "dtw0", "dtw_same"]
    return dict(n=len(y), arms=report, per_digit_correct=details, incremental=generations,
                random_mean=float(np.mean(random)),
                consecutive_gains=all(r["gain"]>r["loss"] for r in generations["h"]),
                retention_pass=not any(r["loss"] for r in generations["h"]),
                superiority=all(report[PRIMARY]["correct"]>report[k]["correct"] for k in rivals)
                            and report[PRIMARY]["correct"]>float(np.mean(random)), **extra)


def obtain(path, offline):
    if path.exists():
        return path.read_bytes()
    if offline:
        raise FileNotFoundError(path)
    raw = subprocess.check_output(["curl", "--silent", "--fail", "--show-error", "--location",
                                   "--max-filesize", "8000000", "--retry", "2", "--proto", "=https",
                                   "--proto-redir", "=https", URL])
    with path.open("xb") as file:
        file.write(raw)
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    lock = verify()
    episodes, versions, fixed, manifest = model.build()
    if manifest != json.loads((HERE / "pen_repair_weights.json").read_bytes()):
        raise ValueError("self-edit replay mismatch")
    memories = memory_controls(episodes, versions)
    generalization = sum((model.render(g, 873991) for g in range(model.GENERATIONS)), [])
    with tempfile.TemporaryDirectory() as temp:
        reader = native.Reader(args.repo, Path(temp))
        synth, synth_sha = predictions([x for _,x in generalization], versions, fixed, memories, reader)
        rows, mask, identity = corpus(obtain(args.archive, args.offline))
        real, real_sha = predictions([p for _,_,_,p in rows], versions, fixed, memories, reader)
    # Labels were needed to filter the digit cohort. The numerical arrays and all
    # interpretation of correctness are constructed after all predictions are hashed.
    y = np.array([int(label) for label,_,_,_ in rows])
    writers = np.array([w for _,w,_,_ in rows])
    primary = measures(real, y, writers)
    used = set(sum(episodes, []))
    result = dict(frozen_sha256=lock, numpy=np.__version__, source=URL, identity=identity,
                  native=reader.proof, weight_digest=model.digest((HERE / "pen_repair_weights.json").read_bytes()),
                  synthetic=measures(synth, np.array([c for c,_ in generalization])),
                  synthetic_duplicates=sum(x in used for x in generalization),
                  all_digits=primary,
                  tst=measures({k:v[mask] for k,v in real.items()}, y[mask], writers[mask]),
                  prediction_hashes=dict(synthetic=synth_sha,uji=real_sha),
                  primary_pass=bool(primary["consecutive_gains"] and primary["retention_pass"]
                                    and primary["superiority"]))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__=="__main__":
    main()
