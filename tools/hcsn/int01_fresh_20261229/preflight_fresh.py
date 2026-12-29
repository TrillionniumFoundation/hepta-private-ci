"""Exercise the fault suite without Rust. Compare newly produced bytes to previous independent evidence."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fresh_job import SCALE,cold,fixture,job,need,online,sha


def expected(repo):
    wire=cold.owner.frames(repo,SCALE)
    captured=json.loads((repo/'research/hcsn_int01_handoff_20261229/CAPTURE.json').read_text())
    details=defaultdict(list)
    for row in captured['records']:
        if row['key'][0]==0:
            details[tuple(row['key'][1:])].append(row['worker'])
    groups=defaultdict(bytes)
    requests={}
    while wire:
        _,p,n,status=wire[:4]
        end=326+int.from_bytes(wire[4:6],'big')
        groups[p,n]+=wire[:end]
        if status==0:
            requests[p,n]=wire[6:326]
        wire=wire[end:]
    need(set(groups)==set(details)==set(requests)=={(i,n) for i in (1,2) for n in (2,3)},'suite coverage')
    return {key:(requests[key],bytes.fromhex(sha(job.canonical(details[key])))+data)
            for key,data in groups.items()}


def report(request,data):
    return dict(wire=sha(data[32:]),request=sha(request),events=data[:32].hex())


def run(repo,library,compiler):
    files=fixture(repo,compiler)
    files['trace.so']=library.read_bytes()
    need(sha(files['trace.so'])==online.core.LIBRARY,'native image')
    cases=expected(repo)
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        root=Path(tmp)
        for k,v in files.items():
            f=root/k
            f.parent.mkdir(exist_ok=True,parents=True)
            f.write_bytes(v)
        def call(key):
            request,expected_bytes=cases[key]
            args=[sys.executable,'-I','-B',str(root/'issue.py'),'0',*map(str,key)]
            p=subprocess.run(args,cwd=root,input=request,capture_output=True,timeout=120)
            need(p.returncode==0 and not p.stderr and p.stdout==expected_bytes,
                 'provider trial '+p.stderr.decode()[-300:])
            return report(request,p.stdout)
        with ThreadPoolExecutor(max_workers=3) as pool:
            results={k:pool.submit(call,k) for k in cases}
            return [dict(part=k[0],step=k[1],wire=v.result()) for k,v in results.items()]


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','library','compiler'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.repo,a.library,a.compiler),indent=2))
