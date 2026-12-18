"""One authorized frozen four-group stdlib reference, with a create-only claim."""
from datetime import datetime, timezone
import hashlib, json, os, platform, resource, signal, subprocess, sys, time, traceback
from pathlib import Path
SOURCE = "6f72590087786009ac1f14387076b0d92b0e28b6"
EXPECTED = {"plan_semantics.py":"8baa100ec1b3b1f75814a1ee18738c1da924b659","PROTOCOL.json":"33f253dfe12423525287a8f6f5f74221de3c63bf","DESIGN_ZH.md":"b962a20667d491c2b453b60183f653c769b49c4f","reference_contract.py":"a2a885209b6a7cec780d17831ab5c6dd90b062d2","owned_planner.py":"cef78184b14dddb2b5de2e79a4aaa42963a151ca","SOURCE_MANIFEST.json":"3dd1b0f39f0e284f51a65fff4e9c6cc5859d7c5a"}
EXEC = Path(__file__).resolve().parent
ROOT = EXEC.parent
OUT = ROOT/"reference_v1"

def utc():
    return datetime.now(timezone.utc).isoformat()

def write(path,value):
    with path.open("x") as s:
        json.dump(value,s,indent=2,allow_nan=False)
        s.write("\n")
        s.flush()
        os.fsync(s.fileno())

def identity(path):
    b=path.read_bytes()
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}

def sources():
    r={n:identity(ROOT/n) for n in EXPECTED}
    if any(r[n]["git_blob"]!=s for n,s in EXPECTED.items()):
        raise ValueError("Frozen source bytes differ")
    return r

def limits():
    resource.setrlimit(resource.RLIMIT_CPU,(10,10))
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))

def main():
    write(EXEC/"CLAIM.json",{"source_commit":SOURCE,"claimed_utc":utc(),
          "key":"policy-native-plan-6f725900-reference-v1"})
    tick=time.perf_counter()
    end={"source_commit":SOURCE,"started_utc":utc(),"complete":False,"fatal":None,
         "science_dispatched":False,"child_exit_code":None,"timed_out":False}
    child,before=None,None
    prior=resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        if platform.python_version()!="3.12.16":
            raise ValueError("Frozen Python 3.12.16 required")
        before=sources()
        write(EXEC/"SOURCE_BINDING.json",{"source_commit":SOURCE,"files":before})
        OUT.mkdir(exist_ok=False)
        argv=[sys.executable,"-B",str(ROOT/"reference_contract.py")]
        env=dict(os.environ)
        for n in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
            env[n]="1"
        write(EXEC/"START.json",{"started_utc":utc(),"argv":argv,"python":platform.python_version(),
              "platform":platform.platform(),"wall_seconds":15,"cpu_seconds":10,
              "address_space_bytes":268435456,"blas_threads":1})
        write(EXEC/"DISPATCH.json",{"requested_utc":utc(),"argv":argv,"attempt":1})
        with (OUT/"STDOUT.raw.txt").open("xb") as stdout,(OUT/"STDERR.raw.txt").open("xb") as stderr:
            child=subprocess.Popen(argv,stdout=stdout,stderr=stderr,env=env,cwd=ROOT,
                                   start_new_session=True,preexec_fn=limits)
            end.update(science_dispatched=True,pid=child.pid)
            try:
                child.wait(timeout=max(.01,15-(time.perf_counter()-tick)))
            except subprocess.TimeoutExpired:
                end["timed_out"]=True
                os.killpg(child.pid,signal.SIGKILL)
                child.wait()
            end["child_exit_code"]=child.returncode
        raw=(OUT/"STDOUT.raw.txt").read_bytes()
        result=json.loads(raw)
        with (OUT/"RESULT.json").open("xb") as s:
            s.write(raw)
        wanted=["all_six_reachable_profiles_and_score_orders",
                "full_head_is_a_child_policy_not_direct_to7",
                "ordinal_exact_ties_and_adjacent_binary64","invalid_physical_profile_and_revision"]
        if (child.returncode or end["timed_out"] or not result["complete"] or result["fatal"]
                or [r["name"] for r in result["groups"]]!=wanted
                or not all(r["passed"] for r in result["groups"])
                or any(result[k] for k in ("model_calls","native_calls","fitted_policy_evaluations","live_owner_calls"))):
            raise AssertionError("The four registered groups did not pass completely")
        end.update(complete=True,groups=4)
    except BaseException:
        end["fatal"]=traceback.format_exc()
    finally:
        if child is not None and child.poll() is None:
            os.killpg(child.pid,signal.SIGKILL)
            child.wait()
            end["child_exit_code"]=child.returncode
        try:
            after=sources()
            end.update(sources_after=after,source_unchanged=before==after)
            if before!=after:
                raise AssertionError("Source before/after differs")
        except BaseException:
            end["complete"]=False
            end["fatal"]=(end["fatal"] or "")+"\n"+traceback.format_exc()
        usage=resource.getrusage(resource.RUSAGE_CHILDREN)
        end.update(finished_utc=utc(),wall_seconds=time.perf_counter()-tick,
                   child_user_cpu_seconds=usage.ru_utime-prior.ru_utime,
                   child_system_cpu_seconds=usage.ru_stime-prior.ru_stime,
                   child_peak_rss_kib=usage.ru_maxrss)
        end["files"]={str(p.relative_to(ROOT)):identity(p) for d in (OUT,EXEC) if d.exists()
                      for p in sorted(d.iterdir()) if p.is_file()}
        write(EXEC/"END.json",end)
    print(json.dumps({k:end.get(k) for k in ("complete","groups","child_exit_code","wall_seconds","fatal")}),flush=True)
    return 0 if end["complete"] else 4

if __name__=="__main__":
    raise SystemExit(main())
