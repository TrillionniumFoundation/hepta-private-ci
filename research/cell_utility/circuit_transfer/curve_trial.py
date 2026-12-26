"""Freeze complete training paths, then re-run and check every joint quality comparison."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from edit_pack import Compiled
from fit_path import LIMITS, REFERENCE, run_one
from hidden_trial import evaluate
from speed_trial import dump, rates
from teachers import HERE, NAMES, prepare, require

NAMESPACES = ("airline", "retail")
TARGETS = ("direct1", "direct3", "adam96")
AXES = ("new_full", "old_full")


def evidence():
    files = ("CURVE_PLAN.md", "fit_path.py", "curve_trial.py", "speed_lock.json", "speed_score.json")
    ids = {f: sha256((HERE/f).read_bytes()).hexdigest() for f in files}
    require(ids["speed_lock.json"] == "9d98db9a3efbc7bb1e5e1170e0e063ac55bb73eae0345ff53ef7ba947ee7765e"
            and ids["speed_score.json"] == "f5831408205b85052a34a6de41b3ced4fe619db15fcf5d536502824e9de3a4ad",
            "prior run")
    for file, ref in REFERENCE["inputs"].items():
        require(sha256((HERE/file).read_bytes()).hexdigest() == ref, file)
    upstream = json.loads((HERE/"hidden_lock.json").read_bytes())
    for file, ref in upstream["files"].items():
        require(sha256((HERE/file).read_bytes()).hexdigest() == ref, file)
    return ids


def crossings(points, gate):
    valid = [i for i, row in enumerate(points) if all(Q(row[k]) >= Q(gate[k]) for k in AXES)]
    stable = [i for i in valid if i+1 in valid and i+2 in valid]
    return dict(first=min(valid, default=None), three=min(stable, default=None), qualifying=valid)


def statistics(models, prior_targets):
    out, thresholds = {}, {}
    for arm in LIMITS:
        size = min(len(buffer[arm]) for _, _, buffer, _ in models.values())
        path = []
        for i in range(size):
            results = {}
            for label, (study, held, bank, prior) in models.items():
                results[label] = evaluate(study, held, dict(parent=prior, updated=bank[arm][i]))
            scores = rates(results, "updated")
            scores.update(old_loss=sum(r["updated"]["old"]["full"] < r["parent"]["old"]["full"]
                                       for r in results.values()),
                          new_loss=sum(r["updated"]["new"]["full"] < r["parent"]["new"]["full"]
                                       for r in results.values()))
            path.append(scores)
        out[arm] = path
        thresholds[arm] = {name: crossings(path, prior_targets[name]["target"]) for name in TARGETS}
    require(out["direct"][0] == out["adam"][0] == out["lbfgs"][0], "readout")
    return out, thresholds


def run(folder, lockdir, output=None):
    manifest = lockdir/"curve_lock.json"
    receipt = dict(inputs=evidence(), folds={})
    if output:
        reference = json.loads(manifest.read_bytes())
        require(receipt["inputs"] == reference["inputs"], "implementation changed")
    data = {}
    with TemporaryDirectory() as tmp:
        compiler = Compiled(tmp)
        for domain in NAMESPACES:
            study = prepare(folder, domain)
            for name in NAMES:
                key = domain+"_"+name
                records, bank, prior = run_one(study, name, compiler)
                path = lockdir/("curve_"+key+".json")
                if output:
                    require(records == json.loads(path.read_bytes()), "path changed")
                    data[key] = (study, name, bank, prior)
                else:
                    dump(path, records)
                receipt["folds"][key] = sha256(path.read_bytes()).hexdigest()
    if not output:
        dump(manifest, receipt)
        return
    require(receipt == reference, "receipt")
    previous = json.loads((HERE/"speed_score.json").read_bytes())
    paths, thresholds = statistics(data, previous["gates"])
    links = {}
    for arm, rows in paths.items():
        dest = output/("curve_"+arm+".json")
        dump(dest, rows)
        links[arm] = sha256(dest.read_bytes()).hexdigest()
    dump(output/"curve_gates.json", dict(thresholds=thresholds, paths=links,
          lock=sha256(manifest.read_bytes()).hexdigest(), order=AXES))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
