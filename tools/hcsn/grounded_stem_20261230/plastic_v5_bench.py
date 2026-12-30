"""Separate isolated write experiments. Linux process counters are not device traffic."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
from time import monotonic_ns as clock

if __package__:
    from . import plastic_v5_crashes as trial
else:
    import plastic_v5_crashes as trial
s,h,c,e=trial.s,trial.h,trial.c,trial.e
need=s.need
KINDS=("raw","fields","hybrid")
ARMS=tuple((kind,mode) for kind in KINDS for mode in ("ordered","cached"))


def io():
    try:
        pairs=Path("/proc/self/io").read_text().splitlines()
        values={k:int(x) for k,x in (line.split(": ",1) for line in pairs)}
        result={k:values[k] for k in ("wchar","syscw","write_bytes","cancelled_write_bytes")}
    except (OSError,ValueError,KeyError):
        return None
    result["ru_oublock"]=resource.getrusage(resource.RUSAGE_SELF).ru_oublock
    return result


def delta(a,b):
    return None if a is None or b is None else {k:b[k]-a[k] for k in a}


def sizes(path):
    entries=[(path/k).stat() for k in s.NAMES]
    return dict(lengths=[x.st_size for x in entries],allocated_bytes=[x.st_blocks*512 for x in entries])


def quantile(values):
    ranked=sorted(values)
    need(len(values)==96 and min(values)>=0,"samples")
    return dict(p50=ranked[47],p95=ranked[91],p99=ranked[95],total=sum(ranked))


def writer(report,source,path,kind,policy):
    j,w,raw=trial.inputs(report,source)
    need((kind,policy) in ARMS,"arm")
    magic={"raw":b"","fields":c.MAGIC,"hybrid":h.MAGIC}[kind]
    encode={"raw":lambda b:b,"fields":c.encode_frame,"hybrid":h.encode}[kind]
    sync=policy=="ordered"
    metrics=s.measure()
    flush=s.measure()
    headers=s.head(magic+j[:40],w[:112])
    anchor=s.cursor(0,headers)
    before=io()
    start=clock()
    s.create(path,headers,metrics,sync)
    fds=s.open_all(path)
    initialized=clock()
    enc=[]
    elapsed=[]
    lengths=list(map(len,headers))
    try:
        for i,frame in enumerate(raw,1):
            a=clock()
            group=s.next_record(anchor,encode(frame),w[112*i:112*(i+1)])
            b=clock()
            s.append(fds,group,metrics,sync)
            anchor=s.cursor(i,group)
            d=clock()
            lengths.extend(map(len,group))
            enc.append(b-a)
            elapsed.append(d-a)
        stop=clock()
        after=io()
        visible=sizes(path)
        visible_data=s.load(path)
        # Keep separate the final cache drain from the per-frame workload.
        drain_begin=clock()
        if not sync:
            for fd in fds:
                s.sync(fd,flush)
            s.sync_dirs(path,flush)
        drain_end=clock()
        last=io()
    finally:
        s.close_all(fds)
    final=sizes(path)
    files=s.load(path)
    need(visible_data==files,"visibility")
    encoded,witness,remainder=s.recover(files,anchor,decode=False)
    if kind=="hybrid":
        decoded=h.restore(encoded,witness,96)
    elif kind=="fields":
        decoded=c.recover(encoded,witness,96)
    else:
        decoded=encoded
    need(decoded==j and witness==w and remainder==(0,0,0),"decoded bytes")
    need(metrics["bytes"]==sum(final["lengths"])==sum(lengths),"length")
    need(metrics["file_syncs"]==(291 if sync else 0) and metrics["dir_syncs"]==(2 if sync else 0),
         "sync count")
    block=os.statvfs(path).f_frsize
    def padded(nums):
        return sum((n+block-1)//block*block for n in nums)
    groups=[sum(lengths[3+9*k:12+9*k])+int(k==0)*sum(lengths[:3]) for k in range(32)]
    return dict(mode=report["mode"],kind=kind,policy=policy,
                input=e.v.digest(report),headers=list(map(len,headers)),logical=e.size_summary(groups),
                metrics=metrics,process_io=delta(before,after),drain_io=delta(after,last),
                init_ns=initialized-start,appender_ns=stop-initialized,frame_ns=quantile(elapsed),
                encode_plus_anchor_ns=quantile(enc),durable_per_frame=sync,
                deferred_fsync=flush,deferred_drain_ns=drain_end-drain_begin if not sync else None,
                visible=visible,final=final,allocation_unit=block,
                padded_model_per_segment=padded(lengths),padded_model_per_file=padded(final["lengths"]),
                hashes=[sha256(x).hexdigest() for x in files],original=report["journals"],
                direct_device_bytes=None)


def run(work,inputs):
    work.mkdir(mode=0o700,exist_ok=False)
    rows=[]
    for run in range(2):
        arms=ARMS if run==0 else ARMS[::-1]
        for mode,(report,path) in zip(e.local.MODES,inputs,strict=True):
            for kind,policy in arms:
                dest=work/f"{run}_{mode}_{kind}_{policy}"
                command=[sys.executable,"-B","-S","-W","error",str(Path(__file__).resolve()),
                         "--worker",str(report),str(path),str(dest),kind,policy]
                row=json.loads(subprocess.run(command,stdout=subprocess.PIPE,check=True).stdout)
                need(row["mode"]==mode,"mode")
                rows.append(dict(run=run,**row))
    return dict(schema="hepta.local.v5.accounting",code=e.v.checksum(Path(__file__)),
                shared=trial.source_pins(),linux_only=True,admission=False,device_actions=0,rows=rows)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    options=ap.add_mutually_exclusive_group(required=True)
    options.add_argument("--worker",nargs=5)
    options.add_argument("--run",nargs=5,metavar=("REPORT_A","SESSION_A","REPORT_B","SESSION_B","NEW_WORK"))
    args=ap.parse_args()
    if args.worker:
        a,b,p,kind,policy=args.worker
        print(json.dumps(writer(json.loads(Path(a).read_bytes()),Path(b),Path(p),kind,policy)))
    else:
        a,b,d,f,g=map(Path,args.run)
        print(json.dumps(run(g,[(a,b),(d,f)]),sort_keys=True,indent=2))
