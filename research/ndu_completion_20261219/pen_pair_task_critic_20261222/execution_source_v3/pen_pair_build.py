"""Two genuine Cargo artifacts plus eight wire tests, using the original PEN preparation/Owner."""
from pathlib import Path
import json
import os
import re
import byte_inputs as bio
import build_profile
import pen_prepare
import pen_checks
import worker_checks as checks

NAMES=tuple("wire_tests::"+n for n in (
    "fixed_teacher_shape_is_admitted_without_forward","label_field_is_not_an_inference_input",
    "missing_teacher_row_is_rejected","outside_raw_coordinate_domain_is_rejected",
    "alternative_model_bytes_are_rejected","zero_data_identity_is_rejected",
    "request_pin_is_not_self_declared","failed_prefix_serialization_keeps_the_first_error"))
BINARY="hepta-pen-pair-experiment"
OVERLAYS={"hepta-pen-pair-experiment.rs":"codex-rs/hepta-neuron/src/bin/hepta-pen-pair-experiment.rs",
          "pen_pair_policy.rs":"codex-rs/hepta-neuron/src/bin/pen_pair_support/mod.rs"}

ARTIFACT_NAMES=("inference","wire_tests")
ARTIFACT_COPY_CAP=16*1024**2

def retain_artifact(path,key,output,work,retention,deadline,meter):
    """Preserve the first complete Cargo bytes in two fixed, independent files."""
    destination=output/"execution_artifacts"/key
    row=dict(name=key,path=str(destination),source_path=str(path),reserved_bytes=0,
             source_pin=None,source_metadata=None,pin=None,metadata=None,complete=False,first_error=None)
    bio.require(key in ARTIFACT_NAMES and len(retention["attempts"])<2 and
        all(r["name"]!=key for r in retention["attempts"]),"two_unique_retained_artifacts")
    retention["attempts"].append(row)
    try:
        bio.check_time(deadline)
        size=path.lstat().st_size
        bio.require(0<size<=ARTIFACT_COPY_CAP-retention["reserved_bytes"],
                    "retained_artifact_aggregate_16_MiB")
        bio.require(size<=meter.aggregate_limit-meter.sample(output,deadline,strict=True),
                    "retained_artifact_disk_reservation")
        retention["reserved_bytes"]+=size;row["reserved_bytes"]=size
        p,raw,metadata=bio.read_file(path,deadline,size,keep=True)
        bio.require(p["bytes"]==size,"retained_source_size")
        row.update(source_pin=p,source_metadata=metadata)
        saved=pen_prepare.materialize(destination,raw,"100755",output,work,deadline)
        written=work["writes"][-1]
        bio.require(saved=={**p,"mode":"100755"} and written["path"]==str(destination)
            and written["complete"] is True,"retained_executable_full_readback")
        current=written["metadata"]
        bio.require(current[:2]!=metadata[:2] and current[5]==1 and
            current[2]&0o7777==0o755 and os.access(destination,os.X_OK),
            "independent_regular_executable_inode")
        row.update(pin=p,metadata=current,complete=True)
        return p,metadata,row
    except BaseException as exc:
        row["first_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000])
        raise

def no_configs(cwd,deadline):
    rows=[]
    for base in (cwd,*cwd.parents):
        for suffix in (".cargo/config",".cargo/config.toml"):
            bio.check_time(deadline);p=base/suffix;absent=not os.path.lexists(p)
            rows.append(dict(path=str(p),absent=absent))
            bio.require(absent,"no_undeclared_ancestor_cargo_config")
    return rows

def select(raw,workspace,target,test,deadline,output,work,retention,meter):
    chosen=[];finished=[]
    lines=raw.splitlines()
    bio.require(len(lines)<=20000,"bounded_Cargo_records")
    for line in lines:
        bio.check_time(deadline);r=json.loads(line)
        if r.get("reason")=="build-finished": finished.append(r)
        if r.get("reason")!="compiler-artifact" or r["target"]["name"]!=BINARY: continue
        item=r["target"];crate=workspace/"codex-rs/hepta-neuron"
        bio.require(item["kind"]==["bin"] and item["crate_types"]==["bin"] and
            r["manifest_path"]==str(crate/"Cargo.toml") and
            item["src_path"]==str(crate/"src/bin"/(BINARY+".rs")) and r["profile"]["test"] is test,
            "real_PEN_bin_or_bin_test_artifact")
        chosen.append(r)
    bio.require(len(chosen)==len(finished)==1 and finished[0]["success"] is True,
                "one_closed_Cargo_artifact")
    path=Path(chosen[0]["executable"])
    bio.require(path.resolve(strict=True)==path and path.is_relative_to(target) and
        str(path) in chosen[0]["filenames"] and os.access(path,os.X_OK),"actual_independent_executable")
    key="wire_tests" if test else "inference"
    pin,metadata,saved=retain_artifact(path,key,output,work,retention,deadline,meter)
    return dict(path=str(path),pin=pin,metadata=metadata,compiler_artifact=chosen[0],
                build_finished=finished[0],execution_artifact=saved)

def compile_stage(source,output,base,source_raw,deadline,final_deadline,result):
    bio.require(not output.exists() and output.resolve(strict=False)==output,
                "create_only_independent_compile_root")
    output.mkdir(mode=0o700)
    result.update(schema="hepta.pen-pair.compile-result.v1",passed=False,first_error=None,
        cleanup_errors=[],inputs_before={},inputs_after={},compiler={},artifacts={},wire_cases=[],
        expected_names=list(NAMES),models_executed=0,execution_artifacts_after={},
        artifact_retention=dict(schema="hepta.pen-pair.retained-artifacts.v1",
            root=str(output/"execution_artifacts"),aggregate_limit=ARTIFACT_COPY_CAP,
            reserved_bytes=0,attempts=[],directory_before=None,directory_after=None))
    work=pen_prepare.new_work();result["preparation"]=work
    raw_inputs={};workspace=vendor_expected=config=None;expected=None
    meter=pen_checks.Meter(output)
