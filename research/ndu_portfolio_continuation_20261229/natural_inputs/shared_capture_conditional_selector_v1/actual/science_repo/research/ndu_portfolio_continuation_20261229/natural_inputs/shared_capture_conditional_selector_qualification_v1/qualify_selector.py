"""Frozen full/crash/resume/score entry; no scientific execution at source creation."""
import argparse
from pathlib import Path
import os
import signal
import sys
import time
import traceback

NATURAL=Path(__file__).resolve().parents[1]
for directory in (NATURAL.parents[2],NATURAL,NATURAL/"forward_process_interface_v1",
                  NATURAL/"video_forward_owner_v1"):
    sys.path.insert(0,str(directory))
from shared_capture_conditional_selector_qualification_v1.qualification_io import (
    decoded,read,write,identity,freeze_sources,check_after,resources,preserve_failure)

def arguments():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=("full","crash","resume","score"),required=True)
    for name in ("repo","source-freeze","freeze-sha256","output"):p.add_argument("--"+name,required=True)
    for name in ("inputs","inputs-sha256","resume-inputs","resume-config",
                 "resume-config-sha256","selection-seal-sha256"):p.add_argument("--"+name)
    a=p.parse_args();a.repo=Path(a.repo).resolve(strict=True);a.output=Path(a.output).resolve()
    a.source_freeze=Path(a.source_freeze).resolve(strict=True)
    if Path(__file__).resolve().parents[4]!=a.repo:raise ValueError("fixed canonical package location")
    if a.mode in ("full","crash","score") and not (a.inputs and a.inputs_sha256):
        raise ValueError("externally frozen actual input package")
    if a.mode=="resume" and not (a.resume_inputs and a.resume_config and a.resume_config_sha256):
        raise ValueError("metadata/weights-only resume package")
    if a.mode=="score" and not a.selection_seal_sha256:raise ValueError("actual sealed choices")
    return a

def numerical_environment():
    import torch
    if str(torch.__version__)!="2.9.1+cpu" or torch.version.cuda is not None or sys.version_info[:3]!=(3,12,3):
        raise ValueError("original qualified one-CPU model environment")
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    return dict(torch=str(torch.__version__),torch_git=torch.version.git_version,
        torch_build=torch.__config__.show(),python=sys.version,
        threads=torch.get_num_threads(),interop=torch.get_num_interop_threads())

def main():
    a=arguments();os.umask(0o077);start=time.monotonic()
    if a.mode=="full":
        if a.output.exists():raise ValueError("new qualification output; no retry overwrite")
        a.output.mkdir(mode=0o700,parents=True)
    elif not a.output.is_dir():raise ValueError("parent-owned child output")
    seconds={"full":540,"crash":100,"resume":85,"score":115}[a.mode]
    deadline=start+seconds
    signal.signal(signal.SIGALRM,lambda signum,frame:(_ for _ in ()).throw(
        TimeoutError("fixed internal scientific deadline")))
    signal.alarm(seconds);primary=None;code=1;report=dict(
        schema="hepta.conditional-selector-qualification.v1",mode=a.mode,passed=False,
        execution_complete=False,internal_seconds=seconds,whole_scientific_tree_seconds=600,
        new_training_updates=0,source_creation_was_not_science=True)
    try:
        before=resources()
        source_pin,source_obj,sources=freeze_sources(a.repo,a.source_freeze,a.freeze_sha256)
        write(a.output/("SOURCE_BEFORE_"+a.mode+".json"),sources)
        write(a.output/("RESOURCE_BEFORE_"+a.mode+".json"),before)
        report.update(source_freeze=source_pin,resources=before)
        if a.mode=="score":
            if "torch" in sys.modules:raise ValueError("no model runtime in independent scoring process")
            from shared_capture_conditional_selector_qualification_v1.qualification_inputs import ActualInputs
            from shared_capture_conditional_selector_qualification_v1.qualification_score import score_all
            inputs=ActualInputs(a.inputs,a.inputs_sha256)
            seal_raw=read(a.output/"SELECTION_SEAL.json")
            seal_pin=identity(seal_raw)
            if seal_pin["sha256"]!=a.selection_seal_sha256:raise ValueError("external selection seal")
            scored=score_all(inputs,a.output,seal_pin)
            report.update(passed=scored["passed"],execution_complete=True,model_calls=0,native_calls=0)
            code=0 if report["passed"] else 1
        else:
            report["environment"]=numerical_environment()
            if a.mode=="full":
                from shared_capture_conditional_selector_qualification_v1.qualification_run import full_run
                code=full_run(a,source_pin,source_obj,sources,deadline,report)
            elif a.mode=="crash":
                from shared_capture_conditional_selector_qualification_v1.qualification_inputs import ActualInputs
                from shared_capture_conditional_selector_qualification_v1.qualification_child import run_crash
                run_crash(a.repo,ActualInputs(a.inputs,a.inputs_sha256),a.output,deadline)
                raise AssertionError("crash child returned without exit77")
            else:
                from shared_capture_conditional_selector_qualification_v1.qualification_child import run_resume
                raw=read(a.resume_config)
                if identity(raw)["sha256"]!=a.resume_config_sha256:raise ValueError("resume config identity")
                config=decoded(raw)
                if (config["schema"]!="hepta.conditional-selector-fresh-config.v1"
                        or config["raw_files_provided"] is not False
                        or config["native_binary_provided"] is not False
                        or config["train_bank_provided"] is not False
                        or identity(read(a.output/"COMMITTED_EXIT.json"))!=config["expected_commit"]):
                    raise ValueError("exact raw-free committed-state restore contract")
                for name,pin in config["files"].items():
                    rel=Path(name)
                    if rel.is_absolute() or ".." in rel.parts:raise ValueError("resume file location")
                    read(Path(a.resume_inputs)/rel,pin)
                run_resume(a.repo,a.resume_inputs,a.output,config,deadline)
                report.update(passed=True,execution_complete=True);code=0
        write(a.output/("SOURCE_AFTER_"+a.mode+".json"),check_after(sources))
        if identity(read(a.source_freeze))!=source_pin:raise ValueError("qualification freeze changed")
        report["resources_after"]=resources();report["sources_unchanged"]=True
        if a.mode=="full":write(a.output/"QUALIFICATION.json",report)
        return code
    except BaseException as error:
        primary=error;report.update(passed=False,error_type=type(error).__name__,error=str(error)[:1024],
            traceback=traceback.format_exc(limit=12)[-8192:])
        preserve_failure(a.output/("ENTRY_FAILED_"+a.mode+".json"),error,{"report":lambda:report})
        traceback.print_exc();return 1
    finally:
        signal.alarm(0);report["entry_seconds"]=time.monotonic()-start
        report["whole_tree_cleanup_and_transport_seconds_are_external"]=True
        try:write(a.output/("ENTRY_RECEIPT_"+a.mode+".json"),report)
        except BaseException:
            if primary is None:raise

if __name__=="__main__":raise SystemExit(main())
