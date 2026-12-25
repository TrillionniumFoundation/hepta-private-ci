"""Fixed exact small-DAG and full-layout checks before any real teacher run."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key] = '1'
import itertools
import sys
import time
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import numpy as np
import risk_graph as r
import fit_core
import policy

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c


def main():
    start = time.process_time()
    counts = defaultdict(int)
    states = [dict(tick=0,charges=0.0),dict(tick=1,charges=.02),dict(tick=1,charges=.02)]
    masks = [[True,True,True,False,True,True]]+[[True,False,False,False,True,True]]*2
    edges = [[None,[(F(1,2),1,F(1,50)),(F(1,2),2,F(1,50))],
                     [(F(1,2),1,F(1,5)),(F(1,2),2,F(1,5))],None,None,None],
             [None]*6,[None]*6]
    law = dict(n=3,edges=edges,masks=masks)
    posterior = [F(3,5),F(9,10),F(3,10)]
    eta = F(3,5)
    augmented = r.augment(law,states,counts)
    actions,targets,value = r.teacher(law,posterior,augmented,eta,counts)
    options = [[a for a,ok in enumerate(masks[i]) if ok] for i,_ in augmented['keys']]
    best = None
    policies = 0
    for choices in itertools.product(*options):
        pmf = r.policy_pmf(law,posterior,augmented,choices,counts)
        score = r.support_value(pmf,eta)
        best = score if best is None else max(best,score)
        policies += 1
    assert best == value == r.support_value(r.policy_pmf(law,posterior,augmented,actions,counts),eta)
    formula_cases = 0
    for fee,eta,mult,p in itertools.product([F(0),F(1),F(2)],[-F(1),F(0),F(1),F(3)],
                                          [F(0),F(1),F(5)],[F(0),F(1,2),F(1)]):
        a,k,u0 = r.terms(fee,eta,mult)
        up = 1-fee-mult*max(fee-1-eta,0)
        un = -1-fee-mult*max(fee+1-eta,0)
        assert (p*up+(1-p)*un-u0)/a == 2*p-1-k
        assert ((1-p)*up+p*un-u0)/a == 1-2*p-k
        formula_cases += 1
    gram = np.tile(np.eye(53),(3,1,1))
    rhs = np.asarray([[(i%7-3)*(a+1)/128 for i in range(53)] for a in range(3)])
    delta,detail = fit_core.direct(np,gram,rhs,F(1,5))
    pivots = fit_core.exact_spd_margin(gram,F(1,2))
    certificate = fit_core.rational_certificate(gram,rhs,1.0,F(1,5),F(1,2),delta,detail['multiplier'])
    assert F(certificate['gap']) < F(1,10**9)
    gradient = 2*(np.einsum('aij,aj->ai',gram,delta)-rhs)
    maximum_error = max(abs(F(float(g))-2*(F(float(x))-F(float(b))))
                        for g,x,b in zip(gradient.ravel(),delta.ravel(),rhs.ravel()))
    assert maximum_error < F(1,10**14)
    q0 = np.array([-0.0,1.25,-.125])
    assert policy.residual_q(np,q0,np.zeros(53),np.zeros((3,53))).tobytes() == q0.tobytes()
    chosen,_ = policy.action(np,np.array([-1.,-1.,-1.]),0.,np.zeros(53),F(1,2),[True]*6,'analytic_belief_only')
    assert chosen == 0
    result = dict(schema='hepta-risk159-fixed-qualification-v1',completed=True,
        exact_small_DAG_policies=policies,exact_risk_formula_cases=formula_cases,
        full_gradient_coordinates=159,maximum_gradient_rounding_error=str(maximum_error),
        direct_gap=certificate['gap'],exact_LDL_pivots=sum(map(len,pivots)),
        signed_zero_parent_identity=True,STOP_first_tie=True,new_real_worlds=0,
        new_real_model_calls=0,new_real_weight_updates=0,synthetic_counts=dict(counts),
        source_files={name:c.pin(c.read(HERE/name)) for name in
                      ('qualify.py','risk_graph.py','fit_core.py','policy.py')},
        CPU_seconds=time.process_time()-start)
    c.save(HERE,'QUALIFICATION.json',result)
    print(c.encoded({k:result[k] for k in ('completed','exact_small_DAG_policies','CPU_seconds')}).decode())


if __name__ == '__main__':
    main()
