"""Independently rerun the fresh fault suite over the two larger physical trajectories."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from large_job import CASES,cold,fixture,job,need,online,sha
from preflight_fresh import report


def expected(repo,label):
    # Accepted request/reply pairs are drawn only from this model size.
    data=cold.owner.frames(repo,CASES[label])
    index=cold.owner.SIZES.index(CASES[label])
    samples={}
    captured=json.loads((repo/'research/hcsn_int01_handoff_20261229/CAPTURE.json').read_text())
    failures=[x for x in captured['records'] if x['rc']!=0]
    need(len(failures)==15,'original failure count')
    while data:
        scale,i,n,rc,length=struct.unpack('>BBBBH',data[:6])
        need(scale==index and not rc and length==192,'model-specific frame')
        request=data[6:326]
        reply=data[326:518]
        wire=b''
        events=[]
        if (i,n)==(1,3):
            for failure in failures:
                mode=failure['mode']
                size={'abort-exit':192,'abort-wire':81}.get(mode,0)
                src=request[:-8]+bytes(8) if mode=='status' else request
                wire+=struct.pack('>BBBBH',index,i,n,failure['rc'],size)+src+reply[:size]
                events.append(failure['worker'])
        wire+=data[:518]
        events.append(dict(completed=8,end='ok',staged_bytes=192,lane_writes=[]))
        samples[i,n]=request,bytes.fromhex(sha(job.canonical(events)))+wire
        data=data[518:]
    need(set(samples)=={(i,j) for i in (1,2) for j in (2,3)},'full suite')
    return samples


def run(repo,library,compiler):
    source=fixture(repo,compiler)
    source['trace.so']=library.read_bytes()
    need(sha(source['trace.so'])==online.core.LIBRARY,'image')
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        root=Path(tmp)
        for k,raw in source.items():
            path=root/k
            path.parent.mkdir(exist_ok=True,parents=True)
            path.write_bytes(raw)
        def call(label):
            scale=cold.owner.SIZES.index(CASES[label])
            results=[]
            for (i,n),(request,stream) in expected(repo,label).items():
                args=[sys.executable,'-I','-B',str(root/'issue.py'),str(scale),str(i),str(n)]
                proc=subprocess.run(args,input=request,capture_output=True,cwd=root,timeout=140)
                need(not proc.returncode and not proc.stderr and proc.stdout==stream,'exact failure stream')
                results.append(dict(part=i,step=n,wire=report(request,proc.stdout)))
            return results
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs={label:pool.submit(call,label) for label in CASES}
            return {k:v.result() for k,v in jobs.items()}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','library','compiler'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.repo,a.library,a.compiler),indent=2))
