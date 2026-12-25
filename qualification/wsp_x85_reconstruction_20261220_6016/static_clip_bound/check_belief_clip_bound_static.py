"""Exact static coefficient bound; no model, NumPy, or optimizer execution."""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import struct

ROOT = Path('/tmp/wsp601614-x85-hidden-readback-preparation-20261220-v1')
BP4 = Path('/tmp/wsp601614-x85-preparation-20261220-v1/saved_feature_recovery/BP4.safetensors')
EXPECTED_SHA = '1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134'
raw = BP4.read_bytes()
assert len(raw) == 17592 and hashlib.sha256(raw).hexdigest() == EXPECTED_SHA
header_len = struct.unpack('<Q', raw[:8])[0]
header = json.loads(raw[8:8+header_len])
payload = raw[8+header_len:]

def load_tensor(name, shape):
    spec = header[name]
    assert spec['dtype'] == 'F32' and spec['shape'] == shape
    lo, hi = spec['data_offsets']
    n = 1
    for d in shape:
        n *= d
    assert hi-lo == 4*n and 0 <= lo <= hi <= len(payload)
    return [Fraction.from_float(v) for v in struct.unpack('<'+'f'*n, payload[lo:hi])]

w2 = load_tensor('network.w2', [4, 48])
b2 = load_tensor('network.b2', [4])
L = abs(b2[3]) + sum(map(abs, w2[3*48:4*48]), Fraction(0))
assert L < 700
u = Fraction(1, 2**53)
gamma100 = 100*u/(1-100*u)
# Conditional on the separately reviewed dot+b error contract:
fp_upper = (1+gamma100)*L

def rational(q):
    return {'numerator': str(q.numerator), 'denominator': str(q.denominator), 'decimal_display_only': format(float(q), '.17g')}

result = {
    'schema': 'hepta.bp4-belief-no-clip-static-bound.v1',
    'status': 'EXACT_STORED_COEFFICIENT_BOUND_PROVED',
    'BP4': {'bytes': len(raw), 'sha256': EXPECTED_SHA},
    'source': {'joint_deploy_sha256': 'c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26', 'belief_output_index': 3},
    'claim': 'For every real hidden vector with |h_j|<=1, the unchanged BP4 Belief row has |b_B+sum w_Bj*h_j|<=L<700. This remains true after arbitrary edits confined to first-layer parameters.',
    'L_exact': rational(L),
    'ideal_margin_below_700': rational(700-L),
    'conditional_gamma100_upper': rational(fp_upper),
    'conditional_gamma100_margin_below_700': rational(700-fp_upper),
    'conditional_fp_claim': 'If the separately reviewed 48-term head dot+b gamma100 absolute-error contract applies to the actual current implementation, |computed logit|<700. This file does not prove that arithmetic contract or any tanh/exp error bound.',
    'rounding_unit': rational(u),
    'new_model_or_H_or_head_calls': 0,
    'new_optimizer_or_candidate': 0,
    'method': 'Decode original F32 values into exact dyadic Fraction, sum 49 absolute values exactly; no dot product with a state is evaluated.',
}
assert fp_upper < 700
out = ROOT / 'BP4_BELIEF_NO_CLIP_STATIC_BOUND.json'
assert not out.exists()
out.write_text(json.dumps(result, sort_keys=True, indent=2)+'\n')
print(json.dumps({'status': result['status'], 'L_exact': result['L_exact'], 'conditional_gamma100_upper': result['conditional_gamma100_upper'], 'model_calls': 0}))
