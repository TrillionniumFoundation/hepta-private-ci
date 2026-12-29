"""Exact-rational posthoc logit bounds; no learning or new generated samples."""
from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct

BASE = Path(__file__).resolve().parent


def exact_f32(value):
    rounded = struct.unpack('<f', struct.pack('<f', value))[0]
    return F.from_float(rounded)


def encoded(value):
    with localcontext() as context:
        context.prec = 40
        decimal = str(Decimal(value.numerator) / Decimal(value.denominator))
    return dict(numerator=str(value.numerator), denominator=str(value.denominator),
                decimal_approximation=decimal)


def main():
    raw = (BASE/'TRAINED_MODEL.json').read_bytes()
    artifact = json.loads(raw)
    seal = json.loads((BASE/'TRAINING_SEAL.json').read_text())
    model_sha = hashlib.sha256(raw).hexdigest()
    assert seal['model_sha256'] == model_sha
    gate = artifact['gate']
    w, b = [exact_f32(v) for v in gate['weight']], exact_f32(gate['bias'])
    assert all(F.from_float(v) == r for v, r in zip(gate['weight'], w))
    assert F.from_float(gate['bias']) == b
    plan = json.loads((BASE/'PLAN.json').read_text())
    c = plan['input_contract']
    delta, u = F(str(c['code_jitter'])), F(1, 2**24)
    gamma = 8*u/(1-8*u)
    # Enclose decimal contract, encoded center, binary64 addition, F32 cast.
    jitter_error = abs(F.from_float(c['code_jitter'])-delta)
    addition64, cast32 = F(1, 2**52), F(1, 2**24)
    gradual_underflow_allowance = 8*F(1, 2**149)/(1-8*u)
    rows = {}
    for name in ['hold_code', 'write_code', 'query_code']:
        center = [F(str(v)) for v in c[name]]
        center32 = [exact_f32(v) for v in c[name]]
        radii = [delta+jitter_error+abs(x-y)+addition64+cast32
                 for x, y in zip(center, center32)]
        midpoint = b+sum(a*x for a, x in zip(w, center))
        radius = sum(abs(a)*r for a, r in zip(w, radii))
        magnitude = abs(b)+sum(abs(a)*(abs(x)+r) for a,x,r in zip(w,center,radii))
        rounding = gamma*magnitude+gradual_underflow_allowance
        lo, hi = midpoint-radius-rounding, midpoint+radius+rounding
        passed = lo > 0 if name == 'write_code' else hi < 0
        rows[name] = dict(decimal_contract_center=[encoded(v) for v in center],
            actual_f32_center=[encoded(v) for v in center32],
            input_coordinate_radius=[encoded(v) for v in radii],
            midpoint=encoded(midpoint), basic_arithmetic_error_bound=encoded(rounding),
            lower_logit=encoded(lo), upper_logit=encoded(hi),
            required_sign='positive' if name == 'write_code' else 'negative',
            strict_sign_margin_proved=passed)
    result = dict(schema='hepta.memory-hold.exact-rational-gate-box-bounds.v1',
        model_sha256=model_sha, freeze_sha256=seal['freeze_sha256'],
        verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        independent_new_samples=0, training_steps=0,
        exact_f32_weights=[encoded(v) for v in w], exact_f32_bias=encoded(b),
        unit_roundoff=encoded(u), gamma8=encoded(gamma),
        decimal_jitter=encoded(delta), binary64_jitter_representation_error=encoded(jitter_error),
        binary64_addition_error_allowance=encoded(addition64),
        f32_input_cast_error_allowance=encoded(cast32),
        gradual_underflow_allowance=encoded(gradual_underflow_allowance),
        codes=rows, all_logit_sign_margins_proved=all(r['strict_sign_margin_proved'] for r in rows.values()),
        assumptions=['The declared typed-code coordinates and jitter support are honored.',
            'At most eight ordinary IEEE F32 round-to-nearest basic operations implement the affine dot plus bias; no overflow and gradual underflow.',
            'An actual gate using sigmoid additionally needs its implementation to preserve the threshold relation sigmoid(z)>=0.5 iff z>=0. This script does not formally verify NumPy libm exp.',
            'Payload/address and model/session identity contracts continue to hold; an admitted write remains a separate semantic/authority question.'],
        result_scope='Conditional domain-wide affine-logit sign guarantee, not generalization outside this declared code domain or a kernel/producer authentication proof.',
        corruption_scope='A corrupted nonwrite marker inside the write box is also proved positive; exact storage faithfully preserves the resulting wrong write.',
        interpretation='With a threshold-preserving gate, the declared clean boxes cause no false writes or missed writes at any admissible finite horizon. Exact hold and fixed query/readout then remove horizon decay, subject to the other contract conditions.')
    with (BASE/'GATE_BOX_BOUNDS.json').open('x') as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps(dict(all_logit_sign_margins_proved=result['all_logit_sign_margins_proved'],
        intervals={k: [v['lower_logit']['decimal_approximation'],v['upper_logit']['decimal_approximation']] for k,v in rows.items()}),indent=2))


if __name__ == '__main__':
    main()
