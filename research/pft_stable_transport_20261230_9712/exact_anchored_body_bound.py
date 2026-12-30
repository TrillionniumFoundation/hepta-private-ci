"""Exact necessary inequality for a declared anchored-real finite-feature model.

Uses no private alpha. No model/native forward, candidate fit, or protocol edit.
GELU derivative magnitude is bounded analytically by the rational 5/4.
"""

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path

import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def exact(value):
    return Fraction.from_float(float(value))


def sqrt_upper(value, bits=96):
    scaled_numerator=value.numerator*(1<<(2*bits))
    rounded=(scaled_numerator+value.denominator-1)//value.denominator
    root=math.isqrt(rounded)
    if root*root<rounded: root+=1
    upper=Fraction(root,1<<bits)
    if upper*upper<value: raise ArithmeticError('Invalid exact square-root bound')
    return upper


def norm_upper(values):
    return sqrt_upper(sum((x*x for x in values),Fraction(0)))


def rational(value):
    return {'numerator':str(value.numerator),'denominator':str(value.denominator)}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--input',default='/tmp/hepta_pft_stable_9712/gelu_inputs/LAYA_GELU_INPUTS.private.npz')
    parser.add_argument('--protocol',default='/tmp/hepta_pft_worktree_9712/research/pft_stable_transport_20261230_9712/GELU_PROTOCOL.json')
    parser.add_argument('--private-output',default='/tmp/hepta_pft_stable_9712/body_bound.private/anchored_body_bound.private.json')
    parser.add_argument('--output')
    args=parser.parse_args()
    input_hash,protocol_hash=sha(args.input),sha(args.protocol)
    protocol=json.loads(Path(args.protocol).read_text())
    if input_hash!='e50855d23abb9c3e69af82bada9d10b4a902abe808794efdd8e2ad1f82a73592' or protocol['input_sha256']!=input_hash:
        raise ValueError('Pinned input mismatch')
    with np.load(args.input,allow_pickle=False) as d:
        h=d['h1'].reshape(42,768).copy();hidden=d['h3'].reshape(42,768).copy();w=d['head'].copy()
        slots=d['target_slots'].copy();base=d['base_w3'].copy();aa=d['a3'][0].copy();bb=float(d['b3'][0,0])
        body_scale=float(d['body_scale']);head_scale=float(d['head_scale'])
    if body_scale!=protocol['body_scale'] or head_scale!=protocol['head_scale']: raise ValueError('Scale mismatch')
    pairs=[(7*g+int(slots[g]),7*g+c) for g in range(6) for c in range(7) if c!=slots[g]]
    differences=np.stack([hidden[t]-hidden[c] for t,c in pairs])
    numerical_rhs=-(differences@w)
    ratios=np.maximum(numerical_rhs,0)/np.linalg.norm(differences,axis=1)
    selected=int(np.argmax(ratios));target,competitor=pairs[selected]
    row=[exact(x)-exact(y) for x,y in zip(hidden[target],hidden[competitor])]
    prior=[exact(x) for x in w]
    numerator=-sum((x*y for x,y in zip(row,prior)),Fraction(0))
    v_upper=norm_upper(row)
    feature_upper=norm_upper([exact(x) for x in h[target]])+norm_upper([exact(x) for x in h[competitor]])
    head4_upper=norm_upper(prior[:4])
    old_real=[exact(x)+exact(bb)*exact(y) for x,y in zip(base,aa)]
    center_drift=sum((abs(x-y) for x,y in zip(prior,old_real)),Fraction(0))
    rows,private_rows=[],[]
    for family in ('head_only','body_only','joint'):
        for radius in protocol['radii']:
            limit=float(radius+protocol['stored_budget_atol']+protocol['stored_budget_rtol']*radius)
            body_cap=exact(body_scale)*exact(limit) if family!='head_only' else Fraction(0)
            head_cap=(exact(head_scale)*exact(limit) if family!='body_only' else Fraction(0))+center_drift
            upper=head_cap*v_upper+Fraction(5,4)*feature_upper*(head4_upper+head_cap)*body_cap
            excluded=bool(numerator>0 and numerator>upper)
            rows.append(dict(family=family,normalized_radius=radius,declared_radius_limit=limit,
                head_center_drift_l1_upper=float(center_drift),body_cap=float(body_cap),head_cap=float(head_cap),
                required_margin_gain=float(numerator),permitted_gain_upper=float(upper),
                signed_gap=float(numerator-upper),exact_necessary_inequality_excludes_all_targets=excluded))
            private_rows.append(dict(family=family,radius_float_hex=float(radius).hex(),
                numerator=rational(numerator),upper=rational(upper),body_cap=rational(body_cap),
                head_cap=rational(head_cap),strict_comparison=excluded))
    private_path=Path(args.private_output);private_path.parent.mkdir(parents=True,exist_ok=True)
    private=dict(schema='hepta.anchored_body_bound.private.v1',input_sha256=input_hash,protocol_sha256=protocol_hash,
        selected_pair_index=selected,target_flat_index=target,competitor_flat_index=competitor,
        numerator=rational(numerator),v_norm_upper=rational(v_upper),feature_norm_sum_upper=rational(feature_upper),
        head4_norm_upper=rational(head4_upper),head_center_drift_l1=rational(center_drift),records=private_rows)
    private_path.write_text(json.dumps(private,indent=2)+'\n')
    result=dict(schema='hepta.anchored_body_bound.v1',source_sha256=sha(__file__),input_sha256=input_hash,
        protocol_sha256=protocol_hash,private_receipt_sha256=sha(private_path),
        derivative_bound='abs(GELU derivative) < 5/4; Phi<=1 and 2*pi*e>16.',
        norm_bounds='Exact rational upper square roots at 96 fractional binary bits; every squared bound rechecked.',
        scope='Real GELU-difference model anchored at supplied F64 H3 and preactivation, captured H1 fixed. Original stored head center drift included. Does not verify native arithmetic or full-real base-graph equivalence.',
        budget_scope='Declared ideal normalized physical ball including numeric tolerance; does not prove that arbitrary floating budget diagnostics equal exact real membership.',
        recovered_or_lost_alpha_used=False,new_candidate_fit=False,native_forward_performed=False,
        records=rows,input_and_protocol_unchanged=sha(args.input)==input_hash and sha(args.protocol)==protocol_hash,
        raw_features_weights_or_private_pair_identity_published=False)
    out=Path(args.output) if args.output else Path(__file__).with_name('exact_anchored_body_bound_results.json')
    out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(output=str(out),private_receipt_sha256=result['private_receipt_sha256'],records=rows),indent=2))


if __name__=='__main__':
    main()
