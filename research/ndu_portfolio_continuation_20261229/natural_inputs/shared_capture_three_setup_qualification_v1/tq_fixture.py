"""Disposable exact-shape three-member fixtures; never represent actual decoder work."""
import hashlib
from pathlib import Path
from durable_state_v1.budget_types import Binding,Cost,action_set_digest
from joint_state_v1.joint_owner import JointOwner,CONTROL_ACTIONS
from shared_capture_three_setup_compute_v1.three_contract import (
    MEMBERS,FULL_LIMITS,MAX_RETAINED,CONTROL_PROFILE,POLICIES,catalog_identity)
from shared_capture_three_setup_compute_v1.identity import BindingScope,source_identity
from shared_capture_three_setup_compute_v1.typed_wire import TensorBytes,encode_tree,tree_identity
from shared_capture_three_setup_compute_v1.wire_contract import SHAPES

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


def control():
    return dict(schema="hepta.joint-controller-state.v1",phase="NEW",profile=CONTROL_PROFILE,
        objective_digest=sha("objective"),execution_generation=sha("model"),
        original_decoder_family=sha("decoder-family"),catalog_identity=catalog_identity(),
        source_generation=source_identity(),policy=POLICIES[0],planner_identity=sha("planner"),
        slot=0,value_json=None,value_digest=None,storage_proof_json=None,storage_proof_digest=None,
        member_digests=None,declared_charged_fee_ticks=0)

def fixture(directory,name,*,maximum=MAX_RETAINED,old_binding=False,old_wire=False,
            extra=None,unadmitted=False,restored=False,extra_decision=False):
    owner=JointOwner.create(Path(directory)/(name+".sqlite3"))
    actions={"controller":CONTROL_ACTIONS,"image":("initialize","readout","stop"),
             "video":("initialize","readout","advance","stop")}
    originals=tuple((k,Binding(sha("model"),sha("objective"),action_set_digest(actions[k]),
        sha(k+"-support"),sha(k+"-resource"))) for k in MEMBERS)
    scope=BindingScope(originals);bound=dict(originals) if old_binding else scope.bound()
    owner.create_run("run",Cost(*FULL_LIMITS),sha("objective"),maximum_operations=32,
                     maximum_retained_bytes=maximum)
    payloads={"controller":control(),"image":image_payload(),"video":video_payload()}
    if extra is not None:payloads[extra]["unexpected"]=None
    local={}
    for k in MEMBERS:
        value=payloads[k]
        if k=="controller" and extra==k:
            base=dict(value);base.pop("unexpected")
            raw=encode_tree(base)[0]
            from shared_capture_three_setup_compute_v1.typed_wire import _encode
            raw=_encode(value)[0]
        else:raw=encode_tree(value)[0]
        if old_wire and k=="image":raw=b"PK\x03\x04"+raw
        state_digest=sha("deliberately-invalid-controller") if k=="controller" and extra==k else tree_identity(value)
        local[k]=owner.register_state("run",k,bound[k],state_digest,raw,actions[k])
    if extra_decision:
        b=Binding(sha("model"),sha("objective"),action_set_digest(("plan","stop")),sha("support"),sha("resource"))
        owner.register_state("run","decision",b,sha("state"),b"disposable-fixture",("plan","stop"))
    if restored:
        saved=owner.restore_portfolio("run",[(k,bound[k]) for k in MEMBERS])
        local={k:r["frontier"] for k,r in zip(MEMBERS,saved)}
    tickets=() if unadmitted else owner.admit_batch("setup",[(local["controller"],"setup:controller","setup",Cost())])
    return owner,scope,local,tickets

def projection(owner):
    return dict(owner=owner.inspect("run"),storage=owner.storage_receipt("run"))
