"""Replace the perpetual boundary insurance proxy by the original fixed-maturity credit price shortfall."""
import argparse
import itertools
import json
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from scipy.special import ndtr
import numpy as np
from coarsened_fit import chart,pooled
from force_fit import arrays,stack
from full_price_force import attach,optimize,select,basis,module
from voltage_history import hist_obs
from two_mode import EM,STARTS,weighted_fit,scoring
from conditional_newton import diff

STATE={}


def family(original):
    class Debt:
        @staticmethod
        def financial(pricer,x):
            x=np.asarray(x);y=np.log1p(x);e,de,_,_=original.financial(pricer,x)
            def H(q):
                h=np.zeros(len(x));d=np.zeros(len(x))
                for b,A in pricer.terms(q):
                    z=(A-y)/pricer.width
                    pref=np.exp(-b*y);prob=ndtr(z);phi=np.exp(-.5*z*z)/np.sqrt(2*np.pi)
                    h+=pref*prob
                    d+=pref*(-b*prob-phi/pricer.width)/(1+x)
                return h,d
            F,Fx=H(0.);G,Gx=H(pricer.q)
            coef=pricer.c/pricer.q-pricer.p.recovery*pricer.boundary/pricer.p.maturity
            # This signed combination avoids subtracting two nearly equal bond prices far from default.
            return e,de,pricer.A*F+coef*G,pricer.A*Fx+coef*Gx
    return Debt


def armfit(key):
    g=STATE[key];q,_=weighted_fit(g,g['weights'],(0.,np.inf));s=[EM(g,g['design6'],q,init) for init in STARTS]
    return key,dict(best=int(np.argmin([f['penalized_nll'] for f in s])),starts=s)


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','records','data','output']:ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--frozen',type=Path);ap.add_argument('--power-scores',type=Path);a=ap.parse_args()
    pde=module('reference_financial_operators',a.pde_component);pr=pde.reference(a.pricing);deb=family(pde);tab=basis(deb,pr)
    if a.frozen:old=json.loads(a.frozen.read_text());arms=old['arms'];trial=old['faces'];fits=old['fits']
    else:
        receipt=json.loads((a.records/'waveform_manifest.json').read_text())
        rec=[r for r in receipt['records'] if r['selected'] and r['role']=='train'];assert len(rec)==12
        W=attach(stack([arrays(json.loads((a.records/(str(r['specimen'])+'.json')).read_text())['data']['1']) for r in rec]),tab)
        trial=[optimize(W,1,list(ff),False,tab) for n in range(1,4) for ff in itertools.combinations(range(3),n)]
        arms={label:select(trial,fac) for label,fac in [('full',{0,1,2}),('remove_E',{0,2}),('remove_L',{0,1})]}
    obs=json.loads(a.data.read_text());cap=max(max(max(r[0],r[5]) for r in v['rows']) for v in obs.values())
    data={}
    for k,m in arms.items():
        geom=chart(deb,pr,m,cap);data[k]={d:hist_obs(v['rows'],m,geom,True) for d,v in obs.items()}
        if not a.frozen:STATE[k]=pooled(data[k])
    if not a.frozen:
        with ProcessPoolExecutor(3,mp_context=mp.get_context('fork')) as pool:fits=dict(pool.map(armfit,arms))
    by={k:{d:scoring(fits[k]['starts'][fits[k]['best']],p) for d,p in dd.items()} for k,dd in data.items()}
    if a.power_scores:by['power']=json.loads(a.power_scores.read_text())['by_donor']['full_rich']
    macro={};delta={};full=by['full']
    for k,dd in by.items():
        macro[k]={s:float(np.mean([v[s] for v in dd.values()])) for s in ('unified','time','binary','alive_endpoint')}
        macro[k].update({s:sum(v[s] for v in dd.values()) for s in ('hits','predicted','windows')})
        delta[k]={s:diff([v[s] for v in full.values()],[dd[key][s] for key in full]) for s in ('unified','time','binary','alive_endpoint')}
    xx=np.array([0.,.01,.25,.5,1.,2.25]);_,_,loss,slope=deb.financial(pr,xx)
    direct=np.array([pr.credit_loss(np.log1p(x)) for x in xx])
    assert max(abs(loss-direct))<2e-12
    eps=1e-5
    _,_,plus,_=deb.financial(pr,xx[1:]+eps);_,_,minus,_=deb.financial(pr,xx[1:]-eps)
    out=dict(arms=arms,faces=trial,fits=fits,by_donor=by,summary=macro,full_minus=delta,
             curve=dict(x=xx.tolist(),credit_loss=loss.tolist(),right_derivative=slope.tolist(),
                        direct_price_max_error=float(abs(loss-direct).max()),derivative_check=float(abs((plus-minus)/(2*eps)-slope[1:]).max())))
    a.output.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
