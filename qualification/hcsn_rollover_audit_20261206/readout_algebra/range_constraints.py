"""UNEXECUTED CANDIDATE: ideal head ranges and convex constraint matrices.

No fitting, data generation or QP solve is implemented. Bounds concern exact
real arithmetic on the specified state domain. This FP64 calculation is not
outward-rounded interval arithmetic and does not certify FP32 inference.
"""
import numpy as np

def _base(tables, center, scale):
    gs=[np.asarray(g,dtype=np.float64) for g in tables]
    if not gs or any(g.ndim!=2 or min(g.shape)<=0 or not np.isfinite(g).all() for g in gs):
        raise ValueError('nonempty finite two-dimensional cell feature tables required')
    d=sum(g.shape[1] for g in gs)
    mu=np.asarray(center,dtype=np.float64)
    sd=np.asarray(scale,dtype=np.float64)
    if mu.shape!=(d,) or sd.shape!=(d,) or not np.isfinite(mu).all() or not np.isfinite(sd).all() or np.any(sd<=0):
        raise ValueError('finite matching center and positive scale required')
    return gs,mu,sd,d

def _head(tables, weights, center, scale):
    gs,mu,sd,d=_base(tables,center,scale)
    w=np.asarray(weights,dtype=np.float64)
    if w.shape!=(d+1,) or not np.isfinite(w).all():
        raise ValueError('one coefficient per feature and final intercept required')
    v=w[:-1]/sd
    beta=float(w[-1]-mu@v)
    coefficients=[]
    offset=0
    for g in gs:
        width=g.shape[1]
        coefficients.append(g@v[offset:offset+width])
        offset+=width
    return coefficients,beta

def ideal_simplex_range(tables, weights, center, scale):
    """Exact-domain formula; the numerical evaluation itself is ordinary FP64."""
    a,beta=_head(tables,weights,center,scale)
    lower=[float(v.min()) for v in a]
    upper=[float(v.max()) for v in a]
    return {'lower':beta+sum(lower),'upper':beta+sum(upper),'effective_intercept':beta,
        'cell_minima':lower,'cell_maxima':upper,
        'lower_vertex_indices':[int(v.argmin()) for v in a],
        'upper_vertex_indices':[int(v.argmax()) for v in a],
        'domain':'product of nonnegative unit-mass simplexes',
        'certifies_actual_fp32_inference':False}

def ideal_tanh_box_range(tables, weights, center, scale):
    """Exact full [-1,1] hypercube formula, not a reachability assertion."""
    a,beta=_head(tables,weights,center,scale)
    radii=[float(abs(v).sum()) for v in a]
    radius=sum(radii)
    return {'lower':beta-radius,'upper':beta+radius,'effective_intercept':beta,
        'cell_l1_radii':radii,
        'lower_sign_witnesses':[(-np.sign(v)).tolist() for v in a],
        'upper_sign_witnesses':[np.sign(v).tolist() for v in a],
        'domain':'product of [-1,1] state hypercubes',
        'certifies_actual_fp32_inference':False}

def _bounds(lower,upper):
    if not np.isfinite(lower) or not np.isfinite(upper) or lower>upper:
        raise ValueError('finite ordered output bounds required')

def simplex_inequalities(tables, center, scale, lower=-1.5, upper=1.5):
    """Return A_ub, b_ub for z=(normalized_weights, bias, ell_cells, u_cells).

    A_ub @ z <= b_ub is equivalent to the ideal full-domain range constraint.
    A solver objective must still be supplied. No constraint is evaluated or
    fit by this function.
    """
    _bounds(lower,upper)
    gs,mu,sd,d=_base(tables,center,scale)
    cells=len(gs)
    ell_start,u_start=d+1,d+1+cells
    size=d+1+2*cells
    rows,rhs=[],[]
    offset=0
    for j,g in enumerate(gs):
        width=g.shape[1]
        for a in g/sd[offset:offset+width]:
            row=np.zeros(size)
            row[offset:offset+width]=a
            row[u_start+j]=-1.
            rows.append(row)
            rhs.append(0.)
            row=np.zeros(size)
            row[offset:offset+width]=-a
            row[ell_start+j]=1.
            rows.append(row)
            rhs.append(0.)
        offset+=width
    row=np.zeros(size)
    row[:d]=-mu/sd
    row[d]=1.
    row[u_start:u_start+cells]=1.
    rows.append(row)
    rhs.append(float(upper))
    row=np.zeros(size)
    row[:d]=mu/sd
    row[d]=-1.
    row[ell_start:ell_start+cells]=-1.
    rows.append(row)
    rhs.append(float(-lower))
    return {'A_ub':np.asarray(rows),'b_ub':np.asarray(rhs),
        'layout':{'weights':[0,d],'bias':d,'ell':[ell_start,ell_start+cells],
                  'u':[u_start,u_start+cells],'variables':size},
        'output_range':[float(lower),float(upper)],'executed_or_qualified':False}

def tanh_box_inequalities(tables, center, scale, lower=-1.5, upper=1.5):
    """Return A_ub, b_ub for z=(normalized_weights, bias, absolute_slacks)."""
    _bounds(lower,upper)
    gs,mu,sd,d=_base(tables,center,scale)
    coordinates=sum(g.shape[0] for g in gs)
    slack_start=d+1
    size=d+1+coordinates
    rows,rhs=[],[]
    offset,coordinate=0,0
    for g in gs:
        width=g.shape[1]
        for a in g/sd[offset:offset+width]:
            for sign in (1.,-1.):
                row=np.zeros(size)
                row[offset:offset+width]=sign*a
                row[slack_start+coordinate]=-1.
                rows.append(row)
                rhs.append(0.)
            coordinate+=1
        offset+=width
    row=np.zeros(size)
    row[:d]=-mu/sd
    row[d]=1.
    row[slack_start:]=1.
    rows.append(row)
    rhs.append(float(upper))
    row=np.zeros(size)
    row[:d]=mu/sd
    row[d]=-1.
    row[slack_start:]=1.
    rows.append(row)
    rhs.append(float(-lower))
    return {'A_ub':np.asarray(rows),'b_ub':np.asarray(rhs),
        'layout':{'weights':[0,d],'bias':d,'absolute_slacks':[slack_start,size],'variables':size},
        'output_range':[float(lower),float(upper)],'executed_or_qualified':False}
