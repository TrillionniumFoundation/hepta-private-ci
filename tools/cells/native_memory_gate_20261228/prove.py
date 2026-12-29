"""Exact rational proof obligations, independent of the HIA instruction list."""
from fractions import Fraction as F
import hashlib
import json
import struct
from codec import P, ROOT, S, D, W, B, nearest_even, probes


def ratio(x):
    x=F(x)
    return str(x.numerator)+'/'+str(x.denominator)


def prove():
    model_path=ROOT/'research/cell_rsi_audit_20261228/memory_hold/TRAINED_MODEL.json'
    model_raw=model_path.read_bytes()
    assert hashlib.sha256(model_raw).hexdigest()==P['model_sha256']
    model=json.loads(model_raw)
    raw_parameters=model['gate']['weight']+[model['gate']['bias']]
    actual_hex=[struct.pack('<f',x).hex() for x in raw_parameters]
    assert actual_hex==P['f32_little_endian_hex']
    exact=[F(struct.unpack('<f',bytes.fromhex(h))[0]) for h in actual_hex]
    assert exact==[F(x,D) for x in list(W)+[B]]
    assert all(F(x)==y for x,y in zip(raw_parameters,exact))
    assert list(P['weights'])==raw_parameters[:3] and P['bias']==raw_parameters[3]
    bound=S*(sum(abs(w) for w in W)+abs(B))
    assert bound==P['absolute_score_bound'] < int(P['i64_max'])
    assert P['scaled_bias']==B*S
    error=F(sum(abs(w) for w in W),2*D*S)
    assert error==F(P['quantization_logit_error'])
    tie_cases=[(F(n,2),nearest_even(F(n,2))) for n in range(-9,10,2)]
    assert [y for x,y in tie_cases]==[-4,-4,-2,-2,0,0,2,2,4,4]
    plan=json.loads((model_path.parent/'PLAN.json').read_text())
    radius=F(1,40)+F(1,1 << 23)
    u=F(1,1 << 24)
    gamma=6*u/(1-6*u)
    boxes={}
    for name in ('write','hold','query'):
        centers=[F(struct.unpack('<f',struct.pack('<f',x))[0])
                 for x in plan['input_contract'][name+'_code']]
        assert all(abs(c)+radius < 1 for c in centers)
        middle=exact[3]+sum(w*c for w,c in zip(exact[:3],centers))
        width=radius*sum(abs(w) for w in exact[:3])
        low,high=middle-width,middle+width
        magnitude=abs(exact[3])+sum(abs(w)*(abs(c)+radius) for w,c in zip(exact[:3],centers))
        float_error=gamma*magnitude+F(6,1 << 149)/(1-6*u)
        native=(low-error,high+error)
        float_interval=(low-float_error,high+float_error)
        expected=1 if name=='write' else 0
        assert (native[0]>0 and float_interval[0]>0) if expected else (native[1]<0 and float_interval[1]<0)
        boxes[name]=dict(center=[ratio(c) for c in centers],radius=ratio(radius),
            real_affine_interval=[ratio(low),ratio(high)],native_quantized_interval=[ratio(x) for x in native],
            standard_f32_affine_error=ratio(float_error),standard_f32_affine_interval=[ratio(x) for x in float_interval],
            expected_gate=expected,minimum_native_margin=float(native[0] if expected else -native[1]))
    return dict(schema='hepta.native-memory-gate.rational-proof.v1',
        model_sha256=P['model_sha256'],parameter_bits=actual_hex,weight_denominator=D,
        integer_weights=list(W),integer_bias=B,input_scale=S,scaled_bias=B*S,
        every_product_and_partial_sum_absolute_bound=bound,i64_max=str((1 << 63)-1),
        global_exact_score_interval=[B*S-S*sum(abs(w) for w in W),B*S+S*sum(abs(w) for w in W)],
        input_error_bound=ratio(F(1,2*S)),logit_error_bound=ratio(error),
        nearest_even_negative_and_positive_half_cases=[[ratio(x),y] for x,y in tie_cases],
        engineering_probe_count=len(probes()),boxes=boxes,
        whole_domain_f32_sigmoid_equivalence=False,weights_retrained_or_quantized=False,
        numeric_proof_scope='Exact rational input quantization and integer HIA-source arithmetic. No independent machine-code refinement theorem.',
        f32_box_scope='Ordinary IEEE round-to-nearest F32 affine operations, at most three products and three sums; includes a conservative absolute subnormal allowance. No universal libm sigmoid theorem.')


if __name__=='__main__':
    print(json.dumps(prove(),sort_keys=True,indent=2))
