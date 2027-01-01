#!/usr/bin/env python3
"""One bounded invocation of the independently reviewed nine-group source."""
import hashlib,json,os,subprocess,sys,time,traceback
from pathlib import Path

ROOT=Path(__file__).resolve().parent
PINS={"THEORY_ZH.md":{"sha256":"681a2e3f40f9974f3c41581dff47350ff47b70fe1d4896d3fd1c5ea92591cf44","bytes":9997},"PROTOCOL.json":{"sha256":"5fdb8635b5f1fe2ed8d83bd3e9e0ee120423b785263156afc75b5632c751bf27","bytes":1534},"fraction_controls.py":{"sha256":"9d9f06e118e2447afb8842caa492bf38ab7d35deb3a8b872a31ec6adfab3a8cd","bytes":46396},"CONTROL_PLAN.json":{"sha256":"ef58975b664ae30af0ffdd72a21f76c2042d74cf31f3251ae9d624b03a50c75f","bytes":4529},"REVISION_CHANGELOG.json":{"sha256":"f3d788c6a5ca4509bdbcc3ee5b52eb52797606476fb153e10a1e3680bf29931d","bytes":4488},"peer_review_001/PEER_REVIEW_ZH.md":{"sha256":"5ea8d6233c8dcc102f0e9325dd8396d9c4497f41279adb92f4ba418bae5c41d7","bytes":3806},"peer_review_001/REVIEW.json":{"sha256":"e6e618a63c5f5972be64d226d6bba2e41114e12982e7621457335700c795d691","bytes":1031},"prior_v1/THEORY_ZH.md":{"sha256":"e1d18cc9a5ee3c929bdfeab3e28e1e0f218641d999fc001a477aecbe338b6896","bytes":8467},"prior_v1/PROTOCOL.json":{"sha256":"9ae2956e14c5808f151a7fe2f33a437c043bd54e6467968f72e056f787188020","bytes":1526},"AUTHORING_RECEIPT.json":{"sha256":"58c116abe43ad1a1ebb0bae14f6131e154fd4c8ec10e97ce9221c866748ee00e","bytes":2833}}
ZERO_FIELDS=("model_calls","real_users","training_runs","native_compilations","network_calls","quartic_root_solver_runs","owner_mutations")

def identity(path):
    data=path.read_bytes()
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def write_new(path,obj):
    with path.open("x",encoding="utf-8") as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)
        f.write("\n")

def main():
    attempt=ROOT/"execution_001"
    attempt.mkdir(exist_ok=False)
    record={"schema":"hepta.operator-rank-one.outer-execution.v1","attempt":1,
            "automatic_retry":False,"child_started":False,"child_reaped":False,
            "utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
            "outer_child_timeout_seconds":40,"source_pins":PINS,
            "wrapper":identity(Path(__file__)),
            "validation_passed":False}
    write_new(attempt/"OUTER_STARTED.json",record)
    start=time.monotonic_ns()
    proc=None
    try:
        before={name:identity(ROOT/name) for name in PINS}
        record["sources_before"]=before
        if before!=PINS:
            raise RuntimeError("exact frozen source identity mismatch before execution")
        review=json.loads((ROOT/"ROOT_STATIC_REVIEW.json").read_text())
        if review.get("source_sha256")!=PINS["fraction_controls.py"]["sha256"] or not review.get("full_source_read"):
            raise RuntimeError("root full-source review mismatch")
        with (attempt/"ROOT_STATIC_REVIEW.json").open("xb") as f:
            f.write((ROOT/"ROOT_STATIC_REVIEW.json").read_bytes())
        command=[sys.executable,"-I","-B",str(ROOT/"fraction_controls.py"),
                 "--output",str(attempt/"scientific")]
        record["command"]=command
        child_start=time.monotonic_ns()
        with (attempt/"stdout.log").open("xb") as out,(attempt/"stderr.log").open("xb") as err:
            proc=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=out,stderr=err,cwd=ROOT)
            record["child_started"]=True
            record["child_pid"]=proc.pid
            try:
                record["exit_code"]=proc.wait(timeout=40)
                record["timed_out"]=False
            except subprocess.TimeoutExpired:
                record["timed_out"]=True
                proc.kill()
                record["exit_code"]=proc.wait(timeout=5)
            record["child_reaped"]=proc.returncode is not None
        record["whole_child_wall_ns"]=time.monotonic_ns()-child_start
        after={name:identity(ROOT/name) for name in PINS}
        record["sources_after"]=after
        record["sources_unchanged"]=before==after==PINS
        result_path=attempt/"scientific"/"RESULTS.json"
        if result_path.is_file() and result_path.stat().st_size<=4194304:
            result=json.loads(result_path.read_text())
            checks={
                "schema":result.get("schema")=="hepta.operator-rank-one.fraction-results.v1",
                "nine_groups":result.get("groups_planned")==9 and result.get("groups_attempted")==9 and result.get("groups_passed")==9,
                "nine_actual_records":isinstance(result.get("groups"),list) and len(result["groups"])==9 and all(x.get("passed") is True for x in result["groups"]),
                "zero_fields":all(type(result.get(k)) is int and result[k]==0 for k in ZERO_FIELDS),
                "no_adoption":result.get("production_adoption") is False,
                "no_retry":result.get("automatic_retry") is False,
                "passed":result.get("passed") is True,
                "sources":result.get("sources_unchanged") is True,
                "no_execution_error":result.get("execution_error") is None,
                "exit":record["exit_code"]==0 and not record["timed_out"] and record["child_reaped"],
                "outer_sources":record["sources_unchanged"],
            }
            record["checks"]=checks
            record["validation_passed"]=all(checks.values())
            record["result_identity"]=identity(result_path)
            record["scientific_summary"]={k:result.get(k) for k in ("passed","groups_planned","groups_attempted","groups_passed","assertions","actual_counts","cpu_ns","wall_ns","maxrss","maxrss_unit",*ZERO_FIELDS,"production_adoption","automatic_retry")}
        else:
            record["error"]="RESULTS.json absent or larger than fixed limit"
    except BaseException as exc:
        record["error"]=repr(exc)
        record["traceback"]=traceback.format_exc()
        if proc is not None and proc.poll() is None:
            proc.kill()
            record["exit_code"]=proc.wait(timeout=5)
            record["child_reaped"]=proc.returncode is not None
    finally:
        record["whole_outer_wall_ns"]=time.monotonic_ns()-start
        record["output_files"]=[{"path":str(p.relative_to(attempt)),**identity(p)}
                                for p in sorted(attempt.rglob("*")) if p.is_file()]
        write_new(attempt/"OUTER_RESULT.json",record)
    print(json.dumps({"attempt_directory":str(attempt),"validation_passed":record["validation_passed"],
        "child_started":record["child_started"],"child_reaped":record["child_reaped"],
        "exit_code":record.get("exit_code"),"whole_child_wall_ns":record.get("whole_child_wall_ns"),
        "scientific_summary":record.get("scientific_summary"),"error":record.get("error")},sort_keys=True))
    return 0 if record["validation_passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
