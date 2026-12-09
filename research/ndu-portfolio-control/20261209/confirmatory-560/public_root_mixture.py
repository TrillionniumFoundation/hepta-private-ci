"""Transfer the registered simultaneous endpoint event to every common public Bernoulli mixture."""
from fractions import Fraction as F
from pathlib import Path
import json,sys

def bounds(bridge,mix):
    if not 0<=mix<=1:raise ValueError('mix is a probability')
    lo,hi=map(F,bridge['population_bounds_from_published_finite_family']['risk_difference'])
    wlo,whi=map(F,bridge['population_bounds_from_published_finite_family']['recursive_inverse_difference'])
    assert hi<0 and whi<0
    # Both conditional MMD squared risks are <=2 for this nonnegative unit-diagonal kernel.
    Dmin=hi**2/8
    # Conditional distributions are equal on prior 1-1719/4000; all other squared distances <=2.
    Dmax=2*F(1719,4000)
    risk=[mix*lo-mix*(1-mix)*Dmax,mix*hi-mix*(1-mix)*Dmin]
    wp=[mix*wlo,mix*whi]
    # Original always takes three text steps, cost 140. 0 <= k <= 1.
    upper_original_W=1/(1+F(50,760)+F(3,16))
    # W_mix<=W_original on the simultaneous event. The bound is useful also before the endpoint.
    delta_U_lower=-mix*whi/(upper_original_W**2)
    return {'root_probability':str(mix),'full_prior_D_lower':str(Dmin),'full_prior_D_upper':str(Dmax),
            'risk_difference_fractions':list(map(str,risk)),'inverse_difference_fractions':list(map(str,wp)),
            'utility_improvement_lower':str(delta_U_lower),'mean_service_cost':str(140-mix*F(3407,400)),
            'risk_difference_upper_per_million_ceiling':(risk[1]*10**6).__ceil__(),
            'utility_improvement_lower_per_million_floor':(delta_U_lower*10**6).__floor__()}

def choose(frozen_choice,root_coin,weight_numerator,denominator=2**48):
    if not isinstance(root_coin,int) or not 0<=root_coin<denominator:raise ValueError('coin outside integer domain')
    if not isinstance(weight_numerator,int) or not 0<=weight_numerator<=denominator:raise ValueError('unrepresentable probability')
    if frozen_choice not in range(9):raise ValueError('unknown public option')
    return frozen_choice if root_coin<weight_numerator else 4

if __name__=='__main__':
    bridge=json.loads(Path(sys.argv[1]).read_bytes())
    assert bridge['outward_cluster_intervals']==3186 and bridge['all_original_deliveries']==50976
    results=[bounds(bridge,v) for v in (F(0),F(1,4),F(1,2),F(3,4),F(1))]
    denom=2**48
    for n in (0,1,denom//2,denom-1,denom):
        for u in {0,denom-1,max(0,n-1),min(denom-1,n)}:
            assert choose(8,u,n)==(8 if u<n else 4)
    print(json.dumps({'estimand':'Common revealed root coin; baseline-relative risk and cost constraints. The probability-one endpoint maximizes utility along this segment on the registered simultaneous event.','examples':results},indent=2))
