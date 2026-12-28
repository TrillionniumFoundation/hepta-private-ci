"""Independent post-result exact verification; no solver or model execution."""
from pathlib import Path
from fractions import Fraction
import gzip, hashlib, io, json, math, os, resource, signal, struct, time

START = time.monotonic()
CPU = time.process_time()
BASE = Path(__file__).resolve().parent
OUTPUT = BASE / 'ROOT_EXACT_WITNESS_VERIFICATION.json'
assert not OUTPUT.exists(), 'create-only verification result'
resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))
os.sched_setaffinity(0, {0})
signal.alarm(30)
import numpy as np

def sha(data):
    return hashlib.sha256(data).hexdigest()

def fraction(value):
    return Fraction(int(value['numerator']), int(value['denominator']))

def word(value):
    return Fraction.from_float(float(value))

def serial(value):
    if isinstance(value, Fraction):
        return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}
    if isinstance(value, dict):
        return {k: serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    return value

def pin(path, digest, size=None):
    path = Path(path)
    assert path.is_file() and not path.is_symlink()
    raw = path.read_bytes()
    assert sha(raw) == digest
    if size is not None:
        assert len(raw) == size
    return raw

protocol_raw = pin(BASE / 'PROTOCOL_FROZEN.json', '8bce2ea7ecf57501b63e2fb3ca481f02ec20182e85c69700908d6f8b6cfad70a', 7981)
protocol = json.loads(protocol_raw)
inputs = {k: pin(v['path'], v['sha256'], v['bytes']) for k, v in protocol['inputs'].items()}
for item in protocol['source_pins'].values():
    pin(item['path'], item['sha256'], item['bytes'])
out = BASE / 'execution/output'
system_raw = pin(out / 'EXACT_NECESSARY_OUTER_SYSTEM.json.gz', '0b1f795f689d620ce00f0b2549db13b4349eb49e6a41ca48f3057d340c64ec34', 502636)
certificate_raw = pin(out / 'EXACT_SEPARATION_CERTIFICATE.json', '294735a1bf2261932ff7822d73fe56e7a8d4bf9300c242bdbffb87694eb8a1c8', 12770)
marginals_raw = pin(out / 'RAW_INEQUALITY_MARGINALS.npz', '226d0d03dbfbad93a8de7f63fe4e5d90de9ff3ee3b46008c63214dc5aedbd06d', 906)
system = json.loads(gzip.decompress(system_raw))
certificate = json.loads(certificate_raw)
with np.load(io.BytesIO(inputs['combined2241']), allow_pickle=False) as z:
    data = {k: z[k].copy() for k in z.files}
with np.load(io.BytesIO(inputs['preflight_row_identities']), allow_pickle=False) as z:
    identities = z['comparison_rows'].copy()
with np.load(io.BytesIO(marginals_raw), allow_pickle=False) as z:
    raw_marginals = z['marginals'].copy()
assert raw_marginals.shape == (5632,) and raw_marginals.dtype == np.float64
assert np.isfinite(raw_marginals).all()
positive = [i for i, value in enumerate(raw_marginals.tolist()) if value < 0]
assert positive == certificate['positive_indices'] and len(positive) == 50
maximum = max(-word(raw_marginals[i]) for i in positive)
assert maximum == fraction(certificate['normalization_positive_maximum'])
weights = [-word(raw_marginals[i]) / maximum for i in positive]
assert weights == [fraction(v) for v in certificate['positive_weights']]
assert all(w > 0 for w in weights)

def decode(raw):
    header_bytes = struct.unpack('<Q', raw[:8])[0]
    header = json.loads(raw[8:8 + header_bytes])
    payload = raw[8 + header_bytes:]
    decoded, tensor_bytes = {}, {}
    for name, spec in header.items():
        if name == '__metadata__':
            continue
        assert spec['dtype'] == 'F32'
        lo, hi = spec['data_offsets']
        count = math.prod(spec['shape'])
        assert hi - lo == count * 4
        chunk = payload[lo:hi]
        tensor_bytes[name] = chunk
        decoded[name] = tuple(Fraction.from_float(v) for v in struct.unpack('<' + 'f' * count, chunk))
    return decoded, tensor_bytes

bp4, bp4_bytes = decode(inputs['BP4'])
reference, reference_bytes = decode(inputs['R'])
for name in ('network.w1', 'network.b1'):
    assert bp4_bytes[name] == reference_bytes[name]
def head(tensors):
    return [list(tensors['network.w2'][a * 48:(a + 1) * 48]) + [tensors['network.b2'][a]] for a in range(4)]
p = head(bp4)
r = head(reference)
assert data['hidden49'].shape == (2241, 49) and data['hidden49'].dtype == np.float64
assert data['BP4_q'].shape == (2241, 6) and data['BP4_q'].dtype == np.float64
assert data['reference_head'].shape == (4, 49)
assert [[word(v) for v in row] for row in data['reference_head']] == p
assert np.isfinite(data['hidden49']).all() and np.isfinite(data['BP4_q']).all()
assert np.max(np.abs(data['hidden49'])) <= 1
assert all(word(v) == 1 for v in data['hidden49'][:, -1])
fixed = sum(((x - y) ** 2 for x, y in zip(p[3], r[3])), Fraction())
radius2 = Fraction(16) - fixed
assert radius2 > 0
assert fixed == fraction(system['fixed_B_distance_squared'])
assert radius2 == fraction(system['remaining_Q_radius_squared']) == fraction(certificate['remaining_Q_radius_squared'])
gamma = Fraction(100, 2 ** 53 - 100)
assert gamma == fraction(system['gamma100'])
normal = [Fraction() for _ in range(147)]
required = Fraction()
support_details = []
for index, multiplier in zip(positive, weights):
    row = system['rows'][index]
    position, winner, competitor, strict, changed = map(int, identities[index])
    assert row['row'] == index and row['position'] == position
    assert row['winner'] == winner and row['competitor'] == competitor
    assert bool(strict) == (competitor < winner) == row['strict_relaxed_to_weak']
    assert int(data['desired_actions'][position]) == winner
    assert data['masks'][position, winner] and data['masks'][position, competitor]
    h = [word(v) for v in data['hidden49'][position]]
    gap = word(data['BP4_q'][position, winner]) - word(data['BP4_q'][position, competitor])
    old_abs, reference_abs, center = Fraction(), Fraction(), Fraction()
    editable = 0
    for sign, action in ((1, winner), (-1, competitor)):
        if action in (1, 2, 3):
            editable += 1
            action_row = action - 1
            for j, hj in enumerate(h):
                old_abs += abs(hj * p[action_row][j])
                reference_abs += abs(hj * r[action_row][j])
                center += sign * hj * (p[action_row][j] - r[action_row][j])
                normal[action_row * 49 + j] += multiplier * sign * hj
    assert editable > 0 and editable == row['editable_action_count']
    support = fraction(row['ball_support_upper'])
    # Independently verify the saved rational bound by squaring, without the worker's sqrt routine.
    assert support >= 0 and support * support >= radius2 * editable * sum((v * v for v in h), Fraction())
    assert old_abs == fraction(row['old_weighted_L1'])
    assert reference_abs == fraction(row['R_weighted_L1'])
    assert gap == fraction(row['saved_gap'])
    error = gamma * (old_abs + reference_abs + support)
    rhs = center - gap - error
    assert error == fraction(row['old_plus_stored_new_error_upper'])
    assert rhs == fraction(row['rhs_for_A_times_Q_minus_R'])
    required += multiplier * rhs
    support_details.append({'comparison_row': index, 'state_position': position, 'world_index': int(data['world_indices'][position]), 'local_state': int(data['local_states'][position]), 'global_id': int(data['global_ids'][position]), 'domain': int(data['domain'][position]), 'winner': winner, 'competitor': competitor, 'desired_change': bool(changed), 'weight': multiplier})
assert normal == [fraction(v) for v in certificate['summed_normal']]
assert required == fraction(certificate['weighted_required_rhs'])
norm2 = sum((v * v for v in normal), Fraction())
assert norm2 == fraction(certificate['summed_normal_norm_squared'])
support = fraction(certificate['ball_support_upper'])
assert support >= 0 and support * support >= radius2 * norm2
margin = required - support
assert margin == fraction(certificate['exact_separation_margin']) and margin > 0
# Separate sqrt-free contradiction: a positive required sum exceeds every ball support value.
assert required > 0 and required * required > radius2 * norm2
summary = {'status': 'PASS_INDEPENDENT_EXACT_NECESSARY_SUBSYSTEM_VERIFICATION',
    'source_sha256': sha(Path(__file__).read_bytes()), 'protocol_sha256': sha(protocol_raw),
    'system_sha256': sha(system_raw), 'certificate_sha256': sha(certificate_raw),
    'pinned_original_input_count': len(inputs), 'positive_rows_verified_from_original_H_scores_masks_F32_heads': 50,
    'raw_binary64_marginals_and_exact_normalization_verified': True,
    'independent_safetensors_decoder': 'stdlib struct F32',
    'worker_imports_or_solver_calls': 0, 'model_or_native_or_DP_or_backward_calls': 0,
    'new_checkpoints_or_new_target_labels': 0,
    'recomputed_required_rhs': required, 'recomputed_normal_norm_squared': norm2,
    'original_remaining_Q_radius_squared': radius2, 'saved_ball_upper_verified_by_exact_squaring': support,
    'exact_margin': margin, 'independent_sqrt_free_positive_squared_gap': required * required - radius2 * norm2,
    'nonzero_Q_normal_blocks': [i for i in range(3) if any(normal[i * 49:(i + 1) * 49])],
    'supported_rows': support_details,
    'scope': 'These frozen labels, H and B under the original qualified Actor error contract and full196 L2-to-R<=4; excludes no alternative safe labels or body/B edits. This verifier checks the 50-row necessary subsystem, not a full original Actor replay.',
    'CPU_seconds': time.process_time() - CPU, 'wall_seconds': time.monotonic() - START,
    'maxrss_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
signal.alarm(0)
with OUTPUT.open('x') as f:
    json.dump(serial(summary), f, sort_keys=True, ensure_ascii=False, indent=2)
    f.write('\n'); f.flush(); os.fsync(f.fileno())
print(json.dumps({k: serial(v) for k, v in summary.items() if k != 'supported_rows'}, sort_keys=True))
