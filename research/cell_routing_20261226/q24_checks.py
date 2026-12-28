"""Cross-check the raw integer grid and the gated readout against two references."""
from hashlib import sha256
from random import Random
from struct import pack
import sys
import numpy as np

from massive_panel import body, require
from q24_read import Decide, SCALE, bound, classify, select
from rls_reference import pack as words


def scalar(a):
    numerator,denominator=float(a).as_integer_ratio()
    magnitude=(2*abs(numerator)*SCALE+denominator)//(2*denominator)
    return -magnitude if numerator<0 else magnitude


def reference(w,x,d):
    def rows(v):
        return np.fromiter(map(scalar,v),dtype="<i8").reshape(-1,d)
    return rows(x)@rows(w).T


def frames(machine):
    rng=Random(198714)
    special=(0.,-0.,5e-324,-5e-324,2.**-1022,-2.**-1022,4.,-4.,
             1.0,-1.0,2.**-52,-2.**-52,1.-2.**-53,1.+2.**-52,2.**-25,-2.**-25,2.**-25-2.**-78,
             2.**-25+2.**-77,3.*2.**-25,-3.*2.**-25,4.-2.**-25,-4.+2.**-25)
    log=sha256()
    counter=[0]*4
    scores=0
    def run(data,want,nout,answer=None,scratch=None):
        code,raw=machine.invoke(data,nout,len(data) if scratch is None else scratch,None if answer is None else len(answer))
        require((code,raw)==(want,answer),("code or bytes",counter,code,want,
                 None if raw is None else sha256(raw).hexdigest()))
        counter[code]+=1
        log.update(pack("<QQQB",len(data),nout,len(data) if scratch is None else scratch,code)+data+(raw or b""))
        return raw
    for j in range(100):
        if j==0:
            d,c,n=384,150,64
        elif j==1:
            d,c,n=1,len(special),len(special)
        elif j==2:
            d,c,n=1,1,1
        else:
            d,c,n=rng.randrange(1,77),rng.randrange(1,22),rng.randrange(1,19)
        version=[0,2**64-1,123][j%3]
        def sample(count):
            if j==1:
                return list(special)
            if j%5:
                return [rng.uniform(-4,4) for _ in range(count)]
            return [rng.choice(special) for _ in range(count)]
        w=sample(c*d)
        x=sample(n*d)
        frame=pack("<4Q",d,c,n,version)+words(w+x)
        expected=pack("<Q",version)+reference(w,x,d).tobytes()
        size=len(expected)
        scores+=c*n
        actual=run(frame,0,size+j%4,expected)
        if n>1:
            cut=n//2
            parts=[]
            for start,end in ((0,cut),(cut,n)):
                f=pack("<4Q",d,c,end-start,version)+words(w+x[start*d:end*d])
                ref=expected[:8]+expected[8+start*c*8:8+end*c*8]
                parts.append(run(f,0,len(ref),ref)[8:])
            require(b"".join(parts)==actual[8:],"split")
        run(frame,1,size,scratch=len(frame)-1)
        run(frame,1,size-1)
        run(frame[:-1],1,size)
        run(frame+b"\0",1,size,scratch=len(frame))
    for i in range(32):
        run(b"\0"*i,1,8)
    for i,limit in enumerate((384,150,64)):
        for value in (0,limit+1,2**64-1):
            h=[1,1,1,0]
            h[i]=value
            run(pack("<4Q",*h),2,16)
    for value in (float("nan"),float("inf"),float("-inf"),4.+2.**-50,-4.-2.**-50):
        for where in (0,7,8,19):
            a=[.5]*20
            a[where]=value
            run(pack("<4Q",4,2,3,7)+words(a),2,56)
    return dict(image=machine.image,counts=counter,reference_scores=scores,frames=log.hexdigest())


def ties(machine):
    tested=0
    deferred=0
    corrected=0
    caught=0
    offsets=[0.,2.**-48,2.**-35,2.**-30,2.**-25,2.**-20,2.**-10,1.]
    log=sha256()
    for d in (1,2,64,384):
        for ranked in (False,True):
            limit=2*bound(d,ranked)
            guard=np.array([[0,i] for i in [limit-1,limit,limit+1]],dtype="<i8")
            require(classify(guard,d,ranked)[1].tolist()==[False,False,True],"strict cutoff")
            for delta in offsets:
                w=np.ones((2,d),dtype="<f8")
                w[1,-1]+=delta
                z=np.zeros((7,d),dtype="<f8")
                z[:,-1]=[4.,-4.,1.,-1.,2.**-25,-2.**-25,0.]
                owner=np.array([2,1]) if ranked else None
                pred,sure,raw=machine(w,z,23,owner)
                ref=reference(w.ravel(),z.ravel(),d)
                require(np.array_equal(raw,ref),"round")
                full=machine.exact(w,z,23)
                expected=select(full,owner)
                require(np.array_equal(pred,expected),"tie result")
                corrected+=int((raw.argmax(axis=1)!=expected).sum())
                caught+=int(((raw.argmax(axis=1)!=expected)&sure).sum())
                tested+=len(z)
                deferred+=int((~sure).sum())
                log.update(pred.astype("<i8").tobytes()+sure.tobytes())
    require(0<corrected<=deferred<tested and caught==0,"counterexamples")
    return dict(rows=tested,fallback=deferred,integer_misses=corrected,false_accept=caught,
                cutoff_cases=24,actions=log.hexdigest())


def check(q,f):
    machine=Decide(q,f)
    return dict(integer=frames(machine.quantized),ranking=ties(machine),
                float_image=machine.full.image)


if __name__=="__main__":
    sys.stdout.buffer.write(body(check(*sys.argv[1:]))+b"\n")
