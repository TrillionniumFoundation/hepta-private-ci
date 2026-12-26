"""Supplement to the raw classifier. Change only the historical method code, never the 321 inputs."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter

import numpy as np

from prefix import root
from transfer_domain.dialogue import events
from transfer_domain.freeze import category
from ..hierarchy.panels import documents
from ..residual.records import SPLITS, load
from ..samples import check
from ..support.fit import stamp
from .fit import EPS, HERE, RESIDUAL, learn, program
from .scoring import DRAWS, LAYERS, PRIMARY, SEED, replay, summarize


def verb_code(action):
    return category(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", action).lower())-1


def methods(repo, split, batch):
    iterator = events.data(repo, split) if split == "train" else documents(repo, split)
    files, output = {}, []
    i = 0
    code = {k: j for j, k in enumerate(batch.names)}
    for name, digest, rows in iterator:
        files[name] = digest
        for row in rows:
            service, c, user = None, None, False
            for turn in row["turns"]:
                if turn["speaker"] == "USER":
                    user = True
                    continue
                if user and service is not None:
                    j = len(output)
                    check(batch.service[j] == code[service] and batch.group[j] == i, "method order")
                    output.append(c)
                for f in turn["frames"]:
                    if f.get("service_call") is not None:
                        service = f["service"]
                        c = verb_code(f["service_call"]["method"])
                        check(0 <= c < 7, "category")
                user = False
            i += 1
    check(len(output) == len(batch.phase) and root(files) == batch.info["files"], "role coverage")
    return np.array(output)


def signature():
    old = json.loads((HERE/"training.json").read_text())
    check(program() == old["program"], "old program")
    return {k: sha256((HERE/k).read_bytes()).hexdigest()
            for k in ("SUPPLEMENT.md", "normalized.py", "training.json")}


def method_counts(batch, codes):
    return {k: np.bincount(codes[batch.phase == j], minlength=7).tolist()
            for j, k in ((0, "stable"), (1, "switch"))}


def initialize(repo, prior, work):
    path = Path(work)
    path.mkdir(exist_ok=True, parents=True)
    start = perf_counter()
    old = json.loads((HERE/"training.json").read_text())
    with np.load(Path(prior)/"model.npz", allow_pickle=False) as f:
        baseline = {k: f[k] for k in f.files}
    check(stamp(baseline) == old["prior"], "model")
    batch = load(repo, "train", set())
    check(batch.info == old["metadata"], "training data")
    codes = methods(repo, "train", batch)
    prepared = perf_counter()
    model, drift = learn(batch, codes, baseline)
    hashes = stamp(model)
    check(all(hashes[k] == old["archive"][k] for k in ("x", "router", "global_head", "names", "keys")),
          "unintended change")
    done = perf_counter()
    np.savez(path/"normalized.npz", **model)
    (path/"normalized_prepare.json").write_text(json.dumps(dict(load_s=prepared-start, train_s=done-prepared)))
    return dict(program=signature(), archive=hashes, training_error=drift,
                method_count=method_counts(batch, codes), assignment=root(codes.tolist()))


def audit_both(raw, supplement):
    combined = {}
    for split in SPLITS[1:]:
        layers = {}
        for idx, label in enumerate(LAYERS[:2]):
            a = raw["panels"][split]["layers"][label]
            b = supplement[split]["layers"][label]
            check(a["coverage"] == b["coverage"], "changed coverage")
            for k in a["brier"]:
                if k.startswith("x_") or k in ("global", "reset"):
                    check(a["brier"][k] == b["brier"][k], "changed control")
            n = a["coverage"]["sources"]
            counts = np.random.default_rng([SEED, SPLITS.index(split), idx]).multinomial(n, np.full(n, 1/n), DRAWS)
            runs = {}
            for rule, layer in (("raw", a), ("normalized", b)):
                metrics = {}
                for k in PRIMARY:
                    c = layer["comparisons"][k]
                    q = float(np.quantile(counts @ c["by_source"]/n, .05/32))
                    metrics[k] = dict(lower=q, passed=c["gain"] >= .001 and c["wins"] > n/2 and q > 0)
                runs[rule] = metrics
            layers[label] = runs
        combined[split] = layers
    return combined


def score(repo, work):
    folder = Path(work)
    frozen = json.loads((HERE/"normalized_training.json").read_text())
    check(frozen["program"] == signature(), "code")
    with np.load(folder/"normalized.npz", allow_pickle=False) as f:
        model = {k: f[k] for k in f.files}
    check(stamp(model) == frozen["archive"], "model")
    original = json.loads((folder/"results.json").read_text())
    check(original["archive"] == json.loads((HERE/"training.json").read_text())["archive"], "raw arm")
    prior = json.loads((RESIDUAL/"results.json").read_text())["panels"]
    seen = set(model["keys"].tolist())
    reports, gates, errors, sizes = {}, {}, [], {}
    times = dict(train=json.loads((folder/"normalized_prepare.json").read_text()))
    for split in SPLITS[1:]:
        start = perf_counter()
        batch = load(repo, split, seen, model["names"].tolist())
        check(batch.info == prior[split]["metadata"], "archive")
        codes = methods(repo, split, batch)
        sizes[split] = method_counts(batch, codes)
        ready = perf_counter()
        loss, diag = replay(batch, codes, model)
        report, drift = summarize(batch, loss, diag, split, prior[split]["tables"])
        reports[split] = report
        gates[split] = {layer: {k: report["layers"][layer]["comparisons"][k]["passed"]
                               for k in PRIMARY} for layer in LAYERS[:2]}
        errors.append(drift)
        times[split] = dict(load_s=ready-start, replay_s=perf_counter()-ready)
    check(max(errors) < EPS, "baseline")
    audit = audit_both(original, reports)
    (folder/"normalized_timing.json").write_text(json.dumps(times, sort_keys=True, indent=1)+"\n")
    return dict(archive=frozen["archive"], panels=reports, gates=gates, draws=DRAWS,
                previous_error=max(errors), counts=sizes, audit32=audit)


if __name__ == "__main__":
    operation = {"fit": initialize, "score": score}[sys.argv[1]]
    print(json.dumps(operation(*sys.argv[2:]), sort_keys=True, indent=1, allow_nan=False))
