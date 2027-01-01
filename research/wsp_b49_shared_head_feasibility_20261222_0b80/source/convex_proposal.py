"""One fixed Euclidean projection proposal, never an infeasibility authority."""
import math
from fractions import Fraction as F
import numpy as np
from dual_projection import Limits,propose


class BudgetedOracle:
    def __init__(self,system,budget):
        self.budget=budget;self.dimension=49
        rows=system['inequalities'];features=system['features']
        self.count=len(rows)
        if not 0<=self.count<=2472 or not 1<=len(features)<=1236:
            raise ValueError('complete bounded49 projection system')
        self.matrix=np.empty((self.count,49),dtype=np.float64)
        self.bounds=np.empty(self.count,dtype=np.float64)
        self.rounded_bounds=0;self.nonzero_coefficients=0
        for i,row in enumerate(rows):
            budget();phi=features[row['feature']];sign=row['sign'];bound=row['bound']
            if len(phi)!=49 or sign not in (-1,1) or type(bound) is not F:
                raise ValueError('exact unscaled sufficient row')
            values=[]
            for value in phi:
                if type(value) is not F:raise TypeError('dyadic original feature')
                converted=float(value)
                if not math.isfinite(converted) or F.from_float(converted)!=value:
                    raise ValueError('original F64 hidden coefficient exact round trip')
                values.append(sign*converted);self.nonzero_coefficients+=value!=0
            converted=float(bound)
            if not math.isfinite(converted) or (bound!=0 and converted==0):
                raise ValueError('finite bound, no nonzero-to-zero underflow')
            self.rounded_bounds+=F.from_float(converted)!=bound
            self.matrix[i]=values;self.bounds[i]=converted
        self.queries=self.fetches=0

    def worst(self,point):
        self.budget();self.queries+=1
        if not self.count:return None,-math.inf
        values=self.bounds-self.matrix@point
        index=int(np.argmax(values))
        return index,float(values[index])

    def row(self,index):
        self.budget();self.fetches+=1
        if type(index) is not int or not 0<=index<self.count:
            raise ValueError('bounded complete row index')
        return self.matrix[index].copy(),float(self.bounds[index])


def solve(system,parent_beta,budget):
    if len(parent_beta)!=49 or any(type(x) is not F for x in parent_beta):
        raise ValueError('actual parent49 reference, not historical teacher weights')
    reference=np.asarray([float(x) for x in parent_beta],dtype=np.float64)
    if not np.isfinite(reference).all() or any(F.from_float(float(x))!=y for x,y in zip(reference,parent_beta)):
        raise ValueError('original parent49 word round trip')
    oracle=BudgetedOracle(system,budget)
    limits=Limits(max_dimension=49,max_constraints=2472,max_queries=256,max_updates=1024,
        primal_tolerance=2.0**-46,dual_tolerance=2.0**-50,
        rank_squared_relative=1e-24,condition_limit=1e12)
    budget();result=propose(reference,oracle,limits);budget()
    result.update(objective='minimum squared edit norm to actual parent49',
        one_proposal_only=True,full_original_B49_ball_separate_exact_gate=True,
        original_row_count=oracle.count,dimension=49,
        rational_bounds_rounded_for_proposal=oracle.rounded_bounds,
        feature_coefficients_exact_F64=True,nonzero_coefficient_count=oracle.nonzero_coefficients,
        complete_oracle_queries=oracle.queries,row_fetches=oracle.fetches,
        fixed_tolerances=dict(primal=(2.0**-46).hex(),dual=(2.0**-50).hex(),
            rank_squared_relative=(1e-24).hex(),condition_limit=(1e12).hex()),
        original_open_system_infeasible_proved=False,production_NDU=False,
        solver_calls=1,iterations_retried=0,post_solver_candidate_selection=False)
    return result
