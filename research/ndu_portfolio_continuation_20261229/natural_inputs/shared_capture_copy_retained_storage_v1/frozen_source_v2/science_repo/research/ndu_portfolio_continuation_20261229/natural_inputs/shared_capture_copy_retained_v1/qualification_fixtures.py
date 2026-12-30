"""Literal schema fixtures only: no decoder, training, scalar solver, or native call."""
from dataclasses import replace
import hashlib
from pathlib import Path
from durable_state_v1.budget_types import Binding, Cost, action_set_digest
from joint_state_v1.joint_owner import JointOwner, Completion, CONTROL_ACTIONS
from .retained_contract import SHAPES, FULL_LIMITS, MEMBERS, MAX_RETAINED
from .typed_wire import TensorBytes, encode_tree, tree_identity
from .storage_bindings import BindingScope

def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()

def tensor(shape, pattern=b"\x00\x00\x00\x3f"):
    count = 1
    for size in shape:
        count *= size
    return TensorBytes(shape, pattern * count)

def image_payload(mode="absent", index=0, stopped=False):
    row = dict(schema="hepta.copy-choice-state.v1", kind="image",
        adapter_digest=sha("image"), phase="NEW", action_index=0, branch=None,
        plan_digest=None, inner=None, history=[])
    if not index:
        if stopped:
            row.update(phase="TERMINAL", action_index=1, branch="absent", plan_digest=sha("plan"))
        return row
    history = [tensor(SHAPES["image"])] if mode == "copy" or index == 2 else []
    if mode == "copy":
        inner = dict(schema="hepta.known-past-image-copy-state.v1", kind="image",
            adapter_digest=sha("copy-inner"), phase="TERMINAL", action_index=1, history=history)
    else:
        inner = dict(schema="hepta.real-forward-state.v1", kind="image",
            adapter_digest=sha("learned-inner"), phase="TERMINAL" if index == 2 else "READOUT_READY",
            action_index=index, states=[(tensor(SHAPES["image_fast"]), tensor(SHAPES["image_fast"]))
                                       for _ in range(2)], logits=None, pending=None,
            history=history, rng_state=None)
    row.update(phase=inner["phase"], action_index=index, branch=mode,
               plan_digest=sha("plan"), inner=inner, history=history)
    return row

def video_payload(index=0, stopped=False):
    history = [tensor(SHAPES["video"]) for _ in range(index // 2)]
    state = None if index == 0 else {
        "neural": [(tensor(SHAPES["video_fast"]), tensor(SHAPES["video_fast"])) for _ in range(2)],
        "last": tensor(SHAPES["video"])}
    pending = tensor(SHAPES["video"]) if index and index % 2 == 0 and index < 8 and not stopped else None
    phase = ("TERMINAL" if stopped or index == 8 else "NEW" if not index else
             "READOUT_READY" if index % 2 else "ADVANCE_READY")
    return dict(schema="hepta.video-patch-forward-state.v1", kind="video", adapter_digest=sha("video"),
        phase=phase, action_index=index + int(stopped and index < 8), state=state,
        pending=pending, history=history)

def control(phase="NEW"):
    return dict(schema="hepta.joint-controller-state.v1", phase=phase,
                profile="hepta.copy-catalog-real.v1", objective_digest=sha("objective"),
                execution_generation=sha("execution"), original_decoder_family=sha("decoder-family"),
                catalog_identity=sha("catalog"), source_generation=sha("controller-source"))

def decision():
    return dict(schema="hepta.paid-pruned-copy-decision-state.v1", phase="NEW",
                adapter_digest=sha("decision"), action_index=0, value_json=None,
                value_digest=None, storage_proof_json=None)

def fixture(directory, name, acknowledged=False, restored=False, maximum=MAX_RETAINED,
            old_binding=False, old_wire=False, extra_member=None):
    owner = JointOwner.create(Path(directory) / (name + ".sqlite3"))
    actions = {"controller": CONTROL_ACTIONS, "decision": ("plan", "stop"),
               "image": ("initialize", "readout", "stop"),
               "video": ("initialize", "readout", "advance", "stop")}
    originals = tuple((kind, Binding(sha(kind + "-model"), sha("objective"),
        action_set_digest(actions[kind]), sha(kind + "-support"), sha(kind + "-resource"))) for kind in MEMBERS)
    binding_scope = BindingScope(originals)
    bindings = dict(originals) if old_binding else binding_scope.bound()
    owner.create_run("run", Cost(*FULL_LIMITS), sha("objective"), maximum_operations=32,
                     maximum_retained_bytes=maximum)
    payloads = {"controller": control(), "decision": decision(),
                "image": image_payload(), "video": video_payload()}
    if extra_member is not None:
        payloads[extra_member]["unexpected"] = None
    local = {}
    for kind in MEMBERS:
        raw = encode_tree(payloads[kind])[0]
        if old_wire and kind == "image":
            raw = bytes((80, 75, 3, 4)) + raw
        local[kind] = owner.register_state("run", kind, bindings[kind], tree_identity(payloads[kind]),
                                          raw, actions[kind])
    ticket = owner.admit_batch("setup", [(local["controller"], "setup:controller", "setup", Cost())])[0]
    payloads["controller"] = control("READY")
    if extra_member == "controller":
        payloads["controller"]["unexpected"] = None
    local["controller"] = owner.complete_batch("setup", [Completion(ticket,
        tree_identity(payloads["controller"]), encode_tree(payloads["controller"])[0])])[0]
    if acknowledged:
        owner.acknowledge("run", "setup:controller", bindings["controller"], hashlib.sha256(b"").hexdigest())
    if restored:
        rows = owner.restore_portfolio("run", [(k, bindings[k]) for k in MEMBERS])
        local = {k: row["frontier"] for k, row in zip(MEMBERS, rows)}
    tickets = owner.admit_batch("plan", [
        (local["controller"], "plan:controller", "dispatch", Cost()),
        (local["decision"], "plan:decision", "plan", Cost())])
    return owner, binding_scope, local, tickets

def projection(owner):
    return {"owner": owner.inspect("run"), "storage": owner.storage_receipt("run")}
