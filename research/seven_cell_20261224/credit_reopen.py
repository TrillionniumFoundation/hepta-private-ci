"""Same-boot, multi-process owner and delayed-feedback qualification. No replay dispatch."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import bridge
from kernels import INPUTS

ROOT = Path(__file__).resolve().parent
THIS = Path(__file__).resolve()
PORT = ROOT/"bridge.py"
BASE = "0709c7d3d80f1ee1a3a0216b5b5fc2c7a2650089"
BUDGET = {"complete":{"memory":13,"quarter":2,"trace":6},
          "missing":{"memory":9,"quarter":2,"trace":4}}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def save(path, record):
    bridge.retain(path.parent,path.name,record)


def require(value):
    if not value:
        raise ValueError("independent owner invariant")


def inventory(path):
    return {f.relative_to(path).as_posix():digest(f) for f in sorted(path.rglob("*")) if f.is_file()}


def interrupted():
    # Same transport up through the fsynced BEGIN. No attempt to make up a lost return.
    kernel,calls,libs,num = sys.argv[1:]
    require(kernel=="memory" and num=="16")
    original = bridge.retain
    def cut(folder, name, value):
        require(name=="16.begin" and value["index"]==16)
        original(folder,name,value)
        os._exit(72)
    bridge.retain = cut
    bridge.run(kernel,Path(calls),Path(libs),int(num))
    raise RuntimeError("cut was not reached")


def audit_calls(folder, case):
    count = Counter()
    seen = set()
    native_ns = 0
    for i in range(1,1+sum(BUDGET[case].values())+int(case=="missing")):
        base = f"{i:02}"
        a = json.loads((folder/(base+".begin")).read_bytes())
        seen.add(base+".begin")
        name = a["kernel"]
        require(a["index"]==i and a["library"]==INPUTS[name][-1])
        if case=="missing" and i==16:
            require(name=="memory" and not (folder/"16.return").exists())
            continue
        b = json.loads((folder/(base+".return")).read_bytes())
        seen.add(base+".return")
        require(all(b[k]==v for k,v in a.items()) and b["status"]=={"memory":88,"quarter":128,"trace":832}[name])
        u,v = ([bytes.fromhex(e) for e in b[f]] for f in ("before","after"))
        require(u[0]==v[0] and u[2]==v[2] and u[1][:16]==v[1][:16] and u[1][-16:]==v[1][-16:])
        count[name] += 1
        native_ns += b["duration_ns"]
    require(count==BUDGET[case] and seen==set(inventory(folder)))
    return dict(returns=dict(count),begins=len(seen)-sum(count.values()),native_ns=native_ns)


def run(exe,libs,dest):
    dest.mkdir(mode=0o700)
    pins = {k:digest(libs/(k+".so")) for k in INPUTS}
    require(all(pins[k]==v[-1] for k,v in INPUTS.items()))
    freeze = dict(sha=BASE,pins=pins,exe=digest(exe),protocol=digest(ROOT/"PROCESS_PROTOCOL.md"),
                  harness=digest(THIS),port=digest(PORT),kernels=digest(ROOT/"kernels.py"),
                  budget=BUDGET,targets=[(1<<22),0],biases=[0,1<<24])
    save(dest/"freeze.json",freeze)
    report = dict(freeze=freeze)
    for case in BUDGET:
        owner = dest/case
        control = dest/(case+"-observer")
        control.mkdir()
        times = []
        phases = []
        missing = control/"not-available"
        def one(stage, stamp=0, readonly=False):
            before = inventory(owner) if readonly else {}
            slot = control/str(len(phases))
            slot.mkdir()
            port = THIS if stage=="cut" else PORT
            if readonly:
                port = missing
            require(digest(exe)==freeze["exe"])
            save(slot/"admission.json",dict(stage=stage,time=stamp,read_only=readonly))
            tic = time.monotonic_ns()
            p = subprocess.run([exe,stage,owner,port,missing if readonly else libs,str(stamp)],
                               capture_output=True,timeout=70)
            elapsed = time.monotonic_ns()-tic
            if p.returncode:
                (slot/"error.txt").write_bytes(p.stderr)
                raise RuntimeError(f"failed stage {stage} status {p.returncode}")
            r = json.loads(p.stdout)
            save(slot/"answer.json",r)
            require(r["phase"]==stage and (not stamp or stamp==r["start"]))
            if readonly:
                require(not r["calls"] and inventory(owner)==before)
            times.append(elapsed)
            phases.append(r)
            return r
        first, latest = one("a"), one("b")
        writes = [first["detail"],latest["detail"]]
        require(writes[0]["origin"]!=writes[1]["origin"] and writes[0]["parent"]!=writes[1]["parent"])
        if case=="complete":
            uses = one("read")
            start = uses["start"]
            repeat = one("repeat",start,True)
            require(repeat["detail"]==uses["detail"])
            # Use the same boot clock and deliberately cross the old delivery boundary.
            remaining = uses["read_deadline"]/1e6-time.clock_gettime(time.CLOCK_BOOTTIME)
            if remaining>0:
                time.sleep(remaining+.05)
            b = one("late-b",start)
            a = one("late-a",start)
            checks = one("verify",start,True)
            require(one("verify",start,True)==checks)
            for i,z in enumerate((a,b)):
                u = uses["detail"]["uses"][i]
                c = checks["detail"]["rows"][i]
                f = z["detail"]
                for key in ("origin","parent"):
                    require(writes[i][key]==u[key]==c[key]==f[key])
                require(c["head"]==u["head"]==writes[i]["head"] and c["key"]==f["key"])
                require(f["target"]==freeze["targets"][i] and u["observed"]<=uses["read_deadline"]<f["outcome_time"])
            require([r["calls"] for r in phases]==[8,7,4,0,1,1,0,0])
        else:
            cut = one("cut")
            v = one("uncertain",cut["start"],True)
            require(one("uncertain",cut["start"],True)==v and v["usage"]==[15,16,1])
            require([r["calls"] for r in phases]==[8,7,1,0,0])
        manifest = inventory(owner)
        save(control/"inventory.json",manifest)
        report[case] = dict(calls=audit_calls(owner/"calls",case),files=len(manifest),
                            history=digest(control/"inventory.json"),phases=phases,process_ns=times)
        require(inventory(owner)==manifest)
        save(control/"completed.json",report[case])
    save(dest/"result.json",report)
    print("ok",[(case,b["files"],b["calls"]) for case,b in report.items() if case in BUDGET])


if __name__=="__main__":
    if sys.argv[1]=="memory":
        interrupted()
    else:
        run(*(Path(arg).resolve() for arg in sys.argv[1:]))
