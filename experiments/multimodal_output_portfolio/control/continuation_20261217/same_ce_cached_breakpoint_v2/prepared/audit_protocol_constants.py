"""Fixed integer/rational arithmetic, not a DP or line-search implementation."""
import json
from fractions import Fraction as F
from pathlib import Path

checks = []
def need(name, ok):
    checks.append({'name': name, 'passed': bool(ok)})
    if not ok:
        raise ValueError(name)

D=3377596642099200000
H=1024*D
S=2**202
need('D_domain', 0<D<2**62)
need('H_exact', H==3458658961509580800000<2**72)
need('S_grid', S==1024*2**192)
need('delta_b_bound', 2*H<2**73)
need('lambda_numerator_bound', S*H<2**274)
need('lambda_denominator_bound', S*2*H<2**275)
need('mixture_occupancy_denominator', 1024*2*H<2**83)
need('mixture_quality_denominator', H*2*H<2**145)
need('leaf_D_cancellation', H//D==1024 and H%D==0)
need('two_depth_extra', (2*16)**2==2**10)
need('node_denominator_bound', S*2*H*2**10<2**285)
need('normalized_node_numerator_bound', 45*4*(2**16+1)*S*2*H*2**10<2**320)
need('four_root_aggregate_bound', 8*S*(2*H)**4<2**497)
need('old_dyadic_denominator_divides', (S*H)%(256*H)==0)
need('log_argument_bit_bound', 497+14+1==512)
need('binary_temporary_room', 2*512+1<2048)
need('new_DP_cap', 2*4*(1+32)==264)
need('new_log_cap', 1+2*2==5)

al, ah = F(1,5), F(4,5)
gl, gh = F(1,2), F(-1,2)
li=(ah-al)/(gl-gh)
theta=-gh/(gl-gh)
value=al+li*gl
need('toy_intersection_lambda', li==F(3,5))
need('toy_equal_lines', value==ah+li*gh==F(1,2))
need('toy_mixing_weight', theta==F(1,2))
need('toy_zero_mixed_slope', theta*gl+(1-theta)*gh==0)
need('toy_mixed_cost_equals_line', theta*al+(1-theta)*ah==value)
need('third_line_can_defeat_intersection', F(2,5)<value)
need('third_line_does_not_defeat_low_endpoint', al<F(2,5))
need('third_line_does_not_defeat_high_endpoint', ah+F(6,5)*gh<F(2,5))
need('other_floor_not_implied', theta*1+(1-theta)*0<F(3,4))

out={'schema':'same-ce-breakpoint-control-constants-v1','scope':'pure fixed arithmetic only; no new DP/exp/log/model','count':len(checks),'all_passed':all(x['passed'] for x in checks),'checks':checks}
(Path(__file__).resolve().parent/'CHECKS.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:out[k] for k in ['count','all_passed']}))
