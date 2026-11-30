"""Three-fold donor-held-out likelihood on measured current plateaus and native spike times."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import minimize
from scipy.special import ndtr
from scipy.stats import kstest
from numpy.polynomial.legendre import leggauss
from event_likelihood import log_survival

HERE=Path(__file__).resolve().parent
REFRACTORY=.001
ARMS=("homogeneous_renewal","current_renewal","HX_initial_wall","weibull_current")
BOUNDS=dict(homogeneous_renewal=((-100.,80.),(-1.,3.7)),
            current_renewal=((-100.,80.),(-80.,50.),(-1.,3.7)),
            HX_initial_wall=((-100.,80.),(-80.,50.),(-1.,3.7)),
            weibull_current=((-4.,6.),(-5.,5.),(-2.,2.)))


def barrier(current):
    # Exact smooth-pasting moment from the Table I He–Xiong contract, one-year maturity.
    # Current is measured in units of 100 pA; liquidity intensity equals 1+current.
    sigma,r,payout,alpha,c,p,tax=.23,.08,.02,.6,6.39,61.68,.27
    q=r+.01*(1+current)
    mu=r-payout-sigma**2/2
    root=lambda rate: np.sqrt(mu**2+2*rate*sigma**2)
    eta=(root(r)-mu)/sigma**2
    def moment(t,b):
        # integral from zero of exp(t z) Phi((b-z)/sigma)
        if abs(t)<1e-9:
            return b*ndtr(b/sigma)+sigma*np.exp(-.5*(b/sigma)**2)/np.sqrt(2*np.pi)
        return (np.exp(t*b+(t*sigma)**2/2)*ndtr(b/sigma+t*sigma)-ndtr(b/sigma))/t
    def passage(h):
        return (moment(-eta+(-mu+h)/sigma**2,-h)
                +moment(-eta+(-mu-h)/sigma**2,h))
    F,G=passage(mu),passage(root(q))
    D=np.exp(-q)*(p-c/q)
    return (((1-tax)*c+p-c/q-D)/eta+D*F+c/q*G)/(payout/(eta-1)+alpha*G)


class Panel:
    def __init__(self,rows,k):
        self.donors=np.array([r["donor"] for r in rows])
        self.amplitude=np.array([r["current_pA"]/100 for r in rows])
        self.initial_ratio=1-np.log([barrier(a)/barrier(0.) for a in self.amplitude])
        assert self.initial_ratio.min()>0
        self.horizon=np.array([r['horizon'] for r in rows])
        self.first_interval=[]
        self.size=len(rows)
        self.counts=np.array([len(r['spikes']) for r in rows])
        u,w=leggauss(k)
        self.zeros=np.flatnonzero(self.counts==0)
        self.active=np.flatnonzero(self.counts>0)
        self.logw={}
        self.starts={}
        self.intervals={}
        self.tails={}
        self.k=k
        for j in range(self.counts.max()):
            ids=np.flatnonzero(self.counts>j)
            nodes=[]
            weights=[]
            for i in ids:
                r=rows[i]
                center=r['spikes'][j]
                half=.5/r["sample_rate"]
                left,right=max(0.,center-half),min(r["horizon"],center+half)
                nodes.append((left+right)/2+u*(right-left)/2)
                weights.append(np.log(w*(right-left)/2))
            self.logw[j]=np.stack(weights)
            self.starts[j]=(ids,np.stack(nodes))
            if j:
                previous_ids,previous=self.starts[j-1]
                sub=np.searchsorted(previous_ids,ids)
                self.intervals[j]=self.starts[j][1][:,None,:]-previous[sub,:,None]-REFRACTORY
                assert self.intervals[j].min()>0
            finished=np.flatnonzero(self.counts[ids]==j+1)
            tail=self.horizon[ids[finished],None]-self.starts[j][1][finished]-REFRACTORY
            self.tails[j]=(finished,tail)
        for r in rows:
            t=r['spikes'][0] if r['spikes'] else r['horizon']
            half=.5/r["sample_rate"] if r['spikes'] else 0.
            self.first_interval.append([max(0,t-half),min(r["horizon"],t+half)])

    def evaluate(self,arm,b,pit=False):
        weibull=arm=="weibull_current"
        if weibull:
            rate=np.exp(b[0]+b[1]*self.amplitude)
            power=np.exp(b[2])
        else:
            mu=b[0]+(0. if arm=="homogeneous_renewal" else b[1])*self.amplitude
            sig=np.exp(b[-1])
        first=self.initial_ratio if arm=="HX_initial_wall" else np.ones(self.size)
        def emit(ids,dt,is_first,hit):
            shape=(len(ids),)+(1,)*(dt.ndim-1)
            if weibull:
                l=rate[ids].reshape(shape)
                z=(l*np.maximum(dt,0))**power
                if hit:
                    return np.log(power*l)+(power-1)*np.log(l*dt)-z
                return -z
            m=mu[ids].reshape(shape)
            y=first[ids].reshape(shape) if is_first else 1.
            if hit:
                return (np.log(y/sig)-.5*np.log(2*np.pi)-1.5*np.log(dt)
                        - .5*(y+m*dt)**2/(sig*sig*dt))
            positive=dt>0.
            # Zero elapsed active time gives survival exactly one.
            safe=np.where(positive,dt,1.)
            return np.where(positive,log_survival(y,safe,m,sig)[0],0.)
        if pit:
            limits=np.asarray(self.first_interval)
            ids=np.arange(self.size)
            low=-np.expm1(emit(ids,limits[:,0],True,False))
            high=np.where(self.counts>0,-np.expm1(emit(ids,limits[:,1],True,False)),1.)
            return low,high
        logs=np.zeros(self.size)
        ids=self.zeros
        logs[ids]=emit(ids,self.horizon[ids],True,False)
        for j in range(len(self.starts)):
            ids,pts=self.starts[j]
            if j==0:
                state=emit(ids,pts,True,True)
            else:
                state=np.logaddexp.reduce(previous[np.searchsorted(previous_ids,ids),:,None]
                                          +emit(ids,self.intervals[j],False,True),axis=1)
            state+=self.logw[j]
            done,tail=self.tails[j]
            if len(done):
                logs[ids[done]]=np.logaddexp.reduce(state[done]+emit(ids[done],tail,False,False),axis=1)
            previous_ids,previous=ids,state
        return logs


def main():
    rows=json.loads((HERE/"allen_panel.json").read_text())["rows"]
    rows.sort(key=lambda r:(r["donor"],r["sweep"]))
    donors=sorted({r["donor"] for r in rows},key=lambda d:hashlib.sha256(f"HCSN-eventlaw-v1/{d}".encode()).digest())
    folds={d:i%3 for i,d in enumerate(donors)}
    fitted=[]
    records=[]
    equal_donor=lambda values,ids:float(np.mean([np.mean(values[ids==d]) for d in np.unique(ids)]))
    starts={"homogeneous_renewal":[(-8.,1.2),(-3.,.4)],
            "current_renewal":[(3.,-7.,1.2),(0.,-4.,.6)],
            "HX_initial_wall":[(3.,-7.,1.2),(0.,-4.,.6)],
            "weibull_current":[(1.,.5,0.),(.1,1.,.4)]}
    for f in range(3):
        train=[r for r in rows if folds[r["donor"]]!=f]
        test=[r for r in rows if folds[r["donor"]]==f]
        learn=Panel(train,3)
        held=Panel(test,3)
        dense=Panel(test,7)
        for arm in ARMS:
            def objective(b):
                return -equal_donor(learn.evaluate(arm,b), learn.donors)
            candidates=[minimize(objective,s,method="L-BFGS-B",bounds=BOUNDS[arm],
                          options={"maxiter":150,"ftol":1e-13,"gtol":2e-6}) for s in starts[arm]]
            chosen=min(candidates,key=lambda z:z.fun)
            assert np.isfinite(chosen.fun)
            b=chosen.x
            vals=held.evaluate(arm,b)
            refined=dense.evaluate(arm,b)
            pitlo,pithi=held.evaluate(arm,b,pit=True)
            fitted.append(dict(fold=f,arm=arm,parameters=b.tolist(),train_mean_nll=chosen.fun,
                               scipy_message=str(chosen.message),success=bool(chosen.success),
                               mesh_3_to_7=float(np.max(abs(vals-refined)))))
            for i,r in enumerate(test):
                records.append(dict(fold=f,arm=arm,donor=r['donor'],sweep=r['sweep'],
                                    events=len(r['spikes']),logmass=float(refined[i]),
                                    first_pit_bounds=[float(pitlo[i]),float(pithi[i])]))
    rng=np.random.default_rng(32901)
    uniforms={(r['donor'],r['sweep']):rng.random() for r in rows}
    summary={}
    donors_sorted=sorted(donors)
    for arm in ARMS:
        res=[r for r in records if r['arm']==arm]
        means=[np.mean([-r['logmass'] for r in res if r['donor']==d]) for d in donors_sorted]
        pits=[]
        for r in res:
            low,high=r['first_pit_bounds']
            pits.append(low+(high-low)*uniforms[(r['donor'],r['sweep'])])
        summary[arm]=dict(donor_mean_nll=float(np.mean(means)),per_donor_nll=dict(zip(donors_sorted,means)),
                          first_event_PIT_KS_D=float(kstest(pits,"uniform").statistic))
    out=dict(data="Allen public human NWB Long Square, 0.5 seconds after detected onset",
             participants=len(donors),sweeps=len(rows),events=sum(len(r["spikes"]) for r in rows),
             censored_first=sum(not r["spikes"] for r in rows),folds=folds,
             protocol_sha256=hashlib.sha256((HERE/"ALLEN_PROTOCOL.md").read_bytes()).hexdigest(),
             panel_sha256=hashlib.sha256((HERE/"allen_panel.json").read_bytes()).hexdigest(),
             likelihood="Joint mass of ordered sample cells and no further event by horizon",
             summary=summary,fits=fitted,observations=records)
    (HERE/"allen_results.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    print(json.dumps({a:[s["donor_mean_nll"],s["first_event_PIT_KS_D"]] for a,s in summary.items()}))
    print("quadrature refinement", max(r['mesh_3_to_7'] for r in fitted), "optimizer convergence", all(r['success'] for r in fitted))


if __name__=="__main__":
    main()
