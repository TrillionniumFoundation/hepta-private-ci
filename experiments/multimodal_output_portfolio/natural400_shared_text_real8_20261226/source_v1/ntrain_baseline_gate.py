"""Pinned successful-47 input admission; hashes are not scientific recomputation."""
import hashlib
import json
from pathlib import Path
from outer_support import checked_manifest, record
from natural400_frozen_c import SOURCE_COMMIT, SOURCE_MANIFEST, EXECUTOR_MANIFEST
REQUIRED=("FILE_MANIFEST.json","science/FILE_MANIFEST.json","EXECUTION.json",
    "science/RESULT.json","science/PROCESS.json","science/ADMISSION.json",
    "science.RECEIPT.json","PUBLICATION.original.json","source/SOURCE_MANIFEST.json",
    "executor/EXECUTOR_MANIFEST.json","science/records/RETURNS.frames")

def admit(binding,retain):
    expected={"schema","root","source_commit","source_manifest","executor_manifest",
              "files","outer_receipt","normal_terminal","normal_job_id","baseline_frozen_before_training"}
    if type(binding) is not dict or set(binding)!=expected or not callable(retain):
        raise ValueError("Complete independently published successful-47 binding required")
    if (binding["schema"]!="natural400.successful47.frozen-C-input.v1"
        or binding["source_commit"]!=SOURCE_COMMIT or binding["source_manifest"]!=SOURCE_MANIFEST
        or binding["executor_manifest"]!=EXECUTOR_MANIFEST
        or binding["baseline_frozen_before_training"] is not True
        or set(binding["files"])!=set(REQUIRED)):
        raise ValueError("Actual successful source and complete baseline binding")
    root=Path(binding["root"])
    if (not root.is_absolute() or str(root)!=binding["root"]
        or any(p.is_symlink() for p in (root,*root.parents))):
        raise ValueError("Canonical original qualification root")
    reads={}
    def take(path,wanted,label):
        if type(wanted) is not dict or set(wanted)!={"bytes","sha256"} or wanted["bytes"]>16<<20:
            raise ValueError("Bounded pinned original metadata")
        info=record(path)
        if info!=wanted:raise ValueError("Original pinned bytes differ: "+label)
        raw=Path(path).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=info["sha256"]:raise ValueError("Read changed")
        retain({"operation":"retained_C_admission","name":label,"raw":raw,"record":info})
        reads[label]=info;return json.loads(raw)
    def get(name):return take(root/name,binding["files"][name],name)
    result=get("science/RESULT.json");process=get("science/PROCESS.json")
    execution=get("EXECUTION.json");admission=get("science/ADMISSION.json")
    receipt=get("science.RECEIPT.json");publication=get("PUBLICATION.original.json")
    science=get("science/FILE_MANIFEST.json");outer=get("FILE_MANIFEST.json")
    sf=get("source/SOURCE_MANIFEST.json");ef=get("executor/EXECUTOR_MANIFEST.json")
    if (binding["files"]["source/SOURCE_MANIFEST.json"]["sha256"]!=SOURCE_MANIFEST
        or binding["files"]["executor/EXECUTOR_MANIFEST.json"]["sha256"]!=EXECUTOR_MANIFEST
        or publication.get("commit")!=SOURCE_COMMIT or publication.get("publication_verified") is not True
        or publication.get("science",{}).get("manifest_sha256")!=SOURCE_MANIFEST
        or publication.get("executor",{}).get("manifest_sha256")!=EXECUTOR_MANIFEST):
        raise ValueError("Actual published qualification identity differs")
    if (result.get("passed") is not True or result.get("fixed_case_groups")!=47
        or result.get("published_commit")!=SOURCE_COMMIT or result.get("source_manifest")!=SOURCE_MANIFEST
        or set(result.get("cases",{}))!={"A","B","C"}
        or sum(map(len,result["cases"].values()))!=47
        or any(r.get("passed") is not True for rows in result["cases"].values() for r in rows)
        or process.get("status")!="PASSED" or process.get("error","missing") is not None
        or process.get("science_returned_passed") is not True or process.get("finalization_errors")!=[]
        or execution.get("science_passed") is not True or execution.get("child_returncode")!=0
        or execution.get("child_terminal") is not True or execution.get("timed_out") is not False
        or execution.get("error","missing") is not None or receipt.get("passed") is not True
        or receipt.get("finalization_errors")!=[] or receipt.get("process")!=process
        or science.get("inventory_errors")!=[] or outer.get("inventory_errors")!=[]):
        raise ValueError("Actual complete successful 47 outcome required")

    if (result["actual_counts"]!=process["actual_counts"] or result["actual_counts"]["logging_errors"]
        or result["actual_counts"]["open_call_ids"] or admission.get("runtime_job_id")!=binding["normal_job_id"]
        or result["bank"]["original_target_reads"]!=64
        or result["bank"]["development_dataflow_only"] is not True
        or result["bank"]["all_16_were_previously_exposed"] is not True):
        raise ValueError("Original dataflow/count success gate differs")
    outer_archive=None
    for label in ("outer_receipt","normal_terminal"):
        desc=binding[label]
        if type(desc) is not dict or set(desc)!={"path","bytes","sha256"}:
            raise ValueError("Actual independent normal/outer evidence descriptor")
        path=Path(desc["path"])
        if not path.is_absolute() or any(p.is_symlink() for p in (path,*path.parents)):
            raise ValueError("Canonical evidence path required")
        evidence=take(path,{key:desc[key] for key in ("bytes","sha256")},label)
        if label=="outer_receipt":
            if (evidence.get("passed") is not True or evidence.get("finalization_errors")!=[]
                or evidence.get("execution")!=execution
                or evidence.get("archive",{}).get("preservation_passed") is not True
                or evidence.get("archive",{}).get("full_member_sha_and_eof_crc_checked") is not True):
                raise ValueError("Original outer archive did not complete")
            outer_archive=evidence["archive"]["archive_record"]
        else:
            # Explicit normalized original process/status/log receipt, frozen by root.
            if (evidence.get("job_id")!=binding["normal_job_id"] or evidence.get("host")!="rog"
                or evidence.get("state")!="succeeded" or evidence.get("exit_code")!=0
                or evidence.get("output_complete") is not True or evidence.get("output_durable") is not True
                or evidence.get("timed_out") is not False or evidence.get("cancelled") is not False
                or evidence.get("stdout_complete") is not True or evidence.get("stderr_complete") is not True):
                raise ValueError("Actual normal operator success and complete logs required")
    checked_manifest(root/"source","SOURCE_MANIFEST.json",SOURCE_MANIFEST)
    checked_manifest(root/"executor","EXECUTOR_MANIFEST.json",EXECUTOR_MANIFEST)
    checked_manifest(root/"science","FILE_MANIFEST.json",binding["files"]["science/FILE_MANIFEST.json"]["sha256"])
    for name,info in binding["files"].items():
        if record(root/name)!=info:raise ValueError("Original admission payload changed")
        if name!="FILE_MANIFEST.json" and outer["files"].get(name)!=info:
            raise ValueError("Original outer inventory does not bind selected input")
    if (science["files"].get("records/RETURNS.frames")!=binding["files"]["science/records/RETURNS.frames"]
        or (root/"science/records/STORAGE_FAILURE.json").exists()):
        raise ValueError("Original science inventory/aggregate integrity differs")
    identity={"binding_sha256":hashlib.sha256(json.dumps(binding,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
        "source_commit":SOURCE_COMMIT,"science_manifest":binding["files"]["science/FILE_MANIFEST.json"],
        "frames":binding["files"]["science/records/RETURNS.frames"],"normal_job_id":binding["normal_job_id"],
        "all_47_original_cases_passed":True,"new_numerical_evaluation":False,
        "outer_original_archive":outer_archive,
        "outer_receipt":binding["outer_receipt"],"normal_terminal":binding["normal_terminal"],
        "train_only_semantic_recovery_hashes_all_original_files":True}
    retain({"operation":"retained_C_gate","identity":identity})
    return root,{"static_values":result["bank"]["static_values"],"identity":identity}
