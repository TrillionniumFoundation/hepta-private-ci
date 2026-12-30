"""Capture frozen synthetic controls before the independent reference is imported."""
import hashlib
import json
import os
from pathlib import Path
import sys
from dataclasses import replace
from fractions import Fraction
from types import SimpleNamespace

runtime, controls_path, identity_path, output_path, source_commit = sys.argv[1:]
identity = json.loads(Path(identity_path).read_text())
expected = {r["path"]: r["sha256"] for r in identity["base"] + identity["overlay"]}
for name, digest in expected.items():
    if hashlib.sha256((Path(runtime) / name).read_bytes()).hexdigest() != digest:
        raise ValueError("runtime identity differs: " + name)
raw_input = Path(controls_path).read_bytes()
if hashlib.sha256(raw_input).hexdigest() != identity["input_sha256"]:
    raise ValueError("frozen control identity differs")
controls = json.loads(raw_input)
sys.path.insert(0, runtime)
from continuation_moment_ndu_v1 import work
from continuation_moment_ndu_v1.types import (
    MomentBox, DeterministicFee, TerminalBox, TargetMoments, ResidualAction,
    ResidualNode, ResidualProblem, bounded_fraction, ratio_record)
from continuation_moment_ndu_v1.moments import prepare_moments, backup
from continuation_moment_ndu_v1.finite_child_support import require_child_moment_compatibility
from continuation_moment_ndu_v1.bindings import bind_critic
from continuation_moment_ndu_v1.residual_solver import residual_bounds

calls = {}


def capture(kind, attempt, call):
    calls[kind] = calls.get(kind, 0) + 1
    try:
        result, record = call()
        return {"status": record["status"], "result": result, "attempt": record}
    except work.MomentFailure as error:
        return {"status": error.detail["status"], "result": None, "failure": error.record(),
                "attempt": attempt.record(), "exception": type(error).__name__}
    except TimeoutError as error:
        return {"status": attempt.status, "result": None, "attempt": attempt.record(),
                "exception": type(error).__name__, "message": str(error)}
    except Exception as error:
        return {"status": "HARNESS_ERROR", "result": None, "attempt": attempt.record(),
                "exception": type(error).__name__, "message": str(error)}


def gate_case(spec):
    attempt = work.Attempt(work.Deadline())
    def body(active):
        domain = prepare_moments(MomentBox(*(Fraction(x) for x in spec["box"])), active)
        points = tuple(bounded_fraction(Fraction(x), active, "control child") for x in spec["support"])
        if any(not -4 <= x <= 0 for x in points):
            raise ValueError("control child is outside the original critic domain")
        witness = require_child_moment_compatibility(domain, points, active)
        return {"witness": [ratio_record(x) for x in witness], "authority": "DENY_ALL",
                "natural_population_coverage": None, "actual_host_fee": None}
    return capture("private_gate", attempt, lambda: work.invoke("finite_child_control", attempt, body))


def integration_case(spec):
    kind = spec["kind"]
    old_time, old_tick = work.time, work.Attempt.tick
    clock = {"now": 0.0}
    late = kind == "late_support_then_persistent_deadline"
    if late:
        work.time = SimpleNamespace(monotonic=lambda: clock["now"])
    deadline = work.Deadline()
    try:
        if kind == "sixty_fifth_support_action":
            attempt = work.Attempt(deadline)
            def repeated(active):
                domain = prepare_moments(MomentBox(*(Fraction(0) for _ in range(4))), active)
                for _ in range(65):
                    require_child_moment_compatibility(domain, (Fraction(0),), active)
                return {"authority": "DENY_ALL"}
            return capture("bounded_work_loop", attempt,
                           lambda: work.invoke("finite_child_work_control", attempt, repeated))
        two = kind in ("valid_two_actions_public", "unselected_incompatible_public")
        values = [Fraction(0)]
        boxes = [MomentBox(*(Fraction(0) for _ in range(4)))]
        children = [(1,)]
        if kind == "valid_two_actions_public":
            values = [Fraction(0), Fraction(-4), Fraction(0)]
            boxes.append(MomentBox(Fraction(-2), Fraction(-2), Fraction(8), Fraction(8)))
            children.append((2, 3))
        elif kind == "unselected_incompatible_public":
            values.append(Fraction(0))
            boxes.append(MomentBox(Fraction(-4), Fraction(-4), Fraction(16), Fraction(16)))
            children.append((2,))
        if kind == "reported_counterexample_public":
            boxes[0] = MomentBox(Fraction(-4), Fraction(-4), Fraction(16), Fraction(16))
        elif kind == "unknown_moment_public":
            boxes[0] = None
        elif kind == "nine_children_public":
            values, children = [Fraction(0)] * 9, [tuple(range(1, 10))]
        elif kind == "unknown_child_critic_public":
            values[0] = None
        elif kind == "oversized_child_fraction_public":
            values[0] = Fraction(-1, 2**256 + 1)
        fee = DeterministicFee(Fraction(0), Fraction(0))
        actions = tuple(ResidualAction("a" + str(i), None, fee, row) for i, row in enumerate(children))
        root_value = Fraction(-4) if kind == "reported_counterexample_public" else Fraction(-1)
        leaves = tuple(ResidualNode(v, TerminalBox(v, v) if type(v) is Fraction
                                    else TerminalBox(Fraction(0), Fraction(0)), ()) for v in values)
        nodes = (ResidualNode(root_value, None, actions),) + leaves
        if kind == "already_expired_public":
            deadline.expire()
        binding_attempt = work.Attempt(deadline)
        bound = capture("bind_critic", binding_attempt,
                        lambda: bind_critic("0" * 64, 1, nodes, binding_attempt))
        if bound["status"] != "COMPLETE":
            return {"stage": "bind_critic", **bound}
        ids = bound["result"]
        actions = tuple(replace(a, moments=TargetMoments(boxes[i], ids["critic_sha256"],
                            ids["context_sha256"][0][i])) for i, a in enumerate(actions))
        nodes = (replace(nodes[0], actions=actions),) + nodes[1:]
        if kind == "stale_whole_critic_public":
            nodes = (nodes[0], replace(nodes[1], critic=Fraction(-1))) + nodes[2:]
        problem = ResidualProblem("0" * 64, ids["critic_sha256"], 1, nodes)
        attempt = work.Attempt(deadline)
        if late:
            def delayed_tick(active, name):
                old_tick(active, name)
                if name == "finite_support_points":
                    clock["now"] = 121.0
            work.Attempt.tick = delayed_tick
        policy = (0,) + (None,) * len(values) if two else None
        result = capture("residual_bounds", attempt,
                         lambda: residual_bounds(problem, attempt, policy=policy))
        result["binding_attempt"] = bound["attempt"]
        if late:
            follow = work.Attempt(deadline)
            result["followup"] = capture("persistent_deadline_backup", follow,
                lambda: backup(MomentBox(*(Fraction(0) for _ in range(4))), fee, follow))
            result["controlled_clock"] = True
        return {"stage": "residual_bounds", **result}
    finally:
        work.time, work.Attempt.tick = old_time, old_tick


with Path(output_path).open("x", encoding="utf-8") as stream:
    entered = {"record": "entered", "source_commit": source_commit,
               "input_sha256": identity["input_sha256"], "runtime": expected,
               "original_qualification_cases_executed": 0, "native_runs": 0,
               "original_data_training": 0, "model_forwards": 0}
    stream.write(json.dumps(entered, sort_keys=True) + "\n")
    stream.flush()
    os.fsync(stream.fileno())
    for group, function in (("gate_cases", gate_case), ("integration_cases", integration_case)):
        for spec in controls[group]:
            row = {"record": "case", "group": group, "id": spec["id"], **function(spec)}
            stream.write(json.dumps(row, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
    summary = {"record": "captured", "calls": calls, "case_count": 38,
               "qualification_success_claimed": False}
    stream.write(json.dumps(summary, sort_keys=True) + "\n")
    stream.flush()
    os.fsync(stream.fileno())
print(json.dumps(summary, sort_keys=True))
