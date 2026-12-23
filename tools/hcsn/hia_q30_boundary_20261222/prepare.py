"""Freeze exact Q30 workloads and rational enclosures of external exp coefficients."""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import random

S = 1 << 30
HALF = S // 2
SEED = 20261222

def exact_step(b, t, a):
    if any(type(x) is not int or not 0 <= x <= S for x in (b, t, a)):
        raise ValueError('Q30 inputs require exact integers in the inclusive box')
    q = S-a
    left, right = q*b, a*t
    total, rounded = left+right, left+right+HALF
    assert 0 <= q <= S and max(left, right, total) <= S*S
    assert 0 <= rounded <= S*S+HALF < 1 << 63
    out = rounded // S
    assert 0 <= out <= S
    return out

def fraction_record(v):
    return dict(numerator=str(v.numerator), denominator=str(v.denominator))

def decimal_text(v):
    with localcontext() as ctx:
        ctx.prec = 90
        return str(Decimal(v.numerator)/Decimal(v.denominator))

def alpha_enclosure(x):
    if x == 0:
        lo = hi = Fraction(0)
    else:
        # For 0 < x <= 1/5 the alternating terms decrease strictly.
        assert 0 < x <= Fraction(1, 5)
        term, partial = Fraction(1), Fraction(0)
        for k in range(1, 33):
            term *= x/k
            partial += term if k % 2 else -term
        lo, hi = partial, partial+term*x/33
    midpoint = (lo+hi)/2
    def half_up(v):
        return (v*S+Fraction(1, 2)).numerator // (v*S+Fraction(1, 2)).denominator
    low_a, high_a = half_up(lo), half_up(hi)
    assert low_a == high_a
    a = low_a
    quantization = abs(Fraction(a, S)-midpoint)
    precompute = (hi-lo)/2
    assert quantization <= Fraction(1, 2*S)
    return dict(x=fraction_record(x), alpha_lower=fraction_record(lo),
        alpha_upper=fraction_record(hi), alpha_midpoint=fraction_record(midpoint),
        alpha_midpoint_decimal=decimal_text(midpoint), A=a, S=S,
        precompute_error_bound=fraction_record(precompute),
        quantization_error=fraction_record(quantization),
        total_coefficient_error_bound=fraction_record(precompute+quantization),
        precompute_error_bound_decimal=decimal_text(precompute),
        quantization_error_decimal=decimal_text(quantization),
        total_coefficient_error_bound_decimal=decimal_text(precompute+quantization),
        interval_rounds_uniquely=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir()
    coefficients = [alpha_enclosure(Fraction(i,20)) for i in range(5)]
    manifest = dict(schema='hepta.hcsn.q30.exp-coefficients.v1',
        scope='outside-native precomputation; native kernel accepts frozen A, not exp',
        relaxation_exact='2', absolute_stage_times_exact=['0','1/40','1/20','3/40','1/10'],
        reference_x_scope='exact rational design times, with separate binary64 clock/exp observations',
        proof='32-term even lower and 33-term odd upper alternating Taylor sums for 1-exp(-x)',
        rounding='nearest integer with ties upward; unique exact-alpha rounding proved by rational interval',
        coefficients=coefficients)
    cases, labels = [], []
    def add(b,t,a,label):
        cases.append(dict(function='relax_q30', arguments=[b,t,a],
            expected=dict(status='returned', values=[exact_step(b,t,a)])))
        labels.append(label)
    for b,t,a in itertools.product((0,1,S//2,S-1,S), repeat=3):
        add(b,t,a,'endpoint_grid')
    # Exactly-half and immediately adjacent fractional weighted positions.
    for b,t in ((0,1),(1,0),(S-1,S),(S,S-1)):
        for a in (S//2-1,S//2,S//2+1):
            add(b,t,a,'half_tie_adjacent')
    for bad in (S+1, 2*S, (1 << 53)-1):
        for index in range(3):
            values = [S//3,2*S//3,coefficients[-1]['A']]
            values[index] = bad
            cases.append(dict(function='relax_q30', arguments=values, expected=dict(status='trapped')))
            labels.append('out_of_box_guard')
    rng = random.Random(SEED)
    for _ in range(128):
        add(*(rng.randrange(S+1) for _ in range(3)), 'fixed_random')
    state = S//7
    for index in range(128):
        target = 0 if index % 31 < 15 else S
        a = coefficients[1+index%4]['A']
        add(state,target,a,'declared_chained_path')
        state = exact_step(state,target,a)
    workload = dict(schema='hepta.hia.agent.workload.v1',cases=cases,
        warmup_iterations=0,repetitions=1)
    assert len(cases) <= 512
    protocol = dict(schema='hepta.hcsn.q30.native-qualification.v1',scale=S,
        source_sha256=hashlib.sha256((Path(__file__).parent/'kernel.hiaasm').read_bytes()).hexdigest(),
        workload_cases=len(cases), workload_labels=labels, random_seed=SEED,
        native_reference='Python arbitrary-precision integers with explicit u64 range guards',
        tool_evaluation_scope='finite cases under installed HIA direct-x86-64 and native runner',
        supplemental_long_sequences=dict(length=4096,
            names=['constant_mid_target','alternating_box_targets','piecewise_target',
                   'zero_alpha','full_alpha','unit_quantum_alpha','varying_frozen_alpha'],
            native_feedback=True,compare='exact Python integer and separately bounded binary64 recurrence',
            floating_reference='external frozen exp coefficient intervals; never computed in HIA'),
        no_real_data=True,no_training=True,no_adoption=True,
        no_C1_or_BP_native_claim=True,no_speedup_claim=True)
    docs = {'COEFFICIENTS.json':manifest,'WORKLOAD.json':workload,'PROTOCOL.json':protocol}
    result={}
    for name, doc in docs.items():
        data=(json.dumps(doc,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
        (args.out/name).write_bytes(data)
        result[name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
    result['source_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    print(json.dumps(result,sort_keys=True))

if __name__ == '__main__':
    main()
