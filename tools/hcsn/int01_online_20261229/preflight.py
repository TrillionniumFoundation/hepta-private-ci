"""Exercise the exact coupled worker separately against all native trajectories and bad inputs."""
import argparse
import concurrent.futures
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from online_job import CASES,core,fixture,need,sha,job
import verify_native as parent


def trial(repo,compiler,library,label):
    size=CASES[label]
    obs,plan,_=parent.observed(repo,label)
    ref=parent.reference(label,plan,obs)
    n=core.STEPS[size]
    rows,updates=parent.decode(obs,ref,n)
    abi=list(parent.abi_rows(size,updates,steps=n))
    source=fixture(repo,compiler)
    source['trace.so']=library.read_bytes()
    need(sha(source['trace.so'])==core.LIBRARY,'image')
    group=lambda start,key:b''.join(bytes.fromhex(r[key]) for r in abi[start:start+8])
    batches=[(group(i,'input_hex'),group(i,'output_hex')) for i in range(0,len(abi),8)]
    seq=parent.expected_schedule(n)
    requests=b''.join(batches[t&127][0] for t in seq)
    responses=b''.join(batches[t&127][1] for t in seq)
    ordered=b''.join(batches[t&127][0]+batches[t&127][1] for t in seq)
    expected=bytes.fromhex(core.LIBRARY)+responses+(8*len(seq)).to_bytes(8,'big')+sha256(ordered).digest()
    rejected=[]
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        root=Path(tmp)
        for k,data in source.items():
            path=root/k
            path.parent.mkdir(exist_ok=True,parents=True)
            path.write_bytes(data)
        cmd=[sys.executable,'-I','-B',str(root/'service.py')]
        def child(data):
            return subprocess.run(cmd,input=data,capture_output=True,cwd=root,timeout=320)
        if label=='HALF':
            batch=requests[:320]
            for reason,raw in [('short',batch[:-1]),('last_dt',batch[:-8]+bytes(8)),
                               ('first_tau',batch[:24]+bytes(8)+batch[32:])]:
                result=child(raw)
                need(result.returncode!=0 and result.stdout==bytes.fromhex(core.LIBRARY)
                     and not (root/'online.json').exists(),'bad frame '+reason+' '+result.stderr.decode()[-400:])
                rejected.append(reason)
        result=child(requests)
        need(result.returncode==0 and not result.stderr and result.stdout==expected,
             'coupled process '+result.stderr.decode()[-500:])
        report=json.loads((root/'online.json').read_text())
    need(report['vm_calls']==len(abi) and report['calls']==8*len(seq)
         and report['new_batches']==[i for i,t in enumerate(seq) if t>=128]
         and report['transcript']==obs['native']['transcript']
         and report['decision_transcript']==sha(b''.join(a+b for a,b in batches)),'transcript')
    for k in ['measured_vm_ns','measured_native_ns']:
        need(report.pop(k)>0,'measurement')
    return dict(report=report,rejected=rejected,requests=sha(requests),responses=sha(responses))


def perform(repo,compiler,library):
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        work={k:pool.submit(trial,repo,compiler,library,k) for k in CASES}
        return {k:v.result() for k,v in work.items()}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','compiler','library'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    print(json.dumps(perform(a.repo,a.compiler,a.library),sort_keys=True,indent=2))
