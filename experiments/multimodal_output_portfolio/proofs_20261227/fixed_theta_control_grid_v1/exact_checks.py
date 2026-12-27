"""Small integer/Fraction checks; no scientific modules or transcendental calls."""
from fractions import Fraction as F
from pathlib import Path
from itertools import product
import argparse
import hashlib
import json
import math
import os


def rational(x):
    x=F(x)
    return {'numerator':x.numerator,'denominator':x.denominator}


def compositions(total,parts):
    if parts==1:
        yield (total,)
    else:
        for first in range(total+1):
            for tail in compositions(total-first,parts-1):
                yield (first,)+tail


def count_dynamic(total,parts):
    previous=[1]*(total+1)
    for _ in range(1,parts):
        following=[];running=0
        for v in previous:
            running+=v;following.append(running)
        previous=following
    return previous[total]


def run():
    counts=[]
    for q,K in product((4,5),(1,2,4,16)):
        a=count_dynamic(K,q);b=math.comb(K+q-1,q-1)
        if a!=b:raise AssertionError('Independent integer counts differ')
        counts.append({'q':q,'K':K,'dynamic_count':a,'stars_bars_count':b})
    if count_dynamic(16,5)!=4845 or count_dynamic(16,4)!=969:
        raise AssertionError('Fixed requested grid count')
    covers=[];point_count=0
    for q,K in product((4,5),(1,2,4,16)):
        maximum=F(-1);witness=None;checked=0;limit=F(q*(q-1),K*K)
        for ns in compositions(5,q):
            a=tuple(F(n,5) for n in ns)
            n=[(K*x.numerator)//x.denominator for x in a[:-1]]
            n.append(K-sum(n))
            grid=tuple(F(i,K) for i in n)
            small=tuple(a[i]-grid[i] for i in range(q-1))
            error=sum((a[i]-grid[i])**2 for i in range(q))
            decomposition=sum(x*x for x in small)+sum(small)**2
            if not (min(n)>=0 and sum(n)==K and error==decomposition and error<=limit and
                    all(F(0)<=x<F(1,K) for x in small) and grid[-1]-a[-1]==sum(small)):
                raise AssertionError('Floor simplex construction or exact cover identity')
            if error>maximum:maximum=error;witness=ns
            checked+=1
        point_count+=checked
        covers.append({'q':q,'K':K,'rational_test_denominator':5,'points':checked,
                       'maximum_squared_error':rational(maximum),'witness_numerators':witness,
                       'proved_uniform_squared_bound':rational(limit)})
    roundups=[]
    for q,upper in ((4,F(7,32)),(5,F(9,32))):
        bound=F(q*(q-1),16*16)
        if upper*upper<bound:raise AssertionError('Rational radius upper bound')
        roundups.append({'q':q,'K':16,'squared_radius':rational(bound),
                         'rational_radius_upper':rational(upper),
                         'squared_margin':rational(upper*upper-bound)})
    estimate_checks=[]
    for eta,epsilon in product((F(0),F(1,100),F(1,16)),(F(0),F(1,100),F(1,32))):
        actual=(F(0),2*eta+epsilon);estimated=(eta,eta+epsilon);chosen=0
        uniform=max(abs(x-y) for x,y in zip(actual,estimated))
        residual=max(estimated)-estimated[chosen];gap=max(actual)-actual[chosen]
        if not (uniform==eta and residual==epsilon and gap==2*eta+epsilon):
            raise AssertionError('Sharp 2eta+epsilon finite instance')
        estimate_checks.append({'eta':rational(eta),'epsilon':rational(epsilon),
                                'actual':list(map(rational,actual)),
                                'estimated':list(map(rational,estimated)),
                                'chosen':chosen,'true_gap':rational(gap)})
    shift_cases=0
    for value,shift,beta,kappa in product((F(-2),F(-1),F(-1,3),F(0),F(1,5),F(2)),
                                         (F(0),F(1,7),F(2)),(F(0),F(1,10)),(F(0),F(1,4))):
        quadratic=3*value*value+3*value*shift+shift*shift
        if quadratic!=3*(value+shift/2)**2+shift*shift/4 or quadratic<0:
            raise AssertionError('Negative-value cubic shift identity')
        old=-beta*value-kappa*value**3
        new=-beta*(value+shift)-kappa*(value+shift)**3
        if new-old>-beta*shift:raise AssertionError('Dissipative upper shift')
        shift_cases+=1
    if not F(4,9)>F(1,3):raise AssertionError('Nonconcavity rational prerequisite')
    mse=F(1,10**6)*F(100)**2
    if mse!=F(1,100) or F(100)<=F(1,10):raise AssertionError('MSE is not uniform error')
    delta_upper=F(9,32);lipschitz=F(1,5);eta=F(1,100);epsilon=F(1,200);horizon=F(3,2)
    rate=lipschitz*delta_upper+2*eta+epsilon
    if rate!=F(13,160) or rate*horizon!=F(39,320):
        raise AssertionError('Illustrative beta0=0 bound arithmetic')
    return {'schema':'ndu.fixed-theta.control-grid.exact-checks.v1','passed':True,
      'scope':'Finite algebra checks supplement the general proof; no experimental or all-domain numerical claim.',
      'grid_counts':counts,'cover_cases':covers,'cover_points_checked':point_count,
      'rational_radius_roundups':roundups,'sharp_estimation_examples':estimate_checks,
      'cubic_shift_cases':shift_cases,'nonconcavity':{'proved_tanh1_lower_square':rational(F(4,9)),
        'required_square_threshold':rational(F(1,3)),'exp_tanh_evaluations':0},
      'MSE_counterexample':{'exceptional_probability':rational(F(1,10**6)),
        'pointwise_error':rational(F(100)),'MSE':rational(mse),'RMSE':rational(F(1,10))},
      'illustrative_parameters_not_fitted_to_data':{'q':5,'K':16,'delta_upper':rational(delta_upper),
        'L_H':rational(lipschitz),'eta':rational(eta),'epsilon':rational(epsilon),
        'beta0':rational(F(0)),'horizon':rational(horizon),
        'residual_rate':rational(rate),'strategy_loss_upper':rational(rate*horizon)},
      'counts':{'candidate_numeric_imports':0,'exp_log_tanh_calls':0,'models':0,'native':0,
        'targets':0,'media':0,'encoder':0,'normal_START':0,'Git_writes':0}}


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    result=run();result['source']={'bytes':Path(__file__).stat().st_size,
      'sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    raw=(json.dumps(result,sort_keys=True,ensure_ascii=True,indent=2)+'\n').encode('ascii')
    with a.output.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    if a.output.read_bytes()!=raw:raise OSError('Exact check result differs on readback')
    print(json.dumps({'passed':True,'result_bytes':len(raw),'result_sha256':hashlib.sha256(raw).hexdigest(),
      'grid_count_q5_K16':4845,'cover_points_checked':result['cover_points_checked'],
      'cubic_shift_cases':result['cubic_shift_cases'],'scientific_calls':0},sort_keys=True))


if __name__=='__main__':main()
