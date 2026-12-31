"""Synthetic calibration, independent Viterbi replay and interval output test."""
import numpy as np
from voice_ops import sha,check,word
from voice_pair import differences
from six_states import fit,SIZES,W,BASE
from six_field import expand
from six_viterbi import search,predict

def calibration(core):
    n=25
    m=np.zeros((n,8),dtype=int)
    m[:,2:]=np.arange(n)[:,None]%np.asarray(SIZES)[None,:]
    align=np.broadcast_to(np.c_[np.arange(1,31,5),np.arange(5,31,5)],(n,6,2)).copy()
    off=np.arange(n+1)*31
    frames=np.random.default_rng(42).integers(-4000,4001,(n*31,31),dtype='<i2')
    z=dict(frames=frames,alignment=align,meta=m,offset=off)
    x=expand(core,frames,off,['hdiff'])['hdiff']
    return fit(x,z,np.ones(n,dtype=bool),2,.5)

def score(k,x,w):
    # Exact binary32 products in binary64, left to right with bias last.
    v=w['emit']
    check(x.dtype==v.dtype==np.float32 and x.shape[1]==186 and v.shape[1]==187,'frame shape')
    dots=k.frames(x,v)
    host=x.astype(float)@v[:,:-1].astype(float).T+v[None,:,-1]
    serial=np.zeros_like(host)
    m=np.broadcast_to(abs(v[None,:,-1].astype(float)),host.shape).copy()
    for j in range(x.shape[1]):
        product=x[:,j,None].astype(float)*v[None,:,j].astype(float)
        np.maximum(m,abs(product),out=m)
        serial+=product
    serial+=v[None,:,-1]
    bad=differences(serial,dots)
    check(not bad,'ordered frame arithmetic')
    # 2*gamma_186*187 < 2^-36, includes alternate binary64 reduction.
    radius=np.ldexp(m,-36)
    lower=np.nextafter(dots-radius,-np.inf)
    upper=np.nextafter(dots+radius,np.inf)
    check(np.all((lower<=host)&(host<=upper)),'BLAS outside envelope')
    def shape(x):return x.reshape(len(x),W,-1)
    # A different balanced binary64 reduction, with all 187 leaves.
    tree=[x[:,j,None].astype(float)*v[None,:,j].astype(float) for j in range(186)]
    tree.append(np.broadcast_to(v[None,:,-1].astype(float),host.shape))
    while len(tree)>1:
        tree=[tree[i]+tree[i+1] for i in range(0,len(tree)-1,2)]+(tree[-1:] if len(tree)%2 else [])
    check(np.all((lower<=tree[0])&(tree[0]<=upper)),'balanced tree')
    return tuple(map(shape,(dots,host,lower,upper,tree[0])))
def margin(answer,lower,upper,w):
    # Row 0 forces all six words, row g+1 forbids word g alone.
    if min(answer)<0:return None
    b=np.stack([lower]+[upper]*6)
    for g,(j,n,y)in enumerate(zip(BASE,SIZES,answer,strict=True)):
        b[0,:,j:j+y,:]=-np.inf;b[0,:,j+y+1:j+n,:]=-np.inf
        b[g+1,:,j+y,:]=-np.inf
    out,z=search(b,np.full(7,len(lower)),w['leave'],w['gaps'])
    check(np.isfinite(z[0])and out[0].tolist()==answer,'candidate alignment')
    alt=max(z[1:])
    check(np.isfinite(alt),'competitor')
    return dict(lower=float(z[0]),other_upper=float(alt),certified=bool(z[0]>alt))
def compare(k,x,w):
    t=len(x);lens=np.array([t])
    a,b,lo,hi,tree=score(k,x,w)
    p,s=k.search(a,w['leave'],w['gaps'])
    v,z=search(a[None],lens,w['leave'],w['gaps'])
    check(p==v[0].tolist()and word(s)==word(z[0]),'Viterbi')
    pb,sb=predict(w,x[None],lens,1.)
    q,h=search(b[None],lens,w['leave'],w['gaps'])
    check(pb[0].tolist()==q[0].tolist()and word(h[0])==word(sb[0]),'host predict')
    balanced,_=search(tree[None],lens,w["leave"],w["gaps"])
    bp=balanced[0].tolist()
    gap=margin(p,lo,hi,w)
    same=(q[0].tolist()==p)
    check(not(gap and gap['certified'] and (not same or bp!=p)),'false certificate')
    return dict(length=t,ordered=p,score=float(s)if np.isfinite(s)else None,
                blastuple=q[0].tolist(),blas_score=float(h[0])if np.isfinite(h[0])else None,
                total=a.size,blas_different=differences(a,b),blas_max_delta=float(abs(a-b).max()),
                tree_different=differences(a,tree),tree_tuple=bp,check=gap)
def negative(k):
    # Six frames and h=1 force transition through each of the six slots.
    x=np.ones((6,186),dtype='<f4')
    w=dict(emit=np.zeros((W,187),dtype='<f4'),leave=np.full(W,.5),gaps=np.full((2,7),.5))
    tie=compare(k,x,w)
    check(tie['ordered']==[0]*6 and not tie['check']['certified'],'tie')
    w['leave'][:]=1.-2.**-52
    w['gaps'][0,:]=2.**-52
    w['emit'][0,-1]=2.**-57
    w['emit'][1,:4]=[2.**-56,0.,1.,-1.]
    case=compare(k,x,w)
    swapped=w['emit'].copy()
    swapped[:,:4]=swapped[:,[2,3,0,1]]
    other=compare(k,x,dict(w,emit=swapped))
    check(case['ordered']==[0]*6 and other['ordered']==case['tree_tuple']==[1]+[0]*5,'reassociation witness')
    check(not case['check']['certified'] and not other['check']['certified'],'reassignment guard')
    return dict(exact_tie=tie,serial=case,cancel_first=other)
def all_tests(core,k,features):
    w=calibration(core)
    rows=[compare(k,x,w)for x in features]
    return dict(calibration=dict(clips=25,frames=775,states=2,ridge=.5,
              hashes={n:sha(v.tobytes())for n,v in w.items()}),
        tested=rows,frame_scores=sum(r['total']for r in rows),
        reordered_scores=sum(r['blas_different']for r in rows),
        tree_scores_changed=sum(r["tree_different"] for r in rows),
        tree_tuple_changed=sum(r["tree_tuple"]!=r["ordered"]for r in rows),
        decoded=sum(r['score']is not None for r in rows),
        certified=sum(int(r['check']['certified'])if r['check'] else 0 for r in rows),
        changed_tuple=sum(r['blastuple']!=r['ordered']for r in rows),negative=negative(k))
