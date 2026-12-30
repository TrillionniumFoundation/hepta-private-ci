"""Append whole pages and validate both a normal and an interrupted run for each layout."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from time import monotonic_ns
if __package__:
    from . import plastic_v5b_pages as pg
else:
    import plastic_v5b_pages as pg

s,e,bench,need=pg.s,pg.e,pg.bench,pg.need
trial=bench.trial
HERE=Path(__file__).resolve().parent


def interrupt(path,page,stop):
    r,w=os.pipe()
    pid=os.fork()
    if pid==0:
        try:
            os.close(r)
            fd=os.open(path,os.O_WRONLY|os.O_APPEND)
            m=s.measure()
            s.store(fd,page[:2048] if stop==0 else page,m)
            if stop>=2:
                s.sync(fd,m)
            if stop==3:
                need(os.write(w,page[-32:])==32,"notification")
            s.die()
        except BaseException:
            os._exit(98)
    os.close(w)
    try:
        data=os.read(r,64)
    finally:
        os.close(r)
    child,status=os.waitpid(pid,0)
    need(child==pid and os.WIFSIGNALED(status) and os.WTERMSIG(status)==signal.SIGKILL,"writer")
    need(data==(page[-32:] if stop==3 else b""),"receipt")


def create(folder):
    folder.mkdir(mode=0o700,exist_ok=False)
    path=folder/"pages.dat"
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_APPEND,0o600)
    m=s.measure()
    s.sync(fd,m)
    s.sync_dirs(folder,m)
    return path,fd,m


def cuts(folder,group,j,w,frames):
    path,fd,m=create(folder)
    os.close(fd)
    anchor=(0,pg.ZERO)
    refused=0
    for index in range(32//group):
        page,_=pg.make_page(index,group,anchor[1],j,w,frames)
        for stop in range(4):
            interrupt(path,page,stop)
            blob=path.read_bytes()
            extra=2048 if stop==0 else 4096
            need(len(blob)==4096*index+extra,"stop offset")
            if stop!=3:
                refused+=trial.reject(lambda:pg.recover(blob,anchor,group))
                raw,side,lost=pg.recover(blob,anchor,group,False)
                k=index*group*3
                prior=(j[:40+sum(map(len,frames[:k]))],w[:112*(k+1)]) if k else (b"",b"")
                need((raw,side)==prior and lost==extra,"original prefix")
                fd=os.open(path,os.O_WRONLY)
                try:
                    os.ftruncate(fd,index*4096)
                    s.sync(fd,m)
                finally:
                    os.close(fd)
                need(pg.recover(path.read_bytes(),anchor,group)==(*prior,0),"repaired")
            else:
                anchor=(index+1,page[-32:])
                k=(index+1)*group*3
                need(pg.recover(blob,anchor,group)==(
                    j[:40+sum(map(len,frames[:k]))],w[:112*(k+1)],0),"confirmed")
    fail=0
    for blob in [path.read_bytes()[:-1],path.read_bytes()[:-pg.PAGE],
                 path.read_bytes()[:pg.PAGE]*2+path.read_bytes()[2*pg.PAGE:]]:
        fail+=trial.reject(lambda:pg.recover(blob,anchor,group,False))
    return dict(stops=4*(32//group),old_prefixes=refused,acknowledged=32//group,
                lost_or_reordered=fail,sha256=e.v.checksum(path))


def run_worker(report,source,binary,work,group):
    j,w,frames=trial.inputs(report,source)
    work.mkdir(mode=0o700,exist_ok=False)
    path,fd,setup=create(work/"clean")
    m=s.measure()
    previous=pg.ZERO
    padding=[]
    times=[]
    a=bench.io()
    try:
        for i in range(32//group):
            start=monotonic_ns()
            page,pad=pg.make_page(i,group,previous,j,w,frames)
            s.store(fd,page,m)
            s.sync(fd,m)
            previous=page[-32:]
            times.append(monotonic_ns()-start)
            padding.append(pad)
    finally:
        os.close(fd)
    b=bench.io()
    raw,side,dropped=pg.recover(path.read_bytes(),(32//group,previous),group)
    need((raw,side,dropped)==(j,w,0),"exact readback")
    cold=e.cold(binary,work/"decoded",report,raw,side)
    failures=cuts(work/"cuts",group,j,w,frames)
    need(failures["sha256"]==e.v.checksum(path),"different writes")
    need(m["bytes"]==path.stat().st_size==pg.PAGE*(32//group),"bound")
    k=sorted(times)
    return dict(mode=report["mode"],group=group,headers=setup,metrics=m,process_io=bench.delta(a,b),
                allocated_bytes=path.stat().st_blocks*512,logical_bytes=path.stat().st_size,
                original=report["journals"],input=e.v.digest(report),frame_count=96,cold=cold,
                failures=failures,padding=padding,device_bytes=None,
                encode_write_sync_ns=dict(p50=k[len(k)//2-1],p95=k[(95*len(k)+99)//100-1],
                                          maximum=k[-1],total=sum(k)))


def pins():
    return {f:e.v.checksum(HERE/f) for f in ("plastic_v5b_pages.py","plastic_v5b_eval.py",
                                             "plastic_v5_bench.py","plastic_v5_crashes.py",
                                             "plastic_v5_store.py")}


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    flags=ap.add_mutually_exclusive_group(required=True)
    flags.add_argument("--worker",nargs=5)
    flags.add_argument("--run",nargs=6,metavar=("READER","REPORT_A","SESSION_A",
                                             "REPORT_B","SESSION_B","NEW_WORK"))
    args=ap.parse_args()
    if args.worker:
        report,source,binary,dest,g=args.worker
        print(json.dumps(run_worker(json.loads(Path(report).read_bytes()),Path(source),Path(binary),
                                    Path(dest),int(g))))
    else:
        reader,a,sa,b,sb,work=map(Path,args.run)
        work.mkdir(mode=0o700,exist_ok=False)
        out=dict(schema="hepta.local.v5.pages",code=pins(),reader=e.v.checksum(reader),
                 power_cut=False,online_per_step=False,admission=False,device_actions=0,rows=[])
        for mode,report,source in zip(e.local.MODES,(a,b),(sa,sb),strict=True):
            for group in (1,2):
                cmd=[sys.executable,"-B","-S","-W","error",str(Path(__file__).resolve()),
                     "--worker",report,source,reader,work/(mode+"_"+str(group)),str(group)]
                row=json.loads(subprocess.run(cmd,stdout=subprocess.PIPE,check=True).stdout)
                need(row["mode"]==mode,"input order")
                out["rows"].append(row)
        print(json.dumps(out,sort_keys=True,indent=2))
