"""Rebuild every profiled ordinate with a full independent least squares solution."""
import json
import numpy as np
from profile_fit import Profile, FEATURE_SCALE
from model import Lookup, forward, lookup, with_bias, choose_grid


def direct_loss(h,y):
    n,d=h.shape
    design=np.column_stack((h,np.ones(n)))
    penalty=np.column_stack((np.eye(d),np.zeros(d)))
    design=np.vstack((design,penalty))
    rhs=np.vstack((y,np.zeros((d,y.shape[1]))))
    coef=np.linalg.lstsq(design,rhs,rcond=None)[0]
    return np.square(design@coef-rhs).sum()


def verify():
    rng=np.random.default_rng(1139)
    gap=0.
    ordinates=0
    for _ in range(18):
        a=rng.integers(-5,6,17);x=rng.integers(-3,4,17);cuts=np.array([-3,0,2])
        embeddings=rng.integers(-10,11,size=(17,4,7))/8; y=np.eye(3)[rng.integers(0,3,17)]
        p=Profile(embeddings,y)
        values=p.losses(a,x,cuts,12)
        actual=[direct_loss(embeddings[np.arange(len(a)),np.searchsorted(cuts,a+q*x,side='right')],y)
                for q in range(-12,13)]
        gap=max(gap,float(np.max(np.abs(values-actual)))); ordinates+=len(values)
    # Full-network example: zero feature contrast at w=0 leaves a zero centered head;
    # an all-at-once weight-plus-readout update separates opposite-signed inputs.
    a=np.zeros(4,dtype=np.int64);x=np.array([-2,-1,1,2]);cuts=np.array([0])
    embeddings=np.tile(np.array([[[0.],[1.]]]),(4,1,1)); y=np.eye(2)[[0,0,1,1]]
    profile=Profile(embeddings,y)
    before=direct_loss(embeddings[:,1],y)
    fixed=choose_grid(a,x,np.tile([[.5,.5]],(4,1)),cuts,0,bound=4)
    new=profile.choose(a,x,cuts,0,4)
    after=direct_loss(embeddings[np.arange(4),np.searchsorted(cuts,a+new*x,side='right')],y)
    assert fixed==0 and new!=0 and after<before
    t0=lookup('native')
    t=Lookup(np.array([-3,0,2])*FEATURE_SCALE,t0.centers,t0.values)
    deep=0
    for _ in range(3):
        x=with_bias(rng.integers(-2,3,size=(11,2))*FEATURE_SCALE)
        w1=rng.integers(-3,4,size=(3,2));w2=rng.integers(-3,4,size=(5,2))
        y=np.eye(3)[rng.integers(0,3,11)]
        z1,h1,z2,h2=forward(x,w1,w2,t)
        for layer,w,inputs,z in [(1,w1,x,z1),(2,w2,h1,z2)]:
            for j in range(w.shape[1]):
                pair=slice(2*j,2*j+2)
                if layer==1:
                    rest=z2-h1[:,pair]@w2[pair]
                    emissions=np.stack([t.values[t.codes(rest+v@w2[pair])].reshape(len(x),-1)/FEATURE_SCALE
                                        for v in t.values],axis=1)
                else:
                    emissions=np.repeat(h2[:,None,:],len(t.values),axis=1)
                    emissions[:,:,pair]=t.values/FEATURE_SCALE
                prof=Profile(emissions,y)
                for k in range(w.shape[0]):
                    old=w[k,j]
                    values=prof.losses(z[:,j]-inputs[:,k]*old,inputs[:,k],t.cuts,4)
                    actual=[]
                    for q in range(-4,5):
                        w[k,j]=q
                        actual.append(direct_loss(forward(x,w1,w2,t)[3],y))
                    w[k,j]=old
                    gap=max(gap,float(np.max(np.abs(values-actual))))
                    ordinates+=len(values);deep+=1
    assert gap<1e-9
    return dict(exhaustive_profiled_grid_scores=ordinates,deep_graph_coordinates=deep,
                max_absolute_gap=float(gap),fixed_head_stalled_at=fixed,profile_selected=new,
                escape_loss_before=float(before),escape_loss_after=float(after))


if __name__=='__main__':
    print(json.dumps(verify(),indent=2))
