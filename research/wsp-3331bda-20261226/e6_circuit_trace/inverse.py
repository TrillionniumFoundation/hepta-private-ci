"""Sparse interval solver on a damaged network and scalar logs only."""
from base import *
from decimal import Decimal,localcontext
from subprocess import run,PIPE
from collections import defaultdict

CHOICES=np.asarray([(j,m)for j in range(48)for m in range(-8,9)if m or not j])
COL,NUM=CHOICES.T


def build(folder):
    exe=Path(folder)/'filter'
    run(['g++','-std=c++17','-O3','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra',
         '-Werror','-fsanitize=undefined','-fno-sanitize-recover=all',
         str(HERE/'kernel.cpp'),'-o',str(exe)],check=True)
    return exe


def words(z):return np.rint(np.asarray(z)*U).astype(np.int64).ravel()


def request(exe,net,x,pairs,limits=None):
    mode=int(limits is None)
    assert x.ndim==2 and x.shape[1]==85 and np.max(abs(x))<=1
    data=arrays(net)
    assert all(np.isfinite(w).all()and np.max(abs(w))<=b for w,b in zip(data,(1,1,2,2),strict=True))
    raw=words(x).reshape(x.shape)
    if not mode:raw=np.column_stack((raw,limits))
    arr=np.concatenate([*(words(w)for w in data),raw.ravel(),np.array([len(pairs)]),
                        np.array(pairs,dtype=np.int64).ravel()])
    payload=f'{mode} {len(x)}\n'+fp.anchors()+' '.join(map(str,arr))+'\n'
    out=run([str(exe)],input=payload.encode(),stdout=PIPE,check=True).stdout
    if mode:return np.frombuffer(out,dtype='=i8').reshape(len(pairs),len(x),52)
    return [line.split()for line in out.decode().splitlines()]


def logit(num,den):
    with localcontext() as ctx:
        ctx.prec=68
        a=Decimal(int(num))/Decimal(int(den))
        if abs(a)>=1:return 60*U if a>0 else -60*U
        return round(Decimal(U)*((1+a).ln()-(1-a).ln()))


def bounds(y,bits):
    den=2<<bits
    return np.asarray([(logit(2*z-3,den)-GUARD,logit(2*z+3,den)+GUARD,
                        logit(2*z,den))for z in y],dtype=np.int64)


def interval_candidates(h,y,r):
    """All legal corrections satisfying every row except possibly one."""
    assert len(y)>=4 and K*r*2<U
    center=y[:,None]-h[:,COL]*NUM[None,:]
    opts=(center[:2]+U//2)//U
    rows=[]
    for i in range(2):
        valid=(abs(opts[i])<=8)&(abs(opts[i]*U-center[i])<=K*r)
        if i:valid&=(opts[i]!=opts[0])|~first_valid
        else:first_valid=valid.copy()
        sel=np.flatnonzero(valid)
        keep=(abs(opts[i,sel]*U-center[:,sel])>K*r).sum(0)<=1
        for j in sel[keep]:rows.append((int(COL[j]),int(NUM[j]),int(opts[i,j])))
    return rows


def raw(values,head,term):
    j,m,b=term
    return K*values[:,48+head]+m*values[:,j]+b*U


def q_complete(views,y,bits,limit=2):
    scale=U>>bits
    r=scale*3//2+GUARD
    W,R,P=views
    obs=y*K*scale
    out=[]
    for cw in interval_candidates(W[:,:48],obs[0]-K*W[:,48],r):
        read=interval_candidates(R[:,:48],obs[1]-raw(R,0,cw)-K*R[:,49],r)
        if not read:continue
        repair=interval_candidates(P[:,:48],obs[2]-raw(P,0,cw)-K*P[:,50],r)
        for cr,cp in product(read,repair):
            out.append((cw,cr,cp))
            if len(out)>=limit:return out
    return out


def profile(h,y,rounding):
    best=None
    for i in range(len(y)):
        a=np.delete(h,i,axis=0)
        r=np.delete(y,i)
        p=a.mean(0)
        c=r.mean()
        x=a-p
        z=r-c
        XX=np.sum(x*x,axis=0)
        XY=z@x
        slope=XY/np.where(XX>1.e-14,XX,1.)
        loss=np.sum((z[:,None]-x*slope)**2,axis=0)
        j=int(loss.argmin())
        cand=(float(loss[j]),j,float(slope[j]),float(c-p[j]*slope[j]))
        if best is None or cand<best:best=cand
    return (snap(best[1:]) if rounding else best[1:]),best[0]


def snap(term):
    j,m,b=term
    a=min(8,max(-8,round(m*K)))
    return (j if a else 0,a/K,min(8,max(-8,round(b*K)))/K)


def ls_head(views,y,bits,bterm,rounding):
    block=views.astype(np.float64)/U
    truth=y.astype(np.float64)/(1<<bits)
    req=[]
    rss=0.
    for k,row in enumerate(block):
        h=row[:,:48]
        target=truth[k]-row[:,48+k]
        if k:
            j,a,b=req[0]
            target-=row[:,48]+a*h[:,j]+b
        term,error=profile(h,target,rounding)
        req.append(term)
        rss+=error
    return tuple([*req,snap(bterm) if rounding else bterm]),rss


def solve(exe,net,obs,linear=True,rerank=False):
    x,y,bits=obs
    assert x.shape==(4,y.shape[1],85)and y.shape[0]==4 and y.dtype==np.int64
    assert 8<=bits<=24 and abs(y).max()<=32<<bits
    coarsened=request(exe,net,x[0],alg.CROSS,bounds(y[0],bits))
    seeds=defaultdict(list)
    fits=[]
    for t,c,j,a,b,*extra in coarsened:
        if t=='g':seeds[int(c)].append((int(j),int(a),int(b)))
        else:
            assert t=='l'
            fits.append((float(extra[0]),int(c),(int(j),float(a),float(b))))
    assert len(fits)==len(alg.CROSS)
    fits.sort()
    _,winner,linear_term=fits[0]
    choices=sorted(set(seeds)|({winner}if linear else set()))
    out=[]
    ls={}
    tested=0
    for start in range(0,len(choices),16):
        use=choices[start:start+16]
        batch=request(exe,net,x[1:].reshape(-1,85),alg.CROSS[use])
        for idx,rows in zip(use,batch,strict=True):
            pair=tuple(map(int,alg.CROSS[idx]))
            views=rows.reshape(3,-1,52)
            if linear and idx==winner:
                for label,rounding in [('linear',False),('snapped',True)]:
                    ls[label]=Diagnosis(pair,ls_head(views,y[1:],bits,linear_term,rounding)[0])
            if idx in seeds and len(out)<2:
                tested+=1
                q=q_complete(views,y[1:],bits)
                for u,t in product(q,seeds[idx]):
                    out.append(Diagnosis(pair,tuple((j,m/K,b/K)for j,m,b in (*u,t))))
                    if len(out)>=2:break
        if len(out)>1 and (not linear or ls):break
    meta=dict(B_bridges=len(seeds),B_solutions=sum(map(len,seeds.values())),tested=tested,
              status=['empty','unique','multiple'][len(out)])
    if linear:assert len(ls)==2
    if rerank:
        assert linear
        minimum=np.inf
        count=0
        for n in range(0,len(fits),8):
            if fits[n][0]>minimum+1.e-13:break
            items=fits[n:n+8]
            pairset=alg.CROSS[[i for _,i,_ in items]]
            rows=request(exe,net,x[1:].reshape(-1,85),pairset)
            for (loss,idx,term),row in zip(items,rows,strict=True):
                if loss>minimum+1.e-13:break
                count+=1
                v=row.reshape(3,-1,52)
                fitted,cost=ls_head(v,y[1:],bits,term,False)
                if cost+loss<minimum:
                    pair=tuple(map(int,alg.CROSS[idx]))
                    minimum=cost+loss
                    ls['rerank']=Diagnosis(pair,fitted)
                    ls['rerank_snap']=Diagnosis(pair,ls_head(v,y[1:],bits,term,True)[0])
        meta['reranked']=count
    return out,ls,meta
