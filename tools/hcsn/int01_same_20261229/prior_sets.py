"""All bounded previous Q61 states for fixed observed drives, clocks and exact outputs."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import struct
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'int01_reconcile_20261229')]
import aliases
from edge_job import corpus,sha,need
from endpoints import F,S,core,fixture,interpret,load,trunc


def interval(y,d,t,e):
    # For a negative quotient the closed face is on the right. Zero admits both signs.
    m=t+e
    lower=y*m+(1-m if y<=0 else 0)
    upper=y*m+(m-1 if y>=0 else 0)
    shift=d*e*F
    a=max(-S,-((shift-lower)//t))
    b=min(S,(upper-shift)//t)
    return a,b


def cases(repo):
    baseline=aliases.records(repo)
    original,_=corpus(repo)
    abi=(repo/'research/hcsn_int01_native_20261229/ABI.jsonl').read_bytes()
    rows=list(map(json.loads,abi.splitlines()))
    totals=Counter()
    bits=Counter()
    per_size=Counter()
    overlaps=Counter()
    matched=set()
    for pos,(before,reply) in enumerate(original):
        choices=[]
        key=rows[8*pos]
        need(key['partition'] in [1,2],'partition')
        for i in range(8):
            src=before[40*i:40*i+40]
            old=int.from_bytes(src[:16],'big',signed=True)
            d,t,e=struct.unpack('>qQQ',src[16:])
            y=int.from_bytes(reply[24*i:24*i+16],'big',signed=True)
            lo,hi=interval(y,d,t,e)
            at=lambda v:trunc(t*v+d*e*F,t+e)
            need(lo<=old<=hi and 0<=hi-lo<=1 and at(lo)==at(hi)==y,'bounded candidate')
            need((lo==-S or at(lo-1)<y) and (hi==S or at(hi+1)>y),'adjacent exclusion')
            totals[hi-lo+1]+=1
            if lo!=hi:
                need(key['partition']==2,'specific observed schedule')
                bits[(lo^hi).bit_count()]+=1
                per_size[key['size']]+=1
            choices.append(range(lo,hi+1))
        extra=[]
        for values in product(*choices):
            alt=b''.join(v.to_bytes(16,'big',signed=True)+before[40*i+16:40*i+40]
                         for i,v in enumerate(values))
            if alt==before:
                continue
            changed=sum((a^b).bit_count() for a,b in zip(alt,before,strict=True))
            if changed==1:
                matched.add(alt.hex())
            extra.append((alt,changed))
        if extra:
            overlaps[len(extra)]+=1
            for alt,changed in extra:
                record={k:key[k] for k in ('size','generation','partition','index')}
                yield dict(record,original=sha(before),other=sha(alt),answer=sha(reply),bits=changed),alt,reply
    need(matched=={r['source'] for r in baseline['matches']},'one-bit subset')
    need(totals=={1:590,2:18} and per_size=={'0.1B':14,'0.5B':2,'1B':2}
         and overlaps=={1:14,3:2} and sum(bits.values())==18,'full classification')


def result(records):
    items=[r for r,_,_ in records]
    need(len(items)==len({r['other'] for r in items})==20 and len({r['original'] for r in items})==16,
         'all changed packets')
    return dict(physical_rows=608,unique_rows=590,ambiguous_rows=18,one_bit_rows=8,multi_bit_rows=10,
                ambiguous_frames=16,alternate_frames=20,changed=items,native=core.LIBRARY)


def run(repo,compiler,library):
    data=list(cases(repo))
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
        for _,raw,expected in data:
            answer=interpret(vm,raw)
            other=b''.join(service.step(fn,raw[j:j+40]) for j in range(0,320,40))
            need(answer==other==expected,'exact 192 bytes')
        need(vm.modules()==identity['modules'],'module closure')
    return result(data)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','compiler','library'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.repo,a.compiler,a.library),sort_keys=True,indent=2))

