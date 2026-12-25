"""Exact finite-policy check of the implemented normalized greedy-loss bound."""
import itertools
import sys
import time
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import evaluate as ev
import risk_graph as r
import risk_summary as summary

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c


def main():
    start = time.process_time()
    import numpy as np
    states = [dict(tick=0,charges=0.0),dict(tick=1,charges=.02),dict(tick=1,charges=.02)]
    masks = [[True,True,True,False,True,True]]+[[True,False,False,False,True,True]]*2
    edges = [[None,[(F(1,2),1,F(1,50)),(F(1,2),2,F(1,50))],
                     [(F(1,2),1,F(1,5)),(F(1,2),2,F(1,5))],None,None,None],
             [None]*6,[None]*6]
    law = dict(n=3,edges=edges,masks=masks)
    posterior = [F(3,5),F(9,10),F(3,10)]
    eta = F(3,5)
    counts = defaultdict(int)
    aug = r.augment(law,states,counts)
    _,targets,value = r.teacher(law,posterior,aug,eta,counts)
    options = [[a for a,ok in enumerate(masks[i]) if ok] for i,_ in aug['keys']]
    checked = 0
    for chosen in itertools.product(*options):
        bounds = []
        for n,(i,fee) in enumerate(aug['keys']):
            scores = np.zeros(6)
            scores[chosen[n]] = 2.0
            assert int(np.argmax(np.where(masks[i],scores,-np.inf))) == chosen[n]
            pairs = [summary.interval(v) if v is not None else (0.0,0.0) for v in targets[n]]
            bounds.append(ev.local_bound(scores,masks[i],posterior[i],fee,eta,
                                         [x[0] for x in pairs],[x[1] for x in pairs]))
        pmf = r.policy_pmf(law,posterior,aug,chosen,counts)
        bound,calls = ev.occupancy_bound(law,aug,chosen,bounds,counts)
        assert calls == pmf['calls']
        assert 0 <= value-r.support_value(pmf,eta) <= bound
        checked += 1
    result = dict(schema='hepta-risk159-evaluation-bound-qualification-v1',completed=True,
        exact_policies_checked=checked,new_real_worlds=0,new_real_model_calls=0,new_weight_updates=0,
        counts=dict(counts),CPU_seconds=time.process_time()-start,
        sources={name:c.pin(c.read(HERE/name)) for name in
                 ('evaluate.py','qualify_evaluation.py','risk_graph.py','risk_summary.py')})
    c.save(HERE,'EVALUATION_QUALIFICATION.json',result)
    c.save(HERE,'EVALUATION_SOURCE_FREEZE.json',dict(
        scientific_protocol=c.pin(c.read(HERE/'PROTOCOL.json')),qualification=c.pin(c.read(HERE/'EVALUATION_QUALIFICATION.json')),
        evaluation_sources={name:c.pin(c.read(HERE/name)) for name in ('evaluate.py','qualify_evaluation.py')},
        actual_independent_law_reads=0,parameters_selected_using_fit_results=False,
        labels_fixed_before_fitting=True))
    print(c.encoded({k:result[k] for k in ('completed','exact_policies_checked','CPU_seconds')}).decode())


if __name__ == '__main__':
    main()
