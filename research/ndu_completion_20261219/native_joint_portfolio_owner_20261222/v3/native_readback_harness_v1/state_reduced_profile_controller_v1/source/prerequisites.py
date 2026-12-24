"""Fixed previous actual facts; never relabel them as new-profile execution."""
from pathlib import Path
import sys
from control_common import (BASE,ADMISSION,ADMISSION_SHA,ROOT,OWN,META,OLD_CORE,
    OLD_CONTROLLER_SHA,PROFILE,PROFILE_SHA,BUDGETS,need,identity,read_json,public_terminal,locks)

def checked_manifest(base, expected=None):
    path=base/"SOURCE_MANIFEST.json"
    actual=identity(path)
    if expected is not None:need(actual["sha256"]==expected,"BORROWED_MANIFEST")
    manifest=read_json(path)
    for pin in manifest["files"]:
        relative=Path(pin["path"])
        need(not relative.is_absolute() and ".." not in relative.parts,"SOURCE_PATH")
        item=identity(base/relative)
        need(item["bytes"]==pin["bytes"] and item["sha256"]==pin["sha256"],"SOURCE_PIN")
    return actual["sha256"]

def command_evidence(result, expected):
    need([r["name"] for r in result["actual_commands"]]==expected,"PREVIOUS_COMMAND_SET")
    for command in result["actual_commands"]:
        need(command["succeeded"] is True and command["returncode"]==0
             and command["complete_double_eof"] is True
             and command["final_postcondition"]["passed"] is True
             and command["timed_out"] is False,"PREVIOUS_COMMAND_FAILED")
        for stream in command["streams"].values():
            actual=identity(Path(stream["path"]))
            need(stream["eof"] and not stream["truncated"] and stream["seen"]==stream["stored"]
                 and actual["bytes"]==stream["bytes"] and actual["sha256"]==stream["sha256"],
                 "PREVIOUS_STREAM_CHANGED")

def same_lock_bytes(actual, expected):
    for stage in ("core","state_id"):
        for name in ("Cargo.toml","Cargo.lock","LOCK_ADMISSION.json"):
            need(all(actual[stage][name][key]==expected[stage][name][key]
                     for key in ("bytes","sha256")),"ADMITTED_LOCK_BYTES")

def core_evidence(receipt):
    public_terminal(receipt)
    need(receipt["result"]["path"]==str(OLD_CORE),"ORIGINAL_CORE_PATH")
    result=read_json(OLD_CORE,receipt["result"])
    need(result["succeeded"] is True and result["failure"] is None
         and result["controller_source_sha256"]==OLD_CONTROLLER_SHA,"ORIGINAL_CORE_RESULT")
    cases=("v3_adaptive_original","v3_clean_original","v3_committed_text_original",
           "v3_fee_variant","deterministic_gain","tiny_positive_gap")
    need(tuple(row["case"] for row in result["cases"])==cases
         and all(row["status"]=="readback_verified" for row in result["cases"]),"ORIGINAL_CORE_CASES")
    command_evidence(result,["git_head_before","git_status_before"]+
                     ["case_"+case for case in cases]+["git_head_after","git_status_after"])
    for name in ("native","locks","binary"):
        need(result["evidence"][name+"_before"]==result["evidence"][name+"_after"],"ORIGINAL_CORE_BOUNDARIES")
    return result

def authorize(phase):
    need(phase in BUDGETS and Path(__file__).resolve().parent==BASE/"source","FIXED_PHASE")
    source_sha=checked_manifest(BASE)
    checked_manifest(ADMISSION,ADMISSION_SHA)
    checked_manifest(PROFILE,PROFILE_SHA)
    profile_source=identity(PROFILE/"source/profile_sources.py")
    need(identity(BASE/"source/profile_sources.py")["sha256"]==profile_source["sha256"],
         "EXACT_PROFILE_CAPTURE_SOURCE")
    auth=read_json(BASE/("AUTHORIZATION_"+phase+".json"))
    allowed={"schema","parent_authorized","phase","source_manifest_sha256",
             "published_source_commits","published_profile_commits","metadata_receipts","core_readback"}
    if phase!="prepare_owned":allowed.add("owned_prepare")
    if phase=="readback_state_id":allowed.update(("compile_receipt","seal_h"))
    need(set(auth)==allowed,"PUBLIC_AUTHORIZATION_FIELDS")
    need(auth["schema"]=="hepta.native-state-reduced-profile.authorization.v1"
         and auth["parent_authorized"] is True and auth["phase"]==phase
         and auth["source_manifest_sha256"]==source_sha
         and auth["published_source_commits"] and auth["published_profile_commits"],
         "PUBLISHED_ROOT_PHASE_AUTHORIZATION")
    fixed=read_json(BASE/"PREREQUISITES.json")
    need(fixed["profile_published_normal_ref"] in auth["published_profile_commits"],"PUBLISHED_PROFILE_REF")
    need(auth["metadata_receipts"]==fixed["metadata_receipts"]
         and auth["core_readback"]==fixed["core_readback"],"ACTUAL_FIXED_PRIOR_RECEIPTS")
    sys.path.insert(0,str(ADMISSION/"source"))
    import bounded_process as bp
    import isolate
    import supervisor as helpers
    import owned_copy
    for module in (bp,isolate,helpers,owned_copy):
        need(Path(module.__file__).resolve().parent==ADMISSION/"source","BORROWED_MODULE")
    config=read_json(ADMISSION/"CONFIG.json")
    need(config["supervisor_root"]==str(ADMISSION),"BORROWED_CONFIG")
    manifest,prepared=helpers.frozen_inputs(config)
    for receipt,stage in zip(auth["metadata_receipts"],("prepare_owned","core_metadata","state_id_metadata")):
        public_terminal(receipt)
        path=META/"stages"/stage/"RESULT.json"
        need(receipt["stage"]==stage and receipt["result"]["path"]==str(path),"ORIGINAL_METADATA_PATH")
        result=read_json(path,receipt["result"])
        need(result["succeeded"] is True and result["failure"] is None
             and result["source_manifest_sha256"]==ADMISSION_SHA
             and result["stage"]==stage,"ORIGINAL_METADATA_RESULT")
        need(result["evidence"]["native_before"]==result["evidence"]["native_after"],"ORIGINAL_METADATA_NATIVE")
        names=[] if stage=="prepare_owned" else ["git_head_before","git_status_before",
              "cargo_metadata","verify_lock","git_head_after","git_status_after"]
        command_evidence(result,names)
    core=core_evidence(auth["core_readback"])
    same_lock_bytes(core["evidence"]["locks_after"],fixed["admitted_locks"])
    same_lock_bytes(locks(config,META),fixed["admitted_locks"])
    if phase!="prepare_owned":
        receipt=auth["owned_prepare"];public_terminal(receipt)
        fixed_request=next(row["request"] for row in read_json(BASE/"REQUESTS.json")["requests"]
                           if row["phase"]=="prepare_owned")
        need(receipt["idempotency_key"]==fixed_request["idempotency_key"],"NEW_PREPARE_KEY")
        path=OWN/"prepare_owned/RESULT.json"
        need(receipt["phase"]=="prepare_owned" and receipt["result"]["path"]==str(path),"NEW_PREPARE_PATH")
        result=read_json(path,receipt["result"])
        need(result["schema"]=="hepta.native-state-reduced-profile.prepare-result.v1"
             and result["succeeded"] is True and result["failure"] is None
             and result["controller_source_sha256"]==source_sha
             and result["profile_manifest_sha256"]==PROFILE_SHA
             and result["Cargo_calls"]==0 and result["Native_calls"]==0,"NEW_PREPARE_RESULT")
        need(result["evidence"]["native_before"]==result["evidence"]["native_after"]
             and result["evidence"]["profile_sources_unchanged"] is True,"NEW_PREPARE_BOUNDARIES")
        from profile_gate import verify_saved_profiles
        verify_saved_profiles(result)
        helpers.owned_sources(ROOT,config,manifest,prepared)
        same_lock_bytes(locks(config),fixed["admitted_locks"])
    return auth,source_sha,config,manifest,prepared,bp,isolate,helpers
