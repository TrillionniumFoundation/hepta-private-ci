"""Pure RHS/guard qualifications, zero real models and worlds."""
import json
from fractions import Fraction as F
import numpy as np
import qp_dual_v3 as d
def qualify():
    z=np.zeros((1,6));z[0,1]=z[0,2]=1.
    epsilon=F(1,2**20);tie=F(1,2**30)
    assert d.rhs_exact(('safety',0,1,2),z,epsilon,tie)==d.GUARD
    z[0,3]=1.+2**-28
    gap=F(float(z[0,3]))-F(float(z[0,1]))
    assert d.rhs_exact(('safety',0,3,1),z,epsilon,tie)==2*d.GUARD-gap
    assert d.rhs_exact(('safety',0,0,5),z,epsilon,tie)==0
    assert d.rhs_exact(('root',0,0,5),z,epsilon,tie)==epsilon
    assert d.generic([[1],[-1]],[d.GUARD,d.GUARD],[1,1],1)['verified_exclusion']
    return dict(completed=True,guard_rhs_cases=4,stronger_infeasible_weaker_feasible_toy=True,
        shared_exact_dual_qualification=d.qualify(),new_worlds=0,new_model_forwards=0,new_neural_gradient_steps=0)
if __name__=='__main__':print(json.dumps(qualify(),sort_keys=True))
