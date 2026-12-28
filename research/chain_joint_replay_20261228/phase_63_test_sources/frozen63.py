"""Evaluate frozen development states on the public test-source partition."""
from collections import Counter, defaultdict
import argparse
from hashlib import sha256
from fractions import Fraction
import importlib.util
import json
from pathlib import Path
import re
import subprocess

OPERATOR = "e1ea0ea421b036bc41066d31d539fed86921a9f00c7b6d1a12405ad9503f60b7"
PREDICTIONS = "69851594ee6608982344d22f6623dd680f073c374ac6d7529d8e64f1538d10a6"
CLASSES = ("M00", "M04", "M10")
PRIMARY = "quadratic3"
REFERENCE = "lexical3"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def load(path):
    check(sha256(path.read_bytes()).hexdigest() == OPERATOR, "fixed evaluator")
    info = importlib.util.spec_from_file_location("frozen_operator", path)
    module = importlib.util.module_from_spec(info)
    info.loader.exec_module(module)
    return module


def corpus(op, root, data):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True)
    check(git("rev-parse", "HEAD").strip() == op.COMMIT, "source")
    inputs = {k: op.read_checked(data / (k + ".json")) for k in op.BLOCKS}
    previous = {r["source_content_sha256"] for rs in inputs.values() for r in rs}
    old_files = {r["file"] for rs in inputs.values() for r in rs}
    config = json.loads(git("show", op.COMMIT + ":config/portability-inventory-v1.json"))
    files = git("ls-tree", "-r", "--name-only", op.COMMIT).splitlines()
    assigned = {}
    for row in config["packages"]:
        if row["module"] not in CLASSES:
            continue
        for filename in files:
            if not filename.startswith(row["path"] + "/") or not filename.endswith(".rs"):
                continue
            if "/tests/" not in filename and not filename.endswith("/tests.rs"):
                continue
            check(filename not in old_files and filename not in assigned, "file overlap")
            assigned[filename] = CLASSES.index(row["module"])
    check(len(assigned) == 88, "file census")
    occurrences = defaultdict(list)
    for f in sorted(assigned):
        for key, text in op.snippets(root, [f]).items():
            occurrences[key].append((f, text))
    clean, truth = [], []
    for key, occ in sorted(occurrences.items()):
        if key in previous or len(occ) != 1:
            continue
        f, text = occ[0]
        clean.append((key, text))
        truth.append((op.digest(f.encode()), assigned[f]))
    meta = {"files_considered": len(assigned), "distinct": len(occurrences),
            "previous": len(previous.intersection(occurrences)),
            "cross_file": sum(k not in previous and len(v)>1 for k, v in occurrences.items()),
            "retained": len(clean)}
    check(meta["previous"] + meta["cross_file"] + len(clean) == len(occurrences), "denominator")
    return inputs, clean, truth, meta


def features(text):
    tokens=re.findall(r'[a-zA-Z_][a-zA-Z_0-9]*',text.lower())
    tokens=[t for t in tokens if not t.startswith('trnm')and t not in {'m00','m04','m10'}]
    counts=[0]*256
    for t in tokens[:1024]:
        digest=sha256(t.encode()).digest();counts[int.from_bytes(digest[:2],'little')%256]+=1 if digest[2]&1 else -1
    return [max(-8,min(8,v))for v in counts]+[8]


def predict(op, opt):
    np = op.np
    inputs, test, _truth, meta = corpus(op, opt.root, opt.data)
    old = (opt.states / "predictions.json").read_bytes()
    check(op.digest(old) == PREDICTIONS, "original states")
    rounds = json.loads(old)["curves"]
    train = [r for batch in op.schedule(inputs["train"]) for r in batch]
    n = len(train)
    block = op.snippets(opt.root, {r["file"] for r in train})
    block.update(dict(test))
    target = [{"x": features(text), "source_content_sha256": key} for key, text in test]
    matrices = op.gram(block, train + target)
    output = {}
    for name, curves in rounds.items():
        for item in curves:
            key = name + str(item["generation"])
            state = opt.states / (name + "-" + str(item["generation"]) + ".npy")
            check(op.digest(state.read_bytes()) == item["state"], "coefficients")
            alpha = np.load(state, allow_pickle=False)
            check(alpha.shape == (item["n"], 3), "shape")
            output[key] = (matrices[name][n:, :len(alpha)] @ alpha).argmax(axis=1).tolist()
    model = op.read_checked(opt.data / "model.json")
    bundle = op.read_checked(opt.data / "evaluation-bundle.json")
    features257 = np.asarray([q["x"] for q in target], dtype=np.int64)
    def normal(m):
        route = np.argmax(features257 @ np.array(m["router"], dtype=np.int64).T, axis=1)
        w = np.asarray(m["base"], dtype=np.int64) + np.asarray(m["deltas"], dtype=np.int64)
        logits = np.einsum("ik,ijk->ij", features257, w[route])
        return np.argmax(logits, axis=1).tolist()
    output["candidate"] = normal(model)
    for name, control in bundle["controls"].items():
        output[name] = normal(control)
    for i, update in enumerate(model["deltas"]):
        output["expert" + str(i)] = np.argmax(features257 @ (np.array(model["base"]) + update).T, axis=1).tolist()
    check(output["best_single"] == output["expert1"], "native selected expert")
    fingerprint = op.digest(op.canonical([key for key, text in test]))
    raw = op.canonical({"predictions": output, "metadata": meta, "queries": fingerprint,
                        "origin": PREDICTIONS, "primary": PRIMARY, "reference": REFERENCE})
    opt.out.mkdir(mode=0o700)
    op.put(opt.out / "forecast.json", raw)
    print("forecast", len(test), len(output), op.digest(raw), meta)


def score(op, opt):
    raw = (opt.out / "forecast.json").read_bytes()
    check(op.digest(raw) == opt.pin, "forecast pin")
    values = json.loads(raw)
    _, clean, truth, meta = corpus(op, opt.root, opt.data)
    check(op.digest(op.canonical([key for key, _ in clean])) == values["queries"], "query order")
    check(meta == values["metadata"] and values["origin"] == PREDICTIONS, "scope")
    check(values["primary"] == PRIMARY and values["reference"] == REFERENCE, "fixed comparison")
    groups, classes = defaultdict(list), defaultdict(list)
    for i, (key, label) in enumerate(truth):
        groups[key].append(i)
        classes[label].append(i)
    check(len(classes) == len(CLASSES), "class support")
    hits, result = {}, {}
    def rate(ok, members):
        return Fraction(sum(ok[i] for i in members), len(members))
    for k, column in values["predictions"].items():
        check(len(column) == len(truth) and all(type(v) is int and 0 <= v < 3 for v in column), "labels")
        ok = [v == label for v, (_, label) in zip(column, truth, strict=True)]
        hits[k] = ok
        cls = [rate(ok, classes[j]) for j in range(3)]
        result[k] = {"n": sum(ok), "class": [float(r) for r in cls],
                     "balanced": float(sum(cls) / 3),
                     "file": float(sum(rate(ok, v) for v in groups.values()) / len(groups))}
    contrasts = {}
    for ref in (REFERENCE, "pooled", "best_single", "candidate", "expert0", "expert1", "expert2", "mean_merge", "mixture3"):
        gap = [int(x)-int(y) for x, y in zip(hits[PRIMARY], hits[ref], strict=True)]
        by_file = [rate(gap, ids) for ids in groups.values()]
        contrasts[ref] = [gap.count(1), gap.count(-1), sum(d > 0 for d in by_file), sum(d < 0 for d in by_file)]
    report = {"counts": [len(classes[j]) for j in range(3)], "files": len(groups), "forecast": opt.pin,
              "metrics": result, "contrasts": contrasts, "release": "NO_UPDATE", "independent": False}
    op.put(opt.out / "truth.json", op.canonical(truth))
    op.put(opt.out / "report.json", op.canonical(report))
    print("counts", len(truth), report["counts"], len(groups))
    for k, v in sorted(result.items()):
        print(k, v["n"], round(v["file"], 6), round(v["balanced"], 6))
    print("comparisons", contrasts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["predict", "score"])
    for item in ("operator", "root", "data", "states", "out"):
        parser.add_argument(item, type=Path)
    parser.add_argument("--pin")
    args = parser.parse_args()
    (predict if args.action == "predict" else score)(load(args.operator), args)
