"""Derivative checks on calibration x only, including declared LIF surrogate."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from threadpoolctl import threadpool_limits

from baselines import LeakyAudio,LIFAudio,TransformerAudio
from population_audio import parameter_count


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);a=parser.parse_args()
    if a.output.exists():raise FileExistsError('Use a fresh immutable verification path.')
    expected='31f9570ec05a25e4d63f8ceb313fa98365133fa91ea2e9531d0dcc7d87843834'
    actual=hashlib.sha256(a.data.read_bytes()).hexdigest()
    if actual!=expected:raise ValueError('Calibration identity changed.')
    with np.load(a.data,allow_pickle=False) as f:x=f['x'].astype(float)
    x=(x-x.mean(axis=(0,1)))/np.maximum(x.std(axis=(0,1)),1e-6)
    rng=np.random.default_rng(821713);results=[]
    for name,model in [('leaky',LeakyAudio()),('lif',LIFAudio()),('transformer',TransformerAudio())]:
        theta=model.copy_initial_theta();logits,cache,_=model.forward(theta,x[:3],True)
        readout=rng.normal(size=logits.shape);grad,xbar,_=model.backward(theta,cache,readout)
        direction={key:rng.normal(size=value.shape)*.1 for key,value in theta.items()}
        dx=rng.normal(size=x[:3].shape)*.1
        analytic=sum(float(np.sum(grad[key]*value)) for key,value in direction.items())+float(np.sum(xbar*dx))
        fds=[]
        for step in [1e-4,1e-5,1e-6]:
            plus={k:v+step*direction[k] for k,v in theta.items()};minus={k:v-step*direction[k] for k,v in theta.items()}
            kwargs={'surrogate_anchors':cache['tape']} if name=='lif' else {}
            lp=model.forward(plus,x[:3]+step*dx,**kwargs)[0];lm=model.forward(minus,x[:3]-step*dx,**kwargs)[0]
            value=float(np.sum(readout*(lp-lm))/(2*step))
            fds.append({'step':step,'finite_difference':value,'absolute_error':abs(value-analytic)})
        cpu=time.process_time();lo,ca,diagnostic=model.forward(theta,x[:32],True)
        model.backward(theta,ca,np.ones_like(lo)/lo.size);seconds=time.process_time()-cpu
        results.append({'arm':name,'parameter_count':parameter_count(theta),'analytic':analytic,
                        'finite_differences':fds,'batch32_forward_reverse_cpu_single_sample':seconds,
                        'scope':'Frozen local affine surrogate graph, not derivative of the hard threshold objective.'
                                if name=='lif' else 'Full actual differentiable forward objective.',
                        'initial_diagnostics':diagnostic})
    passed=all(min(item['absolute_error'] for item in r['finite_differences'])<2e-7 for r in results)
    here=Path(__file__).resolve().parent
    result={'scope':'No fitting, labels, development arrays or test access.','input_sha256':actual,
            'source_sha256':{n:hashlib.sha256((here/n).read_bytes()).hexdigest()
                             for n in ['baselines.py','verify_baselines.py']},
            'passed':passed,'results':results}
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(result,indent=2))
    if not passed:raise AssertionError('Baseline derivative gate failed.')


if __name__=='__main__':
    with threadpool_limits(limits=1):main()
