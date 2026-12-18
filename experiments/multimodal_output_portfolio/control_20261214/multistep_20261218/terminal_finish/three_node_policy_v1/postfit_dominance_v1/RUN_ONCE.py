"""One bounded evaluation of already published exact post-fit Fraction algebra."""
from datetime import datetime, timezone
import hashlib, json, os, platform, resource, subprocess, sys, time, traceback
from pathlib import Path

ROOT=Path(__file__).resolve().parent
PYTHON="/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write(p,value):
    with p.open("x") as f:
        json.dump(value,f,indent=2,allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def execute():
    receipts,output=ROOT/"execution_v1",ROOT/"results_v1"
    receipts.mkdir(exist_ok=False)
    tick,usage=time.perf_counter(),resource.getrusage(resource.RUSAGE_CHILDREN)
    stamp=lambda:datetime.now(timezone.utc).isoformat()
    write(receipts/"CLAIM.json",{"utc":stamp(),"no_retry":True,"pid":os.getpid()})
    result={"complete":False,"fatal":None,"started_utc":stamp(),"child_exit_code":None,
            "timed_out":False,"content_reads":0,"model_calls":0,"fit_calls":0}
    source={ROOT/"audit.py":"813c3017ded3d1cdae330ef4a8c2e764e6475819439c2d9bbec9c9a3ca49f107",
            ROOT/"DERIVATION_ZH.md":"2bc7a45c941cc92ef7813f6382b829de71a052c586bee1a74999ae810e2741e9",
            ROOT.parent/"training_v1/POLICY.json":"fabca726ff6ebeec06a38b5260e038e107d0e8d9c3640bf27f1f8bc74c7ac274"}
    child=None
    try:
        if (platform.python_version()!="3.12.16" or Path(sys.executable).resolve()!=Path(PYTHON).resolve()
                or output.exists() or any(sha(p)!=s for p,s in source.items())):
            raise ValueError("Frozen source, original policy, exact runtime and fresh namespace required")
        command=[PYTHON,"-B",str(ROOT/"audit.py"),"--policy",str(ROOT.parent/"training_v1/POLICY.json"),
                 "--output",str(output)]
        write(receipts/"START.json",{"utc":stamp(),"source_commit":"4025fbf3f5da545f9715fa29a84ee2d513bbaa2b",
              "source_sha256":{str(p):s for p,s in source.items()},"wrapper_sha256":sha(Path(__file__)),
              "command":command,"limits":{"wall_seconds":30,"cpu_seconds":10,"address_space_bytes":536870912}})
        def limits():
            resource.setrlimit(resource.RLIMIT_CPU,(10,10))
            resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
        with (receipts/"STDOUT.raw.txt").open("x") as out,(receipts/"STDERR.raw.txt").open("x") as err:
            child=subprocess.Popen(command,stdout=out,stderr=err,preexec_fn=limits)
            write(receipts/"DISPATCH.json",{"utc":stamp(),"pid":child.pid})
            try:
                result["child_exit_code"]=child.wait(timeout=30-(time.perf_counter()-tick))
            except subprocess.TimeoutExpired:
                child.kill()
                result["child_exit_code"]=child.wait(timeout=5)
                result["timed_out"]=True
        actual=json.loads((output/"RESULT.json").read_text()) if (output/"RESULT.json").exists() else {}
        result["complete"]=(actual.get("complete") is True and result["child_exit_code"]==0
                            and not result["timed_out"] and time.perf_counter()-tick<=30)
    except BaseException:
        result["fatal"]=traceback.format_exc()
    finally:
        if child is not None and child.poll() is None:
            child.kill()
            result["cleanup_exit_code"]=child.wait(timeout=5)
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        same=all(p.is_file() and sha(p)==s for p,s in source.items())
        result.update(source_and_policy_unchanged=same,completed_utc=stamp(),wall_seconds=time.perf_counter()-tick,
                      child_user_cpu_seconds=after.ru_utime-usage.ru_utime,
                      child_system_cpu_seconds=after.ru_stime-usage.ru_stime,child_peak_rss_kib=after.ru_maxrss)
        if not same:
            result["complete"]=False
        write(receipts/"END.json",result)
    print(json.dumps(result),flush=True)
    return 0 if result["complete"] else 4


if __name__=="__main__":
    raise SystemExit(execute())
