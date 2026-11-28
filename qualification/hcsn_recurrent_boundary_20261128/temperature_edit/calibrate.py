"""Evaluate a single temperature edit on native development or sealed test scores."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np

DATA_SHA = "18423277257e2e487521d83a8c116bc7cf5599411f4ff769e569bd849beae6ad"
ARMS = ("stationary", "irreversible", "returning", "lif", "sdpa")
SEEDS = (137, 311, 557)
RUNGS = ("epoch1", "time120", "time900", "time2600")
KEYS = tuple(f"{arm}-{seed}" for arm in ARMS for seed in SEEDS)
METRICS = ("raw_nll", "edited_nll", "top1")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, obj):
    target = path.with_name(path.name + ".tmp")
    target.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")
    target.replace(path)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def native_logits(path, digest, n):
    require(sha(path) == digest, f"native score changed: {path}")
    with np.load(path, allow_pickle=False) as data:
        z = data["logits"].astype(np.float64)
    require(z.shape == (n, 72) and np.isfinite(z).all(), "invalid logits")
    return z - z.max(axis=1, keepdims=True)


def fit(z, y):
    target_mean = z[np.arange(len(y)), y].mean()

    def derivative(beta):
        exp_z = np.exp(beta * z)
        return ((exp_z * z).sum(axis=1) / exp_z.sum(axis=1)).mean() - target_mean

    lo, hi = 1 / 32, 32
    if derivative(lo) >= 0:
        return lo
    if derivative(hi) <= 0:
        return hi
    # A bounded monotone bisection has absolute error below 1e-11 after 42 steps.
    for _ in range(42):
        middle = (lo + hi) / 2
        if derivative(middle) < 0:
            lo = middle
        else:
            hi = middle
    return (lo + hi) / 2


def nll(z, y, beta):
    scaled = beta * z
    return np.log(np.exp(scaled).sum(axis=1)) - scaled[np.arange(len(y)), y]


def score(z, y, actors, beta=None):
    full_beta = fit(z, y) if beta is None else beta
    raw = nll(z, y, 1)
    edited = np.empty(len(y), dtype=np.float64)
    acc = z.argmax(axis=1) == y
    groups = {}
    for actor in np.unique(actors):
        group = actors == actor
        temp = fit(z[~group], y[~group]) if beta is None else beta
        edited[group] = nll(z[group], y[group], temp)
        require(np.array_equal((temp*z[group]).argmax(1),z[group].argmax(1)), "ranks changed")
        groups[str(actor)] = {"n": int(group.sum()), "beta": temp, "sums": [
            raw[group].sum().item(), edited[group].sum().item(), int(acc[group].sum())]}
    return {"full_development_beta": full_beta,
            "metrics": [raw.mean().item(), edited.mean().item(), acc.mean().item()], "actors": groups}


def summarize(rows, mode):
    means = {}
    for arm in ARMS:
        means[arm] = {}
        for rung in RUNGS:
            records = [rows.get(f"{arm}-{seed}", {}).get(rung) for seed in SEEDS]
            if all(records):
                means[arm][rung] = np.mean([r["metrics"] for r in records], axis=0).tolist()
    summaries = {"metrics": METRICS, "means": means, "primary_time2600_minus_time120": None}
    if all("time2600" in rows.get(f"returning-{s}", {}) for s in SEEDS):
        base = means["returning"]["time120"]
        delta = np.subtract(means["returning"]["time2600"], base)
        summaries["primary_time2600_minus_time120"] = delta.tolist()
        if mode == "held":
            rec = rows["returning-137"]["time120"]["actors"]
            actors = sorted(rec)
            sizes = np.array([rec[a]["n"] for a in actors])
            rng = np.random.default_rng(7805)
            boot = rng.integers(0, len(actors), (4000, len(actors)))
            contrasts = []
            for a in actors:
                differences = []
                for s in SEEDS:
                    source = rows[f"returning-{s}"]
                    before, after = [source[r]["actors"][a]["sums"] for r in ("time120","time2600")]
                    differences.append(np.subtract(after, before))
                contrasts.append(np.mean(differences, axis=0))
            means = np.asarray(contrasts)[boot].sum(axis=1) / sizes[boot].sum(axis=1)[:,None]
            summaries["actor_bootstrap_95"] = np.quantile(means, [.025,.975], axis=0).T.tolist()
    return summaries


def main(run, data, out, mode):
    out.mkdir(parents=True, exist_ok=True)
    require(sha(data) == DATA_SHA, "input changed")
    development = mode == "development"
    if not development:
        require(all((run / filename).is_file() for filename in (
            "seal.json","terminal.json","verification.json","strict_verification.json")), "await original seal and verification")
        seal = read(run / "seal.json")
        terminal = read(run / "terminal.json")
        require(terminal["seal_sha"] == sha(run / "seal.json"), "original seal changed")
        frozen = read(out / "frozen_temperatures.json")
        require(frozen["complete"] and frozen["cells"] == 60, "unfinished calibration panel")
        require(frozen["inputs_sha256"] == DATA_SHA, "calibration input changed")
    with np.load(data, allow_pickle=False) as tensor:
        take = tensor["split"] == (1 if development else 2)
        y = tensor["labels"][take]
        actors = np.array([str(x).split("_")[0] for x in tensor["ids"][take]])
    require(len(y) == (1147 if development else 1311), "scope")
    started = time.perf_counter()
    rows = {}
    for key in KEYS:
        cell = run / key
        hist = read(cell / "progress.json")["history"] if development else seal[key]["history"]
        rows[key] = {}
        for rung in RUNGS:
            if rung not in hist:
                require(development, "sealed rung absent")
                continue
            row = hist[rung]
            if development:
                name, digest = row["score_file"], row["score_sha"]
                beta = None
            else:
                observation = terminal["panels"][key][str(row["step"])]
                name, digest = observation["file"], observation["sha"]
                source = frozen["rows"][key][rung]
                require(source["native_sha256"] == row["score_sha"], "unexpected development observation")
                beta = source["full_development_beta"]
            require(Path(name).name == name, "noncanonical file")
            z = native_logits(cell / name, digest, len(y))
            result = score(z, y, actors, beta)
            reported = row["development"] if development else observation["quality"]
            require(abs(result["metrics"][0] - reported["nll"]) < 3e-5, "native NLL disagreement")
            require(abs(result["metrics"][2] - reported["top1"]) < 3e-5, "native accuracy disagreement")
            rows[key][rung] = {**result, "native_sha256": digest, "weight_sha256":row["weight_sha"], "step":row["step"]}
    cells = sum(map(len, rows.values()))
    doc = {"mode": mode, "posthoc_protocol":"5f5d864c09271245d5873e5f74284176f50f373a",
           "inputs_sha256": DATA_SHA, "source_sha256": sha(Path(__file__)), "cells": cells,
           "complete":cells==60, "elapsed_seconds":time.perf_counter()-started,
           "actors":len(np.unique(actors)), "clips":len(y), "rows":rows, **summarize(rows,mode)}
    write(out / (mode + ".json"), doc)
    if development and cells==60:
        name = out / "frozen_temperatures.json"
        if name.exists():
            require(read(name)["rows"] == doc["rows"], "prior frozen temperatures differ")
        else:
            write(name,doc)
    summary = {k:v for k,v in doc.items() if k != "rows"}
    write(out/(mode + "_summary.json"),summary)
    print(json.dumps(summary))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("data", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("mode", choices=("development","held"))
    args = parser.parse_args()
    main(args.run,args.data,args.out,args.mode)
