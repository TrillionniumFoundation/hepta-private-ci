"""Recover all four dense effective rows for known front ends."""
from full_rank import *


def design(net,X):
    w,b,_,_=arrays(net)
    return np.asarray([[np.r_[np.tanh(w@x+b),1.]for x in rows]for rows in X])


def data(codes,bits,k):
    scale=1<<bits
    center=codes.astype(np.float64)/scale
    radius=1.5/scale
    if k==0:
        assert np.max(abs(center))+radius<.99
        lo=np.log1p(center-radius)-np.log1p(-center+radius)
        hi=np.log1p(center+radius)-np.log1p(-center-radius)
    else:lo,hi=center-radius,center+radius
    return .5*(lo+hi),.5*(hi-lo)+1.e-12


def fit(H,obs):
    outputs=[];usual=[];units=[];survivors=[];dropped=[]
    for k,h in enumerate(H):
        y,r=data(obs.y[k],obs.bits,k)
        plausible=exclude(h,y,r)
        if not plausible:return None
        assert len(y)==51
        # These two estimators have identical calibration information.
        usual.append(np.linalg.lstsq(h,y,rcond=None)[0])
        best=np.inf
        for i in range(51):
            sel=np.arange(51)!=i
            t=np.linalg.lstsq(h[sel],y[sel],rcond=None)[0]
            loss=float(np.sum((h[sel]@t-y[sel])**2))
            if loss<best:
                best=loss;chosen=t;omitted=i
        assert np.max(abs(chosen))<8
        rad=[]
        for i in plausible:
            sel=np.arange(51)!=i
            rad.append(verify_radius(h[sel],y[sel],r[sel],chosen))
        outputs.append(chosen)
        units.append(max(rad))
        survivors.append(len(rad))
        dropped.append(omitted)
    return np.array(outputs),np.array(usual),np.array(units),survivors,dropped


def effective(net):
    w,b,v,d=arrays(net)
    t=np.column_stack((v,d))
    return np.stack([t[3],t[0],t[0]+t[1],t[0]+t[2]])


def project(net,t):
    w,b,v,d=arrays(net)
    B,W,R,P=t
    readout=np.stack((W,R-W,P-W,B))
    return mapping(w,b,readout[:,:48],readout[:,48])
