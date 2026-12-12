"""Verified direct, signed-residual and componentwise propagated bounds for the frozen SUM ridge heads."""
from intervals import *
def ones_append(x):
    return np.concatenate((x,np.full((len(x),1),U,dtype=object)),axis=1)
def ratio_upper(rad,obs):
    return max((r.hi*S+S+abs(x).lo-1)//(S+abs(x).lo) for r,x in zip(rad.flat,obs.flat,strict=True))
def scalar_errors(x,r):
    e=abs(x-r)
    lo=S+max(abs(x).lo,abs(r).lo)
    hi=S+max(abs(x).hi,abs(r).hi)
    return e.hi,e.lo*S//hi,(e.hi*S+lo-1)//lo,r.width()
def metric(x,r):
    assert x.shape==r.shape
    raw,l,h,w=zip(*(scalar_errors(a,b) for a,b in zip(x.flat,r.flat,strict=True)))
    return dict(absolute_upper=upper(max(raw)),scaled_maximum=span(I(max(l),max(h))),
                reference_width=upper(max(w)),index=list(map(int,np.unravel_index(h.index(max(h)),x.shape))))
def combine(metrics):
    return [max(v['scaled_maximum'][k] for v in metrics.values()) for k in range(2)]
def model(F,y,n,regularizer=.01,project=True):
    Zr=ones_append(F)
    X=Zr[:n]
    G=X.T@X
    cross=X.T@y[:n]
    penalty=eye(8)*point(regularizer)
    penalty[-1,-1]=Z
    H=G+penalty
    A=inverse(H)
    W=A@cross
    pred=Zr@W
    core=dict(G=G,cross=cross,H=H,A=A,W=W,P=pred,X=Zr,penalty=penalty,n=n,
      info=dict(rows=n,kappa_infinity=span(norm_inf(A)*norm_inf(H)),inverse_norm=span(norm_inf(A)),
        largest_inverse_entry=upper(mag(A)),max_weight=upper(mag(W)),reference_coefficients=[span(t) for t in W.flat]))
    if not project:return core
    L=A@X.T
    J=Zr@A
    hat=J@X.T
    for i in range(n):hat[i,i]=hat[i,i]-U
    core.update(L_abs=np.abs(L),J=J,hat_abs=np.abs(hat))
    return core
def poly_max(*rows):
    return [max(r[i] if i<len(r) else 0 for r in rows) for i in range(max(map(len,rows)))]
def poly_radii(obs,values):
    return [ratio_upper(v,obs) for v in values]
def multiplier(coefficients,digits=10):
    # Find the largest grid multiple of 2^-20 for which this upper polynomial certifies the gate.
    D=1<<20
    def accepted(z):
        power=len(coefficients)-1
        lhs=sum(x*D**(power-i)*z**i for i,x in enumerate(coefficients))
        return lhs*10**digits<=D**power*S
    if not accepted(0):return dict(zero_pass=False,unit_pass=False,low=None,high=None)
    lo,hi=0,D
    while accepted(hi):
        lo=hi;hi*=2
        if hi>2**60:raise ArithmeticError('unbounded multiplier')
    while hi-lo>1:
        m=(hi+lo)//2
        if accepted(m):lo=m
        else:hi=m
    return dict(zero_pass=True,unit_pass=accepted(D),low=lo/D,high=hi/D)
def summarize_poly(coeffs):
    return dict(coeff_upper=[upper(z) for z in coeffs],unit_bound=upper(sum(coeffs)),scale_for_gate=multiplier(coeffs))
def fit(a,y,scope,ref,rf):
    n=ref['n'];x=ones_append(arr(a['features']))
    r=np.concatenate([rf,empty(len(x),1)],axis=1)
    X=x[:n];R=r[:n]
    t=y[:n]
    w=arr(a[scope+'_parameters']).T
    g=arr(a[scope+'_gram'])
    c=arr(a[scope+'_cross'])
    H=ref['H']
    inv=ref['A']
    abs_inv=np.abs(inv)
    metrics={k:metric(v,ref[key]) for k,v,key in [('parameters',w,'W'),('gram',g,'G'),('cross',c,'cross')]}
    # Separate the recorded solve residual from Gram and cross-product one-round errors.
    l=(g+ref['penalty'])@w-c
    hg=g-X.T@X
    hc=c-X.T@t
    # Exact perturbation identity with all signs retained.
    signed=H@w-ref['cross']
    via=l+(ref['G']-g)@w+(c-ref['cross'])
    assert all(q.lo<=0<=q.hi for q in (via-signed).flat)
    signed_w=abs_inv@np.abs(signed)
    # Bound kernel perturbations from pathwise radii around the actual observed matrix.
    absX=np.abs(X);absw=np.abs(w)
    G0=np.abs(hg);G1=absX.T@R+R.T@absX;G2=R.T@R
    C0=np.abs(hc);C1=R.T@np.abs(t)
    Q0=abs_inv@(np.abs(l)+G0@absw+C0)
    Q1=abs_inv@(G1@absw+C1)
    Q2=abs_inv@(G2@absw)
    Qs=[Q0,Q1,Q2]
    assert all((p-q).lo<=0 for p,q in zip(np.abs(ref['W']-w).flat,(Q0+Q1+Q2).flat,strict=True))
    coeffs=dict(parameters=poly_radii(w,Qs),gram=poly_radii(g,[G0,G1,G2]),cross=poly_radii(c,[C0,C1]))
    # Contract the inverse with the clean design before taking absolute values.
    # This preserves signed cancellations in both A Z^T and Z A Z^T - I.
    b=l-hg@w+hc
    E=ref['X']-x
    Es=E[:n]
    Zs=ref['X'][:n]
    fit_residual=Zs@w-t
    assembled=b+Zs.T@(Es@w)+Es.T@fit_residual-Es.T@(Es@w)
    assert all(q.lo<=0<=q.hi for q in (assembled-signed).flat)
    J=ref["J"]
    alpha=r@absw
    beta=R.T@np.abs(fit_residual)
    gamma=R.T@alpha[:n]
    damp=[np.abs(inv@b),ref['L_abs']@alpha[:n]+abs_inv@beta,abs_inv@gamma]
    p_linear=ref['hat_abs']@alpha[:n]+np.abs(J)@beta
    for i in range(n,len(x)):
        p_linear[i,0]=p_linear[i,0]+alpha[i,0]
    p_quadratic=np.abs(J)@gamma
    projected=dict(parameters=poly_radii(w,damp),gram=coeffs['gram'],cross=coeffs['cross'])
    signed_upper={'parameters':ratio_upper(signed_w,w)}
    predictions={}
    for k in ['predictions','batch_predictions']:
        pred=arr(a[scope+'_'+k])
        metrics[k]=metric(pred,ref['P'])
        if n<264:metrics[k+'_held_only']=metric(pred[n:],ref['P'][n:])
        evaldef=np.abs(pred-x@w)
        P0=evaldef+np.abs(x)@Q0
        P1=r@absw+np.abs(x)@Q1+r@Q0
        P2=np.abs(x)@Q2+r@Q1
        P3=r@Q2
        P=[P0,P1,P2,P3]
        coeffs[k]=poly_radii(pred,P)
        bound=[np.abs(pred-x@w+ref['J']@b),p_linear,p_quadratic]
        projected[k]=poly_radii(pred,bound)
        if n<264:projected[k+'_held_only']=poly_radii(pred[n:],[v[n:] for v in bound])
        radius=evaldef+np.abs(x-ref['X'])@absw+np.abs(ref['X'])@signed_w
        signed_upper[k]=ratio_upper(radius,pred)
        if n<264:coeffs[k+'_held_only']=poly_radii(pred[n:],[p[n:] for p in P])
        predictions[k]=upper(mag(evaldef))
    combined=poly_max(*coeffs.values())
    for name,sequence in projected.items():
        assert Q(metrics[name]['scaled_maximum'][0])<=Q(sum(sequence),S)
    p_worst=poly_max(*projected.values())
    return dict(direct=metrics,maximum=combine(metrics),
        signed_residual_bound={k:upper(z) for k,z in signed_upper.items()},
        solve_residual=upper(mag(l)),reference_residual=upper(mag(signed)),
        rounded_gram_error=upper(mag(hg)),rounded_cross_error=upper(mag(hc)),prediction_roundoff=predictions,
        propagation_check=upper(norm_inf(abs_inv@(G0+G1+G2)).hi),
        worst_propagated=summarize_poly(combined),
        projected_worst=summarize_poly(p_worst),
        projected_by_field={k:summarize_poly(v) for k,v in projected.items()},
        propagated_by_field={k:summarize_poly(v) for k,v in coeffs.items()}),combined,p_worst
