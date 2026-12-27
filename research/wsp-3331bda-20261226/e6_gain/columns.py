"""Preserve the Belief17 row and identify how many extra Q coordinates are needed."""
from search import *
def costs(f):
    b=np.asarray(f.D[3],float)
    A,r,t,loc=system(f,b,np.ones(len(f.H),bool))
    mask=np.flatnonzero(np.asarray(f.D,float)[:3].ravel())
    new=np.setdiff1d(np.arange(147),mask)
    return b,A,r,t,loc,mask,new
def sub(A,r,S):
    q,_=minq(A[:,S],r)
    if q is None:return None
    v=np.zeros(147)
    v[S]=q
    return v
def thin(A,r,S,limit,mode='min'):
    selected=S.copy()
    u=sub(A,r,S)
    assert u is not None and u@u<limit
    while True:
        if mode=='min':
            xs=np.argsort(abs(u[selected]))
        elif mode=='stop':
            xs=np.argsort(abs(u[selected]))
            xs=xs[:1]
        else:
            xs=np.arange(len(selected))
        ok=[]
        for x in xs:
            sm=np.delete(selected,x)
            v=sub(A,r,sm)
            if v is not None and v@v<limit:
                ok.append((v@v,sm,v))
                if mode!='drop':break
        if not ok:return selected,u
        _,selected,u=min(ok,key=lambda t:t[0])
def explore(f):
    b,A,r,t,loc,mask,new=costs(f)
    limit=1-b@b
    print('fixed terminal min margin',t,'q limit',np.sqrt(limit),flush=True)
    for gap in (0,2**-24):
        vec=sub(A,r+gap,mask)
        print('same mask',gap,None if vec is None else np.linalg.norm(vec),flush=True)
        st=time.process_time()
        pool=[]
        for j in new:
            v=sub(A,r+gap,np.r_[mask,j])
            if v is not None:pool.append((v@v,int(j),v))
        pool.sort(key=lambda t:t[0])
        print('plus one',gap,'found',len(pool),'budget',sum(m<limit for m,j,q in pool),
              'best',[(np.sqrt(x),i//49) for x,i,q in pool[:3]],time.process_time()-st,flush=True)
    for gap in (2**-20,2**-10):
        v=sub(A,r+gap,np.arange(147))
        if v is not None and v@v<limit:
            S,u=thin(A,r+gap,np.arange(147),limit,'stop')
            print('thin',gap,len(S),np.linalg.norm(u),len(set(new)&set(S)),flush=True)
if __name__=='__main__':explore(Frozen(Path(sys.argv[1])))
