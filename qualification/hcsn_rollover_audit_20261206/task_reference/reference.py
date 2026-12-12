"""Task-informed masked-mean reference; not a generic learned architecture.

Consumes already archived inputs and targets. No task data generation, hidden
training or candidate selection is performed. The reference uses the explicit
a/b masks and query sign supplied by the synthetic task.
"""
import argparse
from datetime import datetime, timezone
import hashlib,json
from pathlib import Path
import numpy as np

def estimate(x):
    if x.ndim != 3 or x.shape[-1] != 5:
        raise ValueError('five-channel episode input required')
    a_count,b_count=x[:,:,1].sum(1),x[:,:,3].sum(1)
    if np.any(a_count <= 0) or np.any(b_count <= 0):
        raise ValueError('both messages must be observed')
    a=(x[:,:,0]*x[:,:,1]).sum(1)/a_count
    b=(x[:,:,2]*x[:,:,3]).sum(1)/b_count
    q=x[:,-1,4]
    if np.any(abs(q) != 1):
        raise ValueError('explicit signed query required at the endpoint')
    return ((1-q)*a+(1+q)*b)/2

def run(root,populations):
    rows,hashes=[],{}
    for seed in populations:
        path=root/f'population_{seed}.npz'
        hashes[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
        archived=np.load(path,allow_pickle=False)
        for condition in ('id','amplitude','timing','distractor'):
            x,y=archived[condition+'__x'],archived[condition+'__y']
            prediction=estimate(x)
            error=prediction-y
            rows.append({'population_seed':seed,'condition':condition,'episodes':len(y),
                'mse':float(np.mean(error**2)),'maximum_absolute_error':float(abs(error).max()),
                'zero_predictor_mse':float(np.mean(y*y))})
    summary=[{'condition':c,'mean_mse':float(np.mean([r['mse'] for r in rows if r['condition']==c]))}
             for c in ('id','amplitude','timing','distractor')]
    return {'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'input_sha256':hashes,'rows':rows,'summary':summary,
        'fitted_parameters':0,'generated_new_populations':False,
        'reference_uses_task_structure':True,'generic_architecture_baseline':False,
        'independent_gaussian_noise_sigma':.03,'message_sample_count':4,
        'unclipped_sample_mean_theoretical_mse':.03**2/4,
        'theoretical_risk_is_bayes_lower_bound':False,
        'interpretation':'An observability and estimator reference. A bounded prior, clipping or shrinkage can reduce risk; this is not an information-theoretic lower bound.'}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('results',type=Path)
    p.add_argument('--populations',type=int,nargs='+',default=[860501,860503])
    a=p.parse_args()
    print(json.dumps(run(a.results,a.populations),indent=2,allow_nan=False))
