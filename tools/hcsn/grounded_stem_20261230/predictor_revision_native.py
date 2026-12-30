"""Read synthetic physical readout digits, re-count labels, replay the old HIA V9 ABI."""
import json
import sys
from hashlib import sha256
from pathlib import Path

PIN='5ce0a57dd322219ddaddf7cd223273c991adc48ceb2bc69c26696427fb9d8241'
LOADER='53e945b7f41acd4a8426941309d8c945a6574dd0b71ad3a3d48c75b57fcda0bb'


def check(test):
    if not test:
        raise ValueError("revision mismatch")


def digest(x):
    return sha256(json.dumps(x,separators=(',',':')).encode()).hexdigest()


def synthetic(duplicate):
    # Direct per-system enumeration independent of the V8 model, no text or corpora.
    rows=[[0]*32 for _ in range(4)]
    for n in [1,2,5,8]:
        for c in range(8):
            for future in [0,1,3]:
                history=[0,2]*(n-1)+[c//4]+[2+c%4]*(1+duplicate)
                history+=([0,2]*future)[:-1]
                for i,v in enumerate(history):
                    if v<2:
                        continue
                    users=[j for j,x in enumerate(history) if x<2 and (j==0 or history[j-1]>=2)]
                    p=sum(j<i for j in users)
                    left=len(users)-p
                    row=rows[0 if p<2 else 1 if p<5 else 2 if p<8 else 3]
                    loc=v-2+4*next((x for x in reversed(history[:i]) if x<2),0)
                    for k,target in enumerate([1,3]):
                        row[16*k+2*loc+(left<target)]+=1
    return rows


def add(rows):
    return [sum(col) for col in zip(*rows,strict=True)]


def decode(name,old,raw,unknown,ref):
    check(len(old)==192 and len(raw)==(360 if name=='complete' else 480))
    check(all(type(x) is int and 0<=x<=12 for x in old+raw))
    integer=lambda a:sum(x*13**j for j,x in enumerate(a))
    total=[integer(old[i:i+5]) for i in range(192) if i%12 in (2,7)]
    rows=[]
    for start in range(0,len(raw),120):
        local=[0]*32
        for c in range(8):
            m=start+15*c
            a,b,d=(integer(raw[i:i+5]) for i in range(m,m+15,5))
            local[2*c:2*c+2]=[b+d,a]
            local[2*c+16:2*c+18]=[d,a+b]
        rows.append(local)
    if name=='complete':
        rows.append([x-y for x,y in zip(total,add(rows),strict=True)])
    check(all(type(x) is int and 0<=x<=65536 for row in [total,unknown,*rows] for x in row))
    check(add([*rows,unknown])==total)
    if name!='pressure':
        first,later=ref
        check(unknown==([0]*32 if name=='complete' else add(first)))
        check(rows==([add(r) for r in zip(first,later,strict=True)] if name=='complete' else later))
    return total,rows


def execute(loader,data,root,program):
    check(sha256(loader).hexdigest()==LOADER and digest(data)==PIN)
    ns={'__name__':'revision_loader'}
    exec(compile(loader,'predictor_native.py','exec'),ns)
    p,vm,pins=ns['get'](Path(root).resolve(),Path(program))
    trace=[]
    def run(v,c,f=None):
        n=0 if f is None else f
        payload=[c//4,c//2%2,c%2,int(f is not None),n]+ns['pack'](v)
        after,want=ns['proposal'](c,f is not None,n,v)
        try:
            r=vm.execute_program(p,'step',payload,max_steps=1379)
        except Exception as exc:
            check(max(after)>65536 and getattr(exc,'code',None)=='bounds')
            trace.append([payload,'bounds'])
            return
        check(max(after)<=65536 and r['status']=='returned' and r['steps']==1379)
        check(r['program_sha256']==ns['PROGRAM'] and r['values']==want)
        trace.append([payload,r['values']])
    ref=[synthetic(d) for d in (0,1)]
    digests={}
    for name,old,raw,unknown in data:
        total,rows=decode(name,old,raw,unknown,ref)
        check(ns['pack'](total)==old)
        digests[name]=digest([total,rows])
        for c in range(8):
            run(total,c)
            if name!='pressure':
                run(total,c,c%4)
                for b,row in enumerate(rows):
                    run(row,c,(c+b)%4)
        if name=='pressure':
            run(total,0,0)
            run(total,0,3)
    check(len(trace)==106 and sum(y=='bounds' for _,y in trace)==2)
    print(json.dumps(dict(program=ns['PROGRAM'],fixture=PIN,pinned=len(pins),
          legacy_queries=24,legacy_updates=16,bin_updates=64,overflows=2,steps_per_success=1379,
          trace=digest(trace),readback=digests,full_network=False,role_admission=False),sort_keys=True))


if __name__=='__main__':
    execute(Path(__file__).with_name('predictor_native.py').read_bytes(),
            json.load(sys.stdin),sys.argv[1],sys.argv[2])
