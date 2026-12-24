"""Create-only baseline-reuse assembly using the unchanged bounded byte/AST assembler helpers."""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import stat
import time
import argparse

BEGAN=time.monotonic()
PRIOR_SHA="9016d360fd32af2620b795b42aceee111e195e08a1633d382cb0a8068f0c98c8"
HELPER_RESERVED_BYTES=18769
helper_read=dict(reserved_bytes=HELPER_RESERVED_BYTES,opened=False,complete=False)
prior_path=Path(__file__).resolve(strict=True).parent/"assemble_strict_endpoint.py"
prior_stat=prior_path.lstat()
if (prior_path.resolve(strict=True)!=prior_path or not stat.S_ISREG(prior_stat.st_mode)
        or prior_stat.st_nlink!=1 or prior_stat.st_size!=18768):
    raise ValueError("ordinary_fixed_assembly_helper")
with prior_path.open("rb") as stream:
    helper_read["opened"]=True
    prior_raw=stream.read(HELPER_RESERVED_BYTES)
if len(prior_raw)!=18768 or hashlib.sha256(prior_raw).hexdigest()!=PRIOR_SHA:
    raise ValueError("unchanged_bounded_assembly_helper")
after_stat=prior_path.lstat()
if any(getattr(prior_stat,k)!=getattr(after_stat,k) for k in
       ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")):
    raise ValueError("stable_pinned_assembly_helper")
helper_read.update(path=str(prior_path),read_bytes=len(prior_raw),complete=True,
                   identity=dict(bytes=len(prior_raw),sha256=PRIOR_SHA))
spec=importlib.util.spec_from_file_location("baseline_reuse_assembly_prior",prior_path)
prior=importlib.util.module_from_spec(spec)
exec(compile(prior_raw,str(prior_path),"exec"),prior.__dict__)
prior.START=BEGAN
prior.reads.append(helper_read)
prior.read_reserved=HELPER_RESERVED_BYTES
START,MAX_OUTPUT,reads,written=prior.START,prior.MAX_OUTPUT,prior.reads,prior.written
need,check,raw_json,encoded,identity,read,write,safe_name=(
    prior.need,prior.check,prior.raw_json,prior.encoded,prior.identity,prior.read,prior.write,prior.safe_name)
consumer_constants,mechanical_contract=prior.consumer_constants,prior.mechanical_contract

def main():
    p=argparse.ArgumentParser()
    for key in ("review-root","direction-receipt","boundary-receipt","boundary-result"):
        p.add_argument("--"+key,type=Path,required=True)
    for key in ("manifest-sha256","direction-receipt-sha256","boundary-receipt-sha256",
                "boundary-result-sha256"):
        p.add_argument("--"+key,required=True)
    a=p.parse_args();cpu=time.process_time_ns();made=False
    need(__debug__ and sys.flags.isolated==sys.flags.no_site==1 and sys.flags.dont_write_bytecode==1,
         "isolated_assert_enabled_bytes_only_assembly")
    need(Path(__file__).resolve(strict=True)==a.review_root/"assemble_reuse.py",
         "fixed_assembly_entry_location")
    manifest_raw,manifest_pin=read(a.review_root/"MANIFEST.json")
    need(manifest_pin["sha256"]==a.manifest_sha256,"frozen_review_manifest")
    review=raw_json(manifest_raw);source={}
    for name,pin in review["files"].items():
        safe_name(name);source[name]=read(a.review_root/name,pin)[0]
    need("assemble_reuse.py" in source and "INPUT_BINDINGS.json" in source,
         "complete_review_bundle")
    binding=raw_json(source["INPUT_BINDINGS.json"])
    need(binding["schema"]=="hepta.strict-margin.endpoint-input-bindings.v1"
         and binding["new_scientific_executions"]==0,"source_only_binding")
    target=Path(binding["locations"]["frozen_root"]);owned=target.parent
    need(owned.is_absolute() and owned.parent.resolve(strict=True)==owned.parent
         and not owned.exists() and not owned.is_symlink(),"new_owned_runtime_root")
    outputs=[binding["locations"][key] for key in
             ("metadata_output","metadata_cache","science_prelaunch_output","science_prelaunch_cache")]
    outputs+=list(binding["locations"]["science"].values())
    need(len(outputs)==len(set(outputs))==7 and all(Path(v).parent==owned for v in outputs)
         and Path(binding["source_plan"])==owned/"SOURCE_PLAN.json","fixed_separate_runtime_locations")
    for name in outputs+[str(target),binding["source_plan"],str(owned/"ASSEMBLY_RESULT.json")]:
        need(not Path(name).exists() and not Path(name).is_symlink(),"no_existing_assembly_output")
    base=Path(binding["base"]["path"])
    raw,_=read(base/"SOURCE_FREEZE.json",binding["base"]["freeze"]);old=raw_json(raw)
    need(old["schema"]=="hepta.root-law-bias.freeze.v1","original_complete_source_freeze")
    files={}
    for name,pin in old["files"].items():
        if (name.startswith(("source/","execution/")) and name!="execution/RUNTIME_EXTRA.json") or name=="SOURCE_BINDINGS.json":
            files[name]=source[name] if name in source else read(base/name,pin)[0]
    legacy_raw,_=read(base/"MECHANICAL_REFERENCES.json",old["files"]["MECHANICAL_REFERENCES.json"])
    need(binding["mechanical_contract"]["legacy_file"]=="MECHANICAL_REFERENCES.json"
         and binding["mechanical_contract"]["strict_audit_file"]=="STRICT_MECHANICAL_REFERENCES.json"
         and identity(legacy_raw)==binding["mechanical_contract"]["legacy_identity"]
         and identity(files["execution/upstream.py"])==binding["mechanical_contract"]["inherited_consumer_identity"]
         and identity(source["STRICT_MECHANICAL_REFERENCES.json"])==binding["mechanical_contract"]["strict_audit_identity"]
         and source["MECHANICAL_REFERENCES.json"]==legacy_raw
         and "STRICT_MECHANICAL_REFERENCES.json" in source
         and identity(source["execution/upstream.py"])==binding["mechanical_contract"]["inherited_consumer_identity"],
         "preserved_legacy_map_and_consumer_namespace")
    need(raw_json(files["SOURCE_BINDINGS.json"])==binding["old_inputs_unchanged"],
         "same_ten_original_input_and_model_bindings")
    supplied={}
    for key in ("direction_receipt","boundary_receipt","boundary_result"):
        raw,pin=read(getattr(a,key))
        need(pin["sha256"]==getattr(a,key+"_sha256"),"fixed_actual_"+key)
        supplied[key]=(raw,raw_json(raw),pin)
    parent_raw,parent_pin=read(binding["parent_result"]["path"],binding["parent_result"])
    parent=raw_json(parent_raw);receipt=supplied["direction_receipt"][1]
    need(receipt["schema"]=="hepta.strict-margin.direction-publication-receipt.v1"
         and receipt["complete_direction_preparation"] is receipt["source_and_runtime_unchanged"] is True
         and all(type(receipt[k]) is int and receipt[k]==0 for k in
             ("child_exit_code","parent_exit_code","actual_H_exit_code","actual_ref_exit_code"))
         and all(receipt[k] is True for k in ("output_complete","output_durable",
             "terminal_publication_confirmed","stdout_eof","stderr_eof","all_content_and_blob_equal"))
         and receipt["kernel_final_waitid"]=="ECHILD"
         and receipt["publication"]==receipt["actual_ref_commit"]
         and receipt["parent_result"]==parent_pin
         and receipt["files"]==binding["direction_files"],"actual_published_strict_S2_receipt")
    need(parent["schema"]=="hepta.strict-margin.direction-parent.v1" and parent["passed"] is True
         and parent["phase"]=="directions" and parent["first_error"] is None
         and parent["child_exit_code"]==0 and parent["timed_out"] is False
         and parent["before"]==parent["after"] and parent["source_and_runtime_unchanged"] is True
         and parent["adopted"]["complete"] is True and parent["adopted"]["final_waitid"]=="ECHILD",
         "actual_complete_strict_S2_parent")
    boundary=supplied["boundary_receipt"][1];result=supplied["boundary_result"][1]
    bound={name:{k:pin[k] for k in ("bytes","sha256")} for name,pin in review["files"].items()}
    need(boundary["schema"]=="hepta.strict-margin.endpoint-boundary-receipt.v1"
         and boundary["passed"] is True and type(boundary["actual_H_exit_code"]) is int
         and boundary["actual_H_exit_code"]==0
         and all(boundary[k] is True for k in ("output_complete","output_durable",
             "terminal_publication_confirmed","stdout_eof","stderr_eof"))
         and boundary["result_identity"]==supplied["boundary_result"][2]
         and boundary["source_files"]==bound and result["source_files"]==bound
         and result["source_manifest_sha256"]==a.manifest_sha256
         and result["schema"]=="hepta.strict-margin.endpoint-boundary-result.v1"
         and result["passed"] is True and result["failure"] is None
         and len(result["cases"])==len({v["name"] for v in result["cases"]})==115
         and [v["name"] for v in result["cases"]]==raw_json(source["BOUNDARY_PLAN.json"])["case_names"]
         and result["legacy_case_names"]==raw_json(source["BOUNDARY_PLAN.json"])["case_names"][:70]
         and result["stage_case_names"]==raw_json(source["BOUNDARY_PLAN.json"])["case_names"][70:88]
         and result["cache_case_names"]==raw_json(source["BOUNDARY_PLAN.json"])["case_names"][88:]
         and all(v["expected_error"]==raw_json(source["BOUNDARY_PLAN.json"])["cache_expected_errors"].get(v["name"])
                 and (v["name"] not in raw_json(source["BOUNDARY_PLAN.json"])["cache_expected_errors"] or
                      v["rejection"]["message"]==v["expected_error"]) for v in result["cases"])
         and all(v["expected"]==("raises_ValueError" if v["name"] in
                 raw_json(source["BOUNDARY_PLAN.json"])["raises_ValueError"] else "predicate_true")
                 for v in result["cases"])
         and all(v["passed"] is True for v in result["cases"]),"actual_all_finite_boundaries")
    need(all(type(result[k]) is int and result[k]==0 for k in
             ("model_calls","reverse_API_calls","LP_solves","NPZ_decodes","original_inputs_read","real_endpoint_calls")),
         "finite_boundaries_no_scientific_replay")
    files.update(source);files["S3_REVIEW_SOURCE.json"]=manifest_raw
    files["qualification/STRICT_ENDPOINT_BOUNDARY_RECEIPT.json"]=supplied["boundary_receipt"][0]
    files["qualification/STRICT_ENDPOINT_BOUNDARY_RESULT.json"]=supplied["boundary_result"][0]
    directions={}
    for name,pin in binding["direction_files"].items():
        safe_name(name);raw,observed=read(Path(binding["direction_root"])/name,pin)
        files["fixed_directions/"+name]=raw;directions["fixed_directions/"+name]=observed
    for name,pin in binding["original_references"].items():
        safe_name(name);raw,observed=read(pin["path"],pin)
        files["fixed_references/"+name]=raw;directions["fixed_references/"+name]=observed
    for name,raw,pin in (("PUBLICATION.json",supplied["direction_receipt"][0],supplied["direction_receipt"][2]),
                         ("PARENT_RESULT.json",parent_raw,parent_pin)):
        files["fixed_directions/"+name]=raw;directions["fixed_directions/"+name]=pin
    need(len(directions)==32,"all_27_new_and_three_original_and_two_control_documents")
    files["fixed_directions/INDEX.json"]=encoded(dict(schema="hepta.strict-margin.endpoint-direction-index.v1",
        files=directions,no_new_model_or_LP_execution=True))
    legacy=raw_json(files["MECHANICAL_REFERENCES.json"])
    audit=raw_json(files["STRICT_MECHANICAL_REFERENCES.json"]);origins={}
    for mapping,key in ((legacy,"path"),(audit,"origin")):
        for row in mapping["files"].values():
            _,found=read(Path(row[key]),{k:row[k] for k in ("bytes","sha256")})
            need(row[key] not in origins or origins[row[key]]==found,"consistent_mechanical_origin")
            origins[row[key]]=found
    mechanical=mechanical_contract(consumer_constants(files["execution/upstream.py"]),legacy,audit,
        {name:identity(raw) for name,raw in files.items()},origins)
    need(sum(len(raw) for raw in files.values())<MAX_OUTPUT//2,"bounded_assembled_source")
    for name,raw in files.items():
        safe_name(name)
        if name.endswith(".py"):ast.parse(raw.decode("utf-8"),filename=name)
    disk=os.statvfs(owned.parent)
    need(disk.f_bavail*disk.f_frsize>=64<<20,"assembly_start_free")
    owned.mkdir();made=True;target.mkdir()
    current={}
    for name,raw in sorted(files.items()):
        destination=target/name;destination.parent.mkdir(parents=True,exist_ok=True)
        current[name]=write(destination,raw)
    science=raw_json(files["WORK_PLAN.proposed.json"])
    limits=dict(science["limits_proposed"],leader_wait_seconds=5,adopted_wait_seconds=5,prelaunch_seconds=30)
    plan=dict(schema="hepta.root-law-bias.source-plan.v1",files=current,locations=binding["locations"],
        plan=dict(science=science),limits=dict(science=limits),new_c_LP_model_qualification_executions=0)
    plan_pin=write(Path(binding["source_plan"]),encoded(plan))
    need({str(p.relative_to(target)) for p in target.rglob("*") if p.is_file()}==set(current),
         "complete_assembled_source_inventory")
    for name,pin in current.items():read(target/name,pin)
    report=dict(schema="hepta.baseline-reuse.endpoint-assembly-result.v1",passed=True,
        source_plan=plan_pin,assembled_files=len(current),assembled_bytes=sum(v["bytes"] for v in current.values()),
        post_metadata_expected_files=len(current)+2,source_files=current,
        read_records=reads.copy(),reserved_read_bytes=prior.read_reserved,
        input_and_readback_actual_bytes=sum(v.get("read_bytes",0) for v in reads),
        written_bytes_before_result=sum(written.values()),cpu_before_result_ns=time.process_time_ns()-cpu,
        wall_before_result_ns=int((time.monotonic()-START)*1000000000),
        actual_qualification_result=supplied["boundary_result"][2],actual_direction_parent=parent_pin,
        mechanical_compatibility_before_write=mechanical,
        new_models=0,new_LPs=0,new_gradients=0,new_qualifications=0,AST_and_bytes_only=True)
    result_pin=write(owned/"ASSEMBLY_RESULT.json",encoded(report))
    check(owned)
    print(json.dumps(dict(passed=True,files=len(current),post_metadata_expected_files=len(current)+2,
                          source_plan=plan_pin,result=result_pin),sort_keys=True),flush=True)
    check(owned)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
