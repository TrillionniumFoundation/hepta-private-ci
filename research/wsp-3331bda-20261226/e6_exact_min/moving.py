"""Moving secant refill and lattice repair, independent of gradient methods."""
from shrink import (refit,alterations,sharpen,forward,GOAL,RIDGE,nnls,solve_triangular)
from proof_read import verify,PARENT,altered
from minimal_upper import rounded_delta
from source import *
from unittest.mock import patch
import core,shrink,scipy.optimize


def secant(c,ids,a,b,margin):
    # Two different real networks, both on one proposed support.
    ga,za,ha,pa,A=forward(c,a)
    gb,zb,hb,pb,B=forward(c,b)
    def ratio(x,y,f):
        step=x-y
        alt=(f(x+1/256)-f(x-1/256))*128
        return np.divide(f(x)-f(y),step,out=alt,where=abs(step)>1.e-8)
    coeff=c.competition.copy()
    coeff[:,3]*=ratio(za[:,3],zb[:,3],lambda z:np.tanh(z/2))[c.index]
    rows=coeff[:,:,None]*ha[c.index,None,:]
    left=(coeff@B[:,:48])*ratio(pa,pb,np.tanh)[c.index]
    mask=ids[ids>=196]-196
    i,j=divmod(mask,86)
    W1=left[:,i]*c.features[c.index][:,j]
    C=np.column_stack((rows.reshape(len(ga),196)[:,ids[ids<196]],W1))
    assert np.max(abs(C@(a[ids]-b[ids])-ga+gb))<1.e-9
    rhs=margin-ga+C@a[ids]
    n=np.linalg.norm(C,axis=1)
    n[n<1.e-12]=1.
    V=C/n[:,None]
    K=V@V.T
    K[np.diag_indices_from(K)]+=RIDGE
    L=np.linalg.cholesky(K)
    dual=nnls(L.T,solve_triangular(L,rhs/n,lower=True),maxiter=2048)[0]
    x=np.zeros_like(a)
    x[ids]=V.T@dual
    return x


def move(c,ids,x,margin=GOAL,steps=32):
    a=x.copy()
    b=np.zeros_like(a)
    best=None
    for it in range(steps):
        z=secant(c,ids,a,b,margin)
        g=forward(c,z)[0].min()
        if g>margin*.96 and (best is None or z@z<best@best):best=z
        if np.linalg.norm(z-a)<1.e-8:break
        a,b=.65*z+.35*a,a
    return z if best is None else best


def support_path(c):
    ids=np.sort(np.r_[np.arange(196),196+np.arange(4128).reshape(48,86)[:,[0,8,80]].ravel()])
    x=None
    while len(ids)>=38:
        fit=refit(c,ids,x,iterations=8)
        if len(ids)<=59:
            ids,fit=sharpen(c,ids,fit)
        cost,x,C,y=fit
        if len(ids)<=49:
            z=move(c,ids,x)
            yield ids,x,z
            if np.linalg.norm(z)>.638:break
        ids=np.sort(ids[alterations(ids,C,y)[max(1,(len(ids)-60)//8):]])


def forbidden(*a,**kw):
    raise AssertionError('gradient or general optimizer not allowed in this path')


def search(key):
    c=sample(key)[2]
    with (patch.object(core,'derivative',forbidden),patch.object(core,'minimize',forbidden),
          patch.object(scipy.optimize,'minimize',forbidden),patch.object(shrink,'sqp',forbidden),
          patch.object(shrink,'minimize',forbidden),patch.object(shrink,'derivative',forbidden)):
        best=None
        track=[]
        for ids,x,z in support_path(c):
            gap=float(forward(c,z)[0].min())
            dist=float(np.linalg.norm(z))
            track.append([len(ids),dist,gap])
            if gap>=LIMIT and dist<R:
                best=ids,x,z
        return best,track


def lattice(c,ids,x):
    current=rounded_delta(x,np.float16)
    def score(z):
        deficit=np.minimum(forward(c,np.asarray(z,dtype=float))[0]-LIMIT*1.15,0)
        loss=float(deficit@deficit)
        budget=max(0,float(z@z)-R*R+1.e-6)
        return loss+.3*budget*budget
    before=score(current)
    trace=[]
    directions=(-1,1)
    for it in range(32):
        if before==0: break
        winner=None
        for j in ids:
            for sign in directions:
                val=np.float16(np.longdouble(PARENT[j])+current[j])
                for count in range(1,5):
                    val=np.nextafter(val,np.float16(sign*np.inf))
                    if count==3: continue
                    trial=current.copy()
                    trial[j]=np.longdouble(val)-np.longdouble(PARENT[j])
                    assert np.float64(np.longdouble(PARENT[j])+trial[j])==val
                    val2=score(trial)
                    if val2<before and (winner is None or val2<winner[0]):
                        winner=(val2,trial,int(j),sign*count)
        if winner is None:break
        before,current,j,n=winner
        trace.append([j,n])
    return current,trace


def decode(words):
    """Exact replacements relative to the public parent, not float16 deltas."""
    result=np.zeros_like(PARENT,dtype=np.longdouble)
    assert len(words)%8==0
    last=-1
    for k in range(0,len(words),8):
        j=int(words[k:k+4],16)
        v=float(np.frombuffer(bytes.fromhex(words[k+4:k+8]),dtype='>f2')[0])
        assert last<j<len(result) and np.isfinite(v)
        result[j]=np.longdouble(v)-np.longdouble(PARENT[j])
        assert result[j]!=0 and PARENT[j]+result[j]==v
        last=j
    return result


def encode(x):
    dest,moves,cost=altered(x)
    actual=dest.astype('>f2')
    code=''.join(f'{i:04x}'+actual[i:i+1].tobytes().hex()for i in moves)
    assert np.array_equal(altered(decode(code))[0],dest)
    return code


def run():
    previous=json.loads((HERE/'sparse.json').read_bytes())
    assert all(digest(HERE/k)==v for k,v in previous['source'].items())
    results={}
    for key in ('627','10'):
        p,t,c,*_=sample(key)
        (ids,x,z),history=search(key)
        accepted=verify(key,z)
        assert accepted['accepted']
        identical=ids.tolist()==previous['results'][key]['exchange']['sqp']['ids']
        assert identical
        naive=verify(key,rounded_delta(z,np.float16))
        fixed,steps=lattice(c,ids,z)
        proof=verify(key,fixed)
        assert proof['accepted'] and proof['total']==len(ids)
        code=encode(fixed)
        assert verify(key,decode(code))==proof
        swapped=verify('10' if key=='627' else '627',fixed)
        results[key]=dict(searched=history,positions=ids.tolist(),same_support_sqp=identical,
            binary64=accepted,naive=naive,repaired=proof,other_case=swapped,patch=code,steps=steps)
    return dict(results=results,source={f:digest(HERE/f) for f in ('moving.py','sparse.json','proof_read.py')})


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
