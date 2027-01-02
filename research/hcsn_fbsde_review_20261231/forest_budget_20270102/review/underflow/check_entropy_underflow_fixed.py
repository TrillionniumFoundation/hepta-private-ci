#!/usr/bin/env python3
"""Four predeclared entropy-underflow probes; no candidate modification."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import math
import sys
import mpmath as mp

CORE = Path(__file__).resolve().parents[5] / "tools/hcsn/stateful_linear_operator_20261231_r19"
sys.path.insert(0, str(CORE))
import forest_budget_feedback as candidate
import entropy_control as physical

EXPECTED = "8a4b7079a7075e6a89c6da577c862827231e41d4b23bb13781c634f06e2300c9"
CASES = [
    dict(name="ordinary_fee_dual_1e-150", temperature=1.0, fee=0.2, dual=1e-150),
    dict(name="ordinary_fee_dual_1e-160", temperature=1.0, fee=0.2, dual=1e-160),
    dict(name="ordinary_fee_dual_1e-170", temperature=1.0, fee=0.2, dual=1e-170),
    dict(name="scaled_temperature_intermediate_underflow", temperature=1e100, fee=2e99, dual=1e-80),
]

def problem(case):
    return dict(id=case['name'], origin_time=0.0, duration=0.5,
        temperature=case['temperature'], terminal_cost=0.0,
        cells=[dict(beta=0.4,diffusion=0.3,reset=0.5,refractory=1.0,
                    kind='active',coordinate=0.4,count=0)],
        hit_costs=[case['fee']], pair_costs=[], resource_weights=[1],
        resource_initial=0, resource_budget=0)

def independent_integral(p0,p1,temperature,fee,dual):
    temperature,fee,dual=map(mp.mpf,(temperature,fee,dual))
    ratio=dual/temperature
    logodds=mp.log(p1/p0)-fee/temperature
    def q(s):
        odds=mp.exp(logodds-ratio*s)
        return odds/(1+odds)
    integral=mp.quad(lambda s:s*q(s)*(1-q(s)),[0,1])
    value=temperature*ratio*ratio*integral
    q0,qa=q(mp.mpf(0)),q(mp.mpf(1))
    closed=temperature*(qa*mp.log(qa/q0)+(1-qa)*mp.log((1-qa)/(1-q0)))
    assert value>0 and abs(value-closed)/value<mp.mpf('1e-50')
    return value,q0,integral,abs(value-closed)/value

def num(value):
    return mp.nstr(value,65)

def main():
    source=CORE/'forest_budget_feedback.py'
    before=hashlib.sha256(source.read_bytes()).hexdigest()
    if before!=EXPECTED:
        raise RuntimeError('Candidate changed before the frozen four-case review')
    mp.mp.dps=430
    started=datetime.now(timezone.utc).isoformat()
    model=physical.core.ConstantClockModel(.4,.3,1.,.5,1.)
    law=physical.core.TransientLaw(model,'active',.4,.5,max_terms=8)
    masses=physical.count_probabilities(law)
    assert len(masses)==2 and min(masses)>0
    beta,diffusion,x,horizon=map(mp.mpf,(.4,.3,.4,.5))
    normal=lambda z:mp.erfc(-z/mp.sqrt(2))/2
    scale=mp.sqrt(2*diffusion*horizon)
    hit=(normal((beta*horizon-x)/scale)+mp.exp(beta*x/diffusion)
         *normal(-(beta*horizon+x)/scale))
    rows=[]
    for case in CASES:
        p=problem(case)
        wanted,q0,variance_integral,cross=independent_integral(
            mp.mpf(masses[0]),mp.mpf(masses[1]),case['temperature'],case['fee'],case['dual'])
        exact_physics,_,_,_=independent_integral(1-hit,hit,case['temperature'],case['fee'],case['dual'])
        rounded=float(wanted)
        row=dict(input=case,positive_variance_integral=num(variance_integral),
            same_physical_masses_reference=num(wanted),
            independently_evaluated_first_hit_reference=num(exact_physics),
            original_unconstrained_risk=num(q0),
            variance_integral_vs_closed_bernoulli_relative_error=num(cross),
            correctly_rounded_binary64_reference=rounded,
            exact_positive_result_representable_as_nonzero_binary64=rounded>0,
            final_reference_is_subnormal=0<rounded<sys.float_info.min)
        try:
            result=candidate.evaluate_forest_feedback(p,candidate.initial_forest_state(p),case['dual'])
            got=result['constraint_extra_cost']
            row.update(candidate_returned=True,candidate_constraint_extra_cost=got,
                candidate_partition_precision_digits=result['counters']['partition_precision_digits'],
                candidate_relative_error=num(abs(mp.mpf(got)-wanted)/wanted),
                matches_correctly_rounded_reference=got==rounded,
                ulps_from_correctly_rounded_reference=(got-rounded)/math.ulp(rounded),
                mathematical_positive_was_returned_as_zero=got==0,
                final_representable_result_lost=got==0 and rounded>0)
        except Exception as error:
            row.update(candidate_returned=False,error_type=type(error).__name__,error=str(error))
        rows.append(row)
    after=hashlib.sha256(source.read_bytes()).hexdigest()
    if before!=after:
        raise RuntimeError('Candidate changed during the frozen review')
    result=dict(kind='targeted_four_predeclared_cases_not_a_full_qualification',
        candidate_sha256=before,candidate_unchanged_during_run=True,
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        started_at_utc=started,finished_at_utc=datetime.now(timezone.utc).isoformat(),
        mp_decimal_digits=mp.mp.dps,physical_binary64_masses=masses,
        independent_high_precision_first_hit_probability=num(hit),
        exact_input_convention='mp.mpf(binary64 scalar): exact stored input values, not rounded decimal substitutes',
        reference='lambda * (delta/lambda)^2 * integral_0^1 s q_s(1-q_s) ds; independent Bernoulli KL cross-check',
        cases=rows,
        scope='Only four requested entropy arithmetic probes; no source edit, model change, rollout, or general task claim')
    path=Path(__file__).with_name('RESULT_FIXED.json')
    with path.open('x',encoding='utf-8') as stream:
        stream.write(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()
