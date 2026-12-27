"""Separate Linux cost diagnostic. No changes to the frozen historical receipt."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
from time import monotonic_ns

import numpy as np

from moments import quantize, shard, solve, verify_local
from outcomes import LOCK
from prefix import ACTIONS, DOMAINS, Q, encoded, root, rows, split
from route_study import packet
from transfer import training, COSTS, require_replay

HERE = Path(__file__).parent


def cpu():
    usage = [resource.getrusage(i) for i in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
    return sum(round(1e9*(r.ru_utime+r.ru_stime)) for r in usage)


def check(condition):
    if not condition:
        raise ValueError("local measurement, identity or gate mismatch")


class Meter:
    def __init__(self, build):
        self.build = build
        self.calls = []
        self.files = []

    def invoke(self, name, payload, path=None):
        data = encoded(payload)
        argv = [self.build / name]
        if path is not None:
            argv.append(path)
        result = subprocess.run(argv, input=data, capture_output=True, check=True, timeout=120)
        check(not result.stderr)
        self.calls.append([name, len(data), len(result.stdout)])
        return json.loads(result.stdout)

    def remove(self, name, path, began):
        size = path.stat().st_size
        path.unlink()
        self.files.append([name, size, monotonic_ns()-began])

    def costs(self, training_ns, evaluation_ns, p95):
        rss = sum(resource.getrusage(i).ru_maxrss for i in
                  (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN))
        byte_ns = sum(n*t for _, n, t in self.files)
        result = dict(training_cpu_ns=training_ns, evaluation_cpu_ns=evaluation_ns,
                      transferred_bytes=sum(a+b for _, a, b in self.calls),
                      resident_bytes=1024*rss, retained_byte_seconds=(byte_ns+999999999)//10**9,
                      serving_p95_ns=max(p95.values()))
        check(set(result) == set(COSTS) and all(v > 0 for v in result.values()))
        return result


def train(archive, meter, freeze):
    models = {}
    exposure = []
    for d in DOMAINS:
        tasks, gpt, claude = training(archive, d)
        exposure += split(tasks)[0]
        data = gpt+claude
        models[d] = {}
        for key, steps in (("parent", gpt), ("reference", data),
                           ("after_user", [s for s in data if not s.x[0]]),
                           ("after_tool", [s for s in data if s.x[0]])):
            reply = meter.invoke("head_contract_merge", [shard(d, steps)])
            verify_local(reply, d, steps)
            check(root(reply) == freeze["audit"][d]["heads"][key]["moments_root"])
            g = np.array(reply["gram_q48_decimal"], np.int64).reshape(65, 65) // Q**2
            r = np.array(reply["rhs_q48_decimal"], np.int64).reshape(len(ACTIONS[d]), 65).T // Q**2
            models[d][key] = quantize(solve(g, r))
    check(sorted(exposure) == freeze["exposure"]["training"] and root(models) == freeze["weights"])
    return models


def test_models(archive, meter, temp, freeze, weights):
    panel = dict(schema="hepta.cell-panel.v1", models=freeze["models"], **freeze["exposure"],
                 costs=dict.fromkeys(COSTS), groups=[])
    p95 = {}
    journals = json.loads((HERE / "route_results.json").read_bytes())
    for d, stratum in zip(DOMAINS, ("gain", "retain"), strict=True):
        tasks, test = rows(archive, d, "o4", False)
        predictions = {}
        w = weights[d]
        for role in ("parent", "reference", "candidate"):
            model = (dict(gates=[[0, 0]], weights=[w["after_user"], w["after_tool"]])
                     if role == "candidate" else dict(gates=[], weights=[w[role]]))
            request = packet(d, model, test)
            log = temp / (d+"-"+role)
            before = monotonic_ns()
            result = meter.invoke("native_route", request, log)
            check(log.stat().st_size == 32*len(test))
            if role == "candidate":
                p95[d] = result["p95_ns"]
                check(hashlib.sha256(log.read_bytes()).hexdigest() == journals[d]["manual"]["journal_sha256"])
            meter.remove(log.name, log, before)
            actions = []
            for step, (edge, y) in zip(test, result["results"], strict=True):
                check(edge == "edge-"+str(step.x[0] if role == "candidate" else 0))
                check(type(y) is int and 0 <= y < len(ACTIONS[d]))
                actions.append(y)
            predictions[role] = actions
        for task in split(tasks)[1]:
            ids = [i for i, s in enumerate(test) if s.source == task]
            panel["groups"].append(dict(source=task, stratum=stratum, target=[test[i].y for i in ids],
                                        **{k: [v[i] for i in ids] for k, v in predictions.items()}))
    return panel, p95


def diagnostics(chain, temp, panel, pins):
    source = chain / "qualification/trajectory-useful-learning/replay_cell_panel.py"
    path = temp / "measured.json"
    path.write_bytes(encoded(panel))
    argv = [sys.executable, "-B", source, path]
    for k, v in pins.items():
        argv += ["--"+k+"-root", v]
    results = {}
    for key, extra, expected in (("no_owner_limits", [], "Aborted"),
                                 ("illustrative_limits", ["--caps", HERE/"local_limits.json"], "NoUpdate")):
        r = json.loads(subprocess.check_output(argv+extra, timeout=60))
        require_replay(r, pins, expected)
        check(not r["missing_costs"] and r["costs"] == panel["costs"])
        check(len(r["checks"]) == 4 and not any(c["passes"] for c in r["checks"]))
        results[key] = {k: r[k] for k in ("gate_decision", "blocked", "receipt_digest", "resource_failures")}
    return results


def study(archive, build, chain, temp):
    if not sys.platform.startswith("linux"):
        raise RuntimeError("Linux ru_maxrss units required")
    meter = Meter(build)
    started = cpu()
    freeze = json.loads((HERE / "freeze.json").read_bytes())
    check(root(freeze) == LOCK)
    w = train(archive, meter, freeze)
    file = temp / "weights"
    began = monotonic_ns()
    file.write_bytes(encoded(w))
    del w
    middle = cpu()
    weights = json.loads(file.read_bytes())
    check(root(weights) == freeze["weights"])
    panel, p95 = test_models(archive, meter, temp, freeze, weights)
    meter.remove("weights", file, began)
    pins = json.loads((HERE / "transfer_results.json").read_bytes())["pins"]
    check(root(panel) == pins["panel"] and len(meter.files) == 7 and len(meter.calls) == 14)
    ended = cpu()
    panel["costs"] = meter.costs(middle-started, ended-middle, p95)
    measured = dict(pins, panel=root(panel))
    results = diagnostics(chain, temp, panel, measured)
    return dict(costs=panel["costs"], original=pins, measured=measured, local_p95_ns=p95,
                calls=meter.calls, retained=meter.files, checks=results, externally_authenticated=False,
                limits_sha256=hashlib.sha256((HERE/"local_limits.json").read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("archive", "build", "chain"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        print(json.dumps(study(args.archive, args.build, args.chain, Path(temp)), sort_keys=True, indent=2))
