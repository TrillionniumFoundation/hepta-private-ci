"""Compile binary Cell trees to a single mainline Q24 route. Exploratory replay."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np

import discover
from moments import contract
from prefix import ACTIONS, DOMAINS, Q, encoded, root, rows
from transfer import training


def compile_gates(gates):
    """Each leaf score equals minus the count of failed path predicates."""
    if len(gates) > 3:
        raise ValueError("at most four children")
    rows = [[0] * 65]
    for leaf, feature in gates:
        if (type(leaf) is not int or type(feature) is not int or not 0 <= leaf < len(rows)
                or not 0 <= feature < 64):
            raise ValueError("invalid gate")
        yes = rows[leaf].copy()
        yes[feature] += Q
        yes[-1] -= Q
        rows[leaf][feature] -= Q
        rows.append(yes)
    return rows


def packet(domain, model, steps):
    leaves = model["weights"]
    if (len(leaves) != len(model["gates"]) + 1
            or any(len(leaf) != len(ACTIONS[domain]) for leaf in leaves)
            or any(len(row) != 65 or any(type(v) is not int or abs(v) > 8*Q for v in row)
                   for leaf in leaves for row in leaf)):
        raise ValueError("route and declared action schema disagree")
    c = contract(domain)
    return dict(encoder=c["encoder_digest"], inputs=c["feature_schema_digest"],
                outputs=root(ACTIONS[domain]), router=compile_gates(model["gates"]),
                leaves=model["weights"], features=[list(s.x) for s in steps])


def replay(binary, d, model, steps):
    request = packet(d, model, steps)
    x = np.asarray(request["features"])
    expected = discover.predict(model, x)
    leaves, _ = discover.dispatch(model["gates"], x)
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "decisions"
        result = subprocess.run([str(binary), str(path)], input=encoded(request),
                                capture_output=True, check=True, timeout=120)
        journal = path.read_bytes()
    out = json.loads(result.stdout)
    if len(journal) != 32 * len(steps) or out.pop("results") != [
            [f"edge-{leaf}", int(y)] for leaf, y in zip(leaves, expected, strict=True)]:
        raise ValueError("journal, selected edge or child mismatch")
    success = expected == [s.y for s in steps]
    groups = np.array([s.source for s in steps])
    macro = float(np.mean([success[groups == g].mean() for g in sorted(set(groups))]))
    out.update(rows=len(steps), tasks=len(set(groups)), macro=macro, model=root(model),
               assignments=np.bincount(leaves, minlength=len(request["leaves"])).tolist(),
               gates=model["gates"], journal_sha256=hashlib.sha256(journal).hexdigest(),
               journal_bytes=len(journal), input_sha256=root(request))
    return out


def study(archive, cache, build):
    pins = json.loads(Path(__file__).with_name("discover_results.json").read_bytes())
    weights = json.loads((cache / "weights.json").read_bytes())
    frozen = json.loads(Path(__file__).with_name("freeze.json").read_bytes())
    if root(weights) != frozen["weights"]:
        raise ValueError("wrong model weights")
    report = {}
    for d in DOMAINS:
        _, gpt, claude = training(archive, d)
        chosen = discover.freeze(d, gpt + claude)
        if root(chosen) != pins[d]["frozen"]["model_digest"]:
            raise ValueError("tree drift")
        models = {"discovered": chosen,
                  "manual": dict(gates=[[0, 0]], weights=[weights[d]["after_user"], weights[d]["after_tool"]]),
                  "pooled": dict(gates=[], weights=[weights[d]["reference"]])}
        _, test = rows(archive, d, "o4", False)
        report[d] = {name: replay(build / "native_route", d, model, test) for name, model in models.items()}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("archive", "cache", "build"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    print(json.dumps(study(args.archive, args.cache, args.build), indent=2, sort_keys=True))
