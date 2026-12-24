"""Thin create-only materialization using the existing bounded byte/AST helpers."""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time
import argparse

BEGAN=time.monotonic()
HELPER_BYTES=18768
HELPER_SHA="9016d360fd32af2620b795b42aceee111e195e08a1633d382cb0a8068f0c98c8"
helper_path=Path(__file__).resolve(strict=True).parent/"assemble_strict_endpoint.py"
before=helper_path.lstat()
if (helper_path.resolve(strict=True)!=helper_path or not stat.S_ISREG(before.st_mode)
        or before.st_nlink!=1 or before.st_size!=HELPER_BYTES):raise ValueError("fixed_byte_helper")
with helper_path.open("rb") as stream:helper_raw=stream.read(HELPER_BYTES+1)
after=helper_path.lstat()
if (len(helper_raw)!=HELPER_BYTES or hashlib.sha256(helper_raw).hexdigest()!=HELPER_SHA
        or any(getattr(before,k)!=getattr(after,k) for k in
               ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_nlink","st_mode"))):
    raise ValueError("same_helper_bytes")
spec=importlib.util.spec_from_file_location("e96_byte_assembly_prior",helper_path)
prior=importlib.util.module_from_spec(spec)
exec(compile(helper_raw,str(helper_path),"exec"),prior.__dict__)
prior.START=BEGAN
prior.MAX_READS=768
prior.read_reserved=HELPER_BYTES+1
prior.reads.append(dict(path=str(helper_path),reserved_bytes=HELPER_BYTES+1,
    read_bytes=HELPER_BYTES,opened=True,complete=True,identity=dict(bytes=HELPER_BYTES,sha256=HELPER_SHA)))
need,check,read,write,encoded,identity,raw_json,safe_name=(prior.need,prior.check,prior.read,
    prior.write,prior.encoded,prior.identity,prior.raw_json,prior.safe_name)


def main():
    p=argparse.ArgumentParser()
    for key in ("review-root","prerequisites","epoch-bindings"):p.add_argument("--"+key,type=Path,required=True)
    for key in ("manifest-sha256","prerequisites-sha256","epoch-bindings-sha256"):p.add_argument("--"+key,required=True)
    a=p.parse_args();cpu=time.process_time_ns()
    need(__debug__ and sys.flags.isolated==sys.flags.no_site==1 and sys.flags.dont_write_bytecode==1,
         "isolated_source_only_assembly")
    need(Path(__file__).resolve(strict=True)==a.review_root/"assemble_pure_interior.py","fixed_assembly_entry")
    manifest_raw,manifest_pin=read(a.review_root/"SOURCE_MANIFEST.json")
    need(manifest_pin["sha256"]==a.manifest_sha256 and len(manifest_raw)<=65536,"published_review_manifest")
    review=raw_json(manifest_raw);source={}
    for name,pin in review["files"].items():
        safe_name(name);source[name]=read(a.review_root/name,pin)[0]
    need(len(source)<=32 and sum(len(v) for v in source.values())<=512<<10,"small_review_bundle")
    mapping=raw_json(source["MATERIALIZATION_MAP.json"])
    need(mapping["schema"]=="hepta.e96.pure-interior.materialization-map.v1"
         and mapping["limits"]["read_attempts"]==prior.MAX_READS==768
         and mapping["limits"]["read_reserved_bytes"]==prior.MAX_IO==32<<20
         and mapping["limits"]["assembly_total_write_bytes"]==prior.MAX_OUTPUT==8<<20,
         "explicit_new_read_count_and_unchanged_total_byte_caps")
    loc=mapping["locations"];target=Path(loc["frozen_root"]);owned=target.parent
    need(owned.is_absolute() and owned.parent.resolve(strict=True)==owned.parent
         and not owned.exists() and not owned.is_symlink(),"new_owned_runtime_root")
    outputs=[loc[n] for n in ("metadata_output","metadata_cache","science_prelaunch_output","science_prelaunch_cache")]
    outputs+=list(loc["science"].values())
    outputs+=[loc[n] for n in ("state_qualification_output","state_qualification_cache")]
    need(len(outputs)==len(set(outputs))==9 and all(Path(v).parent==owned for v in outputs),
         "fixed_separate_stage_locations")
    files={}
    for destination,pin in mapping["external"].items():
        safe_name(destination);files[destination]=read(Path(pin["path"]),pin)[0]
    for destination,name in mapping["local"].items():
        safe_name(destination);need(destination not in files,"unique_local_destination")
        files[destination]=source[name]
    epoch_raw,epoch_pin=read(a.epoch_bindings)
    need(epoch_pin["sha256"]==a.epoch_bindings_sha256 and len(epoch_raw)<=65536,
         "actual_bounded_epoch_binding")
    adapter=importlib.util.module_from_spec(importlib.util.spec_from_file_location(
        "pure_epoch_materialization",a.review_root/"epoch_materialization.py"))
    exec(compile(source["epoch_materialization.py"],str(a.review_root/"epoch_materialization.py"),"exec"),
         adapter.__dict__)
    runtime_raw,epoch_observed=adapter.bind_epoch(prior,epoch_raw)
    need(mapping["dynamic_epoch_targets"]==["execution/RUNTIME.json","execution/EPOCH_BINDINGS.json"]
         and all(n not in files for n in mapping["dynamic_epoch_targets"]),"exact_two_dynamic_epoch_inputs")
    files["execution/RUNTIME.json"]=runtime_raw
    files["execution/EPOCH_BINDINGS.json"]=epoch_raw
    inputs=raw_json(files[mapping["data_plan_file"]])
    need(inputs["schema"]=="hepta.e96.pure-interior.endpoint-inputs.v1"
         and mapping["data_count"]==len(inputs["data"])==73
         and inputs["one_pass_bytes"]==sum(v["bytes"] for v in inputs["data"].values())
             ==mapping["data_bytes"]==16004773 and mapping["materialized_data_files"]==0,
         "seventy_three_exact_external_documents_not_materialized")
    need(all(Path(v["path"]).is_absolute() and not Path(v["path"]).is_relative_to(owned)
             for v in inputs["data"].values()),"external_read_only_word_evidence")
    packet,packet_pin=read(a.prerequisites)
    need(packet_pin["sha256"]==a.prerequisites_sha256 and len(packet)<=65536,
         "actual_small_prerequisite_packet")
    files["ACTUAL_PREREQUISITES.json"]=packet
    files["E96_REVIEW_SOURCE.json"]=manifest_raw
    local={n:identity(v) for n,v in files.items()}
    need(len(files)==mapping["expected_assembled_files"]==108
         and sum(len(v) for v in files.values())<=mapping["limits"]["frozen_payload_bytes"]==7<<20,
         "explicit_bounded_source_payload_without_old_candidate_data")
    def doc(path,pin):
        if path.is_relative_to(target):
            raw=files[str(path.relative_to(target))]
            observed=identity(raw)
            need(observed=={k:pin[k] for k in ("bytes","sha256")},"in_memory_declared_document")
        else:
            raw,observed=read(path,pin)
        return raw_json(raw),observed
    module=importlib.util.module_from_spec(importlib.util.spec_from_file_location(
        "e96_prerequisite_source_only",target/"execution/e96_prerequisites.py"))
    exec(compile(files["execution/e96_prerequisites.py"],str(target/"execution/e96_prerequisites.py"),"exec"),
         module.__dict__)
    qualified=module.check(target,raw_json(packet),local,doc,raw_json(files["PREREQUISITE_POLICY.json"]))
    legacy=raw_json(files["MECHANICAL_REFERENCES.json"]);audit=raw_json(files["STRICT_MECHANICAL_REFERENCES.json"])
    origins={}
    for table,key in ((legacy,"path"),(audit,"origin")):
        for row in table["files"].values():
            _,pin=read(Path(row[key]),{k:row[k] for k in ("bytes","sha256")})
            need(row[key] not in origins or origins[row[key]]==pin,"same_mechanical_origin")
            origins[row[key]]=pin
    mechanical=adapter.mechanical_contract(prior,prior.consumer_constants(files["execution/upstream.py"]),
        legacy,audit,local,origins,identity(runtime_raw))
    for name,raw in files.items():
        safe_name(name)
        if name.endswith(".py"):ast.parse(raw.decode("utf-8"),filename=name)
    disk=os.statvfs(owned.parent);need(disk.f_bavail*disk.f_frsize>=64<<20,"assembly_start_free")
    owned.mkdir(exist_ok=False);target.mkdir(exist_ok=False);current={}
    for name,raw in sorted(files.items()):
        path=target/name;path.parent.mkdir(parents=True,exist_ok=True);current[name]=write(path,raw)
    science=raw_json(files["WORK_PLAN.proposed.json"])
    limits=dict(science["limits_proposed"],leader_wait_seconds=5,adopted_wait_seconds=5,prelaunch_seconds=30)
    plan=dict(schema="hepta.root-law-bias.source-plan.v1",files=current,locations=loc,
        plan=dict(science=science),limits=dict(science=limits),expected_post_metadata_files=len(current)+2,
        new_c_LP_model_qualification_executions=0)
    plan_raw=encoded(plan);need(len(plan_raw)<=131072,"bounded_SOURCE_PLAN")
    plan_pin=write(owned/"SOURCE_PLAN.json",plan_raw)
    need({str(p.relative_to(target)) for p in target.rglob("*") if p.is_file()}==set(current),
         "exact_materialized_source_and_data_set")
    for name,pin in current.items():read(target/name,pin)
    again=module.check(target,raw_json(packet),local,doc,raw_json(files["PREREQUISITE_POLICY.json"]))
    need(qualified==again,"external_qualification_records_unchanged")
    final_runtime,final_epoch=adapter.bind_epoch(prior,epoch_raw)
    need(final_runtime==runtime_raw and final_epoch==epoch_observed,"epoch_metadata_source_pins_unchanged")
    report=dict(schema="hepta.e96.pure-interior-endpoint-assembly-result.v1",passed=True,source_plan=plan_pin,
        assembled_files=len(current),assembled_bytes=sum(v["bytes"] for v in current.values()),
        post_metadata_expected_files=len(current)+2,source_files=current,
        external_qualification_records=qualified,mechanical_compatibility=mechanical,
        external_word_documents_not_copied=73,same_source_state_qualification_pending=True,
        runtime_epoch_metadata=epoch_observed,complete_runtime_admission_pending_metadata=True,
        read_records=list(prior.reads),reserved_read_bytes_before_RESULT=prior.read_reserved,
        actual_read_bytes_before_RESULT=sum(v.get("read_bytes",0) for v in prior.reads),
        written_bytes_before_RESULT=sum(prior.written.values()),
        cpu_before_RESULT_ns=time.process_time_ns()-cpu,wall_before_RESULT_ns=int((time.monotonic()-BEGAN)*1e9),
        new_models=0,new_AD=0,new_LPs=0,new_rank_or_word_construction=0,new_qualifications=0,AST_and_bytes_only=True)
    raw=encoded(report);need(len(raw)<=524288,"bounded_assembly_RESULT")
    result_pin=write(owned/"ASSEMBLY_RESULT.json",raw);check(owned)
    print(json.dumps(dict(passed=True,source_plan=plan_pin,result=result_pin,files=len(current),
        post_metadata_expected_files=len(current)+2,final_read_calls=len(prior.reads),
        final_read_reserved_bytes=prior.read_reserved,
        final_read_bytes=sum(v.get("read_bytes",0) for v in prior.reads),
        final_written_bytes=sum(prior.written.values())),sort_keys=True),flush=True)
    check(owned)
    return 0


if __name__=="__main__":
    try:raise SystemExit(main())
    except Exception as error:
        print(json.dumps(dict(passed=False,error=dict(type=type(error).__name__,message=str(error)),
            read_records=prior.reads,reserved_read_bytes=prior.read_reserved,
            written_bytes=sum(prior.written.values()),no_automatic_retry=True),sort_keys=True),flush=True)
        raise
