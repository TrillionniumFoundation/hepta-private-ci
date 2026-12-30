"""Bounded evidence and actual neural admission hooks for two source-related views."""
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import time

import torch

from durable_real_forward_v1.durable_bridge import decode, encode
from qualification_helpers import private_torch_save
from state_codec import clone_tree, tree_digest
from video_forward_owner_v1.forward_meter import ForwardMeter

from . import capture_contract as contract
from .shared_capture_registry import SharedCaptureRegistry
from .functional_capture import SharedCaptureJoint, objective

CRASH_CODE = 76
CRASH_ROUND = 2
RAW_FILES = tuple(contract.RAW_FILES.values())
WEIGHT_FILES = ("INPUT_MANIFEST.json",) + tuple(
    name for name in contract.PREPARED_FILES if name not in RAW_FILES)
FULL = dict(zip(contract.AXES[:3], contract.FULL_PHYSICAL_COST[:3]))
PREFIX = dict(zip(contract.AXES[:3], contract.CRASH_PREFIX_COST[:3]))
SUFFIX = dict(zip(contract.AXES[:3], contract.RESUME_SUFFIX_COST[:3]))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("bounded public qualification JSON")
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    return dict(bytes=len(raw), sha256=sha(raw))


def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=sha(raw))


def totals(rows):
    return {axis: sum(row[axis] for row in rows.values()) for axis in FULL}


def models(registry):
    return dict(registry.models)


class AdmissionMeter(ForwardMeter):
    """Observe the complete pending batch independently at each real neural root."""
    def __init__(self, registry, controller):
        super().__init__(models(registry))
        self.admission_observations = []
        joint = controller.joint
        for kind, model in models(registry).items():
            def check(module, args, kind=kind):
                index = joint.control["round"]
                names = [name.split(".")[0] for name in contract.functional_actions(index)]
                batch_id = "capture-round-" + str(index).zfill(2)
                view = joint.owner.inspect(joint.frontier.run_id)
                rows = {row["process_id"]: row for row in view["processes"]}
                batch = joint.owner.inspect_batch(joint.frontier.run_id, batch_id)
                members = ["controller", *names]
                if (kind not in names or set(rows) != {"controller", *contract.KINDS}
                        or batch["outcome"] != "pending"
                        or [t["frontier"]["process_id"] for t in batch["tickets"]] != members
                        or any(rows[k]["status"] != "pending" or rows[k]["pending_operation"] != batch_id + ":" + k for k in members)
                        or len({rows[k]["epoch"] for k in rows}) != 1):
                    raise ValueError("real neural entry lacks the complete shared pending batch")
                following = contract.functional_progress(index + 1)
                if (view["run"]["used_operations"] != 2 + index + sum(following)
                        or view["run"]["remaining"] != dict(zip(contract.AXES,
                            contract.remaining(following, contract.FULL_PHYSICAL_COST)))):
                    raise ValueError("the whole batch was not reserved before numerical execution")
                self.admission_observations.append(dict(kind=kind, batch_id=batch_id,
                    members=members, ticket_count=len(members), used_operations=view["run"]["used_operations"],
                    remaining=view["run"]["remaining"], epoch=rows[kind]["epoch"], revision=rows[kind]["revision"]))
            roots = (model,) if kind == "text" else (model.stem, model.head if kind == "video" else model.decoder)
            for module in roots:
                self.handles.append(module.register_forward_pre_hook(check))


class Evidence:
    """Bounded exception context. A hard kill cannot recover unrecorded work."""
    def __init__(self, mode):
        self.mode = mode
        self.owner = self.registry = self.controller = self.meter = None
        self.stage = "entry"
        self.run_ids = []
        self.completed = []
        self.extra = {}
        self.readers = []
        self.deadline = None

    def capture(self):
        cap = 1_048_576
        result = dict(schema="hepta.shared-capture-bounded-failure-evidence.v1", mode=self.mode,
            pid=os.getpid(), stage=self.stage, byte_cap=cap, captured={}, omitted={}, errors={},
            native_invocations=0, hard_kill_physical_cost_recovery_claim=False)
        fields = [("meter", lambda: None if self.meter is None else self.meter.rows),
            ("admission_observations", lambda: getattr(self.meter, "admission_observations", None)),
            ("raw_attempts", lambda: None if self.registry is None else self.registry.raw_attempts),
            ("raw_returns", lambda: None if self.registry is None else self.registry.raw_returns),
            ("joint_history", lambda: None if self.controller is None else self.controller.joint.history),
            ("controller", lambda: None if self.controller is None else dict(
                phase=self.controller.joint.control.get("phase"), round=self.controller.joint.control.get("round"),
                progress=self.controller.joint.control.get("progress"), failed=self.controller.joint.failed,
                pending=self.controller.joint.pending is not None)), ("completed", lambda: self.completed),
            ("additional_context", lambda: self.extra)]
        if self.owner is not None:
            fields += [("owner_" + run, lambda run=run: self.owner.inspect(run)) for run in self.run_ids[:2]]
        fields += self.readers[:4]
        remaining = cap - 65_536
        for name, read in fields:
            try:
                raw = contract.canonical(read())
                if len(raw) > remaining:
                    result["omitted"][name] = dict(bytes=len(raw), sha256=sha(raw))
                else:
                    result["captured"][name] = json.loads(raw)
                    remaining -= len(raw)
            except BaseException as error:
                result["errors"][name] = dict(type=type(error).__name__, error=str(error)[:512])
        if len(contract.canonical(result)) > cap:
            raise ValueError("failure framing exceeded its bound")
        return result


def snapshot_payloads(owner, run_id):
    """Evidence only. Actual recovery must use the unchanged owner restore API."""
    with owner._connect() as db:
        return {row["process_id"]: decode(row["payload"]) for row in
                db.execute("SELECT process_id,payload FROM snapshots WHERE run_id=?", (run_id,))}


def semantic_control(state):
    keys = ("process_id", "operation_id", "action", "quoted_cost", "observed_cost",
            "outcome", "state_digest", "emission_digest")
    rows = []
    for encoded in state["round_records"]:
        original = json.loads(encoded)
        rows.append(dict(round=original["round"], actions=original["actions"],
            progress_before=original["progress_before"], progress_after=original["progress_after"],
            physical_records=[{key: row[key] for key in keys} for row in original["physical_records"]]))
    return {**{key: state[key] for key in state if key != "round_records"}, "round_records": rows}


def accounting(view):
    return dict(initial=view["run"]["initial"], remaining=view["run"]["remaining"],
        used_operations=view["run"]["used_operations"], operations=[dict(
            operation_id=row["operation_id"], process_id=row["process_id"],
            action=row["ticket"]["action"], cost=row["ticket"]["cost"], outcome=row["outcome"],
            model_state_digest=None if row["process_id"] == "controller" else row["result_digest"])
            for row in view["operations"]])


def same_tree(left, right):
    if isinstance(left, torch.Tensor) or isinstance(right, torch.Tensor):
        return (isinstance(left, torch.Tensor) and isinstance(right, torch.Tensor)
                and left.dtype == right.dtype and left.shape == right.shape and torch.equal(left, right))
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return set(left) == set(right) and all(same_tree(left[k], right[k]) for k in left)
    if isinstance(left, (list, tuple)):
        return len(left) == len(right) and all(same_tree(a, b) for a, b in zip(left, right))
    return left == right


def tensor_error(left, right):
    if isinstance(left, torch.Tensor) and isinstance(right, torch.Tensor):
        if left.dtype != right.dtype or left.shape != right.shape:
            raise ValueError("direct-reference tensor shape or dtype mismatch")
        return float((left.double() - right.double()).abs().max()) if left.numel() else 0.0
    if isinstance(left, dict) and isinstance(right, dict) and set(left) == set(right):
        return max((tensor_error(left[k], right[k]) for k in left), default=0.0)
    if type(left) is type(right) and isinstance(left, (list, tuple)) and len(left) == len(right):
        return max((tensor_error(a, b) for a, b in zip(left, right)), default=0.0)
    if type(left) is type(right) and left == right:
        return 0.0
    raise ValueError("direct-reference tree mismatch")


def run_to_end(controller, evidence, save_initial=False):
    initial, prefix, emissions = {}, {}, []
    while controller.joint.control["round"] < contract.FUNCTIONAL_ROUNDS:
        if evidence.deadline is not None and time.monotonic() >= evidence.deadline:
            raise TimeoutError("complete shared-capture qualification deadline reached")
        index = controller.joint.control["round"]
        evidence.stage = "round:" + str(index)
        result = controller.dispatch_round()
        emissions.append(dict(round=index, values=clone_tree(result.emissions)))
        if index == 0 and save_initial:
            initial = {k: clone_tree(m.payload) for k, m in controller.joint.members.items()}
        if index + 1 == CRASH_ROUND and save_initial:
            prefix = {k: clone_tree(m.payload) for k, m in controller.joint.members.items()}
    evidence.stage = "close"
    controller.close()
    return dict(initial=initial, prefix=prefix, emissions=emissions,
        payloads={k: clone_tree(m.payload) for k, m in controller.joint.members.items()},
        controller=clone_tree(controller.joint.control))


def final_view(controller):
    view = controller.observe()
    if (view["run"]["used_operations"] != 20 or any(view["run"]["remaining"].values())
            or len(view["operations"]) != 20 or len(view["processes"]) != 3
            or any(p["status"] != "stopped" or p["pending_operation"] is not None for p in view["processes"])
            or len([e for e in view["events"] if e["kind"] == "admit_batch"]) != 10):
        raise ValueError("complete two-view functional accounting")
    return view


def request_check(args, registry):
    raw = Path(args.request).read_bytes()
    if not 0 < len(raw) <= 65536 or sha(raw) != args.request_sha256:
        raise ValueError("bounded exact child request required")
    request = json.loads(raw)
    keys = {"schema", "owner_path", "run_id", "parent_pid", "model_generation", "objective_digest",
            "resource_digest", "source_freeze_sha256", "input_manifest_sha256", "input_digests",
            "context_digest", "crash_round", "native_invocations"}
    if (set(request) != keys or request["schema"] != "hepta.shared-capture-resume-request.v1"
            or request["run_id"] != "crash-resume" or request["parent_pid"] == os.getpid()
            or request["model_generation"] != registry.generation
            or request["objective_digest"] != contract.digest(objective(registry))
            or request["resource_digest"] != registry.resource_digest
            or request["source_freeze_sha256"] != args.freeze_sha256
            or request["input_manifest_sha256"] != args.input_manifest_sha256
            or request["input_digests"] != registry.manifest["input_tensor_digests"]
            or request["context_digest"] != registry.context["context_digest"]
            or request["crash_round"] != CRASH_ROUND or request["native_invocations"] != 0):
        raise ValueError("immutable three-member child request differs")
    path = Path(request["owner_path"])
    if path.is_symlink() or path.resolve().parent != Path(args.shared_output).resolve():
        raise ValueError("child owner must stay within the fixed private run directory")
    return request


def logical_emission_bytes(rows):
    total = 0
    for row in rows:
        for value in row["values"].values():
            if value is not None:
                if not isinstance(value, torch.Tensor):
                    raise ValueError("committed public emission must be a real Tensor or None")
                total += value.numel() * value.element_size()
    return total
