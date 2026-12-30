"""Actual original or finite-core calls, recorded before a separate reference process."""
import argparse
from dataclasses import replace
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace

parser = argparse.ArgumentParser()
parser.add_argument("--runtime", type=Path, required=True)
parser.add_argument("--mode", choices=("continuum", "finite"), required=True)
parser.add_argument("--output", type=Path, required=True)
parser.add_argument("--source-commit", required=True)
args = parser.parse_args()
HERE = Path(__file__).resolve().parent
manifest = json.loads((HERE / "SOURCE_MANIFEST.json").read_text())
for name, identity in manifest["runtimes"][args.mode].items():
    if hashlib.sha256((args.runtime / name).read_bytes()).hexdigest() != identity["sha256"]:
        raise RuntimeError("runtime source mismatch: " + name)
raw = (HERE / "INPUTS.json").read_bytes()
if hashlib.sha256(raw).hexdigest() != manifest["input_sha256"]:
    raise RuntimeError("input source mismatch")
inputs = json.loads(raw)
sys.path.insert(0, str(args.runtime))
from continuation_moment_ndu_v1 import work
from continuation_moment_ndu_v1.bindings import bind_critic
from continuation_moment_ndu_v1.moments import backup, prepare_moments, prepare_fee
from continuation_moment_ndu_v1.residual_solver import residual_bounds
from continuation_moment_ndu_v1.types import (MomentBox, DeterministicFee, TerminalBox,
    TargetMoments, ResidualAction, ResidualNode, ResidualProblem, bounded_fraction)
if args.mode == "finite":
    from continuation_moment_ndu_v1.finite_extrema import prepare_finite, enclose_finite

TASK = hashlib.sha256(b"hepta.finite-child-extrema.prospective.20261230.b949.v1").hexdigest()
MAX_RECORD = 262144
MAX_TOTAL = 16777216
args.output.mkdir(parents=True, exist_ok=False)
records = []
files = {}
written = 0


def save(name, value):
    global written
    data = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(data) > MAX_RECORD or written + len(data) > MAX_TOTAL:
        raise RuntimeError("frozen output bound reached")
    with (args.output / name).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    written += len(data)
    files[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def call(case, kind, deadline, function, description):
    attempt = work.Attempt(deadline)
    name = f"{len(records) + 1:03d}_{case}_{kind}"
    save(name + ".entered.json", {"case": case, "kind": kind, "input": description,
         "attempt_before": attempt.record()})
    result = failure = None
    started = time.monotonic()
    try:
        result, returned = function(attempt)
        if returned != attempt.record():
            raise AssertionError("returned Attempt differs from retained object")
    except Exception as error:
        failure = {"type": type(error).__name__, "message": str(error)[:2048],
                   "root": getattr(error, "root", None), "policy": getattr(error, "policy", None),
                   "gap": getattr(error, "gap", None)}
        if isinstance(error, work.MomentFailure):
            failure["record"] = error.record()
    record = {"case": case, "kind": kind, "result": result, "failure": failure,
              "attempt": attempt.record(), "elapsed_seconds": time.monotonic() - started}
    save(name + ".returned.json", record)
    records.append(record)
    return result


def direct(spec, attempt):
    box = MomentBox(*(Fraction(x) for x in spec["box"]))
    fee = DeterministicFee(*(Fraction(x) for x in spec["fee"]))
    if args.mode == "continuum":
        return backup(box, fee, attempt)
    def body(active):
        domain = prepare_moments(box, active)
        charge = prepare_fee(fee, active)
        children = tuple(bounded_fraction(Fraction(x), active, "control child") for x in spec["support"])
        if any(x < -4 or x > 0 for x in children):
            raise ValueError("fixed child domain")
        finite = prepare_finite(domain, children, active)
        result = enclose_finite(finite, charge, active)
        return {"schema": "hepta.finite-child-moment-backup.v1", "backup": result.record(),
                "natural_population_coverage": None, "actual_host_fee": None, "authority": "DENY_ALL"}
    return work.invoke("finite_child_backup_control", attempt, body)


def bind_problem(spec, deadline):
    nodes = tuple(ResidualNode(Fraction(n["critic"]),
        None if n["terminal"] is None else TerminalBox(*(Fraction(x) for x in n["terminal"])),
        tuple(ResidualAction(a["name"], None, DeterministicFee(*(Fraction(x) for x in a["fee"])),
                             tuple(a["children"])) for a in n["actions"])) for n in spec["nodes"])
    binding = call(spec["id"], "bind", deadline,
        lambda a: bind_critic(TASK, spec["maximum_depth"], nodes, a), spec)
    if binding is None:
        raise RuntimeError("positive binding failed")
    complete = []
    for i, node in enumerate(nodes):
        actions = tuple(replace(action, moments=TargetMoments(
            MomentBox(*(Fraction(x) for x in spec["nodes"][i]["actions"][j]["box"])),
            binding["critic_sha256"], binding["context_sha256"][i][j]))
            for j, action in enumerate(node.actions))
        complete.append(replace(node, actions=actions))
    return ResidualProblem(TASK, binding["critic_sha256"], spec["maximum_depth"], tuple(complete))


save("ENTERED.json", {"source_commit": args.source_commit, "mode": args.mode,
    "source_manifest_sha256": hashlib.sha256((HERE / "SOURCE_MANIFEST.json").read_bytes()).hexdigest(),
    "input_sha256": manifest["input_sha256"], "reference_imported": False,
    "native_runs": 0, "model_forwards": 0, "training_runs": 0})
deadline = work.Deadline()
for spec in inputs["direct_cases"]:
    if args.mode == "continuum" and not spec["compatible"]:
        continue
    call(spec["id"], "backup", deadline, lambda a, s=spec: direct(s, a), spec)
problems = {}
for spec in inputs["trees"]:
    problem = bind_problem(spec, deadline)
    problems[spec["id"]] = problem
    policy = None if spec["policy"] is None else tuple(spec["policy"])
    call(spec["id"], "residual", deadline,
         lambda a, p=problem, pi=policy: residual_bounds(p, a, pi), spec)

if args.mode == "finite":
    original = problems["T02"]
    root = original.nodes[0]
    unknown = replace(original, nodes=(replace(root, actions=(
        replace(root.actions[0], moments=replace(root.actions[0].moments, box=None)), root.actions[1])), *original.nodes[1:]))
    stale = replace(original, nodes=(root, replace(original.nodes[1], critic=Fraction(-3)), *original.nodes[2:]))
    impossible = replace(original, nodes=(replace(root, actions=(replace(root.actions[0], moments=replace(
        root.actions[0].moments, box=MomentBox(Fraction(-2), Fraction(-2), Fraction(4), Fraction(4)))),
        root.actions[1])), *original.nodes[1:]))
    for case, problem, policy in (("R01", unknown, None), ("R02", stale, None),
                                  ("R03", impossible, (1, None, None, None))):
        call(case, "reject", deadline, lambda a, p=problem, pi=policy: residual_bounds(p, a, pi),
             {"controlled_case": case, "root_task": TASK})
    real_time, real_tick = work.time, work.Attempt.tick
    clock = {"now": 0.0}
    try:
        work.time = SimpleNamespace(monotonic=lambda: clock["now"])
        shared = work.Deadline()
        def late_tick(active, name):
            real_tick(active, name)
            if name == "finite_extrema_segments":
                clock["now"] = 121.0
        work.Attempt.tick = late_tick
        call("R04", "late", shared, lambda a: residual_bounds(problems["T01"], a),
             {"controlled_clock": True, "expires_after": "finite_extrema_segments"})
        work.Attempt.tick = real_tick
        call("R04", "persistent", shared, lambda a: backup(MomentBox(*(Fraction(0) for _ in range(4))),
             DeterministicFee(Fraction(0), Fraction(0)), a), {"same_expired_deadline": True})
    finally:
        work.time, work.Attempt.tick = real_time, real_tick
    def excessive_work(active):
        for _ in range(449):
            active.tick("finite_extrema_segments")
        return {"authority": "DENY_ALL"}
    call("R05", "work_cap", deadline, lambda a: work.invoke("finite_segment_work_control", a, excessive_work),
         {"real_work_ticks": 449, "bound": 448, "controlled_work_primitive": True})

summary = {"mode": args.mode, "calls": len(records), "statuses": {},
           "inverse_entries": sum(r["attempt"]["categories"]["inverse_entries"] for r in records),
           "completed_actions": sum(r["attempt"]["categories"]["completed_actions"] for r in records),
           "native_runs": 0, "model_forwards": 0, "training_runs": 0,
           "all_expected_results_claimed": False}
for record in records:
    status = record["attempt"]["status"]
    summary["statuses"][status] = summary["statuses"].get(status, 0) + 1
save("SUMMARY.json", summary)
seal = {"sealed_before_reference_import": True, "files": dict(files)}
save("SEAL.json", seal)
print(json.dumps(summary, sort_keys=True))
