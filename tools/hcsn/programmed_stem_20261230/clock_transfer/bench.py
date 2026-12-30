"""Measure CPU time per request. No full pairwise attention or interval matrix is formed."""
from time import process_time_ns
from statistics import median
from run import frozen,make,generator,cases,direct,sweep,base3,raw_read,json,np
from model import PAIR,JOIN
import platform

def timed(f,scale):
    f()
    dt=[]
    for _ in range(5):
        t=process_time_ns()
        f()
        dt.append((process_time_ns()-t)/scale/1000)
    return [round(x,4) for x in (min(dt),median(dt),max(dt))]

def measure(n):
    data=generator(n,True)
    group=cases(n)
    neural=make(data)
    rule=make(data,direct)
    neural.prepare()
    rank=base3(data)
    reference=[sweep(data,l,r,x) for l,r,x in group]
    funcs={
        'ordered_sweep':lambda:[sweep(data,l,r,x) for l,r,x in group],
        'packed_replay':lambda:[raw_read(rank,n,l,r,x) for l,r,x in group],
        'indexed_rule':lambda:[rule.read(l,r,x) for l,r,x in group],
        'network':lambda:[neural.read(l,r,x) for l,r,x in group],
        'attention':lambda:[neural.read(l,r,x,'attention') for l,r,x in group],
    }
    for f in funcs.values():assert f()==reference
    read={k:timed(f,len(group)) for k,f in funcs.items()}
    def both(target,touch):
        for i in (n//7,n//3,n//2,0,n-1):
            for a in (data[i]^1,data[i]):
                target.set(i,a)
                if touch:target.prepare()
    edits={
        'network':timed(lambda:both(neural,False),10),
        'attention_including_repack':timed(lambda:both(neural,True),10),
        'indexed_rule':timed(lambda:both(rule,False),10)}
    positions=sum(len(g) for g in neural.tree)
    kv=sum(a.nbytes+b.nbytes for a,b in neural.prepared)
    return dict(length=n,entries=positions,memory=dict(relation_payload_bits=9*positions,
            dense_kv_bytes=kv,stored_int16_field_bytes=PAIR.nbytes+JOIN.nbytes),
            build_us_per_input=dict(network=timed(lambda:make(data),n),
                 indexed_rule=timed(lambda:make(data,direct),n)),
            read_us=read,edit_us=edits,kv_repack_us=timed(neural.prepare,1))

if __name__=='__main__':
    frozen()
    print(json.dumps(dict(python=platform.python_version(),numpy=np.__version__,
        mixed=[measure(n) for n in (31,257,4093)]),indent=1,sort_keys=True))
