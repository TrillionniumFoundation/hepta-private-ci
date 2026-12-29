"""Paired372 train-only inert capture -> first two rows. No old Tree construction."""
import json
from pathlib import Path
import numpy as np
import natural400_core as core
import natural400_input as inp
import natural400_media as media
import natural400_readout as readout
import memory_codec as memory
from natural400_frozen_c import restore_owner,restore_kernel,same
from natural400_retained_words import class_fields,unpack
from n4_return_pack import scan_log,RecordReader,FILE,parse_json
from n4_return_reader import _expand_capture
from natural400_common import owned
from integration_io import read_bound,record

TREE_CAPTURE="snapshot_000884_same_owner_dynamic_actual_tree"
OBJECTIVE_CAPTURE="snapshot_003659_same_owner_dynamic_actual_objective"
OWNER="d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3"
STATE_NAMES=("boundary","active","age","escape")

def paths():
    result=[()]
    result.extend(((a,s),) for a in (1,2) for s in (-1,1))
    result.extend(((a,s),(b,t)) for a in (1,2) for s in (-1,1)
                  for b in (1,2) for t in (-1,1))
    return tuple(result)

def packets_from_words(rows):
    out=[]
    for value in rows:
        p=class_fields(value,"natural400_media.ObservedPacket",("memories","identity"))
        memories=[]
        for value in p["memories"]:
            w=class_fields(value,"memory_codec.Memory",("mode","raw","values","missing","sha256"))
            memories.append(memory.Memory(**w))
        packet=media.ObservedPacket(tuple(memories),p["identity"])
        media.validate_packet(packet);out.append(packet)
    return tuple(out)

def load(binding,retain):
    if type(binding) is not dict or binding["schema"]!="ndu.native-c0.paired372-input.v1":
        raise ValueError("Frozen paired372 input contract")
    if binding["row_indices"]!=[0,1] or binding["no_eval_in_source_role"] is not True:
        raise ValueError("Exactly first two original train rows")
    if set(binding)!={"schema","root","row_indices","no_eval_in_source_role","source_commit",
        "result_commit","owner","metadata","frames","result","captures"}:
        raise ValueError("Complete exact input binding fields")
    if set(binding["metadata"])!={"science/FILE_MANIFEST.json","science/PROCESS.json",
        "source/SOURCE_MANIFEST.json","science/COMPLETE_READBACKS.json"}:
        raise ValueError("No additional metadata/input route")
    if set(binding["captures"])!={TREE_CAPTURE,OBJECTIVE_CAPTURE}:
        raise ValueError("Exactly two preregistered original captures")
    root=Path(binding["root"])
    if str(root)!="/home/qian-qi/work/ndu-natural400-accepted-text-pair-29c21622-20261226-v1/first_evaluation_v1":
        raise ValueError("Fixed train-only paired372 root")
    data={}
    for name,wanted in binding["metadata"].items():
        raw=read_bound(root/name,wanted,cap=65536)
        retain({"operation":"input_metadata","path":str(root/name),"raw":raw,"record":wanted})
        data[name]=json.loads(raw)
    process=data["science/PROCESS.json"]
    if (process["status"]!="PASSED" or process["error"] is not None
            or process["finalization_errors"]!=[] or not process["science_returned_passed"]):
        raise ValueError("Original paired372 process was not complete success")
    mf=data["science/FILE_MANIFEST.json"]
    if mf["inventory_errors"] or mf["files"]["records/"+FILE]!=binding["frames"]:
        raise ValueError("Original train-only frame identity differs")
    if mf["files"]["RESULT.json"]!=binding["result"]:
        raise ValueError("Original result identity differs")
    frame_path=root/"science/records"/FILE
    # A bounded integrity scan of this train-only role; no old47/eval files.
    if record(frame_path,cap=320<<20)!=binding["frames"]:
        raise ValueError("Original entire paired372 aggregate SHA differs")
    index=scan_log(frame_path)
    retained={r["capture"]:r for r in data["science/COMPLETE_READBACKS.json"]}
    for name in (TREE_CAPTURE,OBJECTIVE_CAPTURE):
        a=index["captures"].get(name);b=retained[name]["manifest"]
        if a is None or a["status"]!="complete" or a["frame"]!=b["frame"] or a["graph"]!=b["graph"]:
            raise ValueError("Original exact retained capture differs")
        if a["frame"]!=binding["captures"][name]["frame"] or a["graph"]!=binding["captures"][name]["graph"]:
            raise ValueError("Capture differs from preregistered locator")
    reader=RecordReader(frame_path)
    try:
        target=index["captures"][TREE_CAPTURE]
        graph=parse_json(reader.content(index["records"][target["graph"]],target["graph"]))
        token=graph["root"]["object_ref"];key=graph["nodes"][token]
        tnode=parse_json(reader.content(index["records"][key],key))
        if tnode.get("kind")!="class" or tnode.get("class")!="natural400_core.Tree":
            raise ValueError("Published tree root is not the original Tree")
        original_tree_identity=dict(tnode["fields"])["identity"]
        capture=_expand_capture(index["captures"][OBJECTIVE_CAPTURE],index,reader)
        value=unpack(capture)
    finally:
        reader.close()
    obj=class_fields(value,"natural400_objective.Objective")
    t=class_fields(obj["tree"],"natural400_core.Tree",
        ("owner","input_tape","packets","kernel","static","nodes","ledger","profile","offsets","identity"))
    if (t["static"] is not False or t["profile"]!=core.PROFILE or t["identity"]!=original_tree_identity
            or obj["scope"]!="actual_hard" or tuple(obj["paths"])!=paths()
            or set(t["nodes"])!=set(paths()) or len(t["packets"])!=8):
        raise ValueError("Original complete train dynamic tree/objective scope differs")
    owner=restore_owner(t["owner"]);kernel=restore_kernel(t["kernel"])
    if owner.identity!=OWNER or owner.identity!=binding["owner"]:
        raise ValueError("Frozen accepted-text owner differs")
    all_packets=packets_from_words(t["packets"])
    it=class_fields(t["input_tape"],"natural400_input.Tape",
        ("owner","embedding","missing","stem_raw","stem","joined","fusion_raw","output","identity"))
    if class_fields(it["owner"],"natural400_input.Weights")["identity"]!=owner.input_weights.identity:
        raise ValueError("Original input owner differs")
    input_tape=inp.Tape(owner.input_weights,*(it[k] for k in
        ("embedding","missing","stem_raw","stem","joined","fusion_raw","output")),it["identity"])
    input_tape.validate()
    if it["embedding"].shape!=(8,4,768) or it["missing"].shape!=(8,4):
        raise ValueError("Original train8 embedding/missing layout")
    same(np.stack([media.missing_fraction(p) for p in all_packets]),it["missing"],"packet missing fractions")
    expected_binding={"core_tree_identity":t["identity"],"owner_identity":owner.identity,
        "input_identity":it["identity"],"nodes":tuple((p,t["nodes"][p].fields["identity"]) for p in paths())}
    if obj["binding"]!=expected_binding:
        raise ValueError("Original objective/tree conditioning differs")
    expected={}
    for path in paths():
        node=class_fields(t["nodes"][path],"natural400_core.Node")
        state=class_fields(node["state"],"qvi_batch.State",STATE_NAMES)
        rt=class_fields(node["readout_tape"],"natural400_readout.Tape")
        rw=class_fields(rt["state"],"natural400_readout.StateWords")
        for k in STATE_NAMES:same(state[k],rw[k],"state/readout "+k)
        rstate=readout.StateWords(*(rw[k] for k in STATE_NAMES),rw["identity"])
        rtape=readout.Tape(rstate,rt["output"],rt["mass_error"],rt["identity"]);rtape.validate()
        ht=class_fields(node["head_tape"],"natural400_heads.HeadTape")
        import natural400_heads as heads
        head_tape=heads.HeadTape(**ht)
        core._validate_head_tape(head_tape,owner.head_owner,rtape.output,8)
        signals={}
        for action,step in node["signals"].items():
            f=class_fields(step,"natural400_kernel.SignalStep")
            if class_fields(f["owner"],"natural400_kernel.FrozenInnovationKernel")["source_id"]!=kernel.source_id:
                raise ValueError("Original signal law owner differs")
            signals[action]=owned(f["probability_plus"][:2])
        expected[path]={"state":{k:owned(state[k][:2]) for k in STATE_NAMES},
            "features":owned(rt["output"][:2]),"head_outputs":tuple(owned(a[:2]) for a in ht["outputs"]),
            "policy":owned(node["policy"][:2]),"signal_plus":signals}
    gross={p:owned(obj["gross"][p][:2]) for p in paths()}
    moments={p:owned(obj["moments"][p][:2]) for p in paths()}
    old_steps={}
    for (path,action),value in obj["implicit_steps"].items():
        s=class_fields(value,"hcsn_weighted_adapter.StateStep")
        if len(s["steps"])!=8:raise ValueError("Original eight scalar C0 rows")
        old_steps[path,action]=tuple(
            {k:class_fields(x,"ndu_weighted_driver.Step")[k] for k in
             ("value","mean","z","denominator")} for x in s["steps"][:2])
    if len(old_steps)!=10 or set(old_steps)!={(p,a) for p in paths() if len(p)<2 for a in (1,2)}:
        raise ValueError("Original complete ten C0 batches")
    for p in paths():
        if (gross[p].shape!=(2,) or moments[p].shape!=(2,)
                or not np.isfinite(gross[p]).all() or not np.isfinite(moments[p]).all()
                or np.any(gross[p]<0) or np.any(gross[p]>1) or np.any(moments[p]<=0)):
            raise ValueError("Original leaf values outside the declared continuous fixture domain")
    if record(frame_path,cap=320<<20)!=binding["frames"]:
        raise ValueError("Paired372 original changed during read")
    result={"owner":owner,"kernel":kernel,"embedding":owned(it["embedding"][:2]),
        "missing":owned(it["missing"][:2]),"packets":all_packets[:2],
        "input_output":owned(it["output"][:2]),"gross":gross,"moments":moments,
        "expected":expected,"old_c0":old_steps,
        "provenance":{"original_tree_identity":t["identity"],"original_objective_identity":obj["identity"],
            "original_contexts":8,"selected_rows":(0,1),"original_owner":owner.identity,
            "original_input":it["identity"],"kernel_source":kernel.source_id,
            "captures":binding["captures"],"frames":binding["frames"],"source_role_train_only":True,
            "new_old_model_or_C0_calls":0,"targets_decoded":False,"eval_paths_opened":0}}
    retain({"operation":"input_selection_metadata","provenance":result["provenance"],
            "integrity_scan_frames":index["frame_count"],"selected_typed_capture":OBJECTIVE_CAPTURE,
            "old_tree_reconstructed":False,"full_N8_tree_replayed":False})
    return result
