"""One bounded two-generation numerical unit, no future evaluation entry."""
from pathlib import Path
import json
import os
import subprocess
import sys
import time

START = time.monotonic_ns()

from room_data import check,digest,encode
from site_data import HERE,read
from site_native import keep
from bikes_deps import ready
from bikes_native import ARMS,SEEDS,Runner,load,model,pin
from bikes_opt import train

FILES = ("bikes_native.py","bikes_unit.py","bikes_opt.py","bikes_reader.py","bikes_deps.py",
         "bikes_data.py","bikes_views.json","bikes_deps.json","site_native.py","site_data.py",
         "room_data.py","readout_model.py","linear_native.py","TRANSFER112_PROTOCOL.md")


def manifest(exe):
    return dict(source={f:digest((HERE/f).read_bytes()) for f in FILES},
                exe=digest(Path(exe).read_bytes()),arms=ARMS,seeds=SEEDS,
                cpu_limit=1,memory_limit=2**31,output_limit=2**29,seconds=1200)


def scope():
    entry = next(v[3:] for v in Path("/proc/self/cgroup").read_text().splitlines() if v.startswith("0::"))
    c = Path("/sys/fs/cgroup")/entry.lstrip("/")
    def content(n):
        return (c/n).read_text().strip()
    quota,period = map(int,content("cpu.max").split())
    mem = int(content("memory.max"))
    peak = int(content("memory.peak"))
    check(quota==period and mem==2**31 and 0<=peak<=mem,"cgroup resources")
    return dict(quota=quota,period=period,max_memory=mem,peak=peak,
                cpu_usec=int(dict(v.split() for v in content("cpu.stat").splitlines())["usage_usec"]))


def stage(mode,g,folder,entry,exe,abi,dst):
    buf = subprocess.check_output([sys.executable,"-B",HERE/"bikes_reader.py",mode,str(g),
                                  folder,entry,exe,abi,dst],timeout=120)
    check((dst/"receipt.json").read_bytes()==buf,"child receipt")
    return json.loads(buf)


def run(key,exe,abi,ref,wheel,folder,root):
    unit = int(key)
    check(0<=unit<56,"roster")
    arm,seed = ARMS[unit//8],SEEDS[unit%8]
    src = manifest(exe)
    check(encode(src)==(HERE/"bikes_frozen.json").read_bytes(),"implementation")
    root.mkdir(exist_ok=False)
    keep(root/"begin.json",encode(dict(unit=unit,arm=arm,seed=seed,pin=pin(src),scope=scope())))
    deps = ready(ref,wheel)
    schedule = deps.schedule.schedule(seed)
    keep(root/"schedule.json",encode(schedule))
    h = Runner(root/"native",exe,abi,src["exe"],schedule)
    current = model(arm,seed,"start",schedule["initial"]["theta_q24"])
    history = []
    for g in (1,2):
        before = time.monotonic_ns()
        dst = root/f"g{g}"
        dst.mkdir()
        rows = load(folder,f"train{g}")
        y = load(folder,f"train{g}_labels")
        calls = h.count.copy()
        check(before-START<1200*10**9,"deadline")
        proposal,method = train(h,arm,seed,g,current,rows,y,schedule["generations"][g-1],deps,dst)
        charge = dict(h.count-calls)
        expected = (0,0,0) if arm=="frozen" else (0,256,0) if arm=="box_lsq" else (
            (1024,0,0) if arm=="two_sided" else (1024,1024,0 if arm=="reverse_mode" else 64))
        check(tuple(charge.get(k,0) for k in ("reader_scores","eligibility","update"))==expected,
              "training budget")
        candidates = dict(parent=current,candidate=proposal,q=h.q,k=h.k,exe=src["exe"],
                          train=pin(rows),train_labels=pin(y),method=method,charge=charge,
                          arm=arm,seed=seed,generation=g)
        entrants = dst/"entrants.json"
        keep(entrants,encode(candidates))
        selected = stage("select",g,folder,entrants,exe,abi,dst/"selection")
        check(selected["entry"]==pin(candidates) and selected["parent"]==pin(current)
              and selected["candidate"]==pin(proposal),"selection identity")
        selected_file = dst/"selection/receipt.json"
        hot = stage("use",g,folder,selected_file,exe,abi,dst/"use")
        cold = stage("use",g,folder,selected_file,exe,abi,dst/"cold")
        check(hot==cold and hot["entry"]==pin(selected) and hot["rows"]==16,"independent reuse")
        current = selected["selected"]
        event = dict(g=g,method=method,train=charge,entry=pin(candidates),receipt=pin(selected),
                     parent=selected["parent"],candidate=selected["candidate"],version=pin(current),
                     head=selected["selected_head"],verdict=selected["decision"],
                     losses=selected["loss_q48"],use=pin(hot),future_of_validation=hot["pred"],
                     validation_scores=selected["scores"],elapsed_ns=time.monotonic_ns()-before)
        history.append(event)
        keep(dst/"closed.json",encode(event))
        print(unit,g,event["verdict"],flush=True)
    retained = stage("retain",2,folder,selected_file,exe,abi,root/"retention")
    native = h.finish()
    check(pin(manifest(exe))==pin(src),"actual post-use source")
    files = {p.relative_to(root).as_posix():digest(p.read_bytes()) for p in sorted(root.rglob("*"))
             if p.is_file()}
    receipts = dict(unit=unit,arm=arm,seed=seed,source=pin(src),schedule=pin(schedule),
                    history=history,retention_q48=retained["loss_q48"],native_calls=native["calls"],
                    native_counts=native["counts"],reader=pin(native["readers"]),custody=pin(files),
                    files=len(files),scope=scope(),elapsed_ns=time.monotonic_ns()-START)
    size = sum((root/p).stat().st_size for p in files)
    receipts["payload_bytes"] = size
    final = encode(receipts)
    check(size+len(final)<=2**29 and time.monotonic_ns()-START<1200*10**9,"unit limits")
    keep(root/"terminal.json",final)
    print("COMPLETE",unit,digest(final),time.monotonic_ns()-START,flush=True)


if __name__=="__main__":
    if sys.argv[1]=="freeze":
        sys.stdout.buffer.write(encode(manifest(sys.argv[2])))
    else:
        run(*sys.argv[1:-1],Path(sys.argv[-1]))
