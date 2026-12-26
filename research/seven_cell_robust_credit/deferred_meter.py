"""Cost of 17 sequential signed terminal tasks and two restarts under one quota."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import monotonic_ns as now

from cache_tasks import HERE,require
from intent_load import STRICT,controller,usage

TEST = "learning_fit::cache::calendar_refresh_with_external_questions"


def measure(binary,archive,native,mode,strict,probe=None):
    require(mode in ("clock","value"),"assignment")
    image = sha256(binary.read_bytes()).hexdigest()
    expected = (HERE/f"deferred_{mode}.json").read_bytes()
    def snapshot():
        state = controller()
        if strict:
            require(all(state[k]==v for k,v in STRICT.items()) and len(os.sched_getaffinity(0))==1,"quota")
        if probe is not None:
            probe()
        return state
    initial = snapshot()
    results = []
    with tempfile.TemporaryDirectory(prefix="dq-") as root:
        address = Path(root)/"peer"
        env = dict(os.environ,TMPDIR=root,RUST_MIN_STACK="8388608",HEPTA_TEST_CACHE_SOCKET=str(address),
                   HEPTA_TEST_CACHE_DEFERRED="1")
        require(len(os.fsencode(address))<104,"short socket root")
        start = now()
        proc = subprocess.Popen([sys.executable,"-B","-S",HERE/"deferred_owner.py",
                                 archive,address,native,mode],stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE,env=env)
        try:
            require(proc.stderr.readline()==b"ready\n" and address.is_socket(),"owner ready")
            opened = now()
            for slot in range(8):
                env["HEPTA_TEST_CACHE_SLOT"] = str(slot)
                before = snapshot()
                cpu = usage()
                then = now()
                p = subprocess.run([binary,"--ignored","--exact",TEST,"--test-threads=1"],
                                   capture_output=True,env=env,timeout=150)
                elapsed = now()-then
                child = usage()-cpu
                after = snapshot()
                if p.returncode or b"1 passed" not in p.stdout:
                    # Retain only a bounded classification; never expose host logs in receipts.
                    import re
                    err = p.stdout+b"\n"+p.stderr
                    tags = [s for s in ("timed out","timeout","database","disk","permission denied",
                                        "too many open files","stack overflow","no space left","panic",
                                        "connection reset","broken pipe","assertion","deadline","not found")
                            if s.encode() in err.lower()]
                    where = re.findall(rb"([a-zA-Z0-9_]+\.rs:\d+:\d+)",err)
                    print(json.dumps(dict(slot=slot,exit=p.returncode,sha=sha256(err).hexdigest(),
                                          elapsed_ns=elapsed,completed=len(results),matches=tags,
                                          locations=[z.decode() for z in where[:5]])),file=sys.stderr)
                    raise ValueError(f"slot {slot} exit {p.returncode}")
                def difference(k):
                    return after["cpu"][k]-before["cpu"][k] if "cpu" in before else None
                results.append(dict(slot=slot,available_ns=elapsed,child_ns=child,scope_us=difference("usage_usec"),
                                    throttles=difference("nr_throttled"),on_time=elapsed<=4000000000))
            actual,errors = proc.communicate(timeout=15)
            require(proc.returncode==0 and not errors and actual==expected,"host consistency")
            complete = now()
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=10)
    final = snapshot()
    require(sha256(binary.read_bytes()).hexdigest()==image,"same image")
    return dict(mode=mode,strict=strict,initial=initial,final=final,slots=results,prepare_ns=opened-start,
                complete_ns=complete-start,binary=image,report=sha256(expected).hexdigest(),
                turns=17,passed=sum(r["on_time"] for r in results))


if __name__=="__main__":
    os.umask(0o077)
    binary,archive,native,mode,limit = sys.argv[1:]
    require(limit in ("strict","normal"),"limit")
    result = measure(Path(binary),Path(archive),Path(native),mode,limit=="strict")
    print(json.dumps(result,sort_keys=True,indent=2))
