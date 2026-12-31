"""Frozen combinatorial capacity-gate development challenge. No stored evaluator or corpora."""
from pathlib import Path
import hashlib,sys,json,math,time
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
import gp_bound as g
import gp_rank as r
import gp_port as port
SEED=570462111038
STEPS=96
SIZE=1024
LIMIT=512

def vote(x,rows,solver=r.winner):
    n=x.shape[1]
    k,side,rho,diff,v3,base,parent,fee=rows.T
    ns=len(x)
    flips=np.zeros(ns,bool)
    utility=np.zeros(ns,np.int64)
    possible=(side>0)&(128*diff>=fee*(1-diff)-1e-8)
    jobs=oldcalls=generated=exact=cachehit=0
    maxpeers=0
    memo={}
    for i in np.flatnonzero(possible|(v3>0)):
        orient=int(base[i]);word=x[i]*orient
        k0,address,b=port.code(word,'edge')
        p,m=r.exact(word)
        eligible=64*(m-p)>int(fee[i])*p
        if eligible and b:
            key=(k0,address%b)
            if key in memo:cachehit+=1
            else:
                w,N,A,E=port.choose(port.group(n,*key,"edge"),g.cells,g.c)
                memo[key]=w
                jobs+=1;generated+=N;oldcalls+=A;exact+=E;maxpeers=max(maxpeers,N)
            flips[i]=(memo[key]==address//b)
        net=int(flips[i])-int(v3[i])
        utility[i]=((net*(m-p))<<20)//(p+m)
    return flips,utility,[jobs,oldcalls,generated,exact,cachehit],maxpeers

def challenge(out):
    rng=np.random.default_rng(SEED)
    stats=[]
    calls=np.zeros(5,'i8')
    maxp=0
    start=time.process_time()
    for step in range(STEPS):
        d=g.cd.draw(rng,SIZE)
        for n in (32,96):
            ix,x=g.cd.rows(d,n)
            obs=g.stats(x,verify=512 if step==0 else 0)
            flip,utility,cc,mx=vote(x,obs)
            calls+=cc;maxp=max(maxp,mx)
            A=obs[:,5]
            B=A*(1-2*obs[:,4])
            F=A*(1-2*flip.astype(float))
            # Only after decisions are fixed may the simulated endpoint be read for grading.
            truth=np.column_stack([d[3][ix],-d[3][ix]]).ravel()
            stats.append(np.column_stack([np.full(len(x),n),d[0][ix].repeat(2),A==truth,B==truth,F==truth,utility]))
        if (step+1)%32==0:print(step+1,calls.tolist(),round(time.process_time()-start,3),flush=True)
    a=np.vstack(stats).astype('i8')
    receipt=grade(a)
    receipt.update(dict(seed=SEED,pairs=STEPS*SIZE,stream_counts=calls.tolist(),maxpeers=maxp,
        gate_sha256=hashlib.sha256(Path(port.__file__).read_bytes()).hexdigest(),
        scoring_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
    raw=(json.dumps(receipt,sort_keys=True,indent=1)+'\n').encode()
    (out/'gp_edge.json').write_bytes(raw)
    print(receipt['0'],receipt['32'],receipt['96'],flush=True)
    print(len(raw),hashlib.sha256(raw).hexdigest())

def grade(a):
    rec={}
    for length in (32,96,0):
        r=a[a[:,0]==length] if length else a
        v=r[:,4]-r[:,3]
        p=r[:,5]
        y=v.reshape(-1,2).sum(1)
        z=p.reshape(-1,2).sum(1)
        df=(abs(v)).reshape(-1,2).sum(1)
        q=dict(rows=len(v),v2=int(sum(r[:,2])),v3=int(sum(r[:,3])),rank_gate=int(sum(r[:,4])),
          net=int(sum(v)),gained=int(sum(v>0)),lost=int(sum(v<0)),
          lift=float(v.mean()),posterior_floor=float(p.mean()/2**20),change=float(df.mean()/2))
        wealth=[1<<80]*3
        for u,s,t in zip(y,z,df):
            # H0: realized mean <= 1/512, expected mean <= 1/512, disagreement >= 1/32.
            for j,(delta,shift) in enumerate(((int(u)*(1<<20)-4097,3),(int(s)-4097,2),(65535-int(t)*(1<<20),1))):
                w=(wealth[j]*((1<<(21+shift))+delta))>>(21+shift)
                wealth[j]=min(1<<160,w)
        q['final_q80']=wealth
        rec[str(length)]=q
    rec['worlds']=[]
    for j in range(24):
        r=a[a[:,1]==j];v=r[:,4]-r[:,3]
        rec['worlds'].append([len(v),int(sum(v>0)),int(sum(v<0))])
    return rec

if __name__=='__main__':challenge(Path(sys.argv[2]))
