"""Isolate physical interventions on three analytic coefficients. No task references."""
import sys,time,json
from pathlib import Path
from statistics import median
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from replay34 import change,restore,K,project,require
from mount import Solver
from codec import SPLIT,unpack,digest
from quantity_symbolic.field import START
from run import tensor

def sparse(obj,before,after):
    """Build only the delta columns. Payloads are absolute F32 replacements."""
    m,b,q,inv,coeff=obj
    lanes=np.flatnonzero((before!=after).reshape(20,128,28).any(axis=(0,2)))
    cols=(128*np.arange(20)[:,None]+lanes[None,:]).ravel()
    if not len(cols):return cols,np.empty((2560,0),'<f4')
    w=after[cols].reshape(20,-1)
    op=K.Portable()
    small=(op(inv,2*w.astype('f8')-1)*coeff[3]).reshape(len(cols),28).T.copy()
    out=tensor(K.out_pages(q[:,32:],small,op),(2560,len(cols)))
    return cols,out

def full(obj,after):
    _,_,q,inv,c=obj
    prod=K.Portable()
    enc=K.response(after,inv,c[3],prod)
    return tensor(K.out_pages(q[:,32:],enc,prod),(2560,2560))

def run(obj,bench=False):
    b=obj[1]
    before=b[34].copy()
    old,base=project(obj,None,34)
    original,payload=unpack((base>0).astype('u1'))
    items=[('等差数列中,a_1=3,d=2,求a_5',4*37+1),
           ('等比数列中,a_1=2,a_2=6,求a_5',4*37+25),
           ('(x+1)^6的展开式中x^2的系数为',START[6]+12)]
    def solve(payload):return [Solver(payload).answer(t) for t,_ in items]
    parent=solve(payload)
    require(parent==['11','162','15'],'incorrect parent')
    rows=[]
    for j,(t,bit) in enumerate(items):
        pos=SPLIT*8+bit
        after=before.copy()
        after.flat[pos]^=1
        material,stats=change(obj,old,before,after)
        cols,slice_=sparse(obj,before,after)
        result=old.copy()
        result[:,cols]=slice_
        b[34]=after
        check,read=project(obj,None,34)
        require(K.sha(check)==K.sha(result)==K.sha(material),'patch disagreement')
        view=(read>0).astype('u1')
        require(np.array_equal(view,after),'sign mismatch')
        temp=bytearray(payload)
        temp[bit//8]^=1<<(bit%8)
        try:unpack(view)
        except ValueError:pass
        else:raise ValueError('release digest did not detect the experimental edit')
        recovered,extra=unpack(view,symbol=digest(temp))
        require(np.array_equal(recovered,original),'old programs changed')
        answers=solve(extra)
        require([i for i,v in enumerate(answers) if v!=parent[i]]==[j] and answers[j] is not None,'semantic spill')
        result[:,cols]=old[:,cols]
        require(K.sha(result)==K.sha(old),'physical rollback')
        b[34]=before
        drift=abs(base-read).ravel()
        rows.append(dict(bit=int(bit),matrix=K.sha(material),symbol=digest(extra),change=stats,
                       answers=answers,protected_score_drift=float(max(drift[:pos].max(),drift[pos+1:].max())),
                       min_score=float(abs(read).min()),sparse_values=slice_.nbytes,offset_bytes=cols.nbytes))
    report=dict(questions=[t for t,k in items],initial=parent,initial_matrix=K.sha(old),edits=rows,
                restored=K.sha(result),bytes_per_matrix=old.nbytes,legacy=K.sha(original))
    if bench:
        elapsed={}
        for n in (1,4,16,32,64,128):
            after=before.copy()
            after[:n,0]^=1
            tests={'full':lambda:full(obj,after),'copy':lambda:change(obj,old,before,after)[0],
                   'delta':lambda:sparse(obj,before,after)}
            reference=K.sha(tests['full']())
            times={k:[] for k in tests}
            for r in range(6):
                for k in np.roll(list(tests),r).tolist():
                    start=time.perf_counter_ns()
                    output=tests[k]()
                    dur=time.perf_counter_ns()-start
                    if k=='delta':
                        idx,v=output
                        output=old.copy()
                        output[:,idx]=v
                    require(K.sha(output)==reference,'incorrect check')
                    times[k].append(round(dur/1e6,4))
                    del output
            elapsed[str(n)]={k:dict(median=median(v),all=v) for k,v in times.items()}
        report['wall_ms']=elapsed
    return report

if __name__=='__main__':
    obj,_=restore()
    print(json.dumps(run(obj,'--bench' in sys.argv),indent=1,sort_keys=True,ensure_ascii=False))
