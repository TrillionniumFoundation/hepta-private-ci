#!/usr/bin/env python3
"""Concrete wrong-formula witnesses; Python formulas, no native mutants."""
import argparse
import json
from pathlib import Path
import struct

from corpus import MAX, Q, load_frozen_cases, oracle, output_summary, sha, trunc_div

WITNESSES = {
    'per-product-truncation-s1', 'signed-final-b0-n-1',
    'nearest-vs-truncation-s1', 'maximum-same-sign-1',
    'threshold-t16777216-delta0', 'output-boundary-s1-n1',
    'prefix-cancel-d4096-k16-s1', 'uncertainty-t0-n-1',
}


def row_terms(frame, row=0):
    d, k = struct.unpack_from('<2Q', frame, 8)
    rows = k + 2
    values = struct.unpack_from(f'<{d+rows*d+rows}q', frame, 64)
    features = values[:d]
    weights = values[d+row*d:d+(row+1)*d]
    bias = values[d+rows*d+row]
    products = [x*w for x, w in zip(features, weights)]
    return bias, products, bias*Q + sum(products)


def run(directory):
    chosen = {r['name']: r for r in load_frozen_cases(directory) if r['name'] in WITNESSES}
    assert set(chosen) == WITNESSES
    results = []
    for name in sorted(chosen):
        row = chosen[name]
        status, expected = oracle(row['frame'])
        assert output_summary(status, expected) == row['expected']
        bias, products, total = row_terms(row['frame'])
        result = {'case': name, 'input_sha256': row['input_sha256'],
                  'true_status': status, 'first_row_numerator': total}
        if name.startswith('per-product'):
            result.update(wrong_formula='bias + sum(trunc(product/Q))',
                          correct_value=trunc_div(total,Q),
                          wrong_value=bias+sum(trunc_div(p,Q) for p in products))
        elif name.startswith('signed-final'):
            result.update(wrong_formula='floor(complete_numerator/Q)',
                          correct_value=trunc_div(total,Q), wrong_value=total//Q)
        elif name.startswith('nearest'):
            a, r = divmod(abs(total),Q)
            rounded = a + int(2*r>Q or (2*r==Q and a%2==1))
            rounded = -rounded if total<0 else rounded
            result.update(wrong_formula='nearest_ties_even(complete_numerator/Q)',
                          correct_value=trunc_div(total,Q), wrong_value=rounded)
        elif name.startswith('maximum'):
            wrapped = ((total+(1<<63)) % (1<<64)) - (1<<63)
            result.update(wrong_formula='wrap i64 accumulator after every addition, then truncate',
                          correct_value=2, wrong_value=0, wrapped_numerator=wrapped,
                          wrong_score=trunc_div(wrapped,Q),
                          reason='All identical same-sign rows wrap to zero; wrong implementation accepts all rows.')
            assert wrapped == 0 and status == 2
        elif name.startswith('threshold'):
            summary = output_summary(status,expected)
            threshold = struct.unpack_from('<Q',row['frame'],24)[0]
            result.update(wrong_formula='uncertainty >= threshold',
                          correct_value=summary['abstain'],
                          wrong_value=int(summary['scores'][-1]>=threshold))
        elif name.startswith('output-boundary'):
            result.update(wrong_formula='reject abs(complete_numerator) > MAX*Q before truncation',
                          correct_value=status, wrong_value=2 if abs(total)>MAX*Q else 0,
                          truncated_score=trunc_div(total,Q))
        elif name.startswith('prefix'):
            accum, peak, first = bias*Q, abs(bias*Q), None
            for index, product in enumerate(products):
                accum += product
                peak = max(peak,abs(accum))
                if first is None and not -(1<<63)<=accum<(1<<63):
                    first=index
            result.update(wrong_formula='checked i64 complete-numerator accumulation',
                          correct_value='success',wrong_value='intermediate overflow',
                          absolute_prefix_peak=peak,first_overflow_zero_based_index=first)
            assert status==0 and first is not None and accum==total
        elif name.startswith('uncertainty'):
            _, k = struct.unpack_from('<2Q',row['frame'],8)
            _, _, uncertainty_total = row_terms(row['frame'],k+1)
            result.update(wrong_formula='reject negative uncertainty numerator before truncation',
                          correct_value=status,wrong_value=2 if uncertainty_total<0 else 0,
                          uncertainty_numerator=uncertainty_total,
                          uncertainty_score=trunc_div(uncertainty_total,Q))
        assert result['correct_value'] != result['wrong_value'], name
        result['distinguished'] = True
        results.append(result)
    return {'schema':'hepta.cell-head.semantic-controls.v1','native_mutants_executed':False,
            'scope':'Exact Python formulas on predetermined frozen corpus cases; not additional native qualification',
            'script_sha256':sha(Path(__file__).read_bytes()),
            'corpus_manifest_sha256':sha((directory/'MANIFEST.json').read_bytes()),
            'witnesses':results}


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--corpus',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    report=run(args.corpus)
    args.output.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'witnesses':len(report['witnesses']),'all_distinguished':True,
                      'native_mutants_executed':False},sort_keys=True))
