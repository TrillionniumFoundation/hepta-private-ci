"""Execute the frozen 32-case table; record every entered public call first."""
import argparse
from dataclasses import asdict, is_dataclass, replace
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "science_repo"))
from continuation_moment_ndu_v1.bindings import bind_critic
from continuation_moment_ndu_v1.moments import backup
from continuation_moment_ndu_v1.residual_solver import residual_bounds
from continuation_moment_ndu_v1.types import (MomentBox, DeterministicFee, TerminalBox,
    TargetMoments, ResidualAction, ResidualNode, ResidualProblem)
from continuation_moment_ndu_v1.work import Attempt, Deadline, MomentFailure

MAX_FILE_BYTES = 131072
MAX_TOTAL_BYTES = 4194304
TASK = hashlib.sha256(b"hepta.momentbox.fixed-fixtures.20261230.b949.v1").hexdigest()


def encode(value):
    if isinstance(value, Fraction):
        return {"fraction": [str(value.numerator), str(value.denominator)]}
    if is_dataclass(value):
        return {"nominal_type": type(value).__name__, "fields": encode(asdict(value))}
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(item) for item in value]
    return value


def payload(value):
    return (json.dumps(encode(value), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


class Journal:
    def __init__(self, root):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=False)
        self.bytes_written = 0
        self.files = {}
        self.calls = []

    def save(self, name, value):
        data = payload(value)
        if len(data) > MAX_FILE_BYTES or self.bytes_written + len(data) > MAX_TOTAL_BYTES:
            raise RuntimeError("frozen qualification output-byte cap reached")
        with (self.root / name).open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        self.bytes_written += len(data)
        self.files[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

    def call(self, case, label, deadline, function, description, before=None):
        attempt = Attempt(deadline)
        call_id = f"{len(self.calls) + 1:02d}_{case}_{label}"
        self.save(call_id + ".entered.json", {"case": case, "call": label,
            "input": description, "attempt_before": attempt.record()})
        if before is not None:
            before(attempt)
        result = None
        failure = None
        start = time.monotonic()
        try:
            result, returned_attempt = function(attempt)
            if returned_attempt != attempt.record():
                raise AssertionError("returned attempt differs from actual retained Attempt")
        except Exception as error:
            failure = {"type": type(error).__name__, "message": str(error)[:2048],
                       "root": getattr(error, "root", None), "policy": getattr(error, "policy", None),
                       "gap": getattr(error, "gap", None)}
            if isinstance(error, MomentFailure):
                failure["failure_record"] = error.record()
        record = {"case": case, "call": label, "call_id": call_id,
            "result": result, "failure": failure, "attempt": attempt.record(),
            "call_wall_seconds": time.monotonic() - start}
        self.save(call_id + ".returned.json", record)
        self.calls.append(record)
        return result


def nodes_from(spec):
    result = []
    for node in spec["nodes"]:
        terminal = (None if node["terminal"] is None else
                    TerminalBox(*(Fraction(x) for x in node["terminal"])))
        actions = tuple(ResidualAction(a["name"], None,
                        DeterministicFee(*(Fraction(x) for x in a["fee"])),
                        tuple(a["children"])) for a in node["actions"])
        result.append(ResidualNode(Fraction(node["critic"]), terminal, actions))
    return tuple(result)


def attach_targets(spec, nodes, binding):
    updated = []
    for i, node in enumerate(nodes):
        actions = []
        for j, action in enumerate(node.actions):
            law = spec["nodes"][i]["actions"][j]
            probabilities = tuple(Fraction(x) for x in law["probabilities"])
            if len(probabilities) != len(action.children) or sum(probabilities) != 1:
                raise AssertionError("frozen explicit law is invalid")
            mean = sum(p * nodes[k].critic for p, k in zip(probabilities, action.children))
            second = sum(p * nodes[k].critic ** 2 for p, k in zip(probabilities, action.children))
            target = TargetMoments(MomentBox(mean, mean, second, second),
                binding["critic_sha256"], binding["context_sha256"][i][j])
            actions.append(replace(action, moments=target))
        updated.append(replace(node, actions=tuple(actions)))
    return ResidualProblem(TASK, binding["critic_sha256"], spec["maximum_depth"], tuple(updated))


def main(output):
    start = time.monotonic()
    manifest = json.loads((HERE / "SOURCE_MANIFEST.json").read_text())
    for entry in manifest["files"]:
        data = (HERE / entry["path"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise RuntimeError("frozen source mismatch: " + entry["path"])
    frozen = json.loads((HERE / "INPUTS.json").read_text())
    journal = Journal(output)
    journal.save("RUN_ENTERED.json", {"source_manifest_sha256": hashlib.sha256(
        (HERE / "SOURCE_MANIFEST.json").read_bytes()).hexdigest(), "task_sha256": TASK,
        "planned_cases": 32, "planned_public_calls": 41, "candidate_deadline_seconds": 120,
        "max_file_bytes": MAX_FILE_BYTES, "max_total_bytes": MAX_TOTAL_BYTES,
        "reference_imported": False, "authority": "DENY_ALL"})
    deadline = Deadline()
    problems = {}
    for key, spec in frozen["standalone"].items():
        box = MomentBox(*(Fraction(x) for x in spec["moments"]))
        fee = DeterministicFee(*(Fraction(x) for x in spec["fee"]))
        journal.call(key, "backup", deadline, lambda a, b=box, f=fee: backup(b, f, a), spec)
    for key, spec in frozen["trees"].items():
        specs = spec.get("metadata_only", [spec])
        for ordinal, item in enumerate(specs):
            nodes = nodes_from(item)
            binding = journal.call(key, f"bind_{ordinal}", deadline,
                lambda a, ns=nodes, d=item["maximum_depth"]: bind_critic(TASK, d, ns, a), item)
            if "metadata_only" in spec:
                continue
            if binding is None:
                raise RuntimeError("positive binding failed; preserve partial run, do not fabricate calls")
            problem = attach_targets(item, nodes, binding)
            problems[key] = problem
            policy = item["supplied_policy"]
            policy = None if policy is None else tuple(policy)
            journal.call(key, "residual", deadline,
                lambda a, p=problem, pi=policy: residual_bounds(p, a, pi),
                {"problem": problem, "supplied_policy": policy, "declared_law": item})

    zero = Fraction(0)
    default_box = MomentBox(zero, zero, zero, zero)
    default_fee = DeterministicFee(zero, zero)
    negative_backups = [
        ("N01", None, default_fee),
        ("N02", MomentBox(None, zero, zero, zero), default_fee),
        ("N03", MomentBox(0.0, zero, zero, zero), default_fee),
        ("N04", MomentBox(Fraction(-1, 1 << 256), zero, zero, zero), default_fee),
        ("N05", MomentBox(zero, Fraction(-1), zero, zero), default_fee),
        ("N06", MomentBox(Fraction(-8), Fraction(-5), zero, Fraction(16)), default_fee),
        ("N07", MomentBox(Fraction(-1), Fraction(-1, 2), zero, Fraction(1, 16)), default_fee),
        ("N08", default_box, None),
        ("N09", default_box, DeterministicFee(Fraction(-1), Fraction(-1, 2))),
    ]
    for key, box, fee in negative_backups:
        journal.call(key, "reject_backup", deadline, lambda a, b=box, f=fee: backup(b, f, a),
                     {"moments": box, "fee": fee})
    p11 = problems["P11"]
    p09 = problems["P09"]
    invalid_critic = replace(p09, nodes=(replace(p09.nodes[0], critic=Fraction(-5)),))
    root = p11.nodes[0]
    repeated = replace(root, actions=(root.actions[0], replace(root.actions[1], children=(1,))))
    shared = replace(p11, nodes=(repeated, p11.nodes[1]))
    cycle_action = lambda name, child: ResidualAction(name, None, default_fee, (child,))
    cycle = replace(p09, maximum_depth=2, nodes=(p09.nodes[0],
        ResidualNode(Fraction(-1, 2), None, (cycle_action("cycle1", 2),)),
        ResidualNode(Fraction(-1, 2), None, (cycle_action("cycle2", 1),))))
    old_identity = replace(p11, nodes=(root, replace(p11.nodes[1], critic=Fraction(-1, 4)), p11.nodes[2]))
    bad_target = replace(root.actions[0].moments, context_sha256="0" * 64)
    wrong_context = replace(p11, nodes=(replace(root, actions=(
        replace(root.actions[0], moments=bad_target), root.actions[1])), *p11.nodes[1:]))
    for key, problem, policy in [
        ("N10", invalid_critic, None), ("N11", shared, None), ("N12", cycle, None),
        ("N13", p11, (0, None)), ("N14", old_identity, None), ("N15", wrong_context, None),
    ]:
        journal.call(key, "reject_residual", deadline,
            lambda a, p=problem, pi=policy: residual_bounds(p, a, pi),
            {"problem": problem, "policy": policy})
    original_check = deadline.check

    def install_late_expiry(attempt):
        def check():
            if attempt.counts["completed_nodes"] >= 1:
                deadline.expire()
            original_check()
        deadline.check = check

    p10 = problems["P10"]
    journal.call("N16", "late_deadline", deadline, lambda a: residual_bounds(p10, a),
        {"problem": p10, "injection": "expire at first checkpoint after completed_nodes becomes 1"},
        before=install_late_expiry)
    deadline.check = original_check
    journal.call("N16", "persistent_deadline", deadline, lambda a: residual_bounds(p10, a),
        {"problem": p10, "same_deadline_object": True})

    summary = {"cases_observed": sorted(set(x["case"] for x in journal.calls)),
        "public_calls": len(journal.calls), "attempted_units": sum(
            x["attempt"]["attempted_units"] for x in journal.calls),
        "arithmetic_work_sum": {group: {key: sum(
            (x["attempt"]["arithmetic_work"] or {}).get(group, {}).get(key, 0)
            for x in journal.calls) for key in journal.calls[0]["attempt"]["arithmetic_work"][group]}
            for group in journal.calls[0]["attempt"]["arithmetic_work"]},
        "inverse_entries": sum(x["attempt"]["categories"]["inverse_entries"] for x in journal.calls),
        "completed_nodes": sum(x["attempt"]["categories"]["completed_nodes"] for x in journal.calls),
        "elapsed_host_seconds": time.monotonic() - start,
        "actual_host_fee": None, "natural_population_coverage": None,
        "model_fits": 0, "model_forwards": 0, "native_executions": 0,
        "owner_writes": 0, "reference_imported": False, "authority": "DENY_ALL"}
    journal.save("CANDIDATE_SUMMARY.json", summary)
    journal.save("CANDIDATE_SEAL.json", {"schema": "hepta.momentbox.candidate-seal.v1",
        "files": dict(journal.files), "sealed_before_reference_import": True})
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    main(parser.parse_args().out)
