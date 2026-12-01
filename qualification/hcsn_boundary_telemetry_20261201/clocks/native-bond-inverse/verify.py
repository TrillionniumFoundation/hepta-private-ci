"""Compare observable coupon and repayment risk to direct stopped-cashflow expectations."""
import importlib.util
import json
from dataclasses import replace
from pathlib import Path
from math import exp,log,sqrt,pi
import sys
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq
from native import A,B,C,P,Q,R,gradient,inverse,loss,price_parts

def contract_reference(path):
    spec=importlib.util.spec_from_file_location("he_xiong_anchor",path)
    mod=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=mod
    spec.loader.exec_module(mod)
    return mod

def stopped_cashflows(t,u,w):
    # Integrate the event density times the discounted contractual loss at that event.
    def integrand(s):
        density=u*exp(-((u+w*s)**2)/(2*s))/sqrt(2*pi*s**3)
        return density*((P-A)*exp(-Q*t)+(A-R)*exp(-Q*s))
    return quad(integrand,0,t,epsrel=1e-12,epsabs=1e-12,limit=120)[0]

def check(ref):
    base=ref.Parameters()
    def native_state(w,sigma):
        p=replace(base,volatility=sigma,dividend=base.rate-sigma*sigma/2-sigma*w)
        corners=[ref.RolloverCell(replace(p,tax=tax)).boundary for tax in (0.,1.)]
        tax=(B-corners[0])/(corners[1]-corners[0])
        return ref.RolloverCell(replace(p,tax=tax))
    errors=dict(inverse=0.,stopped_cashflows=0.,jacobian=0.,original_full_maturity_debt_price=0.,boundary=0.)
    dets=[]; cond=[]
    for w in np.linspace(.08,.20,13):
        orig=native_state(w,.23)
        errors['boundary']=max(errors['boundary'],abs(orig.boundary-B))
        for u in np.linspace(.3,2.,35):
            targets=[]
            for t in (.35,1.):
                F,G,safe,price=price_parts(t,u,w)
                targets.append(price)
                if t==1.:
                    errors['original_full_maturity_debt_price']=max(errors['original_full_maturity_debt_price'],
                        abs(safe-price-orig.bond(.23*u)))
                errors['stopped_cashflows']=max(errors['stopped_cashflows'],abs(price-stopped_cashflows(t,u,w)))
                h=1e-5
                fd=np.array([(loss(t,u+h,w)-loss(t,u-h,w))/(2*h),(loss(t,u,w+h)-loss(t,u,w-h))/(2*h)])
                errors['jacobian']=max(errors['jacobian'],np.max(abs(fd-gradient(t,u,w))))
            J=np.stack([gradient(t,u,w) for t in (.35,1.)])
            dets.append(np.linalg.det(J));cond.append(np.linalg.cond(J))
            actual=inverse(.35,targets[0],1.,targets[1])
            errors['inverse']=max(errors['inverse'],np.max(abs(actual-[u,w])))
    assert max(errors.values())<2e-8 and min(dets)>0
    clocks={}
    for t in [.35,.8,.99,.999,1.]:
        J=np.stack([gradient(s,.75,.14) for s in (t,1.)])
        clocks[str(t)]=dict(determinant=float(np.linalg.det(J)),cond=float(np.linalg.cond(J)) if t<1 else None)
    u1,w1=.45368295075,-3.
    y1,y2=loss(.35,u1,w1),loss(1.,u1,w1)
    def implied(w):
        return brentq(lambda u:loss(.35,u,w)-y1,.1,1.)
    w2=brentq(lambda w:loss(1.,implied(w),w)-y2,-2.445,-2.444)
    u2=implied(w2)
    collisions=[]
    for u,w in [(u1,w1),(u2,w2)]:
        orig=native_state(w,.1)
        collisions.append(dict(unit_distance=u,unit_drift=w,volatility=.1,dividend=orig.params.dividend,tax=orig.params.tax,
            asset=orig.boundary*exp(.1*u),endogenous_boundary=orig.boundary,
            native_loss=[loss(t,u,w) for t in (.35,1.)],cash_integral=[stopped_cashflows(t,u,w) for t in (.35,1.)]))
    # Recover an affine pair of hidden coordinates from the two observable coupon debts.
    rng=np.random.default_rng(5701263)
    fit=np.column_stack([np.ones(64),rng.uniform(-1,1,(64,4))])
    test=np.column_stack([np.ones(128),rng.uniform(-1,1,(128,4))])
    W=np.array([[1.05,.14],[.18,.015],[-.14,.010],[.11,-.014],[.08,.008]])
    report=[]
    for bp in [0.,.1,1.]:
        labels=[np.array([loss(t,u,w) for t in (.35,1.)])+rng.uniform(-1,1,2)*(P*bp/1e4) for u,w in fit@W]
        recovered=np.array([inverse(.35,l[0],1.,l[1]) for l in labels])
        weights=np.linalg.lstsq(fit,recovered,rcond=None)[0]
        a,b=test@W,test@weights
        report.append(dict(quote_perturbation_bp_of_face=bp,weight_max_abs=float(np.max(abs(weights-W))),
            held_coordinates_rmse=np.sqrt(np.mean((a-b)**2,axis=0)).tolist(),
            held_third_maturity_loss_mae=float(np.mean([abs(loss(.67,*z)-loss(.67,*y)) for z,y in zip(a,b)]))))
    return dict(grid=455,errors=errors,grid_determinant_range=[min(dets),max(dets)],grid_condition_range=[min(cond),max(cond)],
        nearly_same_remaining_maturity=clocks,negative_drift_collision=collisions,observable_debt_hidden_write=report)

if __name__=='__main__':
    module=contract_reference(Path(sys.argv[1]))
    print(json.dumps(check(module),indent=2,allow_nan=False))
