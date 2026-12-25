"""Byte-only S3 assembly from a fixed old source and completed published S2/boundary evidence."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path

BASE_SHA="22805aee351a55305e2a3062e217d559407fc3729facfd81a16ee21a9c3fd225"
SEEDS=(7103,8207,9301)


def need(ok,name):
    if not ok:
        raise ValueError(name)


def read(path,pin=None):
    path=Path(path)
    need(path.is_absolute() and path.resolve(strict=True)==path and path.is_file()
         and path.lstat().st_nlink==1 and path.stat().st_size<=1<<24,"bounded_single_link_assembly_input")
    before=path.stat()
    raw=path.read_bytes()
    after=path.stat()
    need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
         (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"stable_assembly_input")
    observed=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    need(pin is None or observed=={k:pin[k] for k in ("bytes","sha256")},"complete_assembly_input_identity")
    return raw,observed


def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    result,pin=read(path)
    need(result==raw,"complete_created_source_bytes")
    return pin


def main():
    parser=argparse.ArgumentParser()
    for name in ("review-root","base-root","target-root","direction-root","direction-receipt",
                 "parent-result","boundary-receipt","boundary-result","locations","source-plan"):
        parser.add_argument("--"+name,type=Path,required=True)
    for name in ("review-manifest-sha256","direction-receipt-sha256","parent-result-sha256",
                 "boundary-receipt-sha256","boundary-result-sha256","locations-sha256"):
        parser.add_argument("--"+name,required=True)
    a=parser.parse_args()
    review_raw,review_pin=read(a.review_root/"MANIFEST.json")
    need(review_pin["sha256"]==a.review_manifest_sha256,"fixed_S3_review_source")
    review=json.loads(review_raw)
    base_raw,base_pin=read(a.base_root/"SOURCE_FREEZE.json")
    need(base_pin["sha256"]==BASE_SHA,"fixed_original_74_source")
    base=json.loads(base_raw)
    supplied={}
    for name in ("direction_receipt","parent_result","boundary_receipt","boundary_result","locations"):
        raw,pin=read(getattr(a,name))
        need(pin["sha256"]==getattr(a,name+"_sha256"),"fixed_supplied_"+name)
        supplied[name]=(raw,json.loads(raw),pin)
    receipt=supplied["direction_receipt"][1];parent=supplied["parent_result"][1]
    boundary=supplied["boundary_receipt"][1];boundary_result=supplied["boundary_result"][1]
    need(receipt["schema"]=="hepta.hard-mac.direction-publication-receipt.v1"
         and receipt["complete_direction_preparation"] is True and receipt["source_and_runtime_unchanged"] is True
         and all(type(receipt[k]) is int and receipt[k]==0 for k in
             ("child_exit_code","parent_exit_code","actual_H_exit_code","actual_ref_exit_code"))
         and all(receipt[k] is True for k in ("output_complete","output_durable","terminal_publication_confirmed",
             "stdout_eof","stderr_eof","all_content_and_blob_equal"))
         and receipt["kernel_final_waitid"]=="ECHILD" and receipt["publication"]==receipt["actual_ref_commit"]
         and receipt["parent_result"]==supplied["parent_result"][2]
         and parent["passed"] is True and parent["phase"]=="directions","completed_published_S2_only")
    need(boundary["schema"]=="hepta.hard-mac.S3-boundary-receipt.v1"
         and boundary["passed"] is True and boundary["actual_H_exit_code"]==0
         and all(boundary[k] is True for k in ("output_complete","output_durable","terminal_publication_confirmed",
                                              "stdout_eof","stderr_eof"))
         and boundary["result_identity"]==supplied["boundary_result"][2]
         and boundary_result["passed"] is True and boundary_result["failure"] is None
         and boundary_result["source_manifest_sha256"]==a.review_manifest_sha256,
         "completed_finite_S3_boundaries_only")
    expected_science={"CERTIFICATE_"+str(s)+".json" for s in SEEDS}
    expected_science|={"CANDIDATE_"+str(s)+"_"+str(k)+".json" for s in SEEDS for k in range(8)}
    need(set(receipt["files"])==expected_science,"exact_three_certificates_and_24_slots")
    raw_files={}
    for name,pin in base["files"].items():
        raw,_=read(a.base_root/name,pin)
        if name!="execution/RUNTIME_EXTRA.json" and not name.startswith("fixed_directions/"):
            raw_files[name]=raw
    review_identity={}
    for name,pin in review["files"].items():
        raw,observed=read(a.review_root/name,pin)
        raw_files[name]=raw;review_identity[name]=observed
    need(boundary["source_files"]==boundary_result["source_files"]==review_identity,
         "boundary_binds_all_current_changed_source")
    raw_files["S3_REVIEW_SOURCE.json"]=review_raw
    raw_files["qualification/HARD_MAC_BOUNDARY_RECEIPT.json"]=supplied["boundary_receipt"][0]
    raw_files["qualification/HARD_MAC_BOUNDARY_RESULT.json"]=supplied["boundary_result"][0]
    directions={}
    for name,pin in receipt["files"].items():
        raw,observed=read(a.direction_root/name,pin)
        name="fixed_directions/"+name
        raw_files[name]=raw;directions[name]=observed
    for filename,key in (("PUBLICATION.json","direction_receipt"),("PARENT_RESULT.json","parent_result")):
        name="fixed_directions/"+filename
        raw_files[name]=supplied[key][0];directions[name]=supplied[key][2]
    raw_files["fixed_directions/INDEX.json"]=encoded(dict(schema="hepta.root-law-bias.hard-mac-direction-index.v1",
        files=directions,no_new_model_or_LP_execution=True))
    locations=supplied["locations"][1]
    need(locations["frozen_root"]==str(a.target_root) and set(locations["science"])==
         {"outer_output","outer_cache","child_cache"},"fixed_S3_target_locations")
    for value in [locations[k] for k in ("metadata_output","metadata_cache","science_prelaunch_output",
                                        "science_prelaunch_cache")]+list(locations["science"].values()):
        path=Path(value)
        need(path.is_absolute() and not path.exists() and not path.is_symlink()
             and path.parent.resolve(strict=True)==path.parent,"fresh_fixed_S3_output_or_cache")
    for name,raw in raw_files.items():
        relative=Path(name)
        need(not relative.is_absolute() and str(relative)==name and ".." not in relative.parts,"safe_S3_source_name")
        if name.endswith(".py"):
            ast.parse(raw.decode("utf-8"),filename=name)
    a.target_root.mkdir(parents=False,exist_ok=False)
    files={name:write(a.target_root/name,raw) for name,raw in raw_files.items()}
    science=json.loads(raw_files["WORK_PLAN.proposed.json"])
    limits=dict(science["limits_proposed"],leader_wait_seconds=5,adopted_wait_seconds=5,prelaunch_seconds=30)
    plan=dict(schema="hepta.root-law-bias.source-plan.v1",files=files,locations=locations,
        plan=dict(science=science),limits=dict(science=limits),new_c_LP_model_qualification_executions=0)
    plan_pin=write(a.source_plan,encoded(plan))
    for name,pin in files.items():
        read(a.target_root/name,pin)
    need({str(p.relative_to(a.target_root)) for p in a.target_root.rglob("*") if p.is_file()}==set(files),
         "complete_unexecuted_S3_source_tree")
    print(json.dumps(dict(files=len(files),source_plan=plan_pin,byte_and_AST_only=True,
        new_cost_vectors=0,new_LPs=0,new_models=0,new_qualifications=0),sort_keys=True))


if __name__=="__main__":
    main()
