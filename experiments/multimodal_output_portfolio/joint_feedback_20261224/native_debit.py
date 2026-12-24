"""Exercise a verified isolated HIA build on all branches and boundary values."""
import ctypes as C
import hashlib
from itertools import product
import json
from pathlib import Path
import sys
import numpy as np
from debit import debit,reserve,workload,LIMIT,UNIT,REFUSE,PRICES

ROOT=Path(__file__).resolve().parent
ELF='4aeb6e3d4577e4e417d16ba451dbe3b6a32f69402e3024c368c18870a57abae4'


def require(ok,label):
    if not ok:
        raise ValueError(label)


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def bind(path):
    record=json.loads((ROOT/'debit-build.json').read_bytes())
    require(digest(path)==record['shared']==ELF and record['source']==digest(ROOT/'debit.hia'),'image')
    data=(json.dumps(workload(),separators=(',',':'))+'\n').encode()
    require(record['workload']==hashlib.sha256(data).hexdigest(),'workload')
    require(record['core_admitted'] and not record['adopted'] and record['backend']=='hia-direct'
        and not record['external_assembler'] and not record['llvm'] and
        [x['claim'] for x in record['checks'] if x['status']=='proved']==
        ['core_admission','encoding_check','lowering_refinement'],'admission')
    library=C.CDLL(str(path.resolve()))
    fn=library.debit
    fn.argtypes=[C.c_uint32]*4
    fn.restype=C.c_uint32
    require(digest(path)==ELF,'changed')
    return fn


def replay(fn,file):
    spec=json.loads((ROOT/'grid-results.json').read_bytes())
    require(digest(file)==spec['fixture'],'input')
    data=np.fromfile(file,dtype='<u4').reshape(-1,9)
    require(len(data)==spec['packet_rows'],'size')
    ok=interventions=calls=tight=0
    def count(*args):
        nonlocal calls
        calls+=1
        return fn(*args)
    for row in data:
        cap,*d=map(int,row)
        require(cap in (8,16,32),'cap')
        first,last=tuple(d[:4]),tuple(d[4:])
        plan=reserve(count,(0,)*4,first,cap*UNIT)
        require(plan is not None and plan[0]==first,'first')
        total=tuple(a+b for a,b in zip(first,last))
        remaining=cap*UNIT-sum(t*p for t,p in zip(total,PRICES))
        require(min(*d,remaining)>=0 and max(total)<=UNIT,'deployed')
        tight+=int(remaining==0)
        out=reserve(count,plan[0],last,plan[1])
        require(out==(total,remaining),'last')
        ok+=1
        for j in range(4):
            invalid=list(last)
            invalid[j]=UNIT-first[j]+1
            outcome=reserve(fn,plan[0],invalid,plan[1])
            require(outcome is None,'reject head')
            interventions+=1
        due=plan[1]-remaining
        if due:
            require(reserve(fn,first,last,due-1) is None,'reject short')
            interventions+=1
        require(reserve(fn,first,last,plan[1])==out,'no partial commitment')
    return dict(tables=ok,exactly_spent=tight,calls=calls,invalid_steps=interventions,
                mismatch=0,fixture=spec['fixture'])


def run(path,file=None):
    fn=bind(path)
    w=workload()['cases']
    for z in w:
        require(fn(*z['arguments'])==z['expected']['values'][0],'cases')
    max32=2**32-1
    edge=(0,1,2,3,4,UNIT//2,UNIT-1,UNIT,UNIT+1,2**28,2**30,2**31,max32)
    bal=sorted(set(edge)|{LIMIT-1,LIMIT,LIMIT+1,8*UNIT,16*UNIT})
    valid=refusal=costs=0
    for x in product(edge,edge,edge,bal):
        ans=fn(*x)
        require(ans==debit(*x),'boundary')
        valid+=int(ans<=LIMIT)
        refusal+=int(ans==REFUSE)
    rng=np.random.default_rng(1729)
    for m in range(4):
        for a,b in rng.integers(0,UNIT+1,size=(8192,2)).tolist():
            a,b=min(a,b),abs(a-b)
            for left in (max(0,b*PRICES[m]-1),b*PRICES[m],b*PRICES[m]+1):
                require(fn(m,a,b,left)==debit(m,a,b,left),'cost boundary')
                costs+=1
    random=32768
    for x in rng.integers(0,2**32,size=(random,4)).tolist():
        require(fn(*x)==debit(*x),'random')
    def unexpected(*args):
        raise AssertionError('invalid host argument reached the native function')
    for bad in (1<<32,-1,1.,None,True):
        require(reserve(unexpected,(0,)*4,(0,0,0,bad),LIMIT) is None,'width')
    result=dict(cases=len(w),edge=valid+refusal,edge_rejected=refusal,accepted=valid,
                fee_boundaries=costs,random=random,host_rejected=5,shared=ELF)
    if file:
        result['frozen']=replay(fn,file)
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=='__main__':
    run(*(Path(x) for x in sys.argv[1:]))
