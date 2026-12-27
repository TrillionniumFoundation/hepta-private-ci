"""One derived interval contraction for every saved old endpoint, without fitting.

Reuse the proved distance upper bound to enclose the same local stationary
point more tightly. Exactly three fixed-purpose interval evaluations; no
sampling, native calls, trajectory, or acceptance/adoption of parameters.
"""
from decimal import Decimal as D
from fractions import Fraction as F
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import time

BASE=Path('/tmp/hepta-cell-222d-t6-stationarity-review')
INPUT=BASE.with_suffix('.json')
SOURCE=BASE.with_suffix('.py')
initial_bytes=INPUT.read_bytes()
record=json.loads(initial_bytes)
spec=importlib.util.spec_from_file_location('independent_static_polynomial',SOURCE)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
resource.setrlimit(resource.RLIMIT_CPU,(10,10))
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))
start_cpu,start_wall=time.process_time(),time.perf_counter()
old=json.loads((module.SOURCE/'REGRESSION_INPUTS.json').read_text())
model=module.KnownPolynomial()
results=[]
for endpoint in record['old_endpoint_diagnostics']:
    seed=endpoint['seed'];q=endpoint['q32'];certificate=endpoint['local_certificate']
    assert certificate['unique_interior_stationary_point_certified']
    distance=F(D(certificate['distance_to_unique_local_maximum'][1]))
    scaled=distance*module.S
    radius_q=(scaled.numerator+scaled.denominator-1)//scaled.denominator
    radius=F(radius_q,module.S);t=F(q,module.S)
    prior_left,prior_right=map(F,certificate['domain'])
    assert prior_left<=t-radius<=t+radius<=prior_right
    model.register('old',seed,old['worlds'][str(seed)])
    enclosure=model.evaluate('old',seed,t-radius,t+radius)
    lower,upper=enclosure[2]
    assert upper<0
    mu=upper.copy_negate();lipschitz=lower.copy_negate()
    g0,g1=map(D,endpoint['tied_KKT_residual'])
    refined_distance=(module.LO.divide(g0,lipschitz),module.HI.divide(g1,mu))
    gap=(module.LO.divide(module.LO.multiply(g0,g0),module.HI.multiply(D(2),lipschitz)),
         module.HI.divide(module.HI.multiply(g1,g1),module.LO.multiply(D(2),mu)))
    result={'seed':seed,'radius_q32':radius_q,'domain':[str(t-radius),str(t+radius)],
            'root_containment':'Inherited from previous rigorous distance upper bound and outward Q32 radius ceiling',
            'second_derivative_enclosure':module.encoded(enclosure[2]),
            'mu_lower':str(mu),'L_upper':str(lipschitz),
            'distance_to_same_unique_local_maximum':module.encoded(refined_distance),
            'local_maximum_utility_gap':module.encoded(gap),
            'maximum_possible_local_improvement_below_exact_floor':gap[1]<D('1e-12')}
    endpoint['derived_interval_refinement']=result
    results.append(result)
record['derived_refinement']={'status':'passed','rule':'Exactly once for all three old endpoints: ceil(previous proved distance upper * 2^32) defines an enclosing Q32 radius; tighten only its curvature bound',
    'prior_report_sha256':hashlib.sha256(initial_bytes).hexdigest(),
    'initial_cover_remains_recorded':True,'refinement_is_post_hoc_static_math':True,
    'unique_interval_evaluations':len(model.cache),'saved_world_evaluations':model.world_evaluations,
    'combined_unique_point_or_interval_evaluations':record['evaluation_cost']['unique_point_or_interval_evaluations']+len(model.cache),
    'combined_saved_world_evaluations':record['evaluation_cost']['saved_world_evaluations']+model.world_evaluations,
    'native_calls':0,'training_updates':0,'new_worlds_generated':0,
    'diagnostic_cost':{'cpu_seconds':time.process_time()-start_cpu,'wall_seconds':time.perf_counter()-start_wall},
    'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'primary_checker_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest()}
assert record['derived_refinement']['combined_unique_point_or_interval_evaluations']<=465
assert record['derived_refinement']['combined_saved_world_evaluations']<=5580
assert all(r['maximum_possible_local_improvement_below_exact_floor'] for r in results)
INPUT.write_text(json.dumps(record,indent=2,sort_keys=True,allow_nan=False)+'\n')
print(json.dumps({'refined':results,'cost':record['derived_refinement']},indent=2))
