"""Authenticate the passed five-tree run and project only baseline return words.

No Tree reconstruction, physical forward, C0, native command, reverse, codec,
target or old qualification is performed here.
"""
import json
from pathlib import Path
import numpy as np
from integration_io import read_bound,record,write
from integration_inputs import paths
from natural400_common import checked,owned
from natural400_retained_words import unpack,class_fields
from n4_return_pack import scan_log,RecordReader,parse_json,FILE
from n4_return_reader import _expand_capture
import walsh_tree_parameters as parameters

ROOT="/home/qian-qi/work/ndu-walsh-native-ndu-real-tree-29c21622-20261226-v2"
SOURCE_MANIFEST="8878b247575062ddb551f71a1d17c1fdf0045beb7040ba061538c953fd752724"

def _normal(value):
    if value.get("structuredContent") is not None:return value["structuredContent"]
    rows=[v["text"] for v in value["content"] if v["type"]=="text"]
    if len(rows)!=1:raise ValueError("One original normal response")
    return json.loads(rows[0])

def _same(a,b):
    return type(a) is np.ndarray and type(b) is np.ndarray and a.dtype==b.dtype and a.shape==b.shape and a.tobytes()==b.tobytes()

def load(binding,fixture,output,retain):
    if type(binding) is not dict or set(binding)!={"schema","root","commit","job","metadata","frames"}:
        raise ValueError("Complete prior qualification binding")
    if (binding["schema"]!="ndu.walsh-endpoint.baseline.v1" or binding["root"]!=ROOT
        or binding["commit"]!="96918b6537ec8251308bec2578cca77eeae5a943"
        or binding["job"]!="1a2b4115c7d-d253-33f68"):
        raise ValueError("Fixed successful qualification, never failed v1")
    required={"FIRST_ACTUAL_CONTROLS_V2.json","first_qualification_q1.RECEIPT.json",
       "first_qualification_q1/science/RESULT.json","first_qualification_q1/science/PROCESS.json",
       "first_qualification_q1/science/FILE_MANIFEST.json",
       "first_qualification_q1/science/SOURCE_AFTER.json"}
    if set(binding["metadata"])!=required:raise ValueError("No extra input/eval route")
    original={}
    for i,name in enumerate(sorted(required)):
        raw=read_bound(Path(ROOT)/name,binding["metadata"][name],cap=1<<20)
        write(Path(output)/"input_originals"/("prior_v2_%02d.json"%i),raw)
        retain({"operation":"baseline_metadata","path":str(Path(ROOT)/name),
                "raw":raw,"identity":binding["metadata"][name]})
        original[name]=json.loads(raw)
    controls=original["FIRST_ACTUAL_CONTROLS_V2.json"]
    terminal=_normal(controls["terminal"]);start=_normal(controls["start"])
    if (start["job"]["id"]!=binding["job"] or terminal["job_id"]!=binding["job"]
        or terminal["state"]!="succeeded" or terminal["exit_code"]!=0
        or not terminal["output_complete"] or not terminal["output_durable"]
        or terminal["timed_out"] or any(terminal["log_truncated"].values())):
        raise ValueError("Original normal complete durable success required")
    receipt=original["first_qualification_q1.RECEIPT.json"]
    if (receipt["status"]!="PASSED" or receipt["error"] is not None
        or receipt["finalization_errors"] or receipt["commit"]!=binding["commit"]
        or receipt["source_manifest_sha256"]!=SOURCE_MANIFEST
        or not receipt["archive"]["all_member_sha_and_CRC_readback"]
        or receipt["returns"]["SCIENCE"]["actual_exit_code"]!=0):
        raise ValueError("Original complete outer success")
    process=original["first_qualification_q1/science/PROCESS.json"]
    if process["status"]!="PASSED" or process["error"] is not None or process["finalization_errors"]:
        raise ValueError("Original complete child success")
    after=original["first_qualification_q1/science/SOURCE_AFTER.json"]
    if after["unchanged"] is not True or after["source_manifest_sha256"]!=SOURCE_MANIFEST:
        raise ValueError("Original source-after identity")
    result=original["first_qualification_q1/science/RESULT.json"]
    if (result["passed"] is not True or result["scope"]["source_manifest_sha256"]!=SOURCE_MANIFEST
        or result["scope"]["new_owner"]!=fixture["owner"].identity
        or result["complete_counts"]["all_actual_named_calls"]!=2267):
        raise ValueError("Original successful same-owner full VJP")
    mf=original["first_qualification_q1/science/FILE_MANIFEST.json"]
    if mf["finalization_errors"] or mf["files"]["records/"+FILE]!=binding["frames"]:
        raise ValueError("Original aggregate identity")
    frame_path=Path(ROOT)/"first_qualification_q1/science/records"/FILE
    if record(frame_path,cap=512<<20)!=binding["frames"]:
        raise ValueError("Original complete aggregate bytes differ")
    index=scan_log(frame_path);reader=RecordReader(frame_path)
    selected={}
    try:
        tails=[parse_json(reader.raw(e,e["sha256"])) for e in index["events"][-8:]]
        rows=[e["data"] for e in tails if e["tag"]=="complete_return_index"]
        if len(rows)!=1:raise ValueError("Unique final original complete-return index")
        calls=rows[0]["calls"]
        if len(calls)!=2267:raise ValueError("Original complete named return membership")
        def only(operation):
            found=[(int(k),v) for k,v in calls.items()
                   if v["phase"]=="walsh_native_ndu" and v["operation"]==operation]
            if len(found)!=1:raise ValueError("Unique completed operation: "+operation)
            number,row=found[0]
            if row["capture"]!="call_%06d_return"%number:
                raise ValueError("Completed operation/capture identity")
            return number,row
        def capture(name):
            target=index["captures"].get(name)
            if target is None or target["status"]!="complete":
                raise ValueError("Exact complete retained capture")
            selected[name]={"frame":target["frame"],"graph":target["graph"]}
            return unpack(_expand_capture(target,index,reader))
        number,_=only("fixed_continuous_extension")
        request=capture("call_%06d_request"%number)
        if type(request) is not dict or set(request)!={"args","kwargs"} or len(request["args"])!=1 or request["kwargs"]:
            raise ValueError("Original extension baseline request")
        t=class_fields(request["args"][0],"natural400_walsh_core.Tree")
        coefficients=capture("call_%06d_return"%number)
        number,_=only("flatten_twenty_block_gradient")
        gradient=capture("call_%06d_return"%number)
        # Full passed objective return binds the exact scalar used in the menu.
        objrows=[(int(k),v) for k,v in calls.items() if v["phase"]=="walsh_native_ndu"
                 and v["operation"]=="native_objective_independent"]
        if len(objrows)!=5:raise ValueError("Five original objective returns")
        objnumber=min(k for k,_ in objrows)
        objective=class_fields(capture("call_%06d_return"%objnumber),
                              "natural400_objective_walsh_native.Objective")
    finally:
        reader.close()
    if (t["identity"]!=result["scope"]["base_tree"] or t["static"] is not False
        or set(t["nodes"])!=set(paths()) or len(t["packets"])!=2):
        raise ValueError("Frozen baseline tree identity")
    if class_fields(t["owner"],"natural400_walsh_core.Owner")["identity"]!=fixture["owner"].identity:
        raise ValueError("Frozen baseline owner identity")
    it=class_fields(t["input_tape"],"natural400_input.Tape")
    for name in ("embedding","missing"):
        if not _same(it[name],fixture[name]):raise ValueError("Fixed baseline input: "+name)
    if tuple(class_fields(p,"natural400_media.ObservedPacket")["identity"] for p in t["packets"])!=tuple(p.identity for p in fixture["packets"]):
        raise ValueError("Original packets differ")
    if class_fields(t["kernel"],"natural400_kernel.FrozenInnovationKernel")["source_id"]!=fixture["kernel"].source_id:
        raise ValueError("Original kernel differs")
    if (objective["identity"]!=result["scope"]["base_objective"]
        or objective["recursive_ndu"]!=result["scope"]["base_recursive_ndu"]
        or class_fields(objective["tree"],"natural400_walsh_core.Tree")["identity"]!=t["identity"]):
        raise ValueError("Original objective return differs")
    parameters.admit(gradient,bounded=False)
    if type(coefficients) is not dict or set(coefficients)!=set(paths()):
        raise ValueError("Complete fixed leaf coefficients")
    anchors={}
    for path in paths():
        node=class_fields(t["nodes"][path],"natural400_walsh_core.Node")
        head=class_fields(node["head_tape"],"natural400_heads.HeadTape")
        values=head["outputs"]
        if type(values) is not tuple or len(values)!=4 or type(coefficients[path]) is not tuple or len(coefficients[path])!=4:
            raise ValueError("Four complete head outputs and coefficients")
        for value,c in zip(values,coefficients[path]):
            checked(value,value.shape,"saved full-head anchor")
            checked(c,value.shape,"saved full-head coefficient")
            if value.shape[0]!=2:raise ValueError("Only frozen N2")
        anchors[path]=tuple(owned(v) for v in values)
    for path in paths():
        if not _same(objective["gross"][path],fixture["gross"][path]) or not _same(objective["moments"][path],fixture["moments"][path]):
            raise ValueError("Original G/M anchor mismatch")
    fee=np.asarray((1/2000,2/2000),dtype="<f8")
    if not _same(t["qualification_initial_fee"],fee):
        raise ValueError("Original declared initial fee differs")
    if record(frame_path,cap=512<<20)!=binding["frames"]:
        raise ValueError("Original aggregate changed while projecting")
    evidence={"original_normal_job":binding["job"],"original_commit":binding["commit"],
       "base_tree":t["identity"],"base_objective":objective["identity"],
       "captures":selected,"frame_count":index["frame_count"],
       "opaque_full_aggregate_bytes":binding["frames"]["bytes"],
       "new_Tree_or_model_reconstructed":False,"new_VJP_or_C0":0}
    retain({"operation":"baseline_return_projection","evidence":evidence})
    return {"head_anchor":anchors,"coefficients":coefficients,"gradient":gradient,
        "baseline_value":float(objective["recursive_ndu"]),
        "baseline_moment_diagnostic":float(objective["external_ce"]),
        "baseline_owner":fixture["owner"].identity,"evidence":evidence,
        "original_fee_check":result["root_cost"],"original_single_chain":result["single_chain"]}
