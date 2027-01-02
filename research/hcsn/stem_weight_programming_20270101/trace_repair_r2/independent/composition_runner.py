"""Frozen two-stage object worlds; execute existing Sessions, never a solver."""
import argparse
from dataclasses import asdict
import hashlib
import importlib
import inspect
import itertools
import json
from pathlib import Path
import random
import sys
import time
import traceback
from types import SimpleNamespace


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(condition, message):
    if not condition:
        raise ValueError(message)


def runtime(root, lock):
    runtime_hashes = {}
    for item in lock["files"]:
        raw = (root/item["path"]).read_bytes()
        blob = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        need(blob == item["git_blob"], "frozen runtime Git blob identity")
        runtime_hashes[item["path"]] = sha(raw)
    sys.path.insert(0, str(root))
    prefix = "tools.hcsn.program_cell_20261231.object_tasks"
    names = ("objects", "policy", "session", "xcalc_live.direct_reference")
    modules = [importlib.import_module(prefix+"."+name) for name in names]
    for module in modules:
        need(Path(inspect.getfile(module)).is_relative_to(root), "runtime import escaped frozen root")
    objects, policy, sessions, direct = modules
    return SimpleNamespace(Node=objects.Node, Frame=objects.Frame, Goal=objects.Goal,
        Model=policy.Model, Session=sessions.Session, Outcome=sessions.Outcome,
        Direct=direct.DirectReference, runtime_hashes=runtime_hashes)


class World:
    def __init__(self, api, protocol, seed, suppressed):
        self.api, self.protocol, self.suppressed = api, protocol, suppressed
        self.stage, self.spent, self.revision = 0, [0, 0], 0
        rng = random.Random(seed)
        self.targets = []
        for index in range(2):
            x, y, w, h = rng.randrange(40, 700), rng.randrange(40, 580), rng.randrange(40, 100), rng.randrange(25, 70)
            self.targets.append(api.Node(f"target-{seed}-{index}", "button", f"goal-{rng.randrange(10**8):08d}-{index}", (x, y, x+w, y+h)))

    def frame(self):
        self.revision += 1
        nodes = ()
        if self.stage < 2:
            target = self.targets[self.stage]
            nodes = (target, self.api.Node(target.uid+"-wrong", "button", target.label+"-other", (5,5,35,25)),
                self.api.Node(target.uid+"-disabled", "button", target.label, (5,30,35,50), enabled=False),
                self.api.Node(target.uid+"-hidden", "button", target.label, (5,55,35,75), visible=False))
        self.current = self.api.Frame(self.revision, self.revision*self.protocol["frame_tick_ns"], *self.protocol["screen"], nodes)
        return self.current

    def execute(self, proposal):
        stage = self.stage
        need(stage < 2 and proposal.frame == self.current, "action lacks current world frame")
        target = self.targets[stage]
        need(proposal.node == target, "action hit wrong uid or object")
        x0, y0, x1, y1 = target.bounds
        need(x0 < proposal.point[0] < x1 and y0 < proposal.point[1] < y1, "action point outside target")
        self.spent[stage] += 1
        delivered = self.spent[stage] > self.suppressed[stage]
        if delivered:
            self.stage += 1
        return dict(stage_before=stage, stage_after=self.stage, stage_attempt=self.spent[stage],
            dispatched=delivered, explicit_suppression=not delivered,
            proposal=asdict(proposal), world_changed=delivered)


def snapshot(owner):
    return dict(state=list(owner.state), output=list(owner.output), attempts=owner.attempts,
        pending=None if owner.pending is None else asdict(owner.pending), last_time=owner.last_time,
        last_revision=owner.last_revision, session_id=owner.session_id)


def workflow(api, protocol, model, arm, seed, suppressed, budget, emit):
    world = World(api, protocol, seed, suppressed)
    trial = f"{seed}:{suppressed[0]}:{suppressed[1]}:{budget}:{arm}"
    def record(operation, **data):
        emit(dict(trial=trial, operation=operation, **data))
    record("trial_start", arm=arm, seed=seed, suppressed=list(suppressed), budget=budget,
        targets=[asdict(n) for n in world.targets], model_id="direct-reference" if model is None else model.identity)
    spent, stages, calls = 0, [], dict(initial=0, observe=0, revalidate=0, feedback=0)
    for stage in range(2):
        remaining = budget-spent
        if remaining == 0:
            break
        need(world.stage == stage, "cannot start a later stage before its effect")
        target, cap = world.targets[stage], min(protocol["per_stage_attempt_cap"], remaining)
        goal = api.Goal("button", target.label)
        owner = (api.Direct(goal, max_attempts=cap, max_age_ns=protocol["max_age_ns"], fractions=tuple(protocol["direct_point_fractions"])) if model is None
                 else api.Session(model, goal, max_attempts=cap, max_age_ns=protocol["max_age_ns"]))
        calls["initial"] += 1
        record("stage_start", stage=stage, cap=cap, remaining=remaining, owner=snapshot(owner))
        for cycle in range(3):
            frame = world.frame()
            proposal = owner.observe(frame, now_ns=frame.observed_ns+100)
            calls["observe"] += 1
            record("observe", stage=stage, cycle=cycle, frame=asdict(frame), proposal=None if proposal is None else asdict(proposal), owner=snapshot(owner))
            if proposal is None:
                if owner.state[2] or owner.state[3]:
                    break
                continue
            need(spent < budget and owner.attempts <= cap, "attempt budget violated")
            owner.revalidate(proposal, frame, now_ns=frame.observed_ns+200)
            calls["revalidate"] += 1
            spent += 1
            receipt = world.execute(proposal)
            record("dispatch", **receipt, total_spent=spent)
            later = world.frame()
            extra = owner.observe(later, now_ns=later.observed_ns+100)
            calls["observe"] += 1
            need(extra is None and owner.pending == proposal, "second pending proposal or lost binding")
            record("pending_observe", stage=stage, frame=asdict(later), proposal=None, owner=snapshot(owner))
            outcome = api.Outcome.POSTCONDITION_OBSERVED if receipt["world_changed"] else api.Outcome.NO_EFFECT_CONFIRMED
            owner.feedback(proposal, outcome, observed_revision=later.revision, now_ns=later.observed_ns+200)
            calls["feedback"] += 1
            need(owner.pending is None, "feedback did not clear pending")
            need(not owner.state[2] or world.stage == stage+1, "completion without actual effect")
            record("feedback", stage=stage, outcome=outcome.value, observed_revision=later.revision, owner=snapshot(owner))
            if owner.state[2] or owner.state[3]:
                break
        row = dict(stage=stage, cap=cap, attempts=owner.attempts, completed=bool(owner.state[2]),
            failed=bool(owner.state[3]), pending=owner.pending is not None, world_stage=world.stage, session_id=owner.session_id)
        stages.append(row); record("stage_end", **row)
        if not row["completed"]:
            break
        need(world.stage == stage+1 and not row["failed"] and not row["pending"], "invalid stage handoff")
    completed = world.stage == 2
    need(spent == sum(world.spent) == sum(row["attempts"] for row in stages) and spent <= budget, "workflow ledger mismatch")
    result = dict(trial=trial, arm=arm, seed=seed, suppressed=list(suppressed), budget=budget,
        completed=completed, completed_stages=world.stage, attempts=spent, stages=stages,
        owner_calls=calls, native_calls=0, synthetic_clock=True)
    record("trial_end", result=result)
    return result


def main():
    parser = argparse.ArgumentParser()
    for name in ("runtime", "parent", "candidate", "output"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    root = Path(__file__).parent
    output = Path(args.output); output.mkdir(parents=True, exist_ok=False)
    inputs = dict(parent=Path(args.parent), candidate=Path(args.candidate), protocol=root/"COMPOSITION_PROTOCOL.json", runtime_lock=root/"RUNTIME_LOCK.json", script=Path(__file__))
    before = {k: sha(p.read_bytes()) for k,p in inputs.items()}
    protocol, lock = (json.loads(inputs[k].read_bytes()) for k in ("protocol", "runtime_lock"))
    raw_parent, raw_candidate = inputs["parent"].read_bytes(), inputs["candidate"].read_bytes()
    need(before["parent"] == protocol["parent_file_sha256"] and before["candidate"] == protocol["candidate_file_sha256"], "frozen model bytes")
    api = runtime(Path(args.runtime).resolve(), lock)
    models = dict(parent=api.Model.loads(raw_parent), candidate=api.Model.loads(raw_candidate), direct=None)
    results, started = [], time.perf_counter()
    try:
        with (output/"TRACE.jsonl").open("xb") as trace:
            def emit(row):
                trace.write(canonical(row)); trace.flush()
            for seed, first, second, budget in itertools.product(protocol["geometry_name_seeds"], protocol["suppressed_attempts_per_stage"], protocol["suppressed_attempts_per_stage"], protocol["workflow_attempt_budgets"]):
                for arm in protocol["arms"]:
                    results.append(workflow(api, protocol, models[arm], arm, seed, (first, second), budget, emit))
        status, failure = "completed", None
    except Exception:
        status, failure = "failed", traceback.format_exc()
    after = {k: sha(p.read_bytes()) for k,p in inputs.items()}
    runtime_after = {item["path"]:sha((Path(args.runtime)/item["path"]).read_bytes()) for item in lock["files"]}
    if after != before or runtime_after != api.runtime_hashes:
        status, failure = "failed", "source or input identity changed"
    report = dict(schema="hepta.rsi.fresh-session-composition.run.v2", status=status, failure=failure,
        before_sha256=before, after_sha256=after, runtime_sha256=runtime_after,
        elapsed_seconds=time.perf_counter()-started, results=results, application_runs=0,
        native_calls=0, production_adoptions=0, candidate_solver_imported=False,
        python=sys.version, numpy_version=importlib.import_module("numpy").__version__)
    (output/"RESULT.json").write_bytes(canonical(report))
    print(json.dumps({k:v for k,v in report.items() if k != "results"},sort_keys=True))
    return 0 if status == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
