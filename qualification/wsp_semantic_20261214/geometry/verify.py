"""Outward-rounded exclusion and witness for a cached GELU score extension.

Requires numpy, scipy and python-flint 0.9.0.  NumPy finds a witness only;
every proof inequality is re-evaluated with Arb balls over exact binary inputs.
This bounds an explicitly specified real function, not all machine-code paths
of the live F32 model.  All labels are used retrospectively.
"""
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
import numpy as np
from scipy.special import erf
import flint
from flint import arb,ctx

ctx.prec=160


def exact(x):
    if isinstance(x,(int,np.integer)):return arb(int(x))
    if isinstance(x,str):return arb(x)
    n,d=float(x).as_integer_ratio()
    return arb(n)/arb(d)


def array(a):return [exact(x)for x in np.asarray(a).ravel()]


def dot(a,b):return sum((x*y for x,y in zip(a,b,strict=True)),arb(0))


def norm(a):return dot(a,a).sqrt()


def gelu(x):return x*(1+(x/arb(2).sqrt()).erf())/2


def deriv(x):return (1+(x/arb(2).sqrt()).erf())/2+x*(-x*x/2).exp()/(2*arb.pi()).sqrt()


def show(x):return str(x)


def main(folder, fixed_basis=False):
    start=time.monotonic()
    meta=json.loads((folder/'inputs.json').read_bytes())
    source=(folder/'inputs.npz').read_bytes()
    assert hashlib.sha256(source).hexdigest()==meta['export_sha256']
    with np.load(folder/'inputs.npz',allow_pickle=False)as d:
        x,s,h,z=[d[k].astype('float64')for k in ('x','s','h','z')]
        w=d['w'][:4];y=d['y'].astype(int);ix=d['ix']
    # An exact-real orthonormal basis represents the fixed source LoRA B
    # column space. Float coordinates are used only to search for a witness.
    # Arb reevaluates Q, all gradients and all inequalities independently.
    basis_record=None
    if fixed_basis:
        basis_record=json.loads((folder/'basis.json').read_bytes())
        assert basis_record['adapter_sha256']==meta['adapter_sha256']
        assert basis_record['tensor']=='model.scorer.1.B'
        b=np.asarray(basis_record['rows'],dtype='float64')
        assert b.shape==(4,2)
        b0=array(b[:,0]);b1=array(b[:,1])
        n0=norm(b0);assert n0>0
        q0=[a/n0 for a in b0]
        r=[v-dot(q0,b1)*u for u,v in zip(q0,b1,strict=True)]
        nr=norm(r);assert nr>0
        q1=[a/nr for a in r]
        Q=[[q0[k],q1[k]]for k in range(4)]
    else:
        Q=[[arb(int(i==j))for j in range(4)]for i in range(4)]
    qdim=len(Q[0]);qn=np.array([[float(a)for a in row]for row in Q])
    top=z.argmax(1);bad=np.flatnonzero(top!=y)
    assert len(bad)==409
    # Calculus reduces extrema to these finite points.  Their enclosures
    # strictly verify all constants used below.
    lip=exact('1.129');span=exact('1.258');curv=exact('0.8')
    gp=deriv(arb(2).sqrt())
    assert gp<lip and 2*gp-1<span
    assert 2/(2*arb.pi()).sqrt()<curv
    assert 2*(-arb(2)).exp()/(2*arb.pi()).sqrt()<curv
    # Independently locate one pair, using ordinary arithmetic only as a search.
    delta=h[np.arange(len(y)),y]-h[np.arange(len(y)),top]
    gaps=z[np.arange(len(y)),top]-z[np.arange(len(y)),y]
    j=int(bad[np.argmin(gaps[bad]/np.linalg.norm(delta[bad],axis=1))])
    R=exact('0.08805');parts=1024
    angles=[arb.pi()*k/(2*parts)for k in range(parts+1)]
    us=[R*a.sin()for a in angles[1:]]
    vs=[R*a.cos()for a in angles[:-1]]
    aw=array(w);wn=norm(aw)
    minimum=None;excluded=0;common_slack=exact('0.00063657')
    for row in bad:
        if row==j:continue
        iy,ib=int(y[row]),int(top[row])
        xy,xb=array(x[row,iy]),array(x[row,ib])
        sy,sb=array(s[row,iy]),array(s[row,ib])
        ds=[a-b for a,b in zip(sy,sb,strict=True)]
        d=array(delta[row])
        # The F64 subtraction is exact for the cached binary32 h values.
        assert all(exact(h[row,iy,k])-exact(h[row,ib,k])==d[k]for k in range(768))
        nx,nb=norm(xy),norm(xb)
        xsmall=nx if float(nx)<float(nb)else nb
        dx=norm([a-b for a,b in zip(xy,xb,strict=True)])
        dsmax=max((abs(a)for a in ds),key=float)
        assert all(dsmax>=abs(a)for a in ds)
        dslen=norm(ds);head,tail=norm(d[:4]),norm(d[4:])
        gap=exact(z[row,ib])-exact(z[row,iy])
        for u,v in zip(us,vs,strict=True):
            a,b=curv*dsmax*xsmall*u,span*dslen
            # Either independently valid bound may be chosen; float only
            # chooses which one to evaluate, never decides proof success.
            e=lip*dx*u+(a if float(a)<float(b)else b)
            bound=v*(tail*tail+(head+e)**2).sqrt()+wn*e
            slack=gap-bound
            assert slack>0,(int(row),show(slack))
            assert slack>common_slack
            if minimum is None or float(slack)<float(minimum):minimum=slack
        excluded+=1
    assert excluded==408
    X=x[j,[y[j],top[j]]];S=s[j,[y[j],top[j]]];D=delta[j];gap=gaps[j]
    assert all(exact(D[k])==exact(h[j,y[j],k])-exact(h[j,top[j],k])for k in range(768))
    assert exact(gap)==exact(z[j,top[j]])-exact(z[j,y[j]])

    def searchfun(u):
        L,v=u[:-1],u[-1]
        shift=S+X@(qn@L).T
        g=lambda a:.5*a*(1+erf(a/math.sqrt(2)))
        dp=lambda a:.5*(1+erf(a/math.sqrt(2)))+a*np.exp(-a*a/2)/math.sqrt(2*math.pi)
        inc=(g(shift)-g(S))[0]-(g(shift)-g(S))[1]
        val=float(v@D+(w+v[:4])@inc-gap)
        dv=D.copy();dv[:4]+=inc
        dl=(np.array([1.,-1.])[:,None]*dp(shift)*(w+v[:4])).T@X
        return val,np.vstack([qn.T@dl,dv])

    def candidate(radius):
        u=np.zeros((qdim+1,768))
        for _ in range(100):
            _,g=searchfun(u);u=radius*g/np.linalg.norm(g)
        u*=1-1.e-13
        _,g=searchfun(u)
        return u,float(np.linalg.norm(g)/radius)

    def verify_at(radius):
        rr=exact(radius);u,mult=candidate(float(rr));lm=exact(mult)
        au=[array(r)for r in u];v=au[-1]
        norm2=sum((dot(r,r)for r in au),arb(0))
        assert norm2<=rr*rr
        AX=[array(r)for r in X];AS=[array(r)for r in S];AD=array(D)
        effective=[[sum((Q[q][r]*au[r][d]for r in range(qdim)),arb(0))for d in range(768)]for q in range(4)]
        shifts=[[AS[k][q]+dot(AX[k],effective[q])for q in range(4)]for k in range(2)]
        inc=[gelu(shifts[0][q])-gelu(AS[0][q])-gelu(shifts[1][q])+gelu(AS[1][q])for q in range(4)]
        value=dot(v,AD)+dot([aw[q]+v[q]for q in range(4)],inc)-exact(gap)
        grad=[]
        for q in range(4):
            a,b=[deriv(shifts[k][q])*(aw[q]+v[q])for k in range(2)]
            grad.append([a*AX[0][d]-b*AX[1][d]for d in range(768)])
        grad=[[sum((Q[q][r]*grad[q][d]for q in range(4)),arb(0))for d in range(768)]for r in range(qdim)]
        grad.append([AD[d]+(inc[d]if d<4 else arb(0))for d in range(768)])
        wmax=max((abs(q)for q in aw),key=float)
        assert all(wmax>=abs(q)for q in aw)
        aa=curv*(wmax+rr)*(dot(AX[0],AX[0])+dot(AX[1],AX[1]))
        cc=lip*(norm(AX[0])+norm(AX[1]))
        H=(aa+(aa*aa+4*cc*cc).sqrt())/2
        assert lm>H
        residual2=sum(((grad[k][d]-lm*au[k][d])**2 for k in range(qdim+1)for d in range(768)),arb(0))
        upper=value+lm*(rr*rr-norm2)/2+residual2/(2*(lm-H))
        # Independent true-class margin against every competitor at this point.
        scores=[]
        for k in range(7):
            ax,ash,ah=array(x[j,k]),array(s[j,k]),array(h[j,k])
            shifts=[ash[q]+dot(ax,effective[q])for q in range(4)]
            changes=[gelu(shifts[q])-gelu(ash[q])for q in range(4)]
            scores.append(exact(z[j,k])+dot(ah,v)+dot([aw[q]+v[q]for q in range(4)],changes))
        margins=[scores[y[j]]-score for k,score in enumerate(scores)if k!=y[j]]
        path=folder/(('fixed_'if fixed_basis else '')+'witness_'+radius.replace('.','_')+'.npz')
        with path.open('wb')as f:np.savez(f,u=u)
        return dict(radius=radius,value=show(value),upper=show(upper),norm2=show(norm2),
            hessian_bound=show(H),multiplier=show(lm),residual2=show(residual2),
            all_margins=[show(m)for m in margins],
            negative_upper=bool(upper<0),all_margins_positive=all(m>0 for m in margins),
            witness_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    low=verify_at('0.0880403095'if fixed_basis else '0.088040222')
    high=verify_at('0.0880403125'if fixed_basis else '0.088040225')
    assert low['negative_upper'] and high['all_margins_positive']
    result=dict(schema='hepta.wsp.arb-real-reachability.v1',precision_bits=ctx.prec,
        python_flint=flint.__version__,inputs=meta,relaxation=('fixed source B column space plus output row'if fixed_basis else 'arbitrary four-row first-layer update plus output row'),
        errors=409,excluded_other_pairs=excluded,angular_parts=parts,
        other_pair_radius='0.08805',minimum_other_pair_slack=show(minimum),
        verified_common_slack_lower='0.00063657',selected_binary_subtractions_exact=True,
        selected_row=j,selected_slot=int(ix[j]),lower=low,upper=high,
        derivative_max=show(gp),scope='cached residual real extension, not F32 machine execution',
        selection='retrospective reachability, not a trading candidate',seconds=time.monotonic()-start)
    if fixed_basis:
        result['basis_sha256']=hashlib.sha256((folder/'basis.json').read_bytes()).hexdigest()
        result['basis_rule']='exact-real Gram-Schmidt; Frobenius isometry; nonzero pivots verified with Arb'
    (folder/('verification_fixed.json'if fixed_basis else 'verification.json')).write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)


if __name__=='__main__':main(Path(sys.argv[1]),'--fixed-basis'in sys.argv[2:])
