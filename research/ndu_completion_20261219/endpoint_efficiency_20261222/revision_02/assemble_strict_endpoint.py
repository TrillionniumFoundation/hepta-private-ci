"""Create-only bytes/AST assembly; never imports a research module or executes a model."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

START=time.monotonic()
MAX_IO=32<<20
MAX_READS=512
MAX_OUTPUT=8<<20
reads=[]
written={}
read_reserved=0

def need(ok,name):
    if not ok:raise ValueError(name)

def check(path):
    need(time.monotonic()-START<105,"assembly_cooperative_deadline")
    disk=os.statvfs(path)
    need(disk.f_bavail*disk.f_frsize>=32<<20,"assembly_keep_free")

def raw_json(raw):
    def pairs(items):
        result={}
        for key,value in items:
            need(type(key) is str and key not in result,"unique_assembly_JSON_key")
            result[key]=value
        return result
    def bad(value):raise ValueError("nonfinite_assembly_JSON:"+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def read(path,pin=None):
    global read_reserved
    path=Path(path);check(path.parent)
    upper=(1<<20) if pin is None else pin["bytes"]
    need(type(upper) is int and 0<=upper<=1<<20 and len(reads)<MAX_READS
         and read_reserved+upper+1<=MAX_IO,"assembly_pre_read_budget")
    read_reserved+=upper+1
    row=dict(path=str(path),reserved_bytes=upper+1,opened=False,complete=False)
    reads.append(row)
    need(path.is_absolute() and path.resolve(strict=True)==path,"canonical_assembly_input")
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=upper,
         "bounded_single_link_assembly_input")
    with path.open("rb") as stream:
        row["opened"]=True;raw=stream.read(upper+1)
    row["read_bytes"]=len(raw);after=path.lstat()
    need(len(raw)<=upper and len(raw)==before.st_size
         and all(getattr(before,k)==getattr(after,k) for k in
             ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_nlink","st_mode")),
         "stable_complete_assembly_bytes")
    observed=identity(raw)
    need(pin is None or observed=={k:pin[k] for k in ("bytes","sha256")},"fixed_assembly_input_identity")
    row.update(complete=True,identity=observed);check(path.parent)
    return raw,observed

def write(path,raw):
    path=Path(path);check(path.parent)
    need(len(raw)<=1<<20 and sum(written.values())+len(raw)<=MAX_OUTPUT,"assembly_output_budget")
    with path.open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    written[str(path)]=len(raw)
    check(path.parent)
    again,pin=read(path,identity(raw))
    need(again==raw,"full_created_bytes_readback")
    return pin

def safe_name(name):
    path=Path(name)
    need(type(name) is str and not path.is_absolute() and str(path)==name
         and name and ".." not in path.parts,"safe_source_relative_name")

LEGACY_MECHANICAL_TARGETS=tuple(json.loads("[\"SOURCE_BINDINGS.json\",\"execution/RUNTIME.json\",\"execution/legacy_gate.py\",\"execution/ownership.py\",\"execution/parent_complete_outputs.py\",\"execution/runtime_extra.py\",\"source/bias_edit.py\",\"source/bias_fit.py\",\"source/bridge_io.py\",\"source/directed_path.py\",\"source/endpoint_law.py\",\"source/endpoint_metrics.py\",\"source/endpoint_row.py\",\"source/exact_law.py\",\"source/forward_ledger.py\",\"source/pinned_inputs.py\",\"source/references/interval_math.py\",\"source/references/model.py\",\"source/references/positive_midpoint.py\",\"source/row_evidence.py\",\"source/row_metrics.py\",\"source/row_ops.py\",\"source/weight_inputs.py\",\"source/weight_witness.py\"]"))
STRICT_MECHANICAL_TARGETS=tuple(json.loads("[\"RUNTIME_BINDINGS.json\",\"source/backtrack_work.py\",\"source/candidate_gate.py\",\"source/direction_certificate.py\",\"source/exact_cost.py\",\"source/hard_mac_actual.py\",\"source/margin_certificate.py\",\"source/strict_slots.py\"]"))
MECHANICAL_PARENT="82a5a6a41519e2356634ab5581c535e49716730f"
MECHANICAL_FREEZE="/home/qian-qi/.cache/ndu-image-head-weight-proposal-282018167c22-v1/frozen_v1/SOURCE_FREEZE.json"
MECHANICAL_SHA="efbfae444f74b1f22197d2e469211c94d023293fa09134dedcc846e0b2e17070"

def consumer_constants(raw):
    tree=ast.parse(raw.decode("utf-8"),filename="execution/upstream.py")
    found={}
    for node in tree.body:
        if isinstance(node,ast.Assign):
            for target in node.targets:
                if isinstance(target,ast.Name) and target.id in ("PARENT","PARENT_FREEZE","PARENT_SHA"):
                    need(target.id not in found,"unique_mechanical_consumer_constant")
                    value=ast.literal_eval(node.value)
                    need(type(value) is str,"literal_mechanical_consumer_constant")
                    found[target.id]=value
    need(set(found)=={"PARENT","PARENT_FREEZE","PARENT_SHA"},"complete_mechanical_consumer_constants")
    return found

def mechanical_contract(consumer,legacy,audit,local_pins,origin_pins):
    need(consumer==dict(PARENT=MECHANICAL_PARENT,PARENT_FREEZE=MECHANICAL_FREEZE,PARENT_SHA=MECHANICAL_SHA),
         "unchanged_original_mechanical_consumer")
    need(legacy["schema"]=="hepta.root-law-bias.mechanical.v1"
         and legacy["parent_commit"]==consumer["PARENT"]
         and legacy["parent_freeze_sha256"]==consumer["PARENT_SHA"]
         and set(legacy["files"])==set(LEGACY_MECHANICAL_TARGETS),"original_24_mechanical_contract")
    parent=Path(consumer["PARENT_FREEZE"]).parent
    observed={}
    for name,row in legacy["files"].items():
        need(type(row) is dict and set(row)=={"path","bytes","sha256"},"legacy_mechanical_row_schema")
        original=Path(row["path"]);safe_name(name)
        need(original.is_absolute() and original.is_relative_to(parent)
             and ".." not in original.parts,"legacy_mechanical_origin_scope")
        pin={k:row[k] for k in ("bytes","sha256")}
        need(type(pin["bytes"]) is int and pin["bytes"]>=0 and type(pin["sha256"]) is str
             and len(pin["sha256"])==64 and all(c in "0123456789abcdef" for c in pin["sha256"])
             and local_pins[name]==pin and origin_pins[str(original)]==pin,
             "legacy_mechanical_actual_bytes:"+name)
        observed[name]=dict(origin=str(original),identity=pin)
    need(audit["schema"]=="hepta.strict-margin.endpoint-mechanical-references.v1"
         and type(audit["executed_research_modules"]) is int and audit["executed_research_modules"]==0
         and set(audit["files"])==set(STRICT_MECHANICAL_TARGETS),"separate_strict_8_audit_contract")
    audited={}
    for name,row in audit["files"].items():
        need(type(row) is dict and {"origin","bytes","sha256","publication"}<=set(row)
             and set(row)<={"origin","bytes","sha256","publication","scope"},"strict_origin_row_schema")
        origin=Path(row["origin"]);safe_name(name)
        need(origin.is_absolute() and ".." not in origin.parts,"strict_origin_absolute_path")
        pin={k:row[k] for k in ("bytes","sha256")}
        need(type(pin["bytes"]) is int and pin["bytes"]>=0 and type(pin["sha256"]) is str
             and len(pin["sha256"])==64 and all(c in "0123456789abcdef" for c in pin["sha256"])
             and local_pins[name]==pin and origin_pins[str(origin)]==pin,
             "strict_audit_actual_bytes:"+name)
        audited[name]=dict(origin=str(origin),identity=pin,publication=row["publication"])
    need(set(observed).isdisjoint(audited),"separate_legacy_and_strict_target_sets")
    return dict(legacy_count=len(observed),strict_audit_count=len(audited),
        legacy_sources=observed,strict_audit_sources=audited,
        inherited_upstream_validator_unchanged=True,model_calls=0,LP_solves=0)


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
    need(Path(__file__).resolve(strict=True)==a.review_root/"assemble_strict_endpoint.py",
         "fixed_assembly_entry_location")
    manifest_raw,manifest_pin=read(a.review_root/"MANIFEST.json")
    need(manifest_pin["sha256"]==a.manifest_sha256,"frozen_review_manifest")
    review=raw_json(manifest_raw);source={}
    for name,pin in review["files"].items():
        safe_name(name);source[name]=read(a.review_root/name,pin)[0]
    need("assemble_strict_endpoint.py" in source and "INPUT_BINDINGS.json" in source,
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
            files[name]=read(base/name,pin)[0]
    legacy_raw,_=read(base/"MECHANICAL_REFERENCES.json",old["files"]["MECHANICAL_REFERENCES.json"])
    need(binding["mechanical_contract"]["legacy_file"]=="MECHANICAL_REFERENCES.json"
         and binding["mechanical_contract"]["strict_audit_file"]=="STRICT_MECHANICAL_REFERENCES.json"
         and identity(legacy_raw)==binding["mechanical_contract"]["legacy_identity"]
         and identity(files["execution/upstream.py"])==binding["mechanical_contract"]["inherited_consumer_identity"]
         and identity(source["STRICT_MECHANICAL_REFERENCES.json"])==binding["mechanical_contract"]["strict_audit_identity"]
         and source["MECHANICAL_REFERENCES.json"]==legacy_raw
         and "STRICT_MECHANICAL_REFERENCES.json" in source
         and "execution/upstream.py" not in source,"preserved_legacy_map_and_consumer_namespace")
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
         and len(result["cases"])==len({v["name"] for v in result["cases"]})==70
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
    report=dict(schema="hepta.strict-margin.endpoint-assembly-result.v1",passed=True,
        source_plan=plan_pin,assembled_files=len(current),assembled_bytes=sum(v["bytes"] for v in current.values()),
        post_metadata_expected_files=len(current)+2,source_files=current,
        read_records=reads.copy(),reserved_read_bytes=read_reserved,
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
