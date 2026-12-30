"""Frozen full/crash/double-fresh/score entry; source creation performs no qualification."""
import argparse,os,signal,sys,time,traceback
from pathlib import Path
NATURAL=Path(__file__).resolve().parents[1]
for directory in (NATURAL.parents[2],NATURAL,NATURAL/"forward_process_interface_v1",NATURAL/"video_forward_owner_v1"):
    sys.path.insert(0,str(directory))
from shared_capture_copy_catalog_qualification_v1.q_io import (
    decoded,read,write,identity,freeze_sources,check_after,resources,preserve_failure)

def arguments():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=("full","crash","resume_cleanup","resume_close","score"),required=True)
    for name in ("repo","source-freeze","freeze-sha256","output"):p.add_argument("--"+name,required=True)
    for name in ("inputs","inputs-sha256","resume-inputs","resume-config","resume-config-sha256",
                 "selection-seal-sha256"):p.add_argument("--"+name)
    a=p.parse_args();a.repo=Path(a.repo).resolve(strict=True);a.output=Path(a.output).resolve()
    a.source_freeze=Path(a.source_freeze).resolve(strict=True)
    if Path(__file__).resolve().parents[4]!=a.repo:raise ValueError("frozen canonical package")
    if a.mode in ("full","crash","score") and not(a.inputs and a.inputs_sha256):
        raise ValueError("externally frozen actual input package")
    if a.mode.startswith("resume") and not(a.resume_inputs and a.resume_config and a.resume_config_sha256):
        raise ValueError("metadata/weights-only fresh package")
    if a.mode=="score" and not a.selection_seal_sha256:raise ValueError("immutable selection seal")
    return a

def environment():
    import torch
    if str(torch.__version__)!="2.9.1+cpu" or torch.version.cuda is not None or sys.version_info[:3]!=(3,12,3):
        raise ValueError("frozen original F32 one-CPU environment")
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    return dict(torch=str(torch.__version__),torch_git=torch.version.git_version,
        torch_build=torch.__config__.show(),python=sys.version,
        threads=torch.get_num_threads(),interop=torch.get_num_interop_threads())

def fresh_config(a):
    raw=read(a.resume_config)
    if identity(raw)["sha256"]!=a.resume_config_sha256:raise ValueError("external fresh config")
    config=decoded(raw)
    if (config["schema"]!="hepta.copy-catalog-fresh-config.v1"
            or config["raw_files_provided"] is not False or config["native_binary_provided"] is not False
            or config["train_bank_provided"] is not False
            or identity(read(a.output/"COMMITTED_EXIT_77.json"))!=config["expected_slot1_commit"]):
        raise ValueError("only current committed owner and frozen model assets")
    paths=set()
    for name,pin in config["files"].items():
        rel=Path(name)
        if rel.is_absolute() or ".." in rel.parts:raise ValueError("canonical fresh asset")
        read(Path(a.resume_inputs)/rel,pin);paths.add(str(rel))
    actual={str(p.relative_to(a.resume_inputs)) for p in Path(a.resume_inputs).rglob("*") if p.is_file()}
    if actual!=paths:raise ValueError("fresh asset allowlist: no raw, future, bank or binary")
    return config

def main():
    a=arguments();os.umask(0o077);started=time.monotonic()
    if a.mode=="full":
        if a.output.exists():raise ValueError("new output; no overwrite or automatic retry")
        a.output.mkdir(mode=0o700,parents=True)
    elif not a.output.is_dir():raise ValueError("parent-owned child directory")
    seconds={"full":540,"crash":140,"resume_cleanup":85,"resume_close":55,"score":145}[a.mode]
    deadline=started+seconds
    signal.signal(signal.SIGALRM,lambda s,f:(_ for _ in ()).throw(TimeoutError("fixed internal science deadline")))
    signal.alarm(seconds);primary=None;code=1
    report=dict(schema="hepta.copy-catalog-qualification.v1",mode=a.mode,passed=False,
        execution_complete=False,internal_seconds=seconds,whole_scientific_tree_seconds=600,
        outer_provider_seconds=900,source_creation_was_not_science=True,new_training_updates=0)
    try:
        resource_before=resources()
        source_pin,source_obj,sources=freeze_sources(a.repo,a.source_freeze,a.freeze_sha256)
        write(a.output/("SOURCE_BEFORE_"+a.mode+".json"),sources)
        write(a.output/("RESOURCE_BEFORE_"+a.mode+".json"),resource_before)
        report.update(source_freeze=source_pin,resources=resource_before)
        if a.mode=="score":
            if "torch" in sys.modules or "numpy" in sys.modules:raise ValueError("stdlib isolated scoring only")
            from shared_capture_copy_catalog_qualification_v1.q_inputs import Inputs
            from shared_capture_copy_catalog_qualification_v1.q_score import score_all
            seal_pin=identity(read(a.output/"SELECTION_SEAL.json"))
            if seal_pin["sha256"]!=a.selection_seal_sha256:raise ValueError("externally sealed outputs")
            scored=score_all(Inputs(a.inputs,a.inputs_sha256),a.output,seal_pin)
            report.update(passed=scored["passed"],execution_complete=True,model_calls=0,native_calls=0)
            code=0 if report["passed"] else 1
        else:
            report["environment"]=environment()
            if a.mode=="full":
                from shared_capture_copy_catalog_qualification_v1.q_run import full_run
                code=full_run(a,source_pin,source_obj,sources,deadline,report)
            elif a.mode=="crash":
                from shared_capture_copy_catalog_qualification_v1.q_inputs import Inputs
                from shared_capture_copy_catalog_qualification_v1.q_child import run_crash
                run_crash(a.repo,Inputs(a.inputs,a.inputs_sha256),a.output,deadline)
                raise AssertionError("crash child returned without exit77")
            else:
                from shared_capture_copy_catalog_qualification_v1.q_child import run_resume
                run_resume(a.repo,a.resume_inputs,a.output,fresh_config(a),deadline,a.mode)
                if a.mode=="resume_cleanup":raise AssertionError("cleanup child returned without exit78")
                report.update(passed=True,execution_complete=True);code=0
        write(a.output/("SOURCE_AFTER_"+a.mode+".json"),check_after(sources))
        if identity(read(a.source_freeze))!=source_pin:raise ValueError("qualification freeze changed")
        report.update(resources_after=resources(),sources_unchanged=True)
        return code
    except BaseException as error:
        primary=error;report.update(passed=False,error_type=type(error).__name__,error=str(error)[:1024],
            traceback=traceback.format_exc(limit=12)[-8192:])
        preserve_failure(a.output/("ENTRY_FAILED_"+a.mode+".json"),error,{"report":lambda:report})
        traceback.print_exc();return 1
    finally:
        signal.alarm(0);report["entry_seconds"]=time.monotonic()-started
        report["whole_tree_cleanup_and_transport_are_external"]=True
        secondary=None
        for name in (("QUALIFICATION.json",) if a.mode=="full" else ())+("ENTRY_RECEIPT_"+a.mode+".json",):
            try:write(a.output/name,report)
            except BaseException as error:secondary=secondary or error
        if primary is None and secondary is not None:raise secondary

if __name__=="__main__":raise SystemExit(main())
