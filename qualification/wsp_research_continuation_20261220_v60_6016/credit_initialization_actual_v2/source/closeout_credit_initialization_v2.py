"""Byte-only closeout of a completed fixed case; never imports scientific code."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct
import sys
import zipfile

def need(ok, message):
    if not ok:
        raise ValueError(message)

def p(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def read(path, cap):
    need(path.is_file() and not path.is_symlink(), "missing original regular file")
    raw=path.read_bytes()
    need(len(raw)<=cap,"original byte bound")
    return raw

def same(raw, expected):
    return all(p(raw)[k]==expected[k] for k in ("bytes","sha256"))

def float_words(obj):
    if isinstance(obj,float):
        return {"decimal":obj,"f64le_hex":struct.pack("<d",obj).hex()}
    if isinstance(obj,list):
        return [float_words(v) for v in obj]
    if isinstance(obj,dict):
        return {k:float_words(v) for k,v in obj.items()}
    return obj

def main():
    need(len(sys.argv)==3,"one actual root and independent review destination")
    root=Path(sys.argv[1]).resolve();dest=Path(sys.argv[2]).resolve()
    need(root.is_dir() and not dest.exists(),"actual root and new review only")
    raw_parent=read(root/"PROCESS_RECEIPT.json",131072)
    parent=json.loads(raw_parent);key=parent["key"]
    need(key in ("wsp601614-corewsp-credit-initialization-paired-20261221-v2",),"case identity")
    archive=parent["archive"];need(archive is not None,"no complete saved archive")
    original_zip=read(root/"OUTPUTS.zip",4194304)
    need(same(original_zip,archive["ZIP"]),"complete original ZIP pin")
    originals={};total=0
    with zipfile.ZipFile(root/"OUTPUTS.zip") as z:
        names=[i.filename for i in z.infolist()]
        need(len(names)==len(set(names))<=281,"bounded unique original archive namespace")
        for i in z.infolist():
            name=i.filename;path=PurePosixPath(name)
            need(not path.is_absolute() and ".." not in path.parts
                 and not i.is_dir() and i.compress_type==zipfile.ZIP_STORED
                 and i.file_size<=4194304,"original member shape")
            originals[name]=z.read(name);total+=len(originals[name])
            need(total<=3538944+131072,"full original archive byte bound")
    manifest=json.loads(originals.pop("ARCHIVE_MANIFEST.json"))
    expected={r["path"]:r for r in manifest["files"]}
    need(manifest["key"]==key and set(expected)==set(originals),"whole manifest closure")
    records=[]
    for name,raw in sorted(originals.items()):
        need(same(raw,expected[name]),"member whole hash")
        local=read(root/Path(name),4194304)
        need(local==raw,"whole saved filesystem original differs")
        records.append(dict(path=name,**p(raw)))
    need(len(records)==archive["original_file_count"]
         and sum(r["bytes"] for r in records)==archive["original_bytes"]
         and archive["all_originals_roundtrip"] is True,"whole archived source counts")
    prefix="work/"+key+"/"
    eraw=originals.get(prefix+"ENTRY_RESULT.json")
    entry=None if eraw is None else json.loads(eraw)
    if eraw is not None:
        need(same(eraw,parent["entry_receipt"]),"parent entry binding")
    body_raw=originals.get(prefix+"scientific/RESULT.json")
    body=None if body_raw is None else json.loads(body_raw)
    complete=bool(parent.get("success") is True and parent.get("scientific_completed") is True
      and parent.get("child_exit_code")==0 and parent.get("child_wait4_returned") is True
      and parent.get("collection_complete") is True and not parent.get("timeout")
      and not parent.get("errors") and entry and entry.get("scientific_completed") is True
      and not entry.get("errors") and entry.get("denied",{}).get("count")==0
      and entry.get("closeout",{}).get("all_evidence_closed_and_readback") is True
      and body and body.get("science_body_completed") is True and not body.get("errors"))
    qualification_raw=originals.get(prefix+"scientific/mapping_qualification/RESULT.json")
    qualification=None if qualification_raw is None else json.loads(qualification_raw)
    if complete:
        need(parent["entry_qualification_passed"] is True
             and entry["mapping_qualification_call_intent"] is True
             and entry["mapping_qualification_returned"] is True
             and entry["mapping_qualification_passed"] is True
             and qualification is not None and qualification["passed"] is True
             and qualification["errors"] == [] and qualification["synthetic_cases"] == 1
             and qualification["normalized_word_checks"] == 172
             and qualification["parameter_word_checks"] == 46
             and qualification["logit_word_checks"] == 8
             and qualification["new_gradient_BCE_RNG_build_calls"] == 0,
             "mapping qualification and independent complete parent")
        need(body["mapping_qualification"] == qualification
             and body["steps"] == 1000 and body["random_seed_index"] == 0
             and body["arms"] == ["W_init","R_init_0"] and body["rows"] == 667
             and body["new_build_calls"] == body["new_statistical_fits"] == 0,
             "fixed completed initializer question")
        expected_counts={"fits_completed":10,"optimizer_updates_completed":10000,
          "adam_step_kernel_completed":10000,"backward_completed":10000,
          "adam_coordinate_updates":460000,"train_gradient_forward_completed":10000,
          "train_final_forward_completed":10,"bce_loss_evaluations_completed":10010,
          "heldout_internal_forward_completed":10,"official_final_heldout_forward_completed":10,
          "official_auc_completed":12,"mapping_official_train_forward_completed":5,
          "written_coordinate_mapping_completed":5,"initializations_completed":5,
          "model_storage_readbacks":10,"exports_completed":10,
          "explicit_train_phi_completed":5,"explicit_heldout_phi_completed":5,
          "bound_standardizer_training_completed":5,"bound_standardizer_heldout_completed":5,
          "train_gradient_forward_rows":5336000,"train_final_forward_rows":5336,
          "bce_logaddexp_elements":5341336,"official_final_heldout_forward_rows":1334}
        for k,v in expected_counts.items():
            need(body["counts"].get(k)==v,"saved complete named count: "+k)
        for k in ("run_build_started","program_load_started","standardizer_fits_started"):
            need(body["counts"].get(k,0)==0,"zero additional construction")
        for arm in ("W_init","R_init_0"):
            s=body["arm_completion"][arm]
            need(s["fits_completed"]==5 and s["predictions_complete"] is True
                 and s["metrics_and_oof_preserved"] is True
                 and s["completed_within_cpu_cap"] is True
                 and body["costs"]["logical_cpu_ns"][arm] <= 20000000000,
                 "both original logical arm gates complete")
            need(json.loads(originals[prefix+"scientific/evaluation/"+arm+"_METRICS.json"])
                 ==body["metrics"][arm],"per-arm metric record identity")
        need(json.loads(originals[prefix+"scientific/evaluation/PAIRED_COMPARISON.json"])
             ==body["paired_comparison"],"saved comparison record identity")
        records_by_name={x["name"]:x for x in entry["closeout"]["records"]}
        need(len(records_by_name)==len(entry["closeout"]["records"]),
             "unique complete sink original records")
        for name,item in records_by_name.items():
            need(item["status"]=="COMPLETE" and item["readback_verified"] is True
                 and item["write_failed"] is False
                 and same(originals[prefix+"scientific/"+name],item),
                 "every child original exact byte record")
        child_manifest=json.loads(originals[prefix+"scientific/MANIFEST.json"])
        need(child_manifest["error_count"]==0 and child_manifest["bounded_errors"]==[]
             and child_manifest["poisoned_before_manifest"] is False,
             "unpoisoned complete child evidence")
        need(len(body["fits"])==10 and {(x["arm"],x["fold"]) for x in body["fits"]}
             =={(a,f) for a in ("W_init","R_init_0") for f in range(5)},
             "unique fixed ten fits")
        for x in body["fits"]:
            path=prefix+"scientific/fold_%d/%s/FIT_RESULT.json"%(x["fold"],x["arm"])
            need(json.loads(originals[path])==x and x["completed_updates"]==1000
                 and x["selected_by_metric"] is False
                 and [h["completed_updates"] for h in x["history"]]==[1,10,100,500,1000]
                 and all(h["used_for_selection"] is False for h in x["history"]),
                 "fixed final fit and unselected history bytes")
        relation=parent["prior_failure_and_restoration"]
        need(relation["old_status_retained"]=="FAILED_BEFORE_TARGET_IMPORT"
             and relation["old_failed_key"]=="wsp601614-corewsp-credit-initialization-paired-20261221-v1"
             and relation["new_key"]==key and relation["automatic_retry"] is False
             and relation["restoration_counts"]["post_all_runtime_verified"]==3004,
             "unchanged previous failure and preparation cost")
    report={"schema":"corewsp-initializer-v2-byte-closeout-v1","key":key,
      "scientific_completed_from_joint_receipts":complete,
      "parent":p(raw_parent),"archive":p(original_zip),"all_originals":records,
      "independent_whole_original_byte_verification":True,
      "entry":None if eraw is None else p(eraw),"body":None if body_raw is None else p(body_raw),
      "saved_arm_completion":None if body is None else body.get("arm_completion"),
      "saved_metric_words":None if body is None else float_words(body.get("metrics")),
      "saved_paired_comparison_words":None if body is None else float_words(body.get("paired_comparison")),
      "saved_mapping_qualification":float_words(qualification),
      "saved_mapping_observation_words":None if body is None else float_words(body.get("mapping_observations")),
      "saved_fits_words":None if body is None else float_words(body.get("fits")),
      "saved_prior_failure_and_restoration":parent.get("prior_failure_and_restoration"),
      "saved_named_counts":None if body is None else body.get("counts"),
      "saved_costs":None if body is None else body.get("costs"),
      "child_wait4_rusage":parent.get("child_wait4_rusage"),
      "parent_CPU_increment":parent.get("parent_CPU_increment_before_receipt"),
      "parent_wall_increment":parent.get("parent_wall_increment_before_receipt"),
      "entry_CPU_seconds":None if entry is None else entry.get("entry_CPU_seconds_before_receipt"),
      "entry_wall_seconds":None if entry is None else entry.get("entry_wall_seconds_before_receipt"),
      "body_errors":None if body is None else body.get("errors"),
      "entry_errors":None if entry is None else entry.get("errors"),
      "parent_errors":parent.get("errors"),
      "new_scientific_imports":0,"new_fits":0,"new_forward_calls":0,"new_AUC_calls":0,
      "new_candidate_selection":0,"only_existing_reported_scalar_values_encoded":True}
    dest.parent.mkdir(parents=True,exist_ok=True)
    raw=(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with dest.open("xb") as f:f.write(raw)
    need(dest.read_bytes()==raw,"review original readback")
    print(json.dumps({"review":str(dest),**p(raw),"scientific_completed":complete},sort_keys=True))

if __name__=="__main__":
    main()

