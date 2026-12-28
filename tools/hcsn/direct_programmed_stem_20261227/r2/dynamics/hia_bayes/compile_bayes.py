"""Compile the fixed R2 event weights to an explicit Q24 HIA Bayes update."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from .. import core

SCALE = 1 << 24
MODEL = "969f3d6390ee70eda825e8be50d85648d719edceb1451aabbee32af8de00a2d6"
PROTECTED = "d4d53c80750fde8bce43fdd0290d9fd72b771b3f3becd7d3e9700040c1db53a0"


def oracle(weights, ready, action, observation):
    """Independent rational interpretation of all declared rounding sites."""
    if any(type(v) is not int for v in (ready, action, observation)):
        raise ValueError("integer arguments required")
    if not 0 <= ready <= SCALE or action not in (0, 1) or observation not in (0, 1):
        raise ValueError("arguments outside the frozen Q24 profile")
    p = (SCALE - ready, ready)
    w = weights[action][observation]
    joint = []
    for j in range(2):
        exact = sum(Fraction(p[i] * w[i][j], SCALE) for i in range(2))
        rounded = exact + Fraction(1, 2)
        joint.append(rounded.numerator // rounded.denominator)
    exact = Fraction(joint[1] * SCALE, sum(joint)) + Fraction(1, 2)
    return exact.numerator // exact.denominator


def source(weights):
    lines = ["hia-asm.v1 hepta.hia.program.v8 hcsn_bayes_r2_q24_v1", "exports(update_bayes)",
             "fn update_bayes(ready:u64,action:u64,observation:u64) -> (u64) effects(trap) entry(entry)",
             "block entry(ready:u64,action:u64,observation:u64)",
             f'  limit:u64 = const() {{"value":{SCALE}}}', '  one:u64 = const() {"value":1}',
             "  valid_r:bool = compare.le(ready,limit)", "  valid_a:bool = compare.le(action,one)",
             "  valid_o:bool = compare.le(observation,one)", "  valid_ra:bool = bool.and(valid_r,valid_a)",
             "  valid:bool = bool.and(valid_ra,valid_o)",
             "  branch valid calculate(ready,action,observation) invalid()",
             "block calculate(r:u64,a:u64,o:u64)", f'  scale:u64 = const() {{"value":{SCALE}}}',
             f'  half:u64 = const() {{"value":{SCALE//2}}}', '  two:u64 = const() {"value":2}',
             '  zero:u64 = const() {"value":0}', "  a_zero:bool = compare.eq(a,zero)",
             "  o_zero:bool = compare.eq(o,zero)"]
    for k in range(4):
        i, j = divmod(k, 2)
        for a in range(2):
            for o in range(2):
                lines.append(f'  c{k}_{a}{o}:u64 = const() {{"value":{weights[a][o][i][j]}}}')
        lines.extend([f"  c{k}_hold:u64 = select(o_zero,c{k}_00,c{k}_01)",
                      f"  c{k}_emit:u64 = select(o_zero,c{k}_10,c{k}_11)",
                      f"  w{k}:u64 = select(a_zero,c{k}_hold,c{k}_emit)"])
    lines.append("  not_ready:u64 = int.sub.checked(scale,r)")
    for j in range(2):
        lines.extend([f"  left{j}:u64 = int.mul.checked(not_ready,w{j})",
                      f"  right{j}:u64 = int.mul.checked(r,w{2+j})",
                      f"  sum{j}:u64 = int.add.checked(left{j},right{j})",
                      f"  rounded{j}:u64 = int.add.checked(sum{j},half)",
                      f"  joint{j}:u64 = int.div.checked(rounded{j},scale)"])
    lines.extend(["  denominator:u64 = int.add.checked(joint0,joint1)",
                  "  scaled:u64 = int.mul.checked(joint1,scale)",
                  "  twice_scaled:u64 = int.mul.checked(scaled,two)",
                  "  round_numerator:u64 = int.add.checked(twice_scaled,denominator)",
                  "  twice_denominator:u64 = int.mul.checked(denominator,two)",
                  "  result:u64 = int.div.checked(round_numerator,twice_denominator)",
                  "  ret(result)", "block invalid()", "  trap bounds", "end"])
    return "\n".join(lines)+"\n"


def build(skill_directory, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    skill = core.load_skill(skill_directory)
    if skill.model_digest != MODEL or skill.protected_digest != PROTECTED:
        raise ValueError("only the fixed R2 base law is admitted by this compiler")
    weights = [[[[round(Fraction.from_float(float(v)) * SCALE) for v in row] for row in event]
                for event in action] for action in skill.event_weights]
    flat = [v for action in weights for event in action for row in event for v in row]
    assert len(flat) == 16 and all(type(v) is int and 0 <= v <= SCALE for v in flat)
    rows = [sum(row) for action in weights for event in action for row in event]
    assert min(rows) >= SCALE//16 and max(rows) <= SCALE
    exact_weights = [Fraction.from_float(float(v)) for v in skill.event_weights.reshape(-1)]
    maximum_weight_error = max(abs(Fraction(q,SCALE)-v) for q,v in zip(flat,exact_weights))
    epsilon = maximum_weight_error + Fraction(1,2*SCALE)
    minimum_likelihood = min(sum(Fraction.from_float(float(v)) for v in row)
                             for action in skill.event_weights for event in action for row in event)
    assert minimum_likelihood > 2*epsilon
    local_error_bound = epsilon/(minimum_likelihood-2*epsilon) + Fraction(1,2*SCALE)
    source_text = source(weights)
    profile = dict(schema="hcsn.hia.bayes-q24.profile.v1", model_digest=MODEL,
                   protected_digest=PROTECTED, fixed_core_sha256=hashlib.sha256(Path(core.__file__).read_bytes()).hexdigest(),
                   source_state_weights_sha256=hashlib.sha256((Path(skill_directory)/"state_weights.npz").read_bytes()).hexdigest(),
                   scale=SCALE, event_weights_q24=weights, input_names=["ready_q24","action","observation"],
                   input_domain=dict(ready_q24=[0,SCALE],action=[0,1],observation=[0,1]),
                   output="ready probability in Q24", weight_rounding="nearest; ties to even",
                   joint_rounding="nearest Q24 after each Q48 dot; ties toward positive infinity",
                   ratio_rounding="nearest Q24; ties toward positive infinity", arithmetic="checked u64",
                   source_sha256=hashlib.sha256(source_text.encode()).hexdigest(),
                   generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   operation_count=sum(" = " in line for line in source_text.splitlines()),
                   canonical_model_time_units=True, production_adoption=False,
                   scope="explicit quantized frozen-law profile; no full-model HIA or exact-FP64 equivalence claim")
    proof = dict(schema="hcsn.hia.bayes-q24.source-bounds.v1", covered_valid_inputs=4*(SCALE+1),
                 scalar_type_bits=64, scale=SCALE, weight_min=min(flat),weight_max=max(flat),
                 minimum_quantized_row_mass=min(rows), maximum_quantized_row_mass=max(rows),
                 dot_product_upper_bound=SCALE*SCALE,
                 rounded_dot_numerator_upper_bound=SCALE*SCALE+SCALE//2,
                 joint_q24_upper_bound=SCALE, denominator_upper_bound=2*SCALE,
                 denominator_lower_bound=min(rows)-1,
                 normalized_round_numerator_upper_bound=2*SCALE*SCALE+2*SCALE,
                 doubled_denominator_upper_bound=4*SCALE,
                 all_intermediates_below_2_to_50=True, maximum_weight_error=str(maximum_weight_error),
                 joint_probability_error_bound=str(epsilon), minimum_real_likelihood=str(minimum_likelihood),
                 local_absolute_probability_error_bound_rational=str(local_error_bound),
                 local_absolute_probability_error_bound=float(local_error_bound),
                 theorem="For every admitted R,a,o, both joints have error<=epsilon; ratio error<=epsilon/(eta-2epsilon)+1/(2S).",
                 reference="real arithmetic interpretation of stored FP64 event coefficients; actual FP64 rounding separately measured",
                 source_arithmetic_bound_only=True, all_input_native_refinement_proved=False)
    grid = sorted(set([k*SCALE//64 for k in range(65)] + list(range(8))
                     + [SCALE-k for k in range(8)] + [1<<k for k in range(24)]
                     + [SCALE-(1<<k) for k in range(24)]))
    cases = [dict(function="update_bayes", arguments=[r,a,o],
                  expected=dict(status="returned",values=[oracle(weights,r,a,o)]))
             for r in grid for a in range(2) for o in range(2)]
    bad = [[SCALE+1,0,0],[SCALE+1,1,1],[(1<<64)-1,0,0],[SCALE//2,2,0],
           [SCALE//2,0,2],[SCALE//2,2,2],[0,(1<<64)-1,1],
           [SCALE,1,(1<<64)-1],[(1<<64)-1]*3]
    cases += [dict(function="update_bayes",arguments=x,expected=dict(status="trapped")) for x in bad]
    assert len(cases)<=512
    workload = dict(schema="hepta.hia.agent.workload.v1",cases=cases,warmup_iterations=0,repetitions=1)
    objective = dict(schema="hepta.hia.agent.objective.v1",metric="artifact_bytes",
                     required_claims=["core_admission","encoding_check"],allow_unchanged=True,
                     min_improvement_ratio=0,require_net_benefit=False)
    costs = dict(schema="hepta.hia.agent.cost-policy.v1",external_costs=dict(model_tokens=None,
                 model_wall_ns=None,discovery_wall_ns=None),external_costs_complete=False,
                 expected_invocations="512")
    for name,obj in (("profile.json",profile),("source_bounds.json",proof),("workload.json",workload),
                     ("objective.json",objective),("cost_policy.json",costs)):
        (output/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")
    (output/"bayes.hiaasm").write_text(source_text)
    print(json.dumps(dict(profile=profile,bounds=proof,valid_cases=len(cases)-len(bad),invalid_cases=len(bad)),indent=2))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    build(args.skill,args.output)
