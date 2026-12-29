"""Find pairs of distinct prior-state inputs with identical complete HIA replies."""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from edge_job import corpus,need,sha
from endpoints import F,S,core,fixture,interpret,load,trunc


def records(repo):
    original,_=corpus(repo)
    data=(repo/'research/hcsn_int01_native_20261229/ABI.jsonl').read_bytes()
    rows=list(map(json.loads,data.splitlines()))
    same=[]
    categories=Counter()
    for idx,r in enumerate(rows):
        src=bytes.fromhex(r['input_hex'])
        reply=bytes.fromhex(r['output_hex'])
        old=int.from_bytes(src[:16],'big',signed=True)
        d,t,e=struct.unpack('>qQQ',src[16:])
        x=int.from_bytes(reply[:16],'big',signed=True)
        p=int.from_bytes(reply[16:],'big',signed=True)
        at=lambda v:trunc(t*v+e*d*F,t+e)
        need(at(old)==x and trunc(x,F)==p,'original update')
        for bit in range(37):
            v=old^(1<<bit)
            need(abs(v)<=S,'prior bound')
            if at(v)!=x:
                categories['different_q24' if trunc(at(v),F)!=p else 'only_q61']+=1
                continue
            categories['same_all']+=1
            before,after=original[idx//8]
            lane=r['lane']
            offset=40*lane+15
            need(bit==0 and idx%8==lane and r['partition']==2 and trunc(v,F)==trunc(old,F),
                 'specific prior alias')
            changed=bytearray(before)
            changed[offset]^=1
            need(int.from_bytes(changed[offset-15:offset+1],'big',signed=True)==v,'one source bit')
            same.append(dict(size=r['size'],generation=r['generation'],index=r['index'],partition=2,
                lane=lane,offset=offset,old=old,altered=v,new_state=x,projection=p,
                original=sha(before),source=bytes(changed).hex(),reply=after.hex()))
    need(len(same)==len({r['original'] for r in same})==8 and sum(categories.values())==608*37,'coverage')
    return dict(counts=dict(categories),matches=same,native=core.LIBRARY)


def run(repo,compiler,library):
    data=records(repo)
    files=fixture(repo,compiler)
    files['trace.so']=library.read_bytes()
    need(sha(files['trace.so'])==core.LIBRARY,'image')
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        root=Path(tmp)
        for k,v in files.items():
            path=root/k
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(v)
        vm,identity,service,fn=load(root)
        for r in data['matches']:
            src=bytes.fromhex(r['source'])
            reply=bytes.fromhex(r['reply'])
            actual=interpret(vm,src)
            native=b''.join(service.step(fn,src[i:i+40]) for i in range(0,320,40))
            need(actual==native==reply,'exact duplicate output')
        need(vm.modules()==identity['modules'],'fixed modules')
    return data


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','compiler','library'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.repo,a.compiler,a.library),indent=2,sort_keys=True))

