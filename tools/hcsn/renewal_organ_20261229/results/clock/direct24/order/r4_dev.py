"""Independent synthetic stream stress. No law metadata or hidden signs enter feed or act."""
from pathlib import Path
from time import process_time
import sys,json,hashlib
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r4_live as h
import r4_exact as cert

W=h.load()
SEED=3184812739990
N=8192
Q=np.array(json.loads((HERE/'r4_affine.json').read_text())[0])

def prior(x):
    B=np.full((len(x),2),.5);A=B.copy()
    for s in [*x.T,np.zeros(len(x),'i1')]:
        q=Q[s+1]
        B=q[:,0]*B+q[:,1]*A+q[:,2]
        A=q[:,3]*A+q[:,4]
    return np.where(B[:,0]>B[:,1],1,-1).astype('i1')

def reference(x,y):
    a=x[:48];c=a.count(1);d=sum(p!=q for p,q in zip(a,a[1:]))
    q=x[-16:].count(1);z=sum((v==1)<<i for i,v in enumerate(x[-1:-4:-1]))
    b=int(d*24>c*(48-c))
    state=len(x)|(c<<8)|(b<<14)|(q<<15)|(z<<20)
    if y<0:c,q,z=48-c,16-q,7-z
    reverse=((W[(c*2+b)*17+q]>>z)&1) if len(x)==64 else c<=20 and q<=8
    return state,-y if reverse else y

def exercise(X):
    start=process_time();a=prior(X);prior_cpu=process_time()-start
    rows=X.tolist()
    state=[]
    start=process_time()
    for x in rows:
        t=0
        for s in x:t=h.feed(t,s)
        state.append(t)
    event_cpu=process_time()-start
    start=process_time()
    b=[h.act(t,int(p),W)for t,p in zip(state,a)]
    decision_cpu=process_time()-start
    restarts=0
    for i,(x,t,p,y)in enumerate(zip(rows,state,a,b)):
        assert (t,y)==reference(x,int(p))
        if i%256==0:
            r=0
            for k,s in enumerate(x):
                if k in (0,1,15,47,48,49,63,64,79,80,95,96,111,112):
                    r=int.from_bytes(r.to_bytes(3,'little'),'little')
                    restarts+=1
                    if k in(64,96):h.act(r,1,W)
                r=h.feed(r,s)
            assert r==t
    return a,np.array(b,'i1'),dict(restarts=restarts,cpu_s=[prior_cpu,event_cpu,decision_cpu])

def witness():
    # Same C, last 16, prior and length. Only the order indicator differs at the port.
    seats,_=cert.boxes()
    for mask,sign in enumerate(seats):
        if sign!=1:continue
        tail=[1 if (mask>>i)&1 else -1 for i in range(15,-1,-1)]
        for k in range(2,47):
            q=tail.count(1);z=mask&7
            a,b=W[(2*k)*17+q],W[(2*k+1)*17+q]
            if not ((a^b)>>z)&1:continue
            lo=[1]*k+[-1]*(48-k)
            hi=[1,-1]*min(k,48-k)+([1]*(2*k-48) if k>=24 else [-1]*(48-2*k))
            x=np.array([lo+tail,hi+tail],'i1')
            old,new,_=exercise(x)
            if old.tolist()==[1,1]and new[0]!=new[1]:
                return dict(plus_count=k,tail16=mask,old=old.tolist(),new=new.tolist())
    raise AssertionError('missing witness')

def trial():
    rng=np.random.default_rng(SEED)
    result={}
    for name,n,p,rate,changes in cert.LAWS:
        z=np.where(rng.integers(2,size=N),1,-1).astype('i1')
        X=np.empty((N,n),'i1')
        for t in range(n):
            if t in changes:z=-z
            elif t and rate:z=np.where(rng.integers(8,size=N)<rate,-z,z)
            X[:,t]=np.where(rng.integers(20,size=N)<p,z,-z)
        a,b,times=exercise(X)
        old=a==z;new=b==z
        # Hidden endpoint used here only for post-decision grading.
        result[name]=dict(prior=int(old.sum()),edited=int(new.sum()),gain=int(new.sum()-old.sum()),
            damaged=int(sum(old&~new)),repaired=int(sum(new&~old)),timing=times,
            sha256=hashlib.sha256(b.tobytes()).hexdigest())
    return dict(witness=witness(),seed=SEED,n=N,results=result)

if __name__=='__main__':print(json.dumps(trial(),sort_keys=True,indent=1))
