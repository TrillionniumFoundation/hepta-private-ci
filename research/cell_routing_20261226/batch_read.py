"""Immutable, single-version readout. Only the caller selects or revokes a snapshot."""
from hashlib import sha256
from random import Random
from struct import pack
import sys

from massive_panel import body, require
from native_entry import WordMachine
from rls_reference import pack as words, vector

IMAGE="6fc35353b4bdc047729e0e6bd3a5f8490eb99a0ee53e888ec1d04bec9f7210a0"


class Batch(WordMachine):
    image=IMAGE

    def predict(self, weight, batch, version):
        n,d=batch.shape
        c,width=weight.shape
        require(d==width and 0<d<=384 and 0<c<=150 and 0<n<=64,"shape")
        data=pack("<4Q",d,c,n,version)+weight.astype("<f8",copy=False).tobytes()
        data+=batch.astype("<f8",copy=False).tobytes()
        code,result=self.invoke(data,8*(1+n*c),0)
        require(code==0 and result[:8]==pack("<Q",version),"snapshot")
        return result[8:]


def check(machine):
    rng=Random(198714)
    special=(0.,-0.,5e-324,-5e-324,2.**-1022,-2.**-1022,4.,-4.,
             1.0,-1.0,2.**-52,-2.**-52,1.-2.**-53,1.+2.**-52)
    log=sha256()
    counter=[0]*4
    scores=0
    def run(data,want,nout,answer=None):
        code,raw=machine.invoke(data,nout,0,None if answer is None else len(answer))
        require((code,raw)==(want,answer),("code or bytes",counter,code,want,
                 None if raw is None else sha256(raw).hexdigest()))
        counter[code]+=1
        log.update(pack("<QQB",len(data),nout,code)+data+(raw or b""))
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
        expected=pack("<Q",version)+b"".join(words(vector(w,x[i*d:(i+1)*d])) for i in range(n))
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
        run(frame,1,size-1)
        run(frame[:-1],1,size)
        run(frame+b"\0",1,size)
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


if __name__=="__main__":
    sys.stdout.buffer.write(body(check(Batch(sys.argv[1])))+b"\n")
