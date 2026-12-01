"""Cold scalar replay against saved fits. It never imports the fitting or vectorized pricing code."""
import hashlib,json,math
from pathlib import Path
from native_contract import RolloverCell
import numpy as np

ROOT=Path(__file__).resolve().parent
CELL=RolloverCell()
LOSS0=(CELL.amortized+CELL.terminal-CELL.recovery_value)/CELL.face
RATES=(.20,.85)
K=[(CELL.drift+math.sqrt(CELL.drift**2+2*CELL.variance*r))/CELL.variance for r in RATES]

def prices(x):
    if x<=0:return 0.,LOSS0
    return CELL.equity(x)/CELL.boundary,(CELL.amortized+CELL.terminal-CELL.bond(x))/CELL.face

def probs(par,s,first_eq=True,first_cr=True,second_eq=True,second_cr=True):
    a,t,b,e,l=par;eq,cr=prices(a*(s-t));v=b+e*eq*first_eq+l*(cr-LOSS0)*first_cr
    z=.04+.76/(1+math.exp(-v));eq,cr=prices(z);dist=z+.2*eq*second_eq+.30*(LOSS0-cr)*second_cr
    return [math.exp(-k*dist) for k in K]

def run():
    rec=json.loads((ROOT/'results.json').read_bytes());out={};errors=[]
    for key,study in rec['rows'].items():
        seed=study['seed'];n=study['repeats'];truth=study['unknown_truth_for_evaluation_only'];rng=np.random.default_rng(seed)
        draws=[rng.uniform(*bounds) for bounds in ((.62,1.),(-.16,.16),(-1.58,-1.32),(.59,.89),(1.20,1.90))]
        assert np.max(abs(np.array(draws)-truth))==0
        x=np.linspace(-1,1,194)[:-1]+rng.uniform(.001,.009)
        q=np.array([probs(truth,s) for s in x]);yh=rng.binomial(256,q)
        assert hashlib.sha256(yh.astype('<i8').tobytes()).hexdigest()==study['held_count_sha256']
        train=np.array([probs(truth,s) for s in np.linspace(-1,1,49)])
        y=np.random.default_rng(np.random.SeedSequence([seed,n])).binomial(n,train)
        assert hashlib.sha256(y.astype('<i8').tobytes()).hexdigest()==study['train_count_sha256']
        entry={}
        for name,fit in study['methods'].items():
            if name=='affine_baseline':continue
            p=np.array([probs(fit['parameters'],s) for s in x]);rmse=float(np.sqrt(np.mean((q-p)**2)));nll=float(-np.mean((yh*np.log(p)+(256-yh)*np.log1p(-p))/256))
            errors.extend([abs(rmse-fit['probability_rmse']),abs(nll-fit['observed_held_nll'])])
            entry[name]=dict(independent_rmse=rmse,independent_held_nll=nll)
        gaps={}
        for i,name in enumerate(('first_equity','first_credit','second_equity','second_credit')):
            switches=[True]*4;switches[i]=False;deleted=np.array([probs(truth,s,*switches) for s in x]);gaps[name]=float(np.sqrt(np.mean((deleted-q)**2)))
        entry['truth_untuned_inference_ablations_rmse']=gaps;out[key]=entry
    assert max(errors)<1e-10;print(json.dumps({'max_abs_primary_score_difference':max(errors),'reproduced_training_and_held_count_hashes':len(out),'cases':out},indent=2,allow_nan=False))
if __name__=='__main__':run()
