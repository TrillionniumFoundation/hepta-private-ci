#!/usr/bin/env python3
"""One normal readiness observation for one fixed qiqian provider.

This is not an allocation, a training run, an auth repair, or a retry. It can
execute only after actual offline26 success, source publication, immutable
release publication and all three known normal-CAS activation decisions.
"""
from __future__ import annotations
import argparse
import base64
import json
import os
import resource
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback
import zipfile

SOURCE=Path(__file__).resolve().parent
sys.path.insert(0,str(SOURCE))
from release_common import (WORK,STAGED,digest,ensure_directory,parent_contract,
    parse,regular,save,source_admission,source_publication,write_new)
from publish_candidate import candidate,validate_live_directories,PUBLICATION
from release_qualification import admit as admit_qualification

ENTRY="/home/qian-qi/.local/bin/hepta-compute"
CHILD_TIMEOUT=210
MAX_STREAM=16*1024*1024
MAX_ARCHIVE=64*1024*1024


def activation(index_path,index_sha,admission,images,published_sha):
    if Path(index_path)!=WORK/"ROOT_ACTIVATION_INDEX.json":
        raise ValueError("Fixed root-bound activation index path")
    raw=regular(index_path,index_sha)
    index=parse(raw)
    if (index.get("schema")!="cloud-readiness-release.actual-activation-index.v1"
            or index.get("source_manifest_sha256")!=admission["source_manifest_sha256"]
            or index.get("published_result_sha256")!=published_sha
            or type(index.get("decisions")) is not list or len(index["decisions"])!=3):
        raise ValueError("Three actual known activation decisions required")
    identities=[]
    for step,(row,image) in enumerate(zip(index["decisions"],images["images"])):
        path=WORK/"operator_activate_v1"/("step_"+str(step)+"_"+image["label"]+".DECISION.json")
        data=regular(path,row["sha256"])
        decision=parse(data)
        if (row.get("path")!=str(path) or row.get("bytes")!=len(data)
                or decision.get("schema")!="cloud-readiness-release.operator-decision.v1"
                or decision.get("mode")!="activate" or decision.get("step")!=step
                or decision.get("label")!=image["label"] or decision.get("path")!=image["path"]
                or decision.get("source_manifest_sha256")!=admission["source_manifest_sha256"]
                or decision.get("published_result_sha256")!=published_sha
                or decision.get("state")!="applied_known"
                or decision.get("full_target_readback") is not True):
            raise ValueError("Same complete normal activation required")
        current=regular(image["path"],image["after"]["sha256"])
        if current!=base64.b64decode(image["after"]["base64"],validate=True):
            raise ValueError("Live route differs from actual activated image")
        identities.append({"path":str(path),"bytes":len(data),"sha256":digest(data)})
    return {"index_sha256":digest(raw),"decisions":identities}


def child_limits():
    # Local generated-file ceiling, including each redirected stream. This
    # does not modify normal cloud quotas, credentials or provider configuration.
    resource.setrlimit(resource.RLIMIT_FSIZE,(MAX_STREAM,MAX_STREAM))


def run_command(command,output,counts):
    stdout=output/"stdout.original"
    stderr=output/"stderr.original"
    started=time.monotonic()
    proc=None
    code=None
    timed_out=False
    kill_sent=False
    error=None
    with stdout.open("xb") as out,stderr.open("xb") as err:
        try:
            counts["normal_cli_attempted"]+=1
            proc=subprocess.Popen(command,cwd=WORK,stdout=out,stderr=err,
                                  stdin=subprocess.DEVNULL,start_new_session=True,
                                  preexec_fn=child_limits)
            counts["normal_cli_started"]+=1
            try:
                code=proc.wait(timeout=CHILD_TIMEOUT)
            except subprocess.TimeoutExpired:
                timed_out=True
                # Terminate only the local child process group; do not cancel
                # a remote resource or launch a replacement.
                os.killpg(proc.pid,signal.SIGTERM)
                try:code=proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    kill_sent=True
                    os.killpg(proc.pid,signal.SIGKILL)
                    code=proc.wait(timeout=5)
            counts["normal_cli_returned"]+=1
        except BaseException as exc:
            error={"type":type(exc).__name__,"traceback":traceback.format_exc()}
            # Preserve the local process state. No unknown provider operation
            # is retried; authoritative normal job status remains separate.
        finally:
            out.flush();err.flush()
            os.fsync(out.fileno());os.fsync(err.fileno())
    return {"schema":"cloud-readiness-release.observation-process.v1",
            "command":command,"pid":None if proc is None else proc.pid,
            "exit_code":code,"timed_out":timed_out,"kill_sent":kill_sent,
            "wall_seconds":time.monotonic()-started,"error":error,
            "stdout":{"path":str(stdout),"bytes":stdout.stat().st_size},
            "stderr":{"path":str(stderr),"bytes":stderr.stat().st_size},
            "underlying_remote_effects":"unknown until normal returned evidence is read",
            "actual_counts":dict(counts),"retries":0}

def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest-sha256",required=True)
    parser.add_argument("--candidate-result-sha256",required=True)
    parser.add_argument("--published-result-sha256",required=True)
    parser.add_argument("--qualification-controls",type=Path,required=True)
    parser.add_argument("--qualification-controls-sha256",required=True)
    parser.add_argument("--activation-index",type=Path,required=True)
    parser.add_argument("--activation-index-sha256",required=True)
    parser.add_argument("--provider",choices=("colab","kaggle"),required=True)
    args=parser.parse_args()
    admission=source_admission(SOURCE,args.source_manifest_sha256)
    publication=source_publication(SOURCE,admission)
    parents=parent_contract(SOURCE)
    qualification=admit_qualification(parents,args.qualification_controls,args.qualification_controls_sha256)
    built,groups,images,_=candidate(admission,parents,args.candidate_result_sha256)
    published=parse(regular(PUBLICATION/"RESULT.json",args.published_result_sha256))
    if (published.get("schema")!="cloud-readiness-release.publication.v1" or published.get("passed") is not True
            or published.get("source_admission")!=admission
            or published.get("source_publication")!=publication
            or published.get("qualification")!=qualification
            or published.get("candidate_result_sha256")!=args.candidate_result_sha256):
        raise ValueError("Same published and qualified release required")
    checks=validate_live_directories(parents,groups,images)
    installed=activation(args.activation_index,args.activation_index_sha256,
                         admission,images,args.published_result_sha256)
    output=WORK/"observations"/(args.provider+"_v1")
    if output.exists():raise FileExistsError("Original provider observation already exists; observe original job only")
    ensure_directory(output)
    command=[ENTRY,"evaluate","--provider",args.provider,"--account","qiqian",
             "--accelerator","T4","--timeout","20","--json"]
    intent={"schema":"cloud-readiness-release.observation-intent.v1",
            "source_admission":admission,"source_publication":publication,
            "qualification":qualification,"activation":installed,"canonical_checks":checks,
            "provider":args.provider,"account":"qiqian","command":command,
            "normal_cli_invocations_planned":1,"requested_compute_timeout_seconds":20,
            "local_child_timeout_seconds":CHILD_TIMEOUT,
            "requested_timeout_is_not_network_timeout":True,
            "provider_requests_inside_normal_cli":"not instrumented; retain actual normal response",
            "no_allocation_plan_execute_or_authorize_subcommand":True}
    save(output/"INTENT.json",intent)
    result={"schema":"cloud-readiness-release.observation.v1","observation_complete":False,
            "provider":args.provider,"account":"qiqian","ready_claim":None,
            "actual_counts":{"normal_cli_attempted":0,"normal_cli_started":0,"normal_cli_returned":0},
            "retries":0,"error":None}
    try:
        process=run_command(command,output,result["actual_counts"])
        # Complete raw streams and process metadata precede any JSON parsing.
        save(output/"PROCESS.json",process)
        rawout=regular(output/"stdout.original",limit=MAX_STREAM)
        rawerr=regular(output/"stderr.original",limit=MAX_STREAM)
        save(output/"STREAMS.json",{"stdout":{"bytes":len(rawout),"sha256":digest(rawout)},
                                  "stderr":{"bytes":len(rawerr),"sha256":digest(rawerr)},
                                  "full_files_retained":True})
        result["process"]=process
        if process["error"] is not None:raise RuntimeError("Original local child execution failed; see retained PROCESS")
        if process["timed_out"]:raise TimeoutError("Original normal readiness child exceeded fixed local deadline")
        # A normal nonzero exit is still a retained observation, never evidence
        # that a remote operation was absent. JSON may describe a refusal.
        value=parse(rawout)
        save(output/"RETURN.original.json",value)
        result["original_return"]=value
        result["observation_complete"]=True
        result["normal_exit_code"]=process["exit_code"]
        result["interpretation"]="Read original provider result; exit0 is not a readiness or capacity claim"
    except BaseException as exc:
        result["error"]={"type":type(exc).__name__,"traceback":traceback.format_exc()}
        save(output/"ERROR.original.json",result["error"])
    save(output/"RESULT.json",result)
    rows=[]
    for path in sorted(output.rglob("*")):
        if path.is_symlink():raise ValueError("No output symlink")
        if path.is_file():
            raw=regular(path,limit=MAX_STREAM)
            rows.append({"path":path.relative_to(output).as_posix(),"bytes":len(raw),"sha256":digest(raw)})
    if sum(r["bytes"] for r in rows)>48*1024*1024:raise ValueError("Full original observation cap")
    save(output/"FILE_MANIFEST.json",{"schema":"cloud-readiness-release.observation-files.v1","files":rows})
    paths=sorted(p for p in output.rglob("*") if p.is_file())
    archive_path=output.parent/(output.name+".original.zip")
    with zipfile.ZipFile(archive_path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for path in paths:archive.write(path,path.relative_to(output).as_posix())
    rawzip=regular(archive_path,limit=MAX_ARCHIVE)
    with zipfile.ZipFile(archive_path) as archive:
        if archive.namelist()!=[p.relative_to(output).as_posix() for p in paths] or archive.testzip() is not None:
            raise ValueError("Observation original archive members/CRC")
        for path in paths:
            if archive.read(path.relative_to(output).as_posix())!=regular(path,limit=MAX_STREAM):
                raise ValueError("Observation original archive bytes")
    receipt={"schema":"cloud-readiness-release.observation-receipt.v1",
             "observation_complete":result["observation_complete"],
             "ready_claim":None,"archive":{"path":str(archive_path),"bytes":len(rawzip),
             "sha256":digest(rawzip),"members":len(paths),"all_sha_crc_verified":True},
             "provider":args.provider,"actual_counts":result["actual_counts"],
             "retry_attempts":0}
    save(output.parent/(output.name+".receipt.json"),receipt)
    print(json.dumps(receipt,sort_keys=True))
    return 0 if result["observation_complete"] else 1


if __name__=="__main__":
    raise SystemExit(main())
