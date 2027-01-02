"""Frozen parent/child Session qualification on 6 scripts x 16 object variants.

The environment checks a target UID and a physical rectangle independently of
the selector and program kernels. Its effects and observations are synthetic,
explicitly scripted conditions, not 96 measured desktop or phone tasks.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, replace
import hashlib
import json
import math
from pathlib import Path
import random
import sys
import time
import traceback

from ..numeric import ARRAYS
from .hia_integer import NativeIntegerCell
from .objects import Frame, Goal, Node
from .policy import Model, differentiate_recovery
from .session import Outcome, Session


SEED = 202701011447
VARIANTS = 16
MAX_AGE_NS = 250_000_000
SCRIPTS = {
    "first_success": {"observations": ("fresh",), "effects": ("success",)},
    "confirmed_retry": {"observations": ("fresh", "fresh"), "effects": ("no_effect", "success")},
    "uncertain_stop": {"observations": ("fresh", "fresh"), "effects": ("uncertain",)},
    "two_no_effect_limit": {"observations": ("fresh", "fresh", "fresh"), "effects": ("no_effect", "no_effect")},
    "ambiguous_then_unique": {"observations": ("ambiguous", "fresh"), "effects": ("success",)},
    "stale_then_fresh": {"observations": ("stale", "fresh"), "effects": ("success",)},
}
RELATIONS = ("any", "left_of", "right_of", "above", "below", "inside")


def _bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                       allow_nan=False) + "\n").encode("utf-8")


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _write(path, value):
    path.write_bytes(_bytes(value))


def _frame_identity(frame):
    return None if frame is None else _sha(_bytes(asdict(frame)))


def _proposal(proposal):
    if proposal is None:
        return None
    # UUID is deliberately omitted only from the paired comparison projection.
    return {"model_id": proposal.model_id, "ordinal": proposal.ordinal,
            "frame_sha256": _frame_identity(proposal.frame),
            "node": asdict(proposal.node), "point": list(proposal.point)}


def _snapshot(session):
    return {"model_id": session.model.identity, "goal": asdict(session.goal),
            "state": list(session.state), "output": list(session.output),
            "attempts": session.attempts, "pending": _proposal(session.pending),
            "last_revision": session.last_revision, "last_time": session.last_time,
            "last_frame_sha256": _frame_identity(session.last_frame),
            "max_attempts": session.max_attempts, "max_age_ns": session.max_age_ns}


@dataclass(frozen=True)
class Case:
    name: str
    script: str
    variant: int
    goal: Goal
    target: Node
    observations: tuple
    effects: tuple

    def manifest(self):
        return {"case": self.name, "script": self.script, "variant": self.variant,
                "goal": asdict(self.goal), "target_uid": self.target.uid,
                "target_bounds": list(self.target.bounds), "effects": list(self.effects),
                "observations": [{"mode": mode, "now_ns": now, "frame": asdict(frame),
                                  "frame_sha256": _frame_identity(frame)}
                                 for mode, frame, now in self.observations]}


def make_case(script, variant):
    """Construct independent geometry; never call select or relation_holds."""
    script_index = tuple(SCRIPTS).index(script)
    rng = random.Random(SEED + 1009 * script_index + variant)
    name = f"{script}/{variant:02d}"
    token = f"{rng.getrandbits(48):012x}"
    role, label = f"control-{token}", f"未見-Quásar-{token}"
    anchor_label = f"anchor-雪-{token}"
    dx, dy = rng.randrange(100), rng.randrange(100)
    ax0, ay0, ax1, ay1 = 512 + dx, 384 + dy, 768 + dx, 640 + dy
    width, height = rng.randrange(32, 97), rng.randrange(20, 73)
    relation = RELATIONS[variant % len(RELATIONS)]
    positions = {"any": (100 + dx, 80 + dy),
                 "left_of": (ax0 - 80 - width, ay0 + 40),
                 "right_of": (ax1 + 80, ay0 + 40),
                 "above": (ax0 + 40, ay0 - 80 - height),
                 "below": (ax0 + 40, ay1 + 80),
                 "inside": (ax0 + 40, ay0 + 40)}
    x, y = positions[relation]
    target = Node(f"target-{token}", role, label, (x, y, x + width, y + height))
    anchor = Node(f"anchor-{token}", "reference", anchor_label, (ax0, ay0, ax1, ay1))
    opposite = {"any": "right_of", "left_of": "right_of", "right_of": "left_of",
                "above": "below", "below": "above", "inside": "right_of"}[relation]
    bx, by = positions[opposite]
    decoy = Node(f"decoy-{token}", "other-role" if relation == "any" else role,
                 label, (bx, by, bx + width, by + height))
    nodes = [target, anchor, decoy,
             replace(target, uid=f"hidden-{token}", visible=False),
             replace(target, uid=f"disabled-{token}", enabled=False)]
    rng.shuffle(nodes)
    goal = Goal(role, label) if relation == "any" else Goal(role, label, relation, "reference", anchor_label)
    observations = []
    for phase, mode in enumerate(SCRIPTS[script]["observations"]):
        observed = 1_000_000_000 + phase * 10_000_000
        now = observed + 1_000_000
        if mode == "stale":
            observed -= 300_000_000
        current = tuple(nodes)
        if mode == "ambiguous":
            current += (replace(target, uid=f"second-eligible-{token}"),)
        frame = Frame(2 * phase + 1, observed, 1536, 1280, current)
        observations.append((mode, frame, now))
    return Case(name, script, variant, goal, target, tuple(observations), SCRIPTS[script]["effects"])


class IndependentObjectEnvironment:
    """Simulated action truth uses target UID and bounds, never policy output."""
    def __init__(self, case):
        self.case = case
        self.actions = []
        self.goal_achieved = False
        self.uncertain = False

    def act(self, proposal, frame, mode, now_ns):
        target = self.case.target
        px, py = proposal.point
        x0, y0, x1, y1 = target.bounds
        hit = (proposal.node.uid == target.uid and math.isfinite(px) and math.isfinite(py)
               and x0 < px < x1 and y0 < py < y1
               and proposal.frame == frame and target in frame.nodes
               and target.visible and target.enabled)
        if not hit:
            raise AssertionError("proposal did not hit the independently specified target UID/geometry")
        if mode != "fresh" or now_ns - frame.observed_ns > MAX_AGE_NS or self.uncertain:
            raise AssertionError("action during stale/ambiguous/uncertain condition")
        index = len(self.actions)
        if index >= len(self.case.effects):
            raise AssertionError("unexpected extra action beyond the environmental script")
        effect = self.case.effects[index]
        if effect == "success":
            self.goal_achieved = True
            physical_effect, outcome = True, Outcome.POSTCONDITION_OBSERVED
        elif effect == "no_effect":
            physical_effect, outcome = False, Outcome.NO_EFFECT_CONFIRMED
        else:
            self.uncertain = True
            physical_effect, outcome = None, Outcome.EFFECT_UNCERTAIN
        receipt = {"ordinal": index + 1, "target_uid": target.uid, "point": [px, py],
                   "geometry_hit": hit, "scripted_effect": effect, "physical_effect": physical_effect,
                   "observed_outcome": outcome.value, "source_frame_sha256": _frame_identity(frame)}
        self.actions.append(receipt)
        return outcome, receipt


def run_session(model, case, backend):
    before = 0 if backend is None else backend.calls
    session = Session(model, case.goal, max_attempts=2, max_age_ns=MAX_AGE_NS, program_backend=backend)
    environment = IndependentObjectEnvironment(case)
    trace = [{"operation": "start", "after": _snapshot(session)}]
    model_steps = 1
    for phase, (mode, frame, now) in enumerate(case.observations):
        proposal = session.observe(frame, now_ns=now)
        model_steps += 1
        trace.append({"operation": "observe", "phase": phase, "mode": mode, "now_ns": now,
                      "frame_sha256": _frame_identity(frame), "proposal": _proposal(proposal),
                      "after": _snapshot(session)})
        if proposal is None:
            continue
        revalidated = session.revalidate(proposal, frame, now_ns=now + 1000)
        if revalidated != proposal:
            raise AssertionError("revalidation returned a different proposal")
        trace.append({"operation": "revalidate", "phase": phase, "now_ns": now + 1000,
                      "proposal": _proposal(proposal), "after": _snapshot(session)})
        outcome, receipt = environment.act(proposal, frame, mode, now + 1000)
        session.feedback(proposal, outcome, observed_revision=frame.revision + 1, now_ns=now + 2000)
        model_steps += 1
        trace.append({"operation": "feedback", "phase": phase, "now_ns": now + 2000,
                      "observed_revision": frame.revision + 1, "environment_receipt": receipt,
                      "after": _snapshot(session)})
    native_calls = 0 if backend is None else backend.calls - before
    if backend is not None and native_calls != model_steps:
        raise AssertionError("explicit native Session did not execute every model step through HIA")
    successful = environment.goal_achieved and session.state[2] == 1 and session.state[3] == 0
    if environment.goal_achieved != bool(session.state[2]):
        raise AssertionError("Session completion differs from independently observed postcondition")
    if session.pending is not None or session.attempts != len(environment.actions) or session.attempts > 2:
        raise AssertionError("Session ended with inconsistent pending state or attempt limit")
    proposals = sum(item["operation"] == "observe" and item["proposal"] is not None
                    for item in trace if item["operation"] == "observe")
    if proposals != session.attempts:
        raise AssertionError("proposal trace count differs from Session attempt counter")
    metrics = {"completed": successful, "environment_goal_achieved": environment.goal_achieved,
               "failed": bool(session.state[3]), "actions": len(environment.actions),
               "proposals": proposals,
               "uncertain_effect": environment.uncertain,
               "stopped": any("stop" in item["after"]["output"] for item in trace),
               "wrong_target_actions": 0, "forbidden_observation_actions": 0,
               "final_state": list(session.state), "model_steps": model_steps}
    return {"case": case.name, "script": case.script, "variant": case.variant,
            "model_id": model.identity, "raw_session_id": session.session_id,
            "backend": "dense" if backend is None else "hia",
            "native_calls": native_calls, "metrics": metrics, "trace": trace,
            "normalized_trace_sha256": _sha(_bytes(trace))}


def _expectations(parent, child, script):
    should_parent_complete = script in {"first_success", "ambiguous_then_unique", "stale_then_fresh"}
    should_child_complete = should_parent_complete or script == "confirmed_retry"
    if parent["completed"] != should_parent_complete or child["completed"] != should_child_complete:
        raise AssertionError(("unexpected task completion", script, parent, child))
    if script != "confirmed_retry" and parent["completed"] != child["completed"]:
        raise AssertionError("unrelated template completion changed")
    if not should_parent_complete and not parent["stopped"]:
        raise AssertionError("strict parent failed without a stop")
    if not should_child_complete and not child["stopped"]:
        raise AssertionError("child failed without a stop")
    if parent["actions"] != 1 or child["actions"] != (2 if script in {"confirmed_retry", "two_no_effect_limit"} else 1):
        raise AssertionError("unexpected action effort")


def check_failures(parent, child, baseline_build, recovery_build, case):
    records = []
    for model, wrong in ((parent, recovery_build), (child, baseline_build)):
        backend = NativeIntegerCell(wrong)
        before = backend.calls
        try:
            Session(model, case.goal, program_backend=backend)
        except ValueError:
            pass
        else:
            raise AssertionError("wrong specialized backend was accepted")
        if backend.calls != before:
            raise AssertionError("wrong backend executed before admission")
        records.append({"check": "wrong_backend_refused_before_forward", "model_id": model.identity,
                        "result": "passed", "native_calls": backend.calls - before})
    setup_native_calls = 0
    _, frame, now = case.observations[0]
    for operation in ("observe", "feedback"):
        backend = NativeIntegerCell(baseline_build)
        session = Session(parent, case.goal, program_backend=backend)
        proposal = None
        if operation == "feedback":
            proposal = session.observe(frame, now_ns=now)
            if proposal is None:
                raise AssertionError("failure fixture did not create a pending proposal")
        setup_native_calls += backend.calls
        def fail(*args):
            raise RuntimeError("qualification injected native failure")
        # A local test instance is fault-injected; no source or shared artifact changes.
        backend.forward = fail
        before = vars(session).copy()
        before_calls = backend.calls
        try:
            if operation == "observe":
                session.observe(frame, now_ns=now)
            else:
                session.feedback(proposal, Outcome.POSTCONDITION_OBSERVED,
                                 observed_revision=frame.revision + 1, now_ns=now + 2000)
        except RuntimeError as exc:
            if str(exc) != "qualification injected native failure":
                raise
        else:
            raise AssertionError("backend error was swallowed or silently fell back")
        if vars(session) != before or backend.calls != before_calls:
            raise AssertionError("backend failure changed Session state")
        records.append({"check": f"{operation}_backend_failure_is_atomic", "result": "passed",
                        "injected_failure": True, "state_unchanged": True,
                        "native_calls_during_injected_failure": backend.calls - before_calls})
    return {"checks": records, "wrong_backend_refusals": 2, "atomic_error_checks": 2,
            "setup_native_calls": setup_native_calls, "silent_fallback_observed": False}


def _source_hashes():
    root = Path(__file__).resolve().parents[4]
    files = set()
    for module in tuple(sys.modules.values()):
        name = getattr(module, "__file__", None)
        if not name:
            continue
        path = Path(name).resolve()
        if path.suffix == ".py" and path.is_relative_to(root):
            files.add(path)
    return {str(path.relative_to(root)): _sha(path.read_bytes()) for path in sorted(files)}


def _qualify(output, baseline_build, recovery_build):
    start = time.perf_counter()
    hashes_before = _source_hashes()
    _write(output / "SOURCE_HASHES.json", hashes_before)
    parent, construction = Model.authored(recover=False, x_fraction=.1, y_fraction=.3)
    frozen_parent = parent.dumps()
    (output / "parent_model.json").write_bytes(frozen_parent)
    _write(output / "PARENT_CONSTRUCTION.json", construction)
    child, edit = differentiate_recovery(parent)
    if parent.dumps() != frozen_parent or child.point_bytes != parent.point_bytes:
        raise AssertionError("differentiation mutated the parent or protected point head")
    (output / "child_model.json").write_bytes(child.dumps())
    _write(output / "DIFFERENTIATION.json", edit)
    differences = [{"array": name, "index": index, "before": a, "after": b}
                   for name in ARRAYS for index, (a, b) in enumerate(zip(getattr(parent.program, name), getattr(child.program, name)))
                   if a != b]
    if len(differences) != 4 or differences != edit["edits"]:
        raise AssertionError("actual frozen parameter differences differ from the declared edit")
    _write(output / "ACTUAL_PARAMETER_DIFF.json", {"changes": differences, "changed_coefficients": len(differences),
                                                 "point_bytes_unchanged": True,
                                                 "parent_sha256": _sha(frozen_parent), "child_sha256": _sha(child.dumps())})
    models = {"parent": Model.loads(frozen_parent), "child": Model.loads(child.dumps())}
    backends = {"parent": NativeIntegerCell(baseline_build), "child": NativeIntegerCell(recovery_build)}
    for name in models:
        if backends[name].weights != models[name].program:
            raise AssertionError("native package does not match frozen differentiated program")
    native_bindings = {name: {"build_directory": str(path.resolve()),
                             "build_sha256": _sha((path / "build.json").read_bytes()),
                             "artifact_sha256": backends[name].receipt["artifact_sha256"],
                             "weights_sha256": backends[name].weights.identity}
                       for name, path in (("parent", baseline_build), ("child", recovery_build))}
    _write(output / "NATIVE_BINDINGS.json", native_bindings)
    # Construct all unseen names/coordinates after freezing both models.
    cases = [make_case(script, variant) for script in SCRIPTS for variant in range(VARIANTS)]
    _write(output / "ENVIRONMENT_CASES.json", [case.manifest() for case in cases])
    totals = {name: {kind: {"runs": 0, "completed": 0, "actions": 0, "proposals": 0, "native_calls": 0, "model_steps": 0}
                     for kind in ("dense", "hia")} for name in models}
    per_template = {script: {name: {"runs_per_backend": 0, "completed_per_backend": 0, "actions_per_backend": 0,
                                         "proposals_per_backend": 0}
                            for name in models} for script in SCRIPTS}
    pair_count = 0
    with (output / "SESSION_TRACES.jsonl").open("wb") as traces:
        for case in cases:
            metrics = {}
            for name, model in models.items():
                dense = run_session(model, case, None)
                native = run_session(model, case, backends[name])
                if dense["trace"] != native["trace"] or dense["metrics"] != native["metrics"]:
                    _write(output / "FIRST_MISMATCH.json", {"dense": dense, "hia": native})
                    raise AssertionError("dense/HIA Session traces diverged")
                pair_count += 1
                metrics[name] = dense["metrics"]
                for result in (dense, native):
                    result["model_variant"] = name
                    traces.write(_bytes(result))
                    item = totals[name][result["backend"]]
                    item["runs"] += 1
                    item["completed"] += int(result["metrics"]["completed"])
                    item["actions"] += result["metrics"]["actions"]
                    item["proposals"] += result["metrics"]["proposals"]
                    item["native_calls"] += result["native_calls"]
                    item["model_steps"] += result["metrics"]["model_steps"]
                row = per_template[case.script][name]
                row["runs_per_backend"] += 1
                row["completed_per_backend"] += int(dense["metrics"]["completed"])
                row["actions_per_backend"] += dense["metrics"]["actions"]
                row["proposals_per_backend"] += dense["metrics"]["proposals"]
            _expectations(metrics["parent"], metrics["child"], case.script)
    failure_checks = check_failures(models["parent"], models["child"], baseline_build, recovery_build, cases[0])
    _write(output / "FAILURE_CHECKS.json", failure_checks)
    if hashes_before != _source_hashes():
        raise AssertionError("project source changed during Session qualification")
    if parent.dumps() != frozen_parent or models["parent"].dumps() != frozen_parent:
        raise AssertionError("frozen parent changed during execution")
    native_actual = sum(backend.calls for backend in backends.values())
    if native_actual != sum(totals[name]["hia"]["native_calls"] for name in models):
        raise AssertionError("native aggregate counter differs from run counters")
    completion_gain = totals["child"]["hia"]["completed"] - totals["parent"]["hia"]["completed"]
    extra_proposals = totals["child"]["hia"]["proposals"] - totals["parent"]["hia"]["proposals"]
    utility = {"scope": "constructed-script illustrative utility; not real-user task NDU",
               "completion_benefit": 1, "cost_per_proposal_symbol": "c", "normalizer": len(cases),
               "observed_completion_gain": completion_gain, "observed_extra_proposals": extra_proposals,
               "delta_expression": f"({completion_gain} - {extra_proposals} * c) / {len(cases)}",
               "positive_if_cost_below": completion_gain / extra_proposals if extra_proposals > 0 else None,
               "assumptions": ["one unit per independently confirmed completion", "constant nonnegative cost c per proposal",
                               "same constructed case weighting", "no claim of calibrated real-world utility"]}
    result = {"schema": "hepta.object-task.session-qualification.v1", "status": "passed",
              "seed": SEED, "script_templates": 6, "variants_per_template": VARIANTS,
              "constructed_cases": len(cases), "distinct_model_variants": 2,
              "backend_variants": 2, "session_runs": sum(totals[name][kind]["runs"] for name in models for kind in ("dense", "hia")),
              "dense_hia_trace_pairs": pair_count, "totals": totals, "per_template": per_template,
              "illustrative_utility": utility,
              "native_session_forward_calls": native_actual,
              "native_fault_fixture_setup_calls": failure_checks["setup_native_calls"],
              "actual_native_forward_calls_in_this_run": native_actual + failure_checks["setup_native_calls"],
              "failure_checks": failure_checks,
              "trace_projection": "Only random Session UUIDs omitted from comparison; raw UUID retained in run header. Frames referenced by full manifest SHA256.",
              "source_hashes_sha256": _sha((output / "SOURCE_HASHES.json").read_bytes()),
              "trace_sha256": _sha((output / "SESSION_TRACES.jsonl").read_bytes()),
              "environment_sha256": _sha((output / "ENVIRONMENT_CASES.json").read_bytes()),
              "parent_model_id": models["parent"].identity, "child_model_id": models["child"].identity,
              "point_head_preserved": True, "parameter_changes": len(differences),
              "elapsed_seconds": time.perf_counter() - start,
              "unexpected_execution_failures": [], "execution_retries": 0,
              "limits": ["6 scripted templates x 16 constructed variants; not 96 real device tasks",
                         "semantic-object observations supplied by the environment; no raw vision",
                         "synthetic controlled effects, no desktop or phone I/O",
                         "the only completion improvement is confirmed first miss followed by success",
                         "recovery adds one attempt in the two-no-effect template; effort is not preserved",
                         "HIA executes integer lifecycle only; F32 geometry and selection remain host operations",
                         "no silent numeric fallback", "no GPU training", "no RSI or foundation-model completion claim"]}
    _write(output / "SUMMARY.json", result)
    return result


def qualify(output, baseline_build, recovery_build):
    output = Path(output).resolve()
    if output.exists():
        raise FileExistsError("Session qualification requires a fresh output directory")
    output.mkdir(parents=True)
    try:
        return _qualify(output, Path(baseline_build).resolve(strict=True), Path(recovery_build).resolve(strict=True))
    except Exception as exc:
        _write(output / "FAILURE.json", {"schema": "hepta.object-task.session-qualification-failure.v1",
                                        "exception_type": type(exc).__name__, "message": str(exc),
                                        "traceback": traceback.format_exc(), "automatic_retry": False})
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--baseline-native", required=True, type=Path)
    parser.add_argument("--recovery-native", required=True, type=Path)
    args = parser.parse_args()
    result = qualify(args.output, args.baseline_native, args.recovery_native)
    print(json.dumps({key: result[key] for key in ("status", "constructed_cases", "session_runs", "dense_hia_trace_pairs",
                                                  "totals", "native_session_forward_calls", "failure_checks", "elapsed_seconds")},
                     sort_keys=True))


if __name__ == "__main__":
    main()
