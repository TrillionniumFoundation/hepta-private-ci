#!/usr/bin/env python3
"""Stage SHA-pinned HOST components from a read-only repository checkout.

No APK, Android SDK, phone, network, QNN, adoption or deployment steps.
Outputs live in a fresh directory outside the repository. This runner's own
execution must be qualified separately from earlier local component results.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import sys
import time

PREFIX = "tools/hcsn/mobile_razr_20261227"
HOST = PREFIX+"/candidates/027/host_identity"
PARAMETERS = PREFIX+"/candidates/021/leased_stem_qnn_fp16_r5/parameters-r1/lsq_parameters.c"
EDITOR = PREFIX+"/phone_readout_editor"
DEFAULT_HEADER = "research/android-background-hcsn/hexagon-dense316-scalar-fp32-r4/scalar/adapter/lsq_model.h"
SOURCE_MAP = (
 ("tools/prepare_readout_native_candidate.py",HOST+"/tools/prepare_readout_native_candidate.py",
  27537,"dba4ccbbaa92ef96078fd57830510d3c69bd682ed6346e8338a7285182ccb042"),
 ("source/export_original_native_bindings.c",HOST+"/source/export_original_native_bindings.c",
  2716,"3de0a0f1a63eb417dbccd3c886b9666dbde802338bd893c891f81b1e9fe64f7f"),
 ("source/HostReadoutIdentityCapture.java",HOST+"/source/HostReadoutIdentityCapture.java",
  10460,"34cf9e001f60c59099846ac5772e802eeb33e65e5f42af4d43d7bef8e2d9973f"),
 ("tests/qualify_host_bridge_components.py",HOST+"/tests/qualify_host_bridge_components.py",
  11271,"d2e058a9e93ba7699a422556039d934af2b7e900b113f86cbcd648b2f625e267"),
 ("source-inputs/native-r4/lsq_parameters.c",PARAMETERS,
  910429,"992716785fa42f8787f1024ead421831a74d609e99621ae72e51ca7bce7dfd6c"),
 ("source-inputs/editor-v2/source/checked_edit.py",EDITOR+"/source/checked_edit.py",
  6638,"a4ca599fe6787edd116256ad67a7a6b5918706d290c669d8070682ffcd794824"),
 ("source-inputs/editor-v2/source/masked_readout.py",EDITOR+"/source/masked_readout.py",
  12248,"39919c5be52324cc6e77d387b05cebf3f2bed6bf9b7ea7646b2972c3e6e87f0c"),
 ("source-inputs/editor-v2/tools/propose_edit.py",EDITOR+"/tools/propose_edit.py",
  6289,"3127afa524a048a64706f48428b810c8354a64c88550284f8ee821f7f53ed555"),
 ("source-inputs/editor-v2/requirements.txt",EDITOR+"/requirements.txt",
  13,"223e707367991159ca079d2ba375cc2bb7b0eae8e8be7ed837b76b0985ec5182"),
)
HEADER_PIN = (2637,"a56223ef85d618f8a2f7def11547a2de14aad739370ce7bde4b95126c8c8cda7")
BINDING_PIN = (158188,"3bbeed6a58717cc5271f8438085099dfe376e619a7f4104e9e4dcab947aad4f5")
HEAD_PIN = (7952,"936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def need(ok,message):
    if not ok:
        raise RuntimeError(message)

def record_bytes(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()

def publish(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def pin(raw,expected,name):
    need((len(raw),sha(raw))==expected,"PIN_MISMATCH:"+name)
    return {"bytes":len(raw),"sha256":sha(raw)}

def regular(path,limit):
    need(not path.is_symlink(),"SYMLINK_FILE_NOT_ACCEPTED")
    with path.open("rb") as stream:
        st=os.fstat(stream.fileno())
        need(stat.S_ISREG(st.st_mode) and 0<=st.st_size<=limit,"REGULAR_BOUNDED_FILE_REQUIRED")
        raw=stream.read(limit+1)
    need(len(raw)==st.st_size and len(raw)<=limit,"FILE_CHANGED_OR_OVER_LIMIT")
    return raw

def command(result,name,argv,directory,timeout):
    out,err=directory/(name+".stdout"),directory/(name+".stderr")
    row={"name":name,"argv":[str(x) for x in argv],"returncode":None,
         "started_monotonic_ns":time.monotonic_ns(),"replayed":False}
    result["commands"].append(row)
    env={"PATH":os.environ.get("PATH","/usr/bin:/bin"),"LANG":"C","LC_ALL":"C",
         "PYTHONDONTWRITEBYTECODE":"1","PYTHONHASHSEED":"0"}
    with out.open("xb") as stdout,err.open("xb") as stderr:
        p=subprocess.run(row["argv"],cwd=directory,env=env,
                         stdout=stdout,stderr=stderr,timeout=timeout,check=False)
    row["returncode"]=p.returncode
    row["ended_monotonic_ns"]=time.monotonic_ns()
    for label,path in (("stdout",out),("stderr",err)):
        data=regular(path,32*1024*1024)
        row[label]={"bytes":len(data),"sha256":sha(data)}
    need(p.returncode==0,"COMMAND_FAILED:"+name)
    return out,err

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--native-header",default=DEFAULT_HEADER,
                        help="repository-relative path to the exact actual R4 header")
    parser.add_argument("--cc",default="gcc")
    a=parser.parse_args()
    repo=a.repo_root.resolve(strict=True)
    output=a.output_dir.absolute()
    parent=output.parent.resolve(strict=True)
    need(not parent.is_relative_to(repo),"OUTPUT_MUST_BE_OUTSIDE_CHECKOUT")
    output=parent/output.name
    output.mkdir(mode=0o700,exist_ok=False)
    stage=output/"staged-host-identity"
    stage.mkdir(mode=0o700)
    result={
      "schema":"hepta.host-readout-checkout-runner.v1","scope":"HOST_COMPONENTS_SYNTHETIC_FIXTURES",
      "passed":False,"status":"STARTED","commands":[],"sources":[],
      "python_version":sys.version,"machine":platform.machine(),
      "source_checkout_modified":False,"java_executed":False,
      "signed_apk_accessed":False,"actual_full_pipeline":"NOT_EXECUTED",
      "actual_real_training":"NOT_EXECUTED","phone_calls":0,"qnn_calls":0,
      "wsp_utility":None,"cell_proposal_created":False,"business_adoption_allowed":False,
    }
    code=1
    try:
        rel_header=Path(a.native_header)
        need(not rel_header.is_absolute() and ".." not in rel_header.parts,
             "REPOSITORY_RELATIVE_HEADER_REQUIRED")
        specs=list(SOURCE_MAP)+[("source-inputs/native-r4/lsq_model.h",
                                rel_header.as_posix(),*HEADER_PIN)]
        checked=[]
        for target,relative,size,expected in specs:
            original=(repo/relative).resolve(strict=True)
            need(original.is_relative_to(repo),"INPUT_OUTSIDE_CHECKOUT")
            raw=regular(original,size)
            identity=pin(raw,(size,expected),relative)
            checked.append((target,raw,original,identity))
        # Check every source before publishing the staged copy.
        for target,raw,original,identity in checked:
            publish(stage/target,raw)
            result["sources"].append({"checkout_path":str(original.relative_to(repo)),
                                      "staged_path":target,**identity})
        result["runner_source"]={"bytes":Path(__file__).stat().st_size,
                                "sha256":sha(regular(Path(__file__).resolve(),1024*1024))}
        wrapper=stage/"tools/prepare_readout_native_candidate.py"
        spec=importlib.util.spec_from_file_location("host_components_pinned",wrapper)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        compiler=Path(shutil.which(a.cc) or a.cc).resolve(strict=True)
        compiler_raw=regular(compiler,256*1024*1024)
        result["compiler"]={"path":str(compiler),"bytes":len(compiler_raw),"sha256":sha(compiler_raw)}
        native_dir=stage/"qualification-r1/native-export"
        native_dir.mkdir(parents=True)
        executable=native_dir/"export-original-native"
        header=stage/"source-inputs/native-r4/lsq_model.h"
        parameters=stage/"source-inputs/native-r4/lsq_parameters.c"
        helper=stage/"source/export_original_native_bindings.c"
        command(result,"compile-original-native",[
            compiler,"-std=c11","-O0","-fno-fast-math","-ffp-contract=off",
            "-Wall","-Wextra","-Werror","-I",header.parent,helper,parameters,
            "-o",executable,"-lm"],native_dir,90)
        exported,_=command(result,"constant-export",[executable],native_dir,30)
        raw=regular(exported,BINDING_PIN[0])
        result["native_binding"]=pin(raw,BINDING_PIN,"EXACT_ORIGINAL_BINDING")
        parsed=module.parse_binding(raw)
        head=parsed["slots"][10]["weight"]
        result["original_phone_head"]=pin(head,HEAD_PIN,"EXACT_ORIGINAL_HEAD")
        publish(stage/"source-inputs/native-r4/phone-readout.original-native-export.f32le",head)
        native_record={
            "schema":"hepta.host-original-native-constant-export-ci.v1",
            "passed":True,"source_parameters":module.identify(parameters),
            "actual_r4_header":module.identify(header),"helper":module.identify(helper),
            "compiler":result["compiler"],"native_binding":result["native_binding"],
            "original_phone_head":result["original_phone_head"],
            "phone_head_source":"actual original native C constants; not phone readback",
            "java_native_pair":"NOT_EXECUTED","qnn_calls":0,"phone_calls":0,
            "business_adoption_allowed":False,
        }
        publish(native_dir/"RESULT.json",record_bytes(native_record))
        run_dir=output/"test-execution"
        run_dir.mkdir()
        test_stdout,_=command(result,"component-tests",[
            sys.executable,"-I",stage/"tests/qualify_host_bridge_components.py"],run_dir,120)
        test_summary=json.loads(regular(test_stdout,1024*1024))
        test_report_path=stage/"qualification-r1/component-tests/RESULT.json"
        test_report_raw=regular(test_report_path,8*1024*1024)
        test_report=json.loads(test_report_raw)
        need(test_summary.get("passed") is True and test_summary.get("case_count")==18
             and test_summary.get("failed")==[],"COMPONENT_STDOUT_NOT_PASS")
        need(test_report.get("passed") is True and test_report.get("case_count")==18
             and len(test_report.get("cases",[]))==18
             and all(item.get("passed") is True for item in test_report["cases"]),
             "COMPONENT_REPORT_NOT_PASS")
        need(test_report.get("source_under_test")==module.identify(wrapper),
             "COMPONENT_TESTED_DIFFERENT_SOURCE")
        need(test_report.get("actual_full_wrapper_pipeline")=="NOT_EXECUTED"
             and test_report.get("actual_phone_heldout")=="NOT_EXECUTED"
             and test_report.get("new_real_task_training") is False
             and test_report.get("business_adoption_allowed") is False
             and test_report.get("phone_calls")==0 and test_report.get("qnn_calls")==0,
             "COMPONENT_SCOPE_WIDENED")
        result["component_stdout"]=test_summary
        result["component_report"]={"bytes":len(test_report_raw),"sha256":sha(test_report_raw)}
        result["original_sources_unchanged"]=True
        for _,expected,original,identity in checked:
            current=regular(original,identity["bytes"])
            need(current==expected,"CHECKOUT_SOURCE_CHANGED_DURING_RUN")
        result.update(passed=True,status="HOST_COMPONENTS_PASS",
                      synthetic_labels_and_mutations_only=True,
                      original_head_provenance="native constant export")
        code=0
    except (Exception,) as exc:
        result.update(passed=False,status="HOST_COMPONENTS_REFUSED_OR_INCOMPLETE",
                      error_type=type(exc).__name__,error=str(exc))
        code=1
    result["exit_code"]=code
    publish(output/"RESULT.json",record_bytes(result))
    if code==0:
        publish(output/"COMPLETE.json",record_bytes({
            "schema":"hepta.host-component-checkout-completion.v1",
            "result_sha256":sha((output/"RESULT.json").read_bytes()),
            "scope":"HOST_COMPONENTS_SYNTHETIC_FIXTURES",
            "component_pass":True,"global_model_adoption_pass":False,
            "actual_full_wrapper_pipeline":"NOT_EXECUTED",
            "business_adoption_allowed":False,"phone_calls":0,
        }))
    print(json.dumps({"status":result["status"],"component_pass":result["passed"],
                      "case_count":result.get("component_stdout",{}).get("case_count"),
                      "business_adoption_allowed":False,"phone_calls":0}))
    return code

if __name__=="__main__":
    raise SystemExit(main())
