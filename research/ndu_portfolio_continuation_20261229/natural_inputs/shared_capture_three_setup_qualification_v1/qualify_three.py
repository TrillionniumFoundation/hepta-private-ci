"""Canonical fixed full/crash/fresh entry. Importing source is not execution permission."""
import argparse,os,signal,sys,time,traceback
from pathlib import Path
NATURAL=Path(__file__).resolve().parents[1]
for directory in (NATURAL.parents[2],NATURAL,NATURAL/"forward_process_interface_v1",NATURAL/"video_forward_owner_v1"):
    sys.path.insert(0,str(directory))
from shared_capture_three_setup_qualification_v1.tq_io import (
    decoded,read,write,identity,freeze_sources,check_after,resources,preserve_failure)

def arguments():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=("full","crash","resume"),required=True)
    for name in ("repo","source-freeze","freeze-sha256","output"):p.add_argument("--"+name,required=True)
    for name in ("inputs","inputs-sha256","resume-inputs","resume-config","resume-config-sha256"):
        p.add_argument("--"+name)
    a=p.parse_args();a.repo=Path(a.repo).resolve(strict=True);a.output=Path(a.output).resolve()
    a.source_freeze=Path(a.source_freeze).resolve(strict=True)
    if Path(__file__).resolve().parents[4]!=a.repo:raise ValueError("exact canonical source repository")
    if a.mode in ("full","crash") and not(a.inputs and a.inputs_sha256):
        raise ValueError("externally frozen actual original input package")
    if a.mode=="resume" and not(a.resume_inputs and a.resume_config and a.resume_config_sha256):
        raise ValueError("metadata/weights-only fresh input package")
    return a

def environment():
    import torch
    if str(torch.__version__)!="2.9.1+cpu" or torch.version.cuda is not None or sys.version_info[:3]!=(3,12,3):
        raise ValueError("fixed original CPU runtime for the new typed codec")
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    return dict(torch=str(torch.__version__),torch_git=torch.version.git_version,
        torch_build=torch.__config__.show(),python=sys.version,
        threads=torch.get_num_threads(),interop=torch.get_num_interop_threads())

def fresh_config(a):
    raw=read(a.resume_config)
    if identity(raw)["sha256"]!=a.resume_config_sha256:raise ValueError("external fresh config pin")
    config=decoded(raw)
    if (config["schema"]!="hepta.copy-three-fresh-config.v1"
            or config["raw_files_provided"] is not False or config["native_binary_provided"] is not False
            or config["train_bank_provided"] is not False
            or identity(read(a.output/"COMMITTED_EXIT_79.json"))!=config["expected_commit"]):
        raise ValueError("only the actual committed owner and original model assets")
    files=config["files"]
    for name,pin in files.items():
        rel=Path(name)
        if rel.is_absolute() or ".." in rel.parts or str(rel)!=name:raise ValueError("canonical asset")
        read(Path(a.resume_inputs)/rel,pin)
    actual={str(p.relative_to(a.resume_inputs)) for p in Path(a.resume_inputs).rglob("*") if p.is_file()}
    if actual!=set(files):raise ValueError("no raw inputs, native binary or bank in fresh process")
    return config

def main():
    a=arguments();os.umask(0o077);started=time.monotonic()
    if a.mode=="full":
        if a.output.exists():raise ValueError("new output namespace; no overwrite/retry")
        a.output.mkdir(mode=0o700,parents=True)
    elif not a.output.is_dir():raise ValueError("parent-owned child directory")
    seconds={"full":240,"crash":85,"resume":55}[a.mode]
    deadline=started+seconds
    signal.signal(signal.SIGALRM,lambda s,f:(_ for _ in ()).throw(TimeoutError("fixed internal qualification deadline")))
    signal.alarm(seconds);primary=None;code=1;sources=None;source_pin=None
    report=dict(schema="hepta.copy-three-qualification.v1",mode=a.mode,passed=False,execution_complete=False,
        internal_seconds=seconds,whole_scientific_tree_seconds=300,outer_supervisor_seconds=360,
        source_creation_was_not_science=True,new_training_updates=0,authority="DENY_ALL",
        accepted_only_with_authoritative_exit0_manifest_and_external_tree_cleanup=True)
    try:
        report["resources"]=resources()
        source_pin,source_obj,sources=freeze_sources(a.repo,a.source_freeze,a.freeze_sha256)
        write(a.output/("SOURCE_BEFORE_"+a.mode+".json"),sources)
        write(a.output/("RESOURCE_BEFORE_"+a.mode+".json"),report["resources"])
        report["source_freeze"]=source_pin
        report["environment"]=environment()
        from shared_capture_three_setup_compute_v1.identity import source_identity
        from shared_capture_three_setup_qualification_v1.tq_contract import CORE_GENERATION
        if source_identity()!=CORE_GENERATION:raise ValueError("frozen three-member V2 source generation")
        if a.mode=="full":
            from shared_capture_three_setup_qualification_v1.tq_run import full_run
            code=full_run(a,source_pin,source_obj,sources,deadline,report)
        elif a.mode=="crash":
            from shared_capture_three_setup_qualification_v1.tq_inputs import Inputs
            from shared_capture_three_setup_qualification_v1.tq_child import run_crash
            run_crash(a.repo,Inputs(a.inputs,a.inputs_sha256),a.output,deadline)
            raise AssertionError("post-commit child returned instead of exit79")
        else:
            from shared_capture_three_setup_qualification_v1.tq_child import run_resume
            run_resume(a.repo,a.resume_inputs,a.output,fresh_config(a),deadline)
            report.update(passed=True,execution_complete=True);code=0
    except BaseException as error:
        primary=error;code=1;report.update(passed=False,error_type=type(error).__name__,error=str(error)[:1024],
            traceback=traceback.format_exc(limit=12)[-8192:])
        preserve_failure(a.output/("ENTRY_FAILED_"+a.mode+".json"),error,{"report":lambda:report})
        traceback.print_exc()
    finally:
        signal.alarm(0);secondary=[]
        if sources is not None:
            try:
                write(a.output/("SOURCE_AFTER_"+a.mode+".json"),check_after(sources))
                if identity(read(a.source_freeze,maximum=131072))!=source_pin:raise ValueError("source freeze changed")
                report.update(sources_unchanged=True,resources_after=resources())
            except BaseException as error:
                secondary.append(dict(phase="source/resource-after",type=type(error).__name__,error=str(error)[:1024]))
        report["entry_seconds"]=time.monotonic()-started
        report["whole_tree_cleanup_and_transport_are_external"]=True
        report["secondary_errors"]=secondary
        if secondary:report["passed"]=False;code=1
        for name in (("QUALIFICATION.json",) if a.mode=="full" else ())+("ENTRY_RECEIPT_"+a.mode+".json",):
            try:write(a.output/name,report)
            except BaseException as error:
                secondary.append(dict(phase="final-retention:"+name,type=type(error).__name__,error=str(error)[:1024]));code=1
        if a.mode=="full":
            try:
                from shared_capture_three_setup_qualification_v1.tq_capacity import finish
                finish(a.output)
            except BaseException as error:
                code=1
                preserve_failure(a.output/"FINAL_RETENTION_FAILED.json",error,{"report":lambda:report})
    return 1 if primary is not None else code

if __name__=="__main__":raise SystemExit(main())
