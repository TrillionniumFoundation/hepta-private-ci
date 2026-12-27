"""Offline verification of the V12 research package in a clean checkout."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def main():
    if not __debug__:
        raise RuntimeError("assertions are required")
    env = dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",
               PYTHONDONTWRITEBYTECODE="1")
    for k in ("PYTHONOPTIMIZE",):
        env.pop(k,None)
    def run(folder,*args,stdin=None):
        r = subprocess.run([sys.executable,"-B",*args],cwd=ROOT/folder,env=env,input=stdin,
                           stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        if r.returncode:
            sys.stderr.buffer.write(r.stderr)
            raise RuntimeError((folder,args,r.returncode))
        return r.stdout,r.stderr

    def data(rel):
        return (ROOT/rel).read_bytes()
    checks = {}
    with tempfile.TemporaryDirectory() as temp:
        for name,flag in [("positive_arm",[]),("positive_policy",["--stop"])]:
            (Path(temp)/(name+".py")).write_bytes(run("joint","repair.py",*flag)[0])
        paths = [temp,str(ROOT/"structure")]
        if env.get("PYTHONPATH"):
            paths.extend(str(Path(p).resolve()) for p in env["PYTHONPATH"].split(os.pathsep) if p)
        env["PYTHONPATH"] = os.pathsep.join(paths)
        for folder in ["audit","runtime","structure","speech","speech/transfer","paired",
                       "paired/native","paired/batch","settlement","joint","hybrid","robust","progressive"]:
            # Avoid ambiguous bare imports between independent experiments.
            out,err = run(folder,"-m","unittest","discover","-q","-p","test_*.py")
            completed = re.search(rb"Ran (\d+) tests?",err)
            assert completed and int(completed[1])>0 and b"skipped" not in err,err
            checks[folder] = int(completed[1])
            print(folder,checks[folder],file=sys.stderr,flush=True)
        run("joint","audit.py")
        records = [json.loads(s) for s in data("settlement/cloud.jsonl").splitlines()]
        assert records[-2] == {"compute_succeeded":True,"release":"confirmed"}
        assert sha256(run("settlement","bundle.py")[0]).hexdigest()==records[0]["source_sha256"]
        assert sha256(data("settlement/result.json")).hexdigest()==records[-1]["result_sha256"]
        assert json.loads(data("hybrid/check.json"))["replay"]["unique_trained_states"]==12
        assert json.loads(data("progressive/dual_results.json"))["external"]["all_exits"]==64
        assert sha256(data("runtime/choose.hepta")).hexdigest()==json.loads(
            data("progressive/live.json"))["backend"]["source_sha256"]
        native = False
        if len(sys.argv)>1:
            path = str(Path(sys.argv[1]).resolve())
            sample = run("progressive","portable.py",path,stdin=data("progressive/request.jsonl"))[0]
            assert json.loads(sample)==json.loads(data("progressive/response.jsonl"))
            online = json.loads(run("progressive","online.py",path)[0])
            archived = json.loads(data("progressive/live.json"))
            assert online["cohorts"]==archived["cohorts"]
            compact = json.loads(run("progressive","native_compact.py",path)[0])
            expected = json.loads(data("progressive/native_compact.json"))
            for key in ("policy_sha256","policy_bytes","sessions","packed","tests","total_verified_calls"):
                assert compact[key]==expected[key],key
            native = True
    print(json.dumps(dict(tests=checks,total=sum(checks.values()),joint_audit=True,
                          colab_hashes=True,native_sample_and_replay=native),indent=2))


if __name__=="__main__":
    main()
