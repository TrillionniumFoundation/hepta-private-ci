"""Every emitted integer is compared to an independent arbitrary-precision oracle."""
from pathlib import Path
from hashlib import sha256
import json,random,sys,tempfile
from .native import Signed,load,weights,states,BIAS,D,Q,N,B,need,PREFIX,PUBLIC,read
from .plan import prepare


def examine(engine):
    rows=load()["rows"]
    a,b=rows[0],rows[-1]
    w=tuple(a)
    counts=[]
    for target in [b,a]+rows[1:]+rows[-2::-1]:
        now=engine.transition(w,target)
        counts.append(sum(x!=y for x,y in zip(w,now)))
        w=now
    need(list(w)==a and len(counts)==18,"inverse")
    stepped=tuple(a)
    for j in (1,3,5,7):
        target=tuple(rows[j])
        try:
            engine.transition(stepped,[Q-N+1]+[1]*(N-1))
        except ValueError as exc:
            need("edit range" in str(exc),"oversized")
        else:
            raise ValueError("oversized edit accepted")
        stepped=engine.transition(stepped,target)
    rng=random.Random(engine.lock["seed"])
    digest=sha256()
    cases={}
    def observe(tag,co,h):
        z,y=engine.read(co,h)
        cases[tag]=cases.get(tag,0)+1
        digest.update(z.to_bytes(16,"little",signed=True)+y.to_bytes(16,"little",signed=True))
        return z,y
    for x in [a,b,[Q-(N-1)]+[1]*(N-1)]:
        for k in [-D,-D+1,-(B*B),-B,-1,0,1,B-1,B,B*B,D-1,D]:
            z,y=observe("constant",x,[k]*N)
            need(z==Q*k and y==k,"constant")
        for j in range(N):
            for h in (-D,D):
                v=[0]*N
                v[j]=h
                z,y=observe("basis",x,v)
                need(z==x[j]*h,"orientation")
    co=[Q//2,Q//2-N+2]+[1]*(N-2)
    for k in [-D,-D+1,-D+B-1,-2*B-1,-B-1,-B,-4,-3,-2,-1,0,1,2,3,B-1,B,2*B-1,D-B-1,D-2,D-1]:
        for delta in [-1,0,1]:
            if not -D<=k+delta<=D:continue
            v=[k]*N
            v[0]+=1
            v[-1]+=delta
            z,y=observe("tie_or_neighbor",co,v)
            need(z==Q*k+Q//2+delta and y==k+int(delta>0 or (delta==0 and k%2==1)),"ties")
    for j in range(engine.lock["uniform_rows"]):
        observe("random",rows[j%9],[rng.randint(-D,D) for _ in range(N)])

    rejected=[0,0,0,0]
    def reject(rc,w,h,n=48):
        code,out=engine.raw(w,h,n)
        need(code==rc and out is None,"rejection")
        rejected[rc]+=1
    x=weights(a)
    y=states([0]*N)
    for m in (0,1,7,8,1200,1207,1209,1216):
        reject(1,(x+b"12345678")[:m],y)
    for m in (0,8,1208,2400,2415):
        reject(1,x,y[:m])
    for m in (0,1,8,40,47,49,56):
        reject(1,x,y,m)
    for i in range(N):
        for val in (0,Q+1,D-1):
            v=a.copy()
            v[i]=val
            reject(2,weights(v),y)
        for val in (D*2+1,D*3-1,D*3,D*D-1):
            bad=y[:i*16]+val.to_bytes(16,"little")+y[16*(i+1):]
            reject(2,x,bad)
        v=a.copy()
        v[i]+=1
        reject(3,weights(v),y)
    reject(3,weights([Q]*N),states([D]*N))
    reject(3,weights([Q-1]*N),states([D-1]*N))
    return dict(sequence=counts,writes=len(counts)*N,recovered=w==tuple(a),edited=counts[0],successful=cases,
                rejected=dict(length=rejected[1],entry=rejected[2],mass=rejected[3],oversized_shift=4),
                signed_result_sha256=digest.hexdigest(),reader=engine.read_info,writer=engine.write_info,lock=PREFIX)


if __name__=="__main__":
    for k,v in prepare(Path(sys.argv[1])).items():
        need(read(PUBLIC/(k+".json"))==v,"lock rebuild "+k)
    with tempfile.TemporaryDirectory() as d:
        print(json.dumps(examine(Signed(d)),indent=2))
