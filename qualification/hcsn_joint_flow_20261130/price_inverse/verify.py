"""Check original price symmetries, inverse derivatives, likelihood gradients and gauge ranks."""
import argparse
from dataclasses import replace
import json
import math
from pathlib import Path

import numpy as np

from kernel import cdf,density,interpolate,rates,X,WIDTHS
from native import load
from fit import categories

HERE=Path(__file__).resolve().parent
NAMES=("r","payout","sigma","maturity","premium","coupon","principal")
XS=np.array([.02,.07,.23,.43,.80])


def general_tranche(p,x,t):
    law=p.p
    if np.any(x<=0) or t<=0:raise ValueError("positive margins and maturity required")
    mu,var=p.mu,p.var
    speed=math.sqrt(mu*mu+2*p.q*var)
    F=cdf(mu/var,var*t,x,1)[0]
    G=np.exp((speed-mu)*x/var)*cdf(speed/var,var*t,x,1)[0]
    return p.c/p.q+math.exp(-p.q*t)*(p.par-p.c/p.q)*(1-F)+(law.recovery*p.boundary/law.maturity-p.c/p.q)*G


def aggregate_debt(p,x):
    nodes,weights=np.polynomial.legendre.leggauss(48)
    return sum(w*general_tranche(p,x,(t+1)*p.p.maturity/2) for t,w in zip(nodes,weights))*p.p.maturity/2


def prices(p,put,x):
    return {"wall":np.array([p.boundary]),"equity":np.array(list(map(p.equity,x))),
            "tranche":np.array(list(map(p.bond,x))),"loss":np.array(list(map(p.credit_loss,x))),
            "put":put.common_wall_put(x,p.boundary,p.gamma),
            "strike":np.array([put.strike_for_boundary(p.boundary,p.gamma)]),
            "any_hit":np.array([p.hit(z) for z in x]),
            "discounted_hit":np.array([p.hit(z,p.q) for z in x])}


def fd(fn,theta,h=2e-5):
    unit=np.eye(len(theta))
    return np.column_stack([(fn(theta+h*d)-fn(theta-h*d))/(2*h) for d in unit])


def verify(root,out):
    pricing,put=load(root)
    law=pricing.Contract()
    p=pricing.Prices(law)
    a,v=p.mu/p.var,p.var*law.maturity
    ref=prices(p,put,XS)
    debt=aggregate_debt(p,XS)
    checks={}
    def save(key,value):
        checks[key]=max(checks.get(key,0.),float(value))
    for b in (.125,1,8):
        for c in (.25,1,4):
            lc=replace(law,r=c*law.r,payout=c*law.payout,sigma=law.sigma*math.sqrt(c),
                       maturity=law.maturity/c,premium=c*law.premium,coupon=b*c*law.coupon,principal=b*law.principal)
            q=pricing.Prices(lc)
            obs=prices(q,put,XS)
            for key,y in ref.items():
                factor=b*c if key in ("tranche","loss") else 1 if key.endswith("hit") else b
                save("native_"+key,np.max(np.abs(obs[key]/factor-y)/(1+np.abs(y))))
            for f in (.03,.2,.6,1):
                y=general_tranche(p,XS,f*law.maturity)
                z=general_tranche(q,XS,f*lc.maturity)/(b*c)
                save("fractional_maturity_tranche",np.max(abs(y-z)/(1+abs(y))))
            save("debt_integral",np.max(abs(aggregate_debt(q,XS)/b-debt)/(1+abs(debt))))
    # Exercise non-binary scale changes as a genuinely rounded arithmetic check.
    for b,c in ((.41,1.73),(1.83,.61)):
        scaled=replace(law,r=c*law.r,payout=c*law.payout,sigma=law.sigma*math.sqrt(c),
                       maturity=law.maturity/c,premium=c*law.premium,coupon=b*c*law.coupon,principal=b*law.principal)
        q=pricing.Prices(scaled)
        obs=prices(q,put,XS)
        for key,y in ref.items():
            factor=b*c if key in ("tranche","loss") else 1 if key.endswith("hit") else b
            save("supplementary_nonbinary_group",np.max(abs(obs[key]/factor-y)/(1+abs(y))))
        save("supplementary_nonbinary_aggregate",np.max(abs(aggregate_debt(q,XS)/b-debt)/(1+abs(debt))))
    assert max(checks.values())<3e-10
    true_tranche_err=float(np.max(abs(general_tranche(p,XS,law.maturity)-ref["tranche"])))
    assert true_tranche_err<1e-11
    l0=np.log([getattr(law,name) for name in NAMES])
    def quote_vector(t,normalized):
        l=replace(law,**dict(zip(NAMES,np.exp(t))));q=pricing.Prices(l)
        vals=prices(q,put,XS)
        if normalized:
            for k in ("wall","equity","put","strike"):vals[k]/=l.principal
            for k in ("tranche","loss"):vals[k]*=l.maturity/l.principal
        # Dimensionless normalized values or original positive quote units.
        return np.concatenate([vals[k] for k in vals])
    J=fd(lambda t:quote_vector(t,True),l0)
    gB=np.array([0,0,0,0,0,1,1.]);gC=np.array([1,1,.5,-1,1,1,0.])
    sing=np.linalg.svd(J,compute_uv=False)
    native_raw=quote_vector(l0,False)
    Bweights=np.r_[np.ones(1+5+5+5+5+1),np.zeros(10)]
    Cweights=np.r_[np.zeros(1+5),np.ones(5+5),np.zeros(5+1+10)]
    rawJ=fd(lambda t:quote_vector(t,False),l0)
    EulerErrors=[np.max(abs(rawJ@d-native_raw*exponent)/(1+abs(native_raw)))
                 for d,exponent in ((gB,Bweights),(gC,Cweights))]
    assert max(EulerErrors)<5e-7 and sing[-2]<1e-7<sing[-3]
    estimates=[]
    conds={}
    def inv(y,x,qx):
        fit=interpolate(x,np.exp(y[:3])*x)
        g=(y[3]-y[4])/(qx[1]-qx[0])
        return np.array([fit["a"],fit["v"],g,*rates(fit["a"],fit["v"],g)])
    for label,x,qx in (("spread",X,[.10,.50]),("tight",np.array([.22,.23,.24]),[.10,.12])):
        Q=put.common_wall_put(np.array(qx),p.boundary,p.gamma)
        y=np.r_[np.log(density(a,v,x)/x),np.log(Q)]
        W=np.linalg.inv(np.vander(x,3,increasing=True))
        U=np.zeros((3,5));U[0,:3]=-W[1];U[1,:3]=2*v*v*W[2]
        U[2,3:]=np.array([1.,-1.])/(qx[1]-qx[0])
        rt,dt=rates(a,v,p.gamma)
        V=np.vstack((np.eye(3),[-v*p.gamma,rt/v,v*(p.gamma-a)],
                     [-v*(p.gamma+1),dt/v,v*(p.gamma-a)]))
        analytic=V@U
        numerical=fd(lambda z:inv(z,x,qx),y,h=2e-8)
        err=float(np.max(np.abs(numerical-analytic)/(1+abs(analytic))))
        recovered=inv(y,x,qx)
        exacterr=float(np.max(abs(recovered-[a,v,p.gamma,law.r*law.maturity,law.payout*law.maturity])))
        conds[label]={"vandermonde_condition":float(np.linalg.cond(np.vander(x,3,increasing=True))),
                      "log_data_to_a_row_l2":float(np.linalg.norm(analytic[0])),
                      "log_data_to_v_row_l2":float(np.linalg.norm(analytic[1])),
                      "log_quotes_to_gamma_row_l2":float(np.linalg.norm(analytic[2])),
                      "jacobian_relative_scaled_error":err,"inverse_recovery_max_abs":exacterr}
        assert err<2e-5 and exacterr<5e-10
    for a0 in (-1.2,0.,a):
        for s in (.3,1,2):
            F,dF=cdf(a0,v,X,s)
            Jcdf=fd(lambda u:cdf(u[0],np.exp(u[1]),X,s)[0],np.array([a0,np.log(v)]),h=1e-5)
            save("cdf_derivative_absolute",np.max(abs(dF-Jcdf)))
    p2=pricing.Prices(replace(law,r=law.r+.025,payout=law.payout+.025))
    gauge={"first_passage_cdf_max_difference":max(abs(p.hit(x)-p2.hit(x)) for x in XS),
           "r_pair":[law.r,p2.p.r],"delta_pair":[law.payout,p2.p.payout],"gamma_pair":[p.gamma,p2.gamma],
           "wall_pair":[p.boundary,p2.boundary]}
    assert gauge["first_passage_cdf_max_difference"]<1e-14 and abs(p.gamma-p2.gamma)>.1
    numeric_density=(cdf(a,v,X,1+1e-5)[0]-cdf(a,v,X,1-1e-5)[0])/2e-5
    assert max(abs(numeric_density-density(a,v,X)))<1e-9
    limit=[]
    fisher=[]
    for width in WIDTHS:
        prob,der=categories(a,v,X,width,True)
        z=interpolate(X,prob[:,1]/width)
        z.update(width=width,prob_center=prob[:,1].tolist())
        limit.append(z)
        for three in (False,True):
            prob,der=categories(a,v,X,width,three)
            info=np.einsum("ikd,ikf,ik->df",der,der,1/prob)
            fisher.append({"width":width,"three_categories":three,
                 "information_per_one_path_per_margin":info.tolist(),
                 "condition":float(np.linalg.cond(info)),"standard_errors_at_n4096":np.sqrt(np.diag(np.linalg.inv(info)/4096)).tolist()})
    result={"true":{"a":a,"v":v,"gamma":p.gamma,"rT":law.r*law.maturity,"deltaT":law.payout*law.maturity,
                    "wall":p.boundary},"native_group_and_cdf_checks":checks,
            "arbitrary_tranche_oracle_vs_native_at_m_max_abs":true_tranche_err,
            "normalized_quote_singular_values":sing.tolist(),
            "normalized_jacobian_gauge_residuals":[float(np.max(abs(J@d))) for d in (gB,gC)],
            "raw_Euler_relative_residuals":EulerErrors,
            "inverse_sensitivity":conds,"event_only_exact_counterexample":gauge,"population_bin_interpolation":limit,
            "fisher":fisher,"three_exact_density_intercept_error":interpolate(X,density(a,v,X))["log_intercept_mismatch"],
            "hitting_density_vs_cdf_derivative":float(np.max(abs(numeric_density-density(a,v,X)))),
            "native_cdf_vs_dimensionless_formula_max_abs":float(np.max(abs(cdf(a,v,X,1)[0]-[p.hit(x) for x in X])))}
    out.write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("native",type=Path)
    parser.add_argument("--out",type=Path,default=HERE/"validation.json")
    args=parser.parse_args();verify(args.native,args.out)
