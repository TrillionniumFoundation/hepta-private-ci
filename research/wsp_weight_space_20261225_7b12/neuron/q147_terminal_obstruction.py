"""Exact development counterexample to universal Q147 risk optimality."""
import sys,time
from fractions import Fraction as F
from pathlib import Path
import numpy as np
import io_tools as c

HERE=Path(__file__).resolve().parent
ROOT=HERE/'development_inputs_v1'
EVALUATOR=HERE.parent/'root/transfer/qp_originals/materials/evaluator'


def main():
    start=time.process_time();d=c.load(ROOT/'DATASET.json')
    scores=np.frombuffer(c.read(ROOT/d['global_arrays']['scores']['file'],d['global_arrays']['scores']),dtype='<f8').reshape(76984,6)
    sys.path.insert(0,str(EVALUATOR));import value_core as core
    gamma=F(1,4);compute_cost=F(1,100);witness=None;counts={'terminal_states':0,'both_law_obstructions':0}
    for case in d['cases']:
        world=c.load(ROOT/case['world']['file'],case['world'])
        for i,mask in enumerate(world['masks']):
            if mask!=[True,False,False,False,True,True]:continue
            counts['terminal_states']+=1
            row=scores[case['start']+i]
            assert row[0]==0 and row[4]==-row[5]
            if max(row[4],row[5])<=0:continue
            post={law:F(raw['posterior'][i]) for law,raw in world['raw_laws'].items()}
            if not all(F(3,8)<p<F(5,8) for p in post.values()):continue
            counts['both_law_obstructions']+=1
            laws={}
            for law,p in post.items():
                pmfs={0:{F(0):F(1)},4:{F(1):1-p,F(-1):p},5:{F(1):p,F(-1):1-p}}
                metrics={}
                for a,pmf in pmfs.items():
                    mean=sum((r*mass for r,mass in pmf.items()),F(0));risk=core.cvar_loss(pmf,F(95,100))
                    metrics[a]=dict(mean=str(mean),CVaR95=str(risk),calls='1',NDU=str(mean-gamma*risk-compute_cost))
                assert F(metrics[0]['NDU'])>max(F(metrics[a]['NDU']) for a in (4,5))
                laws[law]=dict(posterior=str(p),metrics=metrics,exact_best_terminal_deficit=str(gamma-abs(2*p-1)))
            if witness is None:
                witness=dict(case=case['name'],state_index=i,global_index=case['start']+i,
                    state_pin=c.pin(c.encoded(world['states'][i])),world=case['world'],
                    masks=mask,fixed_terminal_scores={str(a):float(row[a]) for a in (0,4,5)},laws=laws)
    assert witness is not None
    result=dict(completed=True,source=c.pin(c.read(Path(__file__))),dataset=c.pin(c.read(ROOT/'DATASET.json')),
        gamma=str(gamma),c=str(compute_cost),counts=counts,first_witness=witness,
        theorem='With legal actions {0,4,5} and nonzero fixed terminal score, all Q147 edits choose a terminal certificate; for both true posteriors in(3/8,5/8), STOP strictly beats both terminal actions under one-state CVaR95 NDU',
        scope='Existing development states conditioned individually; not a root-distribution performance gap or new confirmation',
        new_worlds=0,new_candidates=0,model_forward_calls=0,gradient_steps=0,CPU_seconds=time.process_time()-start)
    print(c.save(HERE,'Q147_TERMINAL_OBSTRUCTION.json',result));print(counts)


if __name__=='__main__':main()
