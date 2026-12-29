"""Deterministic encoder and RGB decoder for a registered 32-channel motion experiment."""
import numpy as np
import math


def pairs(previous,current):
    if previous.shape!=current.shape or previous.shape[1:]!=(32,32,3):raise ValueError('frames')
    n=len(previous)
    pad=np.pad(previous,((0,0),(3,3),(3,3),(0,0)),mode='edge')
    best=np.full((n,4,4),np.inf)
    result=np.zeros((n,4,4,2),np.float64)
    for dy in range(-3,4):
        for dx in range(-3,4):
            shifted=pad[:,3+dy:35+dy,3+dx:35+dx]
            delta=np.abs(shifted-current).reshape(n,4,8,4,8,3)
            cost=delta.mean((2,4,5))+.002*(dy*dy+dx*dx)
            pick=cost<best
            result[pick]=(dy,dx)
            best[pick]=cost[pick]
    return result.reshape(n,32)/3


def encode(x):
    if x.shape[1:]!=(4,32,32,3):raise ValueError('4 contexts only')
    return np.stack([pairs(x[:,j],x[:,j+1]) for j in range(3)],1)


def interpolate(image,y,x):
    h,w=image.shape[1:3]
    y=np.clip(y,0,h-1)
    x=np.clip(x,0,w-1)
    n=np.arange(len(image))[:,None,None]
    y0,x0=np.floor(y).astype(int),np.floor(x).astype(int)
    y1,x1=np.minimum(y0+1,h-1),np.minimum(x0+1,w-1)
    f=(y-y0)[...,None]
    g=(x-x0)[...,None]
    return ((1-f)*((1-g)*image[n,y0,x0]+g*image[n,y0,x1])+
            f*((1-g)*image[n,y1,x0]+g*image[n,y1,x1]))


def decode(last,field):
    if field.shape!=(len(last),32) or not np.isfinite(field).all():raise ValueError('motion')
    y,x=np.indices((32,32),dtype=np.float64)
    v=interpolate(np.clip(field.reshape(-1,4,4,2),-1,1),(y-3.5)/8,(x-3.5)/8)
    return np.stack([interpolate(last,y+v[...,0]*scale,x+v[...,1]*scale)
                     for scale in (3.,21/4,111/16,525/64)],1)


def metrics(pred,target,captures):
    if pred.shape!=target.shape or pred.shape!=(17*len(captures),4,32,32,3):raise ValueError('prediction')
    if not (pred.min()>=-1.e-15 and pred.max()<=1+1.e-15):raise ValueError('range')
    diff=pred-target
    mse=(diff**2).mean(axis=(2,3,4))
    w=mse.mean(axis=1)
    a=np.diff(pred,axis=1)
    b=np.diff(target,axis=1)
    return dict(mse=float(w.mean()),mae=float(np.abs(diff).mean()),windows=len(w),
                psnr_db=-10*math.log10(max(w.mean(),1e-30)),p90_mse=float(np.quantile(w,.90)),
                capture_mse={k:float(v.mean()) for k,v in zip(captures,w.reshape(-1,17),strict=True)},
                horizon_mse=mse.mean(axis=0).tolist(),
                horizon_psnr_db=(-10*np.log10(np.maximum(mse.mean(axis=0),1e-30))).tolist(),
                temporal_mse=float(((a-b)**2).mean()),truth_delta=float(np.abs(b).mean()),
                prediction_delta=float(np.abs(a).mean()))


def tests():
    y,x=np.indices((32,32))
    first=np.stack((x/31,y/31,(x+y)/62),-1)[None]
    up=first[:,np.minimum(y[:,0]+1,31)]
    row=np.zeros((1,4,4,2))
    row[...,0]=1/3
    f=row.reshape(1,32)
    assert np.array_equal(pairs(first,up),f)
    assert np.allclose(decode(first,f)[:,0],up,atol=1.e-12,rtol=0)
    down=first[:,:,np.maximum(x[0]-1,0)]
    row[...,0]=0
    row[...,1]=-1/3
    assert np.array_equal(pairs(first,down),f)
    assert np.allclose(decode(first,f)[:,0],down,atol=1.e-12,rtol=0)
    assert np.array_equal(decode(first,np.zeros_like(f)),np.repeat(first[:,None],4,axis=1))
    assert not pairs(first,first).any()
    assert not encode(np.repeat(first[:,None],4,axis=1)).any()
    assert np.array_equal(interpolate(first,y,x),first)
    assert np.array_equal(interpolate(first,-y,-x),np.zeros_like(first))
    assert metrics(np.repeat(first[:,None],4,axis=1).repeat(17,axis=0),
                   np.repeat(first[:,None],4,axis=1).repeat(17,axis=0),['self'])['mse']==0


if __name__=='__main__':tests()
