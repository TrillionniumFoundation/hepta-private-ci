"""Independent physical observations and bounded evidence for the fixed NDU run."""
from dataclasses import asdict
import json
import os
from pathlib import Path
import time

from durable_real_forward_v1.durable_bridge import decode
from four_modal_joint_v1 import four_contract as contract
from four_modal_joint_v1.qualification_common import (
    RAW_FILES, WEIGHT_FILES, accounting, identity, models, same_tree, sha,
    snapshot_payloads, totals, write_json)
from qualification_helpers import private_torch_save
from state_codec import clone_tree, tree_digest
from video_forward_owner_v1.forward_meter import ForwardMeter

from .controller_state import choose

CRASH_CODE = 74
PHYSICAL_KEYS = ("process_id", "operation_id", "action", "quoted_cost",
                 "observed_cost", "outcome", "state_digest", "emission_digest")


def checked_json(path, maximum=4 * 1024**2):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= maximum:
        raise ValueError("bounded original JSON evidence required")
    return json.loads(path.read_bytes())


def partial(output, stage, value, evidence):
    raw = contract.canonical(dict(stage=stage, value=value)) + b"\n"
    if len(raw) > 1_048_576:
        raise ValueError("bounded partial record")
    with os.fdopen(os.open(Path(output) / "RESULTS.partial.jsonl",
            os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "ab") as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())
    evidence.completed.append(dict(stage=stage, persisted=True))


class AdmissionMeter(ForwardMeter):
    """Read pending reservations at actual neural entry, independently of quotes."""
    def __init__(self, registry, controller):
        super().__init__(models(registry))
        self.admission_observations = []
        joint = controller.joint
        for kind, model in models(registry).items():
            def check(module, args, kind=kind):
                slot, before = joint.control["slot"], tuple(joint.control["progress"])
                batch_id = "four-ndu-slot-" + str(slot).zfill(2)
                view = joint.owner.inspect(joint.frontier.run_id)
                rows = {row["process_id"]: row for row in view["processes"]}
                batch = joint.owner.inspect_batch(joint.frontier.run_id, batch_id)
                after = list(before); after[contract.KINDS.index(kind)] += 1
                members = ["controller", kind]
                if (set(rows) != {"controller", *contract.KINDS}
                        or batch["outcome"] != "pending"
                        or [t["frontier"]["process_id"] for t in batch["tickets"]] != members
                        or batch["tickets"][1]["action"] != contract.next_action(kind, before[contract.KINDS.index(kind)]).split(".")[1]
                        or any(rows[k]["status"] != "pending" or rows[k]["pending_operation"] != batch_id + ":" + k for k in members)
                        or len({rows[k]["epoch"] for k in rows}) != 1
                        or view["run"]["used_operations"] != 2 + slot + sum(after)
                        or view["run"]["remaining"] != dict(zip(contract.AXES,
                            contract.remaining(after, contract.FULL_PHYSICAL_COST)))):
                    raise ValueError("real neural work lacks its complete two-ticket prior reservation")
                self.admission_observations.append(dict(kind=kind, batch_id=batch_id, members=members,
                    ticket_count=2, used_operations=view["run"]["used_operations"],
                    remaining=view["run"]["remaining"], epoch=rows[kind]["epoch"], revision=rows[kind]["revision"]))
            roots = (model,) if kind == "text" else (model.stem, model.head if kind == "video" else model.decoder)
            for module in roots:
                self.handles.append(module.register_forward_pre_hook(check))


class Evidence:
    def __init__(self, mode):
        self.mode, self.stage = mode, "entry"
        self.owner = self.registry = self.controller = self.meter = self.runner = None
        self.run_ids, self.completed, self.readers = [], [], []
        self.extra, self.deadline = {}, None

    def capture(self):
        result = dict(schema="hepta.four-ndu-bounded-failure-evidence.v1", mode=self.mode,
            pid=os.getpid(), stage=self.stage, byte_cap=1_048_576, captured={}, omitted={}, errors={},
            native_launch_attempts=None if self.runner is None else self.runner.calls,
            hard_kill_physical_cost_recovery_claim=False)
        fields = [("meter", lambda: None if self.meter is None else self.meter.rows),
            ("admission_observations", lambda: getattr(self.meter, "admission_observations", None)),
            ("raw_attempts", lambda: None if self.registry is None else self.registry.raw_attempts),
            ("raw_returns", lambda: None if self.registry is None else self.registry.raw_returns),
            ("joint_history", lambda: None if self.controller is None else self.controller.joint.history),
            ("controller", lambda: None if self.controller is None else {
                **{k:self.controller.joint.control.get(k) for k in ("phase", "slot", "progress", "tail_mode", "tail_remaining", "plan_digest")},
                "failed":self.controller.joint.failed, "pending":self.controller.joint.pending is not None}),
            ("completed", lambda:self.completed), ("extra", lambda:self.extra)]
        if self.owner is not None:
            fields += [("owner_" + run, lambda run=run:self.owner.inspect(run)) for run in self.run_ids[:2]]
        remaining = 1_048_576 - 65536
        for name, read in [*fields, *self.readers[:4]]:
            try:
                raw = contract.canonical(read())
                if len(raw) > remaining:
                    result["omitted"][name] = dict(bytes=len(raw), sha256=sha(raw))
                else:
                    result["captured"][name] = json.loads(raw); remaining -= len(raw)
            except BaseException as error:
                result["errors"][name] = dict(type=type(error).__name__, error=str(error)[:512])
        if len(contract.canonical(result)) > 1_048_576:
            raise ValueError("failure framing bound")
        return result


def plan_path(controller):
    progress, tail, rows = (0, 0, 0, 0), False, []
    for slot in range(contract.NDU_HORIZON):
        label, after, tail = choose(controller.graph, controller.ids, controller._plan(), slot, progress, tail)
        rows.append(dict(slot=slot, action=label, before=list(progress), after=list(after), tail=tail))
        progress = after
    waits = [row["slot"] for row in rows if row["action"] == "wait"]
    initial = [row["slot"] for row in rows if row["action"].endswith(".initialize")]
    boundary = waits[0] if waits else max(initial)
    if any(row["action"].endswith(".initialize") for row in rows[boundary+1:]):
        raise ValueError("declared crash position must have no future initialization")
    return dict(rows=rows, crash_slot=boundary, rule="first_wait" if waits else "last_initialize",
                tail_selected=bool(waits))


def semantic_control(state):
    value = {k:v for k,v in state.items() if k not in ("plan_tsv", "setup_json", "slot_records", "cleanup_json")}
    value["plan_bytes"] = len(state["plan_tsv"].encode("ascii"))
    value["setup"] = {k:v for k,v in json.loads(state["setup_json"]).items() if k != "wall_seconds"}
    value["slots"] = []
    for text in state["slot_records"]:
        row = json.loads(text)
        row["physical_records"] = [{k:r[k] for k in PHYSICAL_KEYS} for r in row["physical_records"]]
        value["slots"].append(row)
    clean = None if state["cleanup_json"] is None else json.loads(state["cleanup_json"])
    if clean is not None:
        clean["physical_records"] = [{k:r[k] for k in PHYSICAL_KEYS} for r in clean["physical_records"]]
    value["cleanup"] = clean
    return value


def read_emissions(controller):
    result = []
    for row in controller.joint.owner.inspect(controller.joint.frontier.run_id)["operations"]:
        logical = row["ticket"]["cost"]["output_bytes"]
        if logical:
            kind = row["process_id"]
            emitted = controller.joint.committed_emission(kind, row["operation_id"])
            if emitted.numel() * emitted.element_size() != logical:
                raise ValueError("actual committed output bytes differ from reserved logical bytes")
            result.append(dict(operation_id=row["operation_id"], kind=kind, value=clone_tree(emitted)))
    return result


def run_to_end(controller, evidence):
    while controller.joint.control["slot"] < contract.NDU_HORIZON:
        if time.monotonic() >= evidence.deadline:
            raise TimeoutError("fixed complete qualification deadline")
        evidence.stage = "slot:" + str(controller.joint.control["slot"])
        controller.step()
    evidence.stage = "cleanup"
    controller.cleanup()
    evidence.stage = "close"
    controller.close()
    return dict(payloads={k:clone_tree(m.payload) for k,m in controller.joint.members.items()},
        controller=clone_tree(controller.joint.control), emissions=read_emissions(controller))


def physical_check(meter, progress, earlier=(0, 0, 0, 0)):
    spent = [a-b for a,b in zip(contract.spent(progress), contract.spent(earlier))]
    if totals(meter.rows) != dict(zip(contract.AXES[:3], spent[:3])):
        raise ValueError("independent actual hooks disagree with the admitted service prefix")
    return dict(zip(contract.AXES, spent))


def final_report(controller, meter, actual, earlier=(0, 0, 0, 0)):
    view = controller.observe()
    state = controller.joint.control
    progress = tuple(state["progress"])
    segment = physical_check(meter, progress, earlier)
    physical = dict(zip(contract.AXES, contract.spent(progress)))
    logical = sum(x["value"].numel() * x["value"].element_size() for x in actual["emissions"])
    if (state["phase"] != "TERMINAL" or state["slot"] != 36
            or not 0 < view["run"]["used_operations"] <= 79
            or len(view["operations"]) != view["run"]["used_operations"]
            or any(r["status"] != "stopped" or r["pending_operation"] is not None for r in view["processes"])
            or logical != physical["output_bytes"]):
        raise ValueError("complete actual final ledger or logical emissions differ")
    with controller.joint.owner._connect() as db:
        sizes = {r["process_id"]:len(r["payload"]) for r in
            db.execute("SELECT process_id,payload FROM snapshots WHERE run_id=?", (controller.joint.frontier.run_id,))}
    if set(sizes) != {"controller", *contract.KINDS} or not all(0 < x <= 4*1024**2 for x in sizes.values()):
        raise ValueError("actual five serialized snapshots exceed the original codec domain")
    return dict(owner=view, controller=semantic_control(state), meter=meter.rows,
        admission_observations=meter.admission_observations, physical_work=physical, observed_segment_work=segment,
        logical_output_bytes=logical, serialized_snapshot_bytes=sizes,
        storage=controller.joint.owner.storage_receipt(controller.joint.frontier.run_id),
        selected_modalities=[k for k,p in zip(contract.KINDS,progress) if p > 0],
        completed_modalities=[k for k,p,m in zip(contract.KINDS,progress,contract.MAX_PROGRESS) if p == m],
        model_state_digests={k:tree_digest(actual["payloads"][k]) for k in contract.KINDS},
        generation_interval=controller._plan()["policy"], generation_gap=controller._plan()["gap"],
        planning_work=controller._plan()["work"], full_setup_value_audit_performed=False)


def request_check(args, registry, pin):
    request = checked_json(args.request, 65536)
    if identity(args.request)["sha256"] != args.request_sha256:
        raise ValueError("immutable child request identity")
    expected = dict(schema="hepta.four-ndu-resume-request.v1", run_id="crash-resume",
        model_generation=registry.generation, resource_digest=registry.resource_digest,
        source_freeze_sha256=args.freeze_sha256, dependency_inputs_sha256=args.dependency_inputs_sha256,
        native_identity=asdict(pin), boundary_rule="first_wait_else_last_initialize")
    if (any(request.get(k) != v for k,v in expected.items())
            or request.get("parent_pid") == os.getpid()
            or set(request) != {*expected, "owner_path", "parent_pid", "plan_digest", "input_digest", "objective_digest"}):
        raise ValueError("fixed actual child request differs")
    path = Path(request["owner_path"])
    if path.is_symlink() or path.resolve().parent != Path(args.shared_output).resolve():
        raise ValueError("child owner path escapes the private run")
    return request
