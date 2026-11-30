"""Independent scalar file checks, Hessian refits, and two exactly soluble reset controls."""
import argparse
import io
import itertools
import json
import zipfile
from pathlib import Path

import numpy as np
from scipy.linalg import solve
from scipy.special import expit

import history


def scalar_audit(archive,data):
    """Boolean event raster and explicit scalar sums without the production recursion."""
    largest=0.
    rows=0
    fixtures=0
    with zipfile.ZipFile(archive) as z:
        for stim in history.STIMULI:
            vs,ss,rasters=[],[],[]
            for rep in range(4):
                name=f"ChallengeA/training/{stim}-{rep}"
                v=np.loadtxt(io.BytesIO(z.read(name+".voltage")))
                s=np.loadtxt(io.BytesIO(z.read(name+".spiketimes")), ndmin=2)[:,0].astype(int)
                mask=np.zeros(len(v), dtype=bool)
                mask[s]=True
                vs.append(v); ss.append(s); rasters.append(mask)
            k=0
            for a,b in itertools.combinations(range(4),2):
                other=[r for r in range(4) if r not in [a,b]]
                for t in range(2500,len(vs[0])-9,10):
                    if rasters[a][t:t+10].any() == rasters[b][t:t+10].any():
                        continue
                    index=[np.searchsorted(s,t) for s in ss]
                    if min(index)<2:
                        continue
                    age=[t-s[i-1] for s,i in zip(ss,index)]
                    if min(age[a],age[b])<20 or max(age[a],age[b])>1250 or abs(age[a]-age[b])>10:
                        continue
                    assert data[stim]["y"][k] == rasters[a][t:t+10].any()
                    assert data[stim]["lags"][k] == abs(age[a]-age[b])
                    if k%41==0:
                        def trial(r):
                            s=ss[r][:index[r]]
                            i=vs[r][:,1]
                            v=vs[r][:,2]
                            vals=[float(r==j) for j in range(3)]
                            vals += [np.exp(-age[r]*.2/tau) for tau in [2,5,20,100]]
                            vals += [np.log(age[r]*.2),np.mean(i[t:t+10])]
                            for tau in [1,5,20,100]:
                                w=np.exp(-.2/tau)
                                vals.append((1-w)*np.sum(i[:t][::-1]*np.power(w,np.arange(t))))
                            hist=[np.log(min((s[-1]-s[-2])*.2,250))]
                            hist += [sum(np.exp(-(s[-1]-s[:-1])*.2/tau)) for tau in [10,50,200]]
                            return np.array(vals),np.array(hist),np.array([v[t-1],v[t-1]-v[t-6]])
                        ba,ha,va=trial(a); bb,hb,vb=trial(b)
                        hc,hd=(trial(r)[1] for r in other)
                        x=np.r_[ba-bb,ha-hb,hc-hd,va-vb]
                        largest=max(largest,float(np.max(abs(x-data[stim]["x"][k]))))
                        fixtures+=1
                    k+=1
            assert k==len(data[stim]["y"])
            rows+=k
    assert largest<1e-8
    return rows,fixtures,largest


def newton(x,y):
    scale=np.sqrt(np.einsum("ij,ij->j",x,x)/len(x))
    scale=np.where(scale<1e-12,1.,scale)
    z=x/scale
    w=np.zeros(x.shape[1])
    def val(w):
        return np.sum(np.logaddexp(0.,(1.-2.*y)*(z@w)))+.5*np.dot(w,w)
    for _ in range(100):
        prob=expit(z@w)
        g=z.T@(prob-y)+w
        if np.max(abs(g)) < 3e-7:
            break
        H=(z.T*(prob*(1-prob)))@z+np.eye(w.size)
        delta=solve(H,g,assume_a="pos")
        step=1.
        while val(w-step*delta)>val(w)+1e-12:
            step*=.5
            if step<1e-10:
                raise RuntimeError("Newton line search stalled")
        w-=step*delta
    assert np.max(abs(g))<3e-7
    return w/scale


def reset_controls():
    # Last reset at s, a survived bins, a prior complete interval of length j.
    # Model M0 fresh known p. Model Mmix has a fixed latent p across each trial.
    ps=np.array([.05,.35])
    def forecast(prior,j,a):
        weights=np.array(prior)*ps*(1-ps)**(j-1+a)
        return weights@ps/weights.sum()
    def discordant(q,r):
        return q*(1-r)/(q*(1-r)+r*(1-q))
    fixed=[forecast([1.,0.],j,4) for j in (2,25)]
    mixture=[forecast([.5,.5],j,4) for j in (2,25)]
    odds=discordant(*mixture)
    same=discordant(*fixed)
    advantage=float(np.log(2)+odds*np.log(odds)+(1-odds)*np.log(1-odds))
    assert abs(same-.5)<1e-14 and odds>.6 and advantage>.03
    # Conformance for strict exclusion of the current spike and any future spike.
    spikes=np.array([5,12,30,38,55])
    for t in [30,31,38,51,55,75]:
        ok,age,h=history.event_state(spikes,np.array([t]))
        prior=spikes[spikes<t]
        oracle=[np.log(min(250,(prior[-1]-prior[-2])*.2))]
        oracle.extend(np.exp(-(prior[-1]-prior[:-1])*.2/tau).sum() for tau in [10,50,200])
        assert ok[0] and age[0]==t-prior[-1] and np.allclose(h[0],oracle)
    return {"known_fixed_probability":fixed,"known_fixed_pair_choice":same,
            "constant_latent_probabilities":ps.tolist(),"latent_mixture_next_probability":mixture,
            "latent_mixture_pair_choice":odds,"latent_mixture_gain_nats":advantage,
            "example_observed_previous_ISI_bins":[2,25],"event_free_bins_since_latest_spike":4}


def verify(archive,results):
    data=history.features(archive)
    rows,fixtures,feature_error=scalar_audit(archive,data)
    worst,antisymmetry=0.,0.
    n=0
    for stim,test in data.items():
        train=[v for key,v in data.items() if key!=stim]
        for m,ix in history.MODELS.items():
            w=newton(np.vstack([v["x"][:,ix] for v in train]),np.concatenate([v["y"] for v in train]))
            logit=test["x"][:,ix]@w
            antisymmetry=max(antisymmetry,float(max(abs(expit(logit)+expit((-test["x"][:,ix])@w)-1))))
            for k,mask in {"all":test["lags"]>=0,"exact":test["lags"]==0,"near":test["lags"]>0}.items():
                un=np.logaddexp(0.,(1-2*test["y"][mask])*logit[mask])
                expected=results["folds"][stim]["models"][m]["scores"][k]["nll"]
                worst=max(worst,abs(un.mean()-expected))
                n+=1
    assert worst<3e-6
    return {"independent_pair_count":rows,"independent_feature_rows":fixtures,
            "max_feature_difference":feature_error,"independent_Hessian_refits":40,
            "independent_fold_scores":n,"max_NLL_difference":worst,
            "max_reversed_design_probability_symmetry_error":antisymmetry,
            "registered_protocol_sha256":history.hashlib.sha256(Path(__file__).with_name("PROTOCOL.md").read_bytes()).hexdigest(),
            "reset_controls":reset_controls()}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("archive")
    p.add_argument("results")
    p.add_argument("output")
    a=p.parse_args()
    result=verify(a.archive,json.loads(Path(a.results).read_text()))
    Path(a.output).write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result,indent=2))
