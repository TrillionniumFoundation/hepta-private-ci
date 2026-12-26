"""Time the actual score boundaries without changing the Rust binary or its task stream."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import monotonic_ns

from cache_tasks import HERE,require
from deferred_meter import TEST
from deferred_owner import assign,serve
from intent_load import STRICT,controller


def stamp():
    wall = monotonic_ns()
    state = controller()
    require(all(state[k]==v for k,v in STRICT.items()) and len(os.sched_getaffinity(0))==1,"quota")
    return [wall,state["cpu"]["usage_usec"]]


def observer(archive,sensor,address,mode,clock=stamp):
    rows = assign(archive,sensor,mode)
    entries = []
    code, = [c for c in serve.__code__.co_consts if getattr(c,"co_name",None)=="send"]
    def boundary(frame,event,arg):
        if event=="call" and frame.f_code is code:
            entries.append(clock())
    sys.setprofile(boundary)
    try:
        result = serve(address,rows)
    finally:
        sys.setprofile(None)
    require(len(entries)==19*8,"observations")
    # Include the archive in the same canonical report as the main task service.
    from cache_tasks import ARCHIVE
    result.update(mode=mode,archive=ARCHIVE)
    raw = (json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode()
    require(raw==(HERE/f"deferred_{mode}.json").read_bytes(),"same scoring")
    print(json.dumps([sha256(raw).hexdigest(),entries]))


def profile(binary,archive,native,mode,clock=stamp,program=__file__):
    begin,end = [],[]
    fingerprint = sha256(binary.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(prefix="pt-") as root:
        addr = Path(root)/"p"
        env = dict(os.environ,TMPDIR=root,RUST_MIN_STACK="8388608",HEPTA_TEST_CACHE_SOCKET=str(addr),
                   HEPTA_TEST_CACHE_DEFERRED="1")
        proc = subprocess.Popen([sys.executable,"-B","-S",program,"observer",archive,native,addr,mode],
                                stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env)
        try:
            require(proc.stderr.readline()==b"ready\n","observer")
            for i in range(8):
                env["HEPTA_TEST_CACHE_SLOT"] = str(i)
                begin.append(clock())
                p = subprocess.run([binary,"--ignored","--exact",TEST,"--test-threads=1"],
                                   capture_output=True,env=env,timeout=150)
                end.append(clock())
                require(p.returncode==0 and b"1 passed" in p.stdout,f"slot {i} exit {p.returncode}")
            data,err = proc.communicate(timeout=15)
            require(proc.returncode==0 and not err,"observer exit")
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=10)
    expected = (HERE/f"deferred_{mode}.json").read_bytes()
    report,events = json.loads(data)
    require(report==sha256(expected).hexdigest() and len(events)==152,"trace report")
    require(fingerprint==sha256(binary.read_bytes()).hexdigest(),"binary")
    blocks = {"admission":(0,1),"A":(1,7),"A_to_B":(7,8),"remaining_B":(8,17),
              "B_to_C":(17,18),"C_to_R":(18,19),"exit":(19,20)}
    def subtract(a,b):
        return [x-y for x,y in zip(a,b,strict=True)]
    totals = {name:[0,0] for name in blocks}
    slots = []
    for i in range(8):
        t = [begin[i]]+events[i*19:(i+1)*19]+[end[i]]
        d = [subtract(b,a) for a,b in zip(t,t[1:])]
        require(all(x>=0 and y>=0 for x,y,*_ in d),"monotonic")
        slots.append(d)
        for name,(l,r) in blocks.items():
            for j in range(2):
                totals[name][j] += t[r][j]-t[l][j]
    return dict(binary=fingerprint,receipt=report,mode=mode,wall_ns_and_scope_us=slots,totals=totals)


if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1]=="observer":
        observer(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4],sys.argv[5])
    else:
        print(json.dumps(profile(*map(Path,sys.argv[1:4]),sys.argv[4]),sort_keys=True,indent=2))
