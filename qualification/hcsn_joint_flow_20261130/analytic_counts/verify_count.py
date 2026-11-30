"""Independent read-only audit, with no searches/tuning on biological held data."""
import argparse, json, hashlib
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.stats import norm
import torch
from torch_counts import _hit,window_count_tails
torch.set_default_dtype(torch.float64)
q=torch.tensor

def pdf(d,t,v=.4,s=.3):
    if t<=0:return 0.
    return d*np.exp(-.5*(d-v*t)**2/(s*s*t))/(s*np.sqrt(2*np.pi*t**3))
def cdf(d,t,v=.4,s=.3):
    return quad(lambda u:pdf(d,u,v,s),0,t,epsabs=1e-12,epsrel=1e-12)[0]
def convolve(a,b,t,v=.4,s=.3):
    if t<=0:return 0.
    # Nonidentical two-flight laws, integrated independently before composing.
    return quad(lambda u:pdf(a,u,v,s)*cdf(b,t-u,v,s),0,t,epsabs=2e-10)[0]

def verify(old):
    grid=np.array([.06,.55]);gaps=np.array([.08,.42,.13])
    active=np.array([.25,.35]);r=.4;t=.9;dead=.1;left=.025
    arr=window_count_tails(q(active),q(r),q(grid),q(gaps),t,.4,.3,dead,left).numpy()
    first=sum(w*cdf(d,t) for w,d in zip(active,grid))+r*cdf(gaps[0],t-left)
    second=sum(w*convolve(d,gaps[0],t-dead) for w,d in zip(active,grid))+r*convolve(gaps[0],gaps[1],t-dead-left)
    def calc(theta):
        active=torch.stack((.25+.07*theta,.35-.04*theta));r=.4-.03*theta
        gaps=q([.08,.42,.13])*torch.exp(theta*q([.81,-.45,.35]))
        out=window_count_tails(active,r,q(grid),gaps,.9+.01*theta,.4-.12*theta,.3+.08*theta,.1+.05*theta,.025+.02*theta)
        return out@q([.5,2.,-.3])
    th=q(.2,requires_grad=True)
    bp=torch.autograd.grad(calc(th),th)[0].item(); h=1e-5
    fd=((calc(q(.2+h))-calc(q(.2-h)))/(2*h)).item()
    # Endpoint of Gaussian branch where image=(v*t+d)/sd=0, plus negative drift.
    x=q(.35,requires_grad=True); speed=q(-.5,requires_grad=True); end=q(.7,requires_grad=True); sd=q(.21,requires_grad=True)
    branch=torch.autograd.gradcheck(_hit,(x,end,speed,sd),eps=1e-6,atol=1e-7,rtol=1e-5)
    fixed_rps=np.array([.71,.4,.37])
    # One fixed-horizon inverse is strictly monotone and uniquely exists in the interior.
    A=np.array([brentq(lambda d:cdf(d,.75)-s,.01,3.) for s in fixed_rps])
    reconstructed=np.array([cdf(d,.75) for d in A])
    # Distinct half-lifetime distributions for a point reset and two-grid reset.
    grid7=np.linspace(.015,1.3,7);j=np.searchsorted(grid7,.30);hi=(.30-grid7[j-1])/(grid7[j]-grid7[j-1])
    point=cdf(.3,.30)
    native_mix=(1-hi)*cdf(grid7[j-1],.3)+hi*cdf(grid7[j],.3)
    # Zero drift-change score cannot bound parameter-dependent events.
    move_fd=(cdf(.42+h,.85,.22,.45)-cdf(.42-h,.85,.22,.45))/(2*h)
    # Example Zeno reset schedule; at level sum(2^-n)=1 a positive event mass explodes.
    explosion=cdf(1.,1.,.4,.3)
    root=Path(__file__).resolve().parent
    locked=json.loads((root/'choices.json').read_text())
    score=json.loads((root/'scores.json').read_text())
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    stamps={key:sha(path)==locked[key] for key,path in [
      ("protocol_sha256",root/"PROTOCOL.md"),("paths_sha256",old/"history_hit/paths.py"),("development_sha256",old/"forces/adaptation/dev-plateaus.json"),("donor_split_sha256",old/"forces/adaptation/donor-split.json")]}
    stamps["choices_sha256"]=sha(root/"choices.json")==score["choices_sha256"]
    worst=0; actual={}
    for horizon,res in score["horizons"].items():
        for name,rec in res["results"].items():
            tab=rec["by_sweep"];donors=sorted({e['donor'] for e in tab})
            for metric,key in [('rps','rps'),('mean_capped_count','expected_capped'),('first_event_brier','brier'),('actual_capped','actual')]:
                check=np.mean([np.mean([x[key] for x in tab if x["donor"]==d]) for d in donors])
                worst=max(worst,abs(rec[metric]-check))
        a,b=[res['results'][k] for k in ['boundary_mixture','gamma_mixture']]
        diffs=[np.mean([x['rps']-y['rps'] for x,y in zip(a['by_sweep'],b['by_sweep']) if x['donor']==d]) for d in donors]
        boot=np.random.default_rng(221130).choice(diffs,(20000,len(donors))).mean(1)
        actual[horizon]={"delta":np.mean(diffs),"CI":np.quantile(boot,[.025,.975]).tolist()}
    return {"two_flight_quad_errors":(arr[:2]-[first,second]).tolist(),"mixed_parameter_bp":bp,"mixed_parameter_fd":fd,"outward_switch_gradcheck":branch,"recovered_single_horizon_distances":A.tolist(),"tail_reconstruction_error":float(max(abs(reconstructed-fixed_rps))),"point_reset_first_prob":point,"native_two_point_reset_first_prob":native_mix,"moving_boundary_gradient":move_fd,"summable_gap_explosion_probability":explosion,"matched_prespecified_data_hashes":stamps,"max_aggregate_replay_error":worst,"bootstrap_replay":actual}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent',type=Path)
    out=verify(parser.parse_args().parent)
    assert max(abs(x) for x in out['two_flight_quad_errors'])<1e-7 and abs(out['mixed_parameter_bp']-out['mixed_parameter_fd'])<1e-7
    assert out['max_aggregate_replay_error']<1e-10 and all(out["matched_prespecified_data_hashes"].values())
    print(json.dumps(out,indent=2))
