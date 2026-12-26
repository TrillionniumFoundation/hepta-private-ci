"""Read-only arithmetic/hash audit of received private receipts; no model or fit."""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import math
import struct

ROOT = Path(__file__).resolve().parent


def require(ok, message):
    if not ok: raise RuntimeError(message)


def sha(b): return hashlib.sha256(b).hexdigest()


def f64(rows): return b''.join(struct.pack('<d', x) for row in rows for x in row)


generation_bytes = (ROOT / 'recovered/GENERATION_RESULT.json').read_bytes()
evaluation_bytes = (ROOT / 'recovered/EVALUATION_RESULT.json').read_bytes()
require(sha(generation_bytes) == '7a981f19a09a1e996e0f4c5863829f1843e0853b2684e0ae12f0ddd92e21ccdc', 'generation raw bytes')
require(sha(evaluation_bytes) == '5f53896bc34eeb4b2e0e4dfd0fdd4524c0c5877218175ad52ef2a12279f98e03', 'evaluation raw bytes')
gen, ev = json.loads(generation_bytes), json.loads(evaluation_bytes)
require([x['arm'] for x in gen['arms']] == [x['arm'] for x in ev['arms']], 'all six identities retained in order')
results = []
for g, e in zip(gen['arms'], ev['arms']):
    b = (ROOT / 'private' / Path(e['raw_receipt']['path']).name).read_bytes()
    require(len(b) == e['raw_receipt']['bytes'] and sha(b) == e['raw_receipt']['sha256'], 'received raw receipt')
    r = json.loads(b); a = r['auxiliary']
    require(r['candidate_identity_sha256'] == g['candidate_identity_sha256'] == e['candidate_identity_sha256'], 'candidate identity cross-link')
    enc, dec = f64(a['patched_encoder_weight']), f64(a['patched_decoder_weight'])
    require(len(enc) == len(dec) == 32 * 8, '64 F64 final values')
    require(sha(b'B-W01:F64:enc[4,8]:dec[8,4]\0' + enc + dec) == g['identity']['parameter_sha256'], 'candidate canonical parameter hash from actual raw arrays')
    require(enc == f64(a['original_encoder_weight']), 'protected encoder all bits')
    before_dec = f64(a['original_decoder_weight'])
    bit_changes = sum(dec[i:i+8] != before_dec[i:i+8] for i in range(0, len(dec), 8))
    require(bit_changes == g['changed_decoder_bit_words'], 'actual changed decoder word count')
    predictions = r['predictions']
    require(len(predictions) == 8 and all(len(x) == 8 for x in predictions), '8x8 predictions')
    require(sha(f64(predictions)) == e['candidate_prediction_sha256'], 'actual prediction bytes')
    exact_sse = sum((Fraction.from_float(x) - int(i == j))**2
                    for i, row in enumerate(predictions) for j, x in enumerate(row))
    reported_sse = e['metrics']['target_patched']
    require(abs(float(exact_sse) - reported_sse) <= 2 * math.ulp(reported_sse), 'raw-output exact rational SSE agrees to rounding')
    old, new = a['original_encoded'], a['patched_encoded']
    require(len(old) == len(new) == 32 and all(len(x) == 4 for x in old + new), 'retention extent')
    require(old == new and f64(old) == f64(new), 'all 128 retained encoder output words exact')
    results.append({'arm': g['arm'], 'raw_receipt_sha256': sha(b),
                    'candidate_parameter_sha256_reconstructed_from_raw_arrays': g['identity']['parameter_sha256'],
                    'candidate_identity_sha256': g['candidate_identity_sha256'],
                    'protected_encoder_bit_words': 32, 'changed_decoder_bit_words': bit_changes,
                    'retained_encoder_output_bit_words': 128,
                    'reported_sse': reported_sse, 'exact_rational_SSE_of_recorded_outputs': {
                        'numerator': str(exact_sse.numerator), 'denominator': str(exact_sse.denominator)},
                    'exact_rational_SSE_rounded_to_binary64': float(exact_sse),
                    'exact_rational_SSE_relation_to_4': 'equal' if exact_sse == 4 else 'above' if exact_sse > 4 else 'below',
                    'model_rerun': False, 'all_bindings_pass': True})
result = {'schema': 'msp-bw01-independent-received-receipt-audit-v1', 'status': 'PASS_ALL_SIX',
          'generation_result_sha256': sha(generation_bytes), 'evaluation_result_sha256': sha(evaluation_bytes),
          'model_or_optimizer_calls': 0, 'arms': results,
          'scope': 'Only the recorded F64 output words and actual raw parameter/retention arrays. Exact residual arithmetic is not a certificate of the original model forward or of global F64 optimality.'}
body = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
with (ROOT / 'INDEPENDENT_RECEIPT_CHECK.json').open('xb') as f: f.write(body)
print(json.dumps({'status': result['status'], 'bytes': len(body), 'sha256': sha(body),
                  'SSE_relations_to_4': [(x['arm'], x['exact_rational_SSE_relation_to_4']) for x in results]}, sort_keys=True))
