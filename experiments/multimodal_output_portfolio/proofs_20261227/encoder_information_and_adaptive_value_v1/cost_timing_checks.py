"""Exact checks of inside versus outside cost placement, with F(y)=2y."""
from fractions import Fraction as Q
from pathlib import Path
import json

c = Q(3, 8)
static = Q(1, 2)/2
inside = (1-c)/2
outside = Q(1, 2)-c
assert (static, inside, outside) == (Q(1, 4), Q(5, 16), Q(1, 8))
assert inside > static > outside
result = {'schema':'ndu.cost-timing-exact-example.v1', 'passed':True,
          'rho':'1','kappa':'0','cost':str(c),'static':str(static),
          'inside_cost_value':str(inside),'outside_cost_value':str(outside),
          'inside_threshold':'1/2','outside_threshold':'1/4',
          'model_calls':0,'original_target_reads':0}
(Path(__file__).parent/'COST_TIMING_RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
