"""Two-stage stability check. Input vectors are Q20 filtered coordinates, no labels."""
import sys,math,json
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_seek import frames,check,file,Search
from theta20_proof import prove
from film_theta import A
U=2.**-24
def gamma(n):return (n*U)/(1-n*U)
def norm_budget(rows,step):
    # Each rounded Q20 block mean is reconstructed in double before normalization.
    dim=20
    tol=math.sqrt(dim)*1.214e-6
    result=[]
    for row in rows:
        check(row.shape[1]==dim and len(row)<=4096 and (np.abs(row)<=3).all()
              and np.array_equal(row*A,np.rint(row*A)),'Q20')
        means=np.add.reduceat(row.astype('f8'),np.arange(0,len(row),step),axis=0)
        lengths=np.minimum(step,len(row)-np.arange(0,len(row),step))
        rx=np.sqrt((means*means).sum(1))/lengths
        r=max(0.,float(rx.min())-1.e-11-tol)
        result.append(tol/(r+.001)+5.e-6)
    return np.asarray(result)
def bound(dist,x,y,n,m,gap):
    # Arrays broadcast by query and template. Directed margins cover double bookkeeping.
    sig=gamma(2*(n+m)+4)
    a=x+y+6.e-6
    d=dist.astype('f8')
    lo=np.maximum(0.,(d/(1+sig)-a)/(1+a/gap))
    hi=d/(1-sig)*(1+a/gap)+a
    return lo-1.e-9,hi+1.e-9

def compare(kernel,questions,bank,coarse=160,maximum=512):
    k=coarse-1
    check(0<coarse<=maximum<=len(bank),'width')
    lens=np.array([len(t)for t in bank])
    query=np.array([len(t)for t in questions])
    n=len(query)
    g0,g1=map(float,map(np.float32,(.14,.16)))
    one=norm_budget(questions,4)
    two=norm_budget(bank,4)
    dc=kernel.score(frames(questions,4),frames(bank,4),g0)[0]
    lower,upper=bound(dc,one[:,None],two[None,:],(query[:,None]+3)//4,(lens[None,:]+3)//4,g0)
    prior=(np.float32(.56)/np.sqrt(lens.astype('f4')))
    score=dc+prior
    ranked=np.argsort(score,axis=1,kind='stable')
    lower+=prior
    upper+=prior
    # Make room also for single precision formation of each observed penalized score.
    lower=np.minimum(lower,score.astype('f8')-1.e-9)
    upper=np.maximum(upper,score.astype('f8')+1.e-9)
    cutoff=np.partition(upper,k,axis=1)[:,k]
    safe=np.partition(lower,k,axis=1)[:,k]
    potential=lower<=cutoff[:,None]
    necessary=upper<safe[:,None]
    del lower,upper
    check(np.all(np.take_along_axis(potential,ranked[:,:coarse],axis=1)),'coverage')
    width=potential.sum(1)
    first=np.arange(n)
    winner=ranked[:,:coarse]
    # Strict top-one inside the observed shortlist and inside every possible shortlist.
    extra=[]
    for i in range(n):
        mask=potential[i].copy()
        mask[winner[i]]=False
        cand=np.flatnonzero(mask)
        extra.append(cand[:maximum-coarse])
    needed=max(map(len,extra))
    ids=np.zeros((n,coarse+needed),dtype='i4')
    ids[:,:coarse]=winner
    for i,left in enumerate(extra):ids[i,coarse:coarse+len(left)]=left
    v=kernel.score(frames(questions,1),frames(bank,1),g1,ids)[0]
    left=norm_budget(questions,1)
    right=norm_budget(bank,1)
    lo,hi=bound(v,left[:,None],right[ids],query[:,None],lens[ids],g1)
    denom=np.sqrt(lens[ids].astype('f4'))
    vals=v+np.float32(1.)/denom
    charge=np.float32(1.)/denom
    lo=np.minimum(lo+charge,vals.astype('f8')-1.e-9)
    hi=np.maximum(hi+charge,vals.astype('f8')+1.e-9)
    choice=np.argmin(vals[:,:coarse],axis=1)
    sel=ids[first,choice]
    top=hi[first,choice]
    lo[first,choice]=np.inf
    lo[np.arange(ids.shape[1])[None,:]>=width[:,None]]=np.inf
    same=top<lo[:,:coarse].min(axis=1)
    global_ok=(width<=maximum)&necessary[first,sel]&(top<lo.min(axis=1))
    return dict(n=n,shortlist=coarse,within_maximum=int((width<=maximum).sum()),
      stable_subset=int((width==coarse).sum()),stable_fixed_first=int(same.sum()),
      guaranteed_inside=int(necessary[first,sel].sum()),stable_final=int(global_ok.sum()),
      candidates=[int(z)for z in np.percentile(width,[0,50,90,100])],
      stable_ids=file_id(sel.astype('<i4').tobytes()+np.packbits(global_ok).tobytes()))
def file_id(b):
    import hashlib
    return hashlib.sha256(b).hexdigest()
def selftest():
    proof=prove()
    check(proof['output_upper_times_1e20']<121400000000000,'bound')
    g=np.random.default_rng(2913)
    def draw(n):return (g.integers(-A,A+1,size=(n,20),dtype='i4').astype('f4')/np.float32(A))
    names=[draw(int(g.integers(15,31))) for _ in range(240)]
    xs=[np.concatenate((draw(10),t,draw(14))) for t in names[:16]]
    s=Search(2)
    r=compare(s,xs,names,32,78)
    tie=compare(s,xs,[names[0]]*240,32,78)
    check(tie['stable_final']==0 and r['stable_final']>0,'controls')
    return dict(noise=r,tie=tie,source=file(Path(__file__)))
if __name__=='__main__':
    print(json.dumps(selftest(),sort_keys=True,indent=1))
