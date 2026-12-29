"""Exact successful-artifact admission. No old model or target is evaluated."""
import json
from pathlib import Path
from integration_io import read_bound,record,write,sha
from ref_contract import word,EXTRA

def _normal(value):
    if value.get("structuredContent") is not None:return value["structuredContent"]
    rows=[v["text"] for v in value["content"] if v["type"]=="text"]
    if len(rows)!=1:raise ValueError("One complete original normal response")
    return json.loads(rows[0])

def admit(binding,source,output,retain):
    if (binding["schema"]!="ndu.retained-reference.inputs.v1"
            or binding["no_eval"] is not True or binding["tree_count"]!=4
            or binding["contexts"]!=2 or tuple(binding["extra_initial"])!=EXTRA):
        raise ValueError("Frozen two-context four-tree input contract")
    groups=[]
    for name in ("baseline","endpoints"):
        group=binding[name]
        root=Path(group["root"]);prefix=group["output"]
        # Explicit complete allowlist; no result/eval discovery or directory walk.
        required={group["normal_name"],prefix+".RECEIPT.json",
            prefix+"/science/PROCESS.json",prefix+"/science/FILE_MANIFEST.json",
            prefix+"/science/SOURCE_AFTER.json",prefix+"/science/RESULT.json"}
        if set(group["metadata"])!=required:raise ValueError("Exact six original metadata files")
        originals={}
        for relative in sorted(required):
            path=Path(relative)
            if path.is_absolute() or ".." in path.parts:raise ValueError("Metadata relative name")
            wanted=group["metadata"][relative]
            retain("metadata_request",{"group":name,"path":str(root/path),"wanted":wanted})
            raw=read_bound(root/path,wanted,cap=1<<20)
            saved=write(Path(output)/"input_originals"/name/path,raw)
            retain("metadata_return",{"group":name,"path":str(root/path),
                "raw":raw,"saved":saved})
            originals[relative]=json.loads(raw)
        controls=originals[group["normal_name"]]
        normal=_normal(controls[group["normal_status_key"]])
        start=_normal(controls["start"])
        if (start["job"]["id"]!=group["job"] or normal["job_id"]!=group["job"]
            or normal["state"]!="succeeded" or normal["exit_code"]!=0
            or not normal["output_complete"] or not normal["output_durable"]
            or normal["timed_out"] or any(normal["log_truncated"].values())
            or normal.get("automatic_retry") is not False):
            raise ValueError("Bound original normal complete/durable exit zero")
        receipt=originals[prefix+".RECEIPT.json"]
        if (receipt["status"]!="PASSED" or receipt["error"] is not None
            or receipt["finalization_errors"] or receipt["commit"]!=group["commit"]
            or receipt["source_manifest_sha256"]!=group["source_manifest_sha256"]
            or not receipt["archive"]["all_member_sha_and_CRC_readback"]
            or receipt["returns"]["SCIENCE"]["actual_exit_code"]!=0
            or receipt["returns"]["SCIENCE"]["timed_out"]
            or receipt["returns"]["SCIENCE"]["error"] is not None):
            raise ValueError("Original successful archived outer contract")
        process=originals[prefix+"/science/PROCESS.json"]
        if process["status"]!="PASSED" or process["error"] is not None or process["finalization_errors"]:
            raise ValueError("Original successful final child")
        source_raw=(Path(source)/"bindings"/group["source_manifest_file"]).read_bytes()
        if sha(source_raw)!=group["source_manifest_sha256"]:
            raise ValueError("Frozen original source manifest bytes")
        after=originals[prefix+"/science/SOURCE_AFTER.json"]
        if (after["unchanged"] is not True
            or after["source_manifest_sha256"]!=group["source_manifest_sha256"]
            or after["all_members"]!=json.loads(source_raw)["files"]):
            raise ValueError("Original complete source-after identity")
        result=originals[prefix+"/science/RESULT.json"]
        if result["passed"] is not True:raise ValueError("Original successful numerical result")
        if name=="baseline":
            if (result["scope"]["source_manifest_sha256"]!=group["source_manifest_sha256"]
                or result["scope"]["new_owner"]!=group["expected"][0]["owner"]
                or result["scope"]["base_tree"]!=group["expected"][0]["tree"]
                or result["scope"]["base_objective"]!=group["expected"][0]["objective"]
                or result["complete_counts"]["all_actual_named_calls"]!=2267):
                raise ValueError("Original qualified base tree/objective")
        else:
            if (result["source_manifest_sha256"]!=group["source_manifest_sha256"]
                or result["menu"]!=binding["original_menu"]
                or result["complete_counts"]["total_returned"]!=1335
                or result["complete_counts"]["total_expected"]!=1335
                or result["complete_counts"]["passed"] is not True):
                raise ValueError("Original three-endpoint menu must remain unchanged")
            rows=result["baseline"]["original_fee_check"]["pre_fee_root_rows"]
            if tuple(word(float(x["base_setup_copy"])) for x in rows)!=tuple(
                    word(float(x)) for x in binding["base_setup_copy"]):
                raise ValueError("Independent saved base/setup/copy fee origins")
        mf=originals[prefix+"/science/FILE_MANIFEST.json"]
        if mf["finalization_errors"] or mf["files"]["records/RETURNS.frames"]!=group["frames"]:
            raise ValueError("Original complete aggregate manifest")
        frame=root/prefix/"science/records/RETURNS.frames"
        retain("frame_identity_request",{"group":name,"path":str(frame),"wanted":group["frames"]})
        actual=record(frame,cap=512<<20)
        retain("frame_identity_return",{"group":name,"path":str(frame),"actual":actual})
        if actual!=group["frames"]:raise ValueError("Original aggregate bytes differ")
        groups.append({"group":name,"root":str(root),"frame":str(frame),
            "job":group["job"],"commit":group["commit"],"source_manifest":group["source_manifest_sha256"],
            "frames":actual,"normal_exit_code":normal["exit_code"],
            "normal_complete":normal["output_complete"],"normal_durable":normal["output_durable"],
            "archive":receipt["archive"],"named_calls":group["named_calls"],
            "original_result":group["metadata"][prefix+"/science/RESULT.json"]})
    return {"passed":True,"groups":groups,"original_menu":binding["original_menu"],
        "original_normal_service_authority_separately_confirmed_by_root":True,
        "decoded_target_or_eval_files":0,"new_model_or_native_calls":0}
