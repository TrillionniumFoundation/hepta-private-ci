"""Atomic readback of the real owner. This module never admits or completes."""
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import stat
from durable_state_v1.budget_types import Cost, Frontier, Ticket
from joint_state_v1.joint_owner import JointOwner
from .retained_contract import (MEMBERS, AXES, FULL_LIMITS, MAX_RETAINED,
    MAX_OWNER_OPERATIONS, PROFILE, WIRE, Unsupported, canonical, digest, hex_digest)
from .storage_bindings import BindingScope, source_generation
from .typed_wire import decode_tree, tree_identity

OWNER_PINS = {
    "joint_state_v1.joint_owner": "1e329e0813a0fc386aa61137c19d32e666e6b4093fe31d393c3786317a86e35d",
    "durable_state_v1.durable_owner": "b37199036511b3d6975214ae8a8d62b40592ed051cdf6473e5e78201116c2220",
    "durable_state_v1.shared_budget": "1790bc3823c742271185bf0277940d4b0d97d0e95173771143d63ea35e24a9bb",
    "durable_state_v1.budget_types": "4a308ee94b3f395b576034cca064064761da908b0d647395ea62b7cb96ea94fc",
}

@dataclass(frozen=True)
class ProofScope:
    encoded: bytes
    def record(self):
        return json.loads(self.encoded)
    def identity(self):
        return hashlib.sha256(self.encoded).hexdigest()

def _owner_identity(owner):
    import sys
    if type(owner) is not JointOwner:
        raise Unsupported("actual original nominal JointOwner")
    for name, expected in OWNER_PINS.items():
        module = sys.modules.get(name)
        if module is None or hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest() != expected:
            raise Unsupported("exact actual owner source")
    path = Path(owner.path)
    info = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise Unsupported("one regular trusted owner file")
    if any(type(v) is not int or not 0 <= v < (1 << 64) for v in (info.st_dev, info.st_ino)):
        raise Unsupported("bounded local filesystem identity")
    return {"path_sha256": hashlib.sha256(os.fsencode(str(path))).hexdigest(),
            "device": info.st_dev, "inode": info.st_ino}

def _initial_payload(kind, value):
    if type(value) is not dict:
        raise Unsupported("actual initial member payload")
    controller = {"schema", "phase", "profile", "objective_digest", "execution_generation",
                  "original_decoder_family", "catalog_identity", "source_generation"}
    decision = {"schema", "phase", "adapter_digest", "action_index", "value_json", "value_digest"}
    image = {"schema", "kind", "adapter_digest", "phase", "action_index",
             "branch", "plan_digest", "inner", "history"}
    video = {"schema", "kind", "adapter_digest", "phase", "action_index", "state", "pending", "history"}
    schemas = {"controller": ("hepta.joint-controller-state.v1",),
               "decision": ("hepta.paid-copy-decision-state.v1", "hepta.paid-pruned-copy-decision-state.v1"),
               "image": ("hepta.copy-choice-state.v1",), "video": ("hepta.video-patch-forward-state.v1",)}
    if kind not in schemas or value.get("schema") not in schemas[kind]:
        raise Unsupported("the actual member schema cannot be exchanged")
    required = {"controller": controller, "decision": decision, "image": image, "video": video}[kind]
    if kind == "decision" and value["schema"] == schemas["decision"][1]:
        required = required | {"storage_proof_json"}
    if set(value) != required:
        raise Unsupported("complete fixed initial fields; no extra metadata")
    if kind == "controller":
        if value["phase"] != "READY" or value["profile"] != "hepta.copy-catalog-real.v1":
            raise Unsupported("one decision after setup and before generation")
        for key in controller - {"schema", "phase", "profile"}:
            hex_digest(value[key], "initial controller " + key)
        return
    hex_digest(value["adapter_digest"], "initial adapter identity")
    if type(value["action_index"]) is not int or value["action_index"] != 0 or value["phase"] != "NEW":
        raise Unsupported("exact unused initial action index and phase")
    if kind == "decision":
        if any(value[k] is not None for k in required & {"value_json", "value_digest", "storage_proof_json"}):
            raise Unsupported("decision has no previous value or proof")
    elif kind == "image":
        if (value["kind"] != "image" or any(value[k] is not None for k in ("branch", "plan_digest", "inner"))
                or type(value["history"]) is not list or value["history"] != []):
            raise Unsupported("exact image initial state")
    elif (value["kind"] != "video" or value["state"] is not None or value["pending"] is not None
            or type(value["history"]) is not list or value["history"] != []):
        raise Unsupported("exact video initial state")

def _rows(db, table, run_id, maximum):
    rows = [dict(row) for row in db.execute("SELECT * FROM " + table + " WHERE run_id=?", (run_id,))]
    if len(rows) > maximum:
        raise Unsupported("bounded actual " + table)
    return rows

def capture_pending(owner, run_id, batch_id, tickets, binding_scope, local_frontiers):
    if type(binding_scope) is not BindingScope:
        raise Unsupported("explicit new binding scope")
    tickets = tuple(tickets)
    if (len(tickets) != 2 or any(type(t) is not Ticket for t in tickets)
            or [(t.frontier.process_id, t.action) for t in tickets] != [
                ("controller", "dispatch"), ("decision", "plan")]
            or any(t.cost != Cost() or t.frontier.run_id != run_id for t in tickets)):
        raise Unsupported("the actual two-ticket paid planning batch")
    if (type(local_frontiers) is not dict or set(local_frontiers) != set(MEMBERS)
            or any(type(f) is not Frontier or f.run_id != run_id or f.process_id != key
                   for key, f in local_frontiers.items())):
        raise Unsupported("all four exact local predecessor frontiers")
    generation = source_generation()
    before = _owner_identity(owner)
    bound = binding_scope.bound()
    expected = {t.frontier.process_id: t for t in tickets}
    with owner._connect() as db:
        db.execute("BEGIN")
        owner._pending_batch(db, batch_id, tickets)
        run = dict(owner._run(db, run_id))
        limits = db.execute("SELECT * FROM durable_limits WHERE run_id=?", (run_id,)).fetchone()
        coordinator = owner._coordinator(db, run_id)
        if (limits is None or coordinator != "controller" or limits["maximum_bytes"] != MAX_RETAINED
                or run["maximum_operations"] != MAX_OWNER_OPERATIONS or run["used_operations"] != 3
                or tuple(json.loads(run["initial"])[a] for a in AXES) != FULL_LIMITS
                or tuple(json.loads(run["remaining"])[a] for a in AXES) != FULL_LIMITS
                or run["objective"] != bound["controller"].objective_digest):
            raise Unsupported("frozen full-capacity first-decision profile only")
        processes = _rows(db, "processes", run_id, 4)
        if {p["process_id"] for p in processes} != set(MEMBERS):
            raise Unsupported("complete four-member portfolio")
        operations = _rows(db, "operations", run_id, 3)
        if len(operations) != 3:
            raise Unsupported("one setup plus two pending operations")
        completed = [r for r in operations if r["outcome"] != "pending"]
        if (len(completed) != 1 or completed[0]["process_id"] != "controller"
                or completed[0]["outcome"] != "succeeded"
                or json.loads(completed[0]["ticket"])["action"] != "setup"):
            raise Unsupported("no unaccounted earlier model or failed operations")
        pending_batches = [dict(r) for r in db.execute(
            "SELECT batch_id,tickets FROM joint_batches WHERE run_id=? AND outcome='pending'", (run_id,))]
        if len(pending_batches) != 1 or pending_batches[0]["batch_id"] != batch_id:
            raise Unsupported("one whole pending batch")
        snapshots = [dict(r) for r in db.execute(
            "SELECT process_id,revision,state_digest,payload_digest,length(payload) AS bytes "
            "FROM snapshots WHERE run_id=? ORDER BY process_id", (run_id,))]
        outputs = [dict(r) for r in db.execute(
            "SELECT operation_id,process_id,emission_digest,acknowledged,length(emission) AS bytes "
            "FROM outbox WHERE run_id=? ORDER BY operation_id", (run_id,))]
        if ({r["process_id"] for r in snapshots} != set(MEMBERS) or len(snapshots) != 4
                or len(outputs) != 1 or outputs[0]["operation_id"] != completed[0]["operation_id"]):
            raise Unsupported("complete initial snapshots and existing setup outbox")
        if any(type(r["bytes"]) is not int or not 0 < r["bytes"] <= MAX_RETAINED for r in snapshots):
            raise Unsupported("snapshot length before loading bytes")
        snapshot_bytes = sum(r["bytes"] for r in snapshots)
        output_bytes = sum(r["bytes"] or 0 for r in outputs)
        if (any(type(r["bytes"]) is not int or not 0 < r["bytes"] <= MAX_RETAINED for r in snapshots)
                or snapshot_bytes + output_bytes != limits["retained_bytes"]
                or not 0 <= limits["retained_bytes"] <= MAX_RETAINED):
            raise Unsupported("actual retained ledger must equal all bytes")
        actual_states = {}
        for process in processes:
            key = process["process_id"]
            old, pending = local_frontiers[key], expected.get(key)
            frontier = pending.frontier if pending is not None else old
            status = "pending" if pending is not None else "active"
            if (process["epoch"], process["revision"], process["state_digest"], process["status"],
                json.loads(process["binding"])) != (
                    frontier.epoch, frontier.revision, frontier.state_digest, status, asdict(bound[key])):
                raise Unsupported("complete current binding/epoch/revision/status anchor")
            if pending is not None and (pending.frontier.epoch != old.epoch
                    or pending.frontier.revision != old.revision + 1
                    or pending.frontier.state_digest != old.state_digest):
                raise Unsupported("actual pending predecessor")
            snap = next(r for r in snapshots if r["process_id"] == key)
            if (snap["revision"], snap["state_digest"]) != (old.revision, old.state_digest):
                raise Unsupported("the same committed predecessor snapshot")
            raw = db.execute("SELECT payload FROM snapshots WHERE run_id=? AND process_id=?",
                             (run_id, key)).fetchone()[0]
            if hashlib.sha256(raw).hexdigest() != snap["payload_digest"]:
                raise Unsupported("actual snapshot bytes identity")
            value = decode_tree(raw)
            if tree_identity(value) != old.state_digest:
                raise Unsupported("actual decoded state matches original tree_digest")
            _initial_payload(key, value)
            actual_states[key] = {"phase": value["phase"], "action_index": value.get("action_index"),
                                 "wire_bytes": len(raw), "state_digest": old.state_digest}
        for row in outputs:
            if (row["process_id"] != "controller" or row["emission_digest"] != hashlib.sha256(b"").hexdigest()
                    or row["bytes"] not in (None, 0)):
                raise Unsupported("the existing setup outbox is read and must be empty by owner contract")
            raw = db.execute("SELECT emission FROM outbox WHERE run_id=? AND operation_id=?",
                             (run_id, row["operation_id"])).fetchone()[0]
            if row["acknowledged"] not in (0, 1):
                raise Unsupported("outbox acknowledgement status")
            if row["acknowledged"]:
                if raw is not None:
                    raise Unsupported("acknowledged output bytes still retained")
            elif type(raw) is not bytes or hashlib.sha256(raw).hexdigest() != row["emission_digest"]:
                raise Unsupported("actual unacknowledged output identity")
        db.execute("COMMIT")
    after = _owner_identity(owner)
    if after != before or source_generation() != generation:
        raise Unsupported("owner file replaced during snapshot")
    record = {"schema": "hepta.copy15-retained-scope.v1", "authority": "DENY_ALL",
        "scope": "storage-only; exact first planning pending batch",
        "observation_kind": "owner-and-wire-only", "profile": PROFILE, "wire": WIRE,
        "source_generation": source_generation(), "owner_file": before, "run_id": run_id,
        "objective_digest": run["objective"], "binding_scope": binding_scope.as_record(),
        "local_frontiers": {key: asdict(local_frontiers[key]) for key in MEMBERS},
        "batch_id": batch_id, "tickets": [asdict(t) for t in tickets],
        "member_states": actual_states, "snapshots": snapshots, "outbox": outputs,
        "current_retained_bytes": limits["retained_bytes"], "maximum_retained_bytes": MAX_RETAINED,
        "remaining": json.loads(run["remaining"]), "used_operations_post_admit": 3,
        "maximum_operations": MAX_OWNER_OPERATIONS,
        "physical_database_size_is_not_retained_payload_bytes": True}
    return ProofScope(canonical(record))

def assert_current(scope, owner, run_id, batch_id, tickets, binding_scope, local_frontiers):
    if type(scope) is not ProofScope:
        raise Unsupported("scopes are recomputed; no Boolean proof parameter")
    current = capture_pending(owner, run_id, batch_id, tickets, binding_scope, local_frontiers)
    if current.encoded != scope.encoded:
        raise Unsupported("stale full scope, including epoch even if revision is unchanged")
    return current

def capture_joint(joint):
    """Actual bridge entry: verify local payloads before reading its real owner."""
    from .storage_joint_bridge import JointForward
    from state_codec import tree_digest
    from .producer_guard import observe_producers, validate_controller
    if type(joint) is not JointForward or joint.failed or joint.pending is None:
        raise Unsupported("one live new-profile bridge with actual pending admission")
    JointForward.check_storage_binding(joint.storage_binding, joint.binding,
        {key: member.binding for key, member in joint.members.items()})
    validate_controller(joint.control)
    producers = observe_producers(joint)
    local = {"controller": (joint.frontier, joint.control)}
    for key, member in joint.members.items():
        member.adapter.validate(member.payload)
        local[key] = (member.frontier, member.payload)
    for frontier, payload in local.values():
        if tree_digest(payload) != frontier.state_digest:
            raise Unsupported("actual local payload and its predecessor digest")
    batch_id, tickets = joint.pending
    observed = capture_pending(joint.owner, joint.frontier.run_id, batch_id, tickets,
        joint.storage_binding, {key: pair[0] for key, pair in local.items()}).record()
    if canonical(observe_producers(joint)) != canonical(producers):
        raise Unsupported("producer metadata changed during actual scope readback")
    observed["observation_kind"] = "owner-and-frozen-actual-producers"
    observed["producers"] = producers
    return ProofScope(canonical(observed))

def assert_current_joint(scope, joint):
    if type(scope) is not ProofScope:
        raise Unsupported("real recomputed producer and owner scope required")
    current = capture_joint(joint)
    if current.encoded != scope.encoded:
        raise Unsupported("producer or complete owner observation changed")
    return current
