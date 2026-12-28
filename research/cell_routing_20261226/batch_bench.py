"""Use an actual stream prefix, compare two native interfaces and two host baselines."""
from hashlib import sha256
from pathlib import Path
from statistics import median
from struct import pack
from time import perf_counter_ns as clock
import sys
import numpy as np

from batch_read import Batch
from live_bundle import replay
from massive_cell import respond
from massive_guard import fourth
from massive_panel import body,digest,require
from rls_checks import RLS
from rls_live import EXPECTED
from rls_reference import Frame,vector

SESSION="f4850acc2995e045506f4cd885df8f7d7f92692093b7669f15a857d4a2b72408"
ARMS=("old","single","batch32","scalar","blas")


def state(path,old):
    student=replay([Path(path)])
    require(student.head==SESSION,"accepted stream")
    h=student.state.leaf
    order=[k for k in student.summary[0]["order"] if h.bits[k]]
    require(len(order)==20,"prefix")
    inv=tuple((np.eye(64)/h.fit.ridge).ravel())
    w=tuple(h.fit.base.T.ravel())
    spent=0
    for k in order:
        frame=Frame(64,60,1,int(h.target[k]),inv,w,tuple(student.state.x[k]))
        start=clock()
        code,raw=old(frame)
        spent+=clock()-start
        require((code,raw)==frame.result() and code==0,"update")
        inv,w,_=frame.parse(raw)
    data=fourth(student.task)
    require(len(data.examples)==1990,"panel")
    weight=np.asarray(w,dtype="<f8").reshape(60,64)
    require(np.max(np.abs(weight-h.fit.w.T))<1e-8,"batch state")
    return (np.array(inv,dtype="<f8"),weight,np.ascontiguousarray(data.examples,dtype="<f8"),
            len(order),student.task.owner,data.y,spent)


def complete(old,inverse,weight,x):
    # Cache the invariant part of the original serialized state for the whole call.
    fixed=inverse.tobytes()+weight.tobytes()
    header=pack("<4Q",64,60,0,0)+fixed
    n=len(fixed)+8*60
    data=[]
    for v in x:
        code,raw=old.invoke(header+v.tobytes(),n,n+16*64)
        require(code==0 and raw[:len(fixed)]==fixed,"full state changed")
        data.append(raw[len(fixed):])
    return b"".join(data)


def run(saved,old_lib,new_lib):
    old,new=RLS(old_lib),Batch(new_lib)
    inverse,w,x,version,owner,y,spent=state(saved,old)
    def packed(size):
        return b"".join(new.predict(w,x[i:i+size],version) for i in range(0,len(x),size))
    def python():
        vals=tuple(w.ravel().tolist())
        return np.asarray([vector(vals,q) for q in x.tolist()],dtype="<f8").tobytes()
    backends=(lambda:complete(old,inverse,w,x),lambda:packed(1),lambda:packed(32),
              python,lambda:(x@w.T).astype("<f8",copy=False).tobytes())
    times={name:[] for name in ARMS}
    warm={}
    frozen=sha256(inverse.tobytes()+w.tobytes()+x.tobytes()).hexdigest()
    baseline=None
    largest=0.
    for round_id in range(-1,5):
        order=[0,1,2,3,4] if round_id<0 else [(round_id+i)%5 for i in range(5)]
        for arm in order:
            before=clock()
            raw=backends[arm]()
            duration=clock()-before
            if round_id<0:
                warm[ARMS[arm]]=duration
            else:
                times[ARMS[arm]].append(duration)
            if baseline is None:
                baseline=raw
            require(len(raw)==1990*60*8,"all scores")
            scores=np.frombuffer(raw,dtype="<f8").reshape(1990,60)
            if arm<4:
                require(raw==baseline,"ordered scores")
            else:
                delta=float(np.max(np.abs(scores.ravel()-np.frombuffer(baseline,dtype="<f8"))))
                require(delta<1.e-10,"matrix scores")
                largest=max(largest,delta)
            pred=respond(scores,owner)
            require(digest(pred.tolist())==EXPECTED and int((pred==y).sum())==969,"actions")
            require(frozen==sha256(inverse.tobytes()+w.tobytes()+x.tobytes()).hexdigest(),"writes")
        print("round",round_id,"done",file=sys.stderr,flush=True)
    return dict(session=SESSION,snapshot=frozen,version=version,old=old.image,new=new.image,
                native_update_ns=spent,actions=EXPECTED,correct=969,requests=len(x),
                scores=sha256(baseline).hexdigest(),words=1990*60,max_blas_error=largest,
                warm_ns=warm,measure_ns=times,median_ns={k:median(v) for k,v in times.items()})


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:]))+b"\n")
