"""Verify only geometry-backed constants; no fitting or new panel access."""
from fractions import Fraction
import argparse
import hashlib
import json
import math
from pathlib import Path

EXPECTED = '56d9ae291f4d13c6bf7fdf86b20860ca58bd71245ea8f343a124f24ca5dbe681'

def rat(x):
    return Fraction(int(x['numerator']),int(x['denominator']))

def rec(x):
    return {'numerator':str(x.numerator),'denominator':str(x.denominator),
            'approximate_F64':float(x)}

def main(args):
    raw=args.geometry.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==EXPECTED
    data=json.loads(raw)
    ratios=[rat(c['stored_radius_squared'])/rat(c['exact_norm_squared'])
            for c in data['cells']]
    assert len(ratios)==33 and all(0<x<Fraction(49,625) for x in ratios)
    denominator_factors=[rat(c['exact_norm_squared'])/
                        Fraction.from_float(c['F64_norm_squared'])
                        for c in data['cells']]
    assert all(x>0 for x in denominator_factors)
    common=min(denominator_factors)
    bounds={}
    for t in (Fraction(1,100),Fraction(1,10)):
        zeta=(1-t*t)**2*(1-Fraction(7,25)*t)
        bounds[str(t)]={'epsilon_divided_by_radius':rec(t),
                       'ideal_norm_amplitude_lower_factor':rec(zeta),
                       'stored_denominator_lower_factor':rec(zeta*common)}
    output={'schema':'pft.local-field.conditional-scope.v1',
            'geometry_result_sha256':EXPECTED,'strict_ratio_upper_bound':rec(Fraction(49,625)),
            'all_radius_over_norm_strictly_below_7_over_25':True,
            'maximum_exact_radius_squared_over_norm_squared':rec(max(ratios)),
            'minimum_exact_norm_over_stored_norm':rec(common),'bounds':bounds,
            'probability_guarantee_evaluated':False,'full_vocab_lipschitz_constants_available':False,
            'iid_zero_trigger_example':{'n':64,'delta':.05,
                'upper_support_probability_F64':-math.expm1(math.log(.05)/64),
                'applicable_to_current_fixed_corpus_protocol':False},
            'candidate_fits':0,'model_calls':0,'third_panel_reads':0}
    with args.output.open('x') as f:
        json.dump(output,f,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps(output,allow_nan=False))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--geometry',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    main(p.parse_args())
