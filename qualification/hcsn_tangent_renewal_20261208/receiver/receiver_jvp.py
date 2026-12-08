"""Exact forward sensitivities for the existing AudioMNIST hidden receiver.

This adapter consumes the original receiver.Cell and parent parameter dict.
It differentiates the complete piecewise-bilinear recurrence, including price
feedback, moving-boundary transport of the mean, and next-step state. It never
calls a reverse pass. This is derivative-based optimization, not gradient-free
weight programming. At interpolation knots/clipping endpoints the classical
derivative may not exist; branch diagnostics make that qualification explicit.
"""
import numpy as np


def scores_jvp(keys, weights, parent, law, directions, *, diagnostics=False):
    """Return scores and JVPs, with axes (batch, classes, directions).

    directions has shape (n_directions, input_width, receiver_width).
    For keys held fixed, each result is d scores(W + eps*direction)/d eps.
    The returned branch derivative agrees with receiver.Cell.reverse away
    from knots. Diagnostics count exact/near branch boundaries, not a proof
    that a finite perturbation stays in the same interpolation cells.
    """
    keys=np.asarray(keys,dtype=np.float64)
    weights=np.asarray(weights,dtype=np.float64)
    directions=np.asarray(directions,dtype=np.float64)
    if keys.ndim!=3 or weights.ndim!=2 or directions.ndim!=3:
        raise ValueError('expected keys [B,T,I], weights [I,O], directions [R,I,O]')
    if keys.shape[2]!=weights.shape[0] or directions.shape[1:]!=weights.shape:
        raise ValueError('incompatible receiver dimensions')
    if directions.shape[0]<1:
        raise ValueError('at least one tangent direction is required')
    if not all(np.isfinite(a).all() for a in (keys,weights,directions)):
        raise ValueError('non-finite inputs')
    drive=keys@weights
    ddrive=np.einsum('nti,rij->ntjr',keys,directions,optimize=True)
    batch,steps,width=drive.shape
    r=directions.shape[0]
    zero=np.zeros((batch,width),dtype=np.float64)
    dzero=np.zeros((batch,width,r),dtype=np.float64)
    m=zero+.18;bprev=zero.copy();fb=zero.copy()
    dm=dzero.copy();dbprev=dzero.copy();dfb=dzero.copy()
    nclass=parent['head'].shape[1]
    head=np.asarray(parent['head']).reshape(steps,width,4,nclass)
    score=np.broadcast_to(parent['bias'],(batch,nclass)).copy()
    score-=parent['hm']@parent['head']
    jac=np.zeros((batch,nclass,r),dtype=np.float64)
    minimum=np.inf;near=0;clipped=0;states=[]
    for t in range(steps):
        u=np.tanh(drive[:,t]+fb)
        du=(1-u*u)[...,None]*(ddrive[:,t]+dfb)
        b=np.log1p(law.k*u)
        db=(law.k/(1+law.k*u))[...,None]*du
        live=m+bprev-b
        dlive=dm+dbprev-db
        sx=(u+1)*law.ns
        sy=np.clip(live,0,1.2)*law.ms
        i=np.minimum(sx.astype(int),law.f.shape[0]-2)
        j=np.minimum(sy.astype(int),law.f.shape[1]-2)
        a=(sx-i)[...,None];rho=(sy-j)[...,None]
        f00=law.f[i,j];f01=law.f[i,j+1]
        f10=law.f[i+1,j];f11=law.f[i+1,j+1]
        low=f00+rho*(f01-f00);high=f10+rho*(f11-f10)
        v=low+a*(high-low)
        fu=law.ns*(high-low)
        fx=law.ms*((1-a)*(f01-f00)+a*(f11-f10))*((live>0)&(live<1.2))[...,None]
        dv=fu[...,None]*du[...,None,:]+fx[...,None]*dlive[...,None,:]
        h=np.tanh(v[...,:2]-law.c[:2])
        fb=.15*h.sum(-1)
        dfb=.15*((1-h*h)[...,None]*dv[...,:2,:]).sum(-2)
        bprev=b;dbprev=db;m=v[...,3];dm=dv[...,3,:]
        out=np.concatenate([b[...,None],v[...,:3]],axis=-1)
        dout=np.concatenate([db[...,None,:],dv[...,:3,:]],axis=-2)
        score+=np.einsum('ncf,cfo->no',out,head[t],optimize=True)
        jac+=np.einsum('ncfr,cfo->nor',dout,head[t],optimize=True)
        if diagnostics:
            # Positions are in grid coordinates for both input axes.
            du_grid=np.abs(sx-np.rint(sx))
            dx_grid=np.abs(sy-np.rint(sy))
            interior=(live>0)&(live<1.2)
            gaps=np.concatenate([du_grid.ravel(),dx_grid[interior].ravel(),
                                 np.minimum(np.abs(live),np.abs(live-1.2)).ravel()])
            minimum=min(minimum,float(gaps.min()))
            near+=int(np.count_nonzero(gaps<1e-8))
            clipped+=int(np.count_nonzero(~interior))
            states.append((i.copy(),j.copy(),interior.copy()))
    if diagnostics:
        return score,jac,{'min_distance_to_piece_boundary':minimum,
                          'near_piece_boundaries':near,
                          'clipped_states':clipped,
                          'branch_states':states}
    return score,jac


def branch_changes(reference, other):
    return sum(int(np.count_nonzero(a!=b))
               for left,right in zip(reference['branch_states'],other['branch_states'])
               for a,b in zip(left,right))
