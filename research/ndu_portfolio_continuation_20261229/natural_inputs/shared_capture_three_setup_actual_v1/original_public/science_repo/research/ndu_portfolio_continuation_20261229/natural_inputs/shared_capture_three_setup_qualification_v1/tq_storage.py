"""New wire and real SQLite scope checks, distinct from original four-member qualification."""
from dataclasses import replace
import hashlib,json
from pathlib import Path
from durable_state_v1.budget_types import Cost
from shared_capture_three_setup_compute_v1.three_contract import Unsupported,all_plans,canonical,digest
from shared_capture_three_setup_compute_v1.setup_scope import capture_pending,SetupScope
from shared_capture_three_setup_compute_v1.retained_bounds import table,compact
from shared_capture_three_setup_compute_v1.typed_wire import (
    TensorBytes,encode_tree,decode_tree,tree_identity,MAGIC,_encode,_check)
from shared_capture_three_setup_compute_v1.wire_contract import envelope,SHAPES,stage_envelopes
from shared_capture_copy_catalog_v1.copy_catalog import all_plans as original_plans
from .tq_fixture import fixture,projection,control,image_payload,video_payload,tensor
from .tq_io import write,deep

def capture(f):
    return capture_pending(f[0],"run","setup",f[3],f[1],f[2])

def current(old,f,**changed):
    if type(old) is not SetupScope:raise Unsupported("exact new three-member observation")
    now=capture_pending(changed.get("owner",f[0]),"run",changed.get("batch","setup"),
        changed.get("tickets",f[3]),changed.get("bindings",f[1]),changed.get("local",f[2]))
    if now.encoded!=old.encoded:raise Unsupported("complete actual readback differs")
    return now

def run_owner(evidence,directory):
    directory=Path(directory);directory.mkdir(mode=0o700)
    fixtures={}
    for label,options in (("fresh",{}),("fenced",{"restored":True})):
        f=fixture(directory,label,**options);fixtures[label]=f
        before=projection(f[0]);scope=capture(f);t=table(scope);proof=compact(scope,t);after=projection(f[0])
        evidence.check("three-owner:"+label,before==after and len(t["plans"])==15
            and sum(len(p["stages"]) for p in t["plans"])==180 and t["all_prefixes_bound"]==301584
            and len(proof.encode())<=16384
            and (label!="fenced" or all(x.epoch==1 for x in f[2].values())),
            dict(scope=scope.record(),table=t,proof_identity=digest(json.loads(proof)),
                 proof_bytes=len(proof.encode()),before=before,after=after))
    f=fixtures["fresh"];scope=capture(f);owner=f[0]
    cases=[
        ("boolean-scope",lambda:current(True,f),owner),
        ("wrong-batch",lambda:current(scope,f,batch="other"),owner),
        ("missing-ticket",lambda:current(scope,f,tickets=()),owner),
        ("extra-ticket",lambda:current(scope,f,tickets=f[3]*2),owner),
        ("changed-ticket-cost",lambda:current(scope,f,tickets=(replace(f[3][0],cost=Cost(events=1)),)),owner),
        ("changed-ticket-action",lambda:current(scope,f,tickets=(replace(f[3][0],action="wait"),)),owner),
        ("stale-revision",lambda:current(scope,f,local=dict(f[2],image=replace(f[2]["image"],revision=1))),owner),
        ("stale-epoch-same-revision",lambda:current(scope,f,local=dict(f[2],image=replace(f[2]["image"],epoch=1))),owner),
        ("wrong-state-digest",lambda:current(scope,f,local=dict(f[2],image=replace(f[2]["image"],state_digest="f"*64))),owner),
        ("forged-source",lambda:current(SetupScope(canonical(dict(scope.record(),source_generation="f"*64))),f),owner),
    ]
    options=(("old-binding",dict(old_binding=True)),("lower-retained",dict(maximum=4194303)),
        ("old-wire",dict(old_wire=True)),("extra-decision",dict(extra_decision=True)),
        ("extra-image-field",dict(extra="image")),("extra-video-field",dict(extra="video")),
        ("extra-controller-field",dict(extra="controller")))
    for name,kwargs in options:
        bad=fixture(directory,name,**kwargs);cases.append((name,lambda bad=bad:capture(bad),bad[0]))
    other=fixture(directory,"other-owner")
    cases.append(("different-real-owner",lambda:current(scope,other),other[0]))
    failed=fixture(directory,"failed");failed_scope=capture(failed);failed[0].fail_batch("setup",failed[3])
    cases.append(("failed-batch",lambda:current(failed_scope,failed),failed[0]))
    corrupt=fixture(directory,"ledger-corruption")
    with corrupt[0]._transaction() as db:
        db.execute("UPDATE durable_limits SET retained_bytes=retained_bytes+1 WHERE run_id='run'")
    cases.append(("retained-ledger-mismatch",lambda:capture(corrupt),corrupt[0]))
    if len(cases)!=20:raise AssertionError("fixed twenty actual owner rejections")
    for name,action,own in cases:
        evidence.reject("three-owner-reject:"+name,action,(ValueError,),lambda own=own:own.inspect("run"))
    return scope,table(scope)

def run_envelopes(evidence,scope,t):
    new=all_plans();old=original_plans()
    same=[]
    for a,b in zip(new,old):
        aa=deep(a);aa["cleanup_owner_operations"]+=1;aa["steps"][-1]["fee_rate_ticks"]+=100000
        same.append(aa==b)
    evidence.check("old15-to-new15-exact-economic-map",len(new)==15 and all(same),
        dict(all_actions_physical_progress_preserved=True,cleanup_difference=-1,last_slot_fee_difference=-100000))
    current_bytes=scope.record()["current_retained_bytes"]
    old_sizes={r["process_id"]:r["bytes"] for r in scope.record()["snapshots"]}
    controller_upper=envelope("controller").serialized_bytes
    rows=[]
    for plan,majorant in zip(new,t["plans"]):
        for stage in majorant["stages"]:
            name=stage["stage"]
            if name=="pending-setup":actual=current_bytes
            elif name=="committed-setup":actual=controller_upper+old_sizes["image"]+old_sizes["video"]
            else:
                step=next(x for x in stage_envelopes(plan["image_mode"],plan["video"]) if x["stage"]==name)
                stopped=name in ("cleanup","close")
                image=image_payload(plan["image_mode"],step["image_index"],stopped and plan["image_mode"]=="absent")
                video=video_payload(step["video_index"],stopped and plan["video"]<4)
                raws=[encode_tree(x)[0] for x in (image,video)]
                if any(tree_identity(decode_tree(r))!=tree_identity(x) for r,x in zip(raws,(image,video))):
                    raise AssertionError("new wire exact TensorBytes and tree structure")
                output=step["image_outputs"]*len(encode_tree(tensor(SHAPES["image"]))[0])
                output+=step["video_outputs"]*len(encode_tree(tensor(SHAPES["video"]))[0])
                actual=controller_upper+sum(len(r) for r in raws)+output
            rows.append(dict(key=plan["key"],stage=name,serialized_upper_used=actual,
                proved_upper=stage["retained_upper"],passed=actual<=stage["retained_upper"]))
    evidence.check("all180-new-three-member-retained-prefixes",len(rows)==180 and all(r["passed"] for r in rows),
        dict(rows=rows,controller_is_analytical_envelope_not_synthetic_plan=True))
    # The serializer's induction uses the syntactic role envelope. This fixture is
    # deliberately not a semantic controller value and is never admitted to an owner.
    structural={"schema":"hepta.joint-controller-state.v1","padding":"x"*(98304-80)}
    raw,stats=_encode(structural);_check(stats,envelope("controller"))
    evidence.check("controller-structural-string-majorant",len(raw)<=controller_upper,
        dict(bytes=len(raw),upper=controller_upper,semantic_controller=False,owner_admitted=False,stats=stats))

def run_codec(evidence):
    good=encode_tree(control())[0]
    cases=(
        ("old-wire",lambda:decode_tree(bytes((80,75,3,4))+good)),
        ("truncated",lambda:decode_tree(good[:-1])),
        ("trailing",lambda:decode_tree(good+b"extra")),
        ("tag",lambda:decode_tree(MAGIC+b"X")),
        ("schema",lambda:encode_tree({"schema":"unknown"})),
        ("controller-extra",lambda:encode_tree(dict(control(),extra=None))),
        ("controller-wrong-profile",lambda:encode_tree(dict(control(),profile="old"))),
        ("controller-float",lambda:encode_tree(dict(control(),declared_charged_fee_ticks=0.0))),
        ("controller-source",lambda:encode_tree(dict(control(),source_generation="f"*64))),
        ("controller-uncommitted-value",lambda:encode_tree(dict(control(),value_json="{}"))),
        ("wrong-shape",lambda:encode_tree(TensorBytes((1,28,29),b""))),
        ("wrong-length",lambda:encode_tree(TensorBytes(SHAPES["image"],b""))),
        ("nonfinite",lambda:encode_tree(tensor(SHAPES["image"],bytes.fromhex("0000807f")))),
        ("inner-absent",lambda:encode_tree(dict(image_payload(),inner={}))),
        ("many-history",lambda:encode_tree(dict(video_payload(),history=[tensor(SHAPES["video"])]*5))),
        ("arbitrary-object",lambda:encode_tree(object())),
    )
    for name,action in cases:evidence.reject("three-codec-reject:"+name,action,(ValueError,))
    import torch
    from state_codec import tree_digest,tensor_storage_receipt
    from shared_capture_three_setup_compute_v1 import bounded_codec as codec
    before=codec.metrics()
    pattern=bytes.fromhex("000000000000008001000000ffff7f7f")
    literals=[]
    for shape in (SHAPES["image"],SHAPES["video"]):
        count=4
        for n in shape:count*=n
        literals.append(TensorBytes(shape,(pattern*((count+15)//16))[:count]))
    literals += [image_payload("copy",1),image_payload("learned",2),video_payload(8),control()]
    for i,tree in enumerate(literals):
        actual=codec._from_wire(tree,torch);raw=codec.encode(actual);restored=codec.decode(raw)
        storage=tensor_storage_receipt(restored)
        evidence.check("new-codec-real-tensor-roundtrip:"+str(i),
            tree_digest(actual)==tree_digest(restored)==tree_identity(tree)
            and all(r["logical_bytes"]==r["storage_bytes"] for r in storage),
            dict(bytes=len(raw),tensor_storage=storage,model_calls=0))
    after=codec.metrics()
    evidence.check("new-codec-attempt-accounting",all(after[k]-before[k]==6 for k in
        ("encode_attempts","decode_attempts","completed_encodes","completed_decodes")),
        dict(before=before,after=after))
