"""Recover one saved PDI decomposition without a policy or occupancy DP.

The positive changed decision is at tick 5, so its two one-step expressions
contain only original terminal words. Unique incoming edges establish the
two exact occupancies. The previously saved exact PDI then fixes the sole
reached negative contribution. This is algebraic readback, not a new trial.
"""
import time
START = time.monotonic()
CPU = time.process_time()
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import struct
from fractions import Fraction as F
import zipfile

os.sched_setaffinity(0, {min(x for x in os.sched_getaffinity(0) if x != 0)})
for _name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_name] = '1'
import numpy as np

ROOT = Path(__file__).resolve().parent


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def pair(x):
    return {'numerator': str(x.numerator), 'denominator': str(x.denominator), 'approximate': float(x)}


def rational(x):
    return F(int(x['numerator']), int(x['denominator']))


def checked(path, expected):
    raw = Path(path).read_bytes()
    if pin(raw) != expected:
        raise ValueError('original complete byte identity')
    return raw


def arrays(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as a:
        record = json.loads(a['_record'].tobytes())
        values = {k: a[k].copy() for k in a.files if k != '_record'}
    expected = {k: {'dtype': v.dtype.str, 'shape': list(v.shape), 'bytes': v.nbytes,
                    'sha256': pin(v.tobytes())['sha256']} for k, v in values.items()}
    if record['arrays'] != expected:
        raise ValueError('original array words')
    return record, values


study = json.loads((ROOT / 'STUDY_REQUESTS.json').read_bytes())
protocol_raw = (Path(study['source_root']) / 'PROTOCOL.json').read_bytes()
if pin(protocol_raw)['sha256'] != study['protocol_sha256']:
    raise ValueError('frozen protocol')
p = json.loads(protocol_raw)
config = json.loads((ROOT / 'fit_53/INPUTS.json').read_bytes())
original_root = Path(config['original_root'])
original_protocol = json.loads((original_root / 'ORIGINAL_PROTOCOL.json').read_bytes())
item = next(x for x in original_protocol['fits']['53']['graphs'] if x['world_index'] == 47)
graph_pin = {k: item['graph'][k] for k in ('bytes', 'sha256')}
graph_raw = checked(original_root / item['graph']['path'], graph_pin)
g = json.loads(gzip.decompress(graph_raw))
prior_raw = checked(config['calibration']['archive'], p['calibration_prior']['archive'])
with zipfile.ZipFile(io.BytesIO(prior_raw)) as z:
    index = json.loads(z.read('FRAME_INDEX.json'))['frames']
    stream = z.read('FIT_53.frames')
    found = []
    for it in index:
        if it['fit'] != 53 or it['stage'] != 'KEEP_POLICY':
            continue
        at = it['offset']
        n = struct.unpack('>Q', stream[at:at + 8])[0]
        raw = stream[at + 40:at + 40 + n]
        if pin(raw)['sha256'] != it['payload_sha256']:
            raise ValueError('original baseline frame')
        record, values = arrays(raw)
        if record['metadata']['world_index'] == 47:
            found.append((raw, values))
    if len(found) != 1:
        raise ValueError('one original baseline')
    old_raw, old = found[0]
readback_raw = (ROOT / 'READBACK.json').read_bytes()
readback = json.loads(readback_raw)
best_raw = checked(ROOT / 'fit_53/owner/science/BEST.zip', readback['results']['53']['best_raw'])
with zipfile.ZipFile(io.BytesIO(best_raw)) as z:
    member = 'CURRENT_13_W47_POLICY.npz'
    new_raw = z.read(member)
    expected = json.loads(z.read('MEMBERS.json'))[member]
    if pin(new_raw) != expected:
        raise ValueError('original selected policy')
    _, new = arrays(new_raw)
    point = json.loads(z.read('POINT.json'))
    cert = next(x['certificate'] for x in point['worlds'] if x['world_index'] == 47)
if not (point['point_index'] == 13 and cert['state_count'] == 575
        and cert['reached_negative_advantage_nodes'] == 1
        and cert['positive_advantage_reached_nodes'] == 1
        and 467 in cert['negative_advantage_nodes_first32']
        and rational(cert['exact_PDI_residual']) == 0):
    raise ValueError('original exact certificate identity')

# Every positive incoming edge at these five nodes is inspected; no occupancy
# recurrence, policy value sweep, or model function is invoked.
path = [0, 231, 467, 468, 495, 500]
edge_rows = []
mass = F(1)
occupancy = {0: mass}
for before, node in zip(path, path[1:]):
    incoming = [(i, probability, fee)
                for i, action in enumerate(new['actions']) if int(action) in (1, 2, 3)
                for probability, after, fee in g['edges'][i][int(action) - 1]
                if after == node and probability > 0]
    if len(incoming) != 1 or incoming[0][0] != before:
        raise ValueError('unique positive incoming path')
    _, probability, fee = incoming[0]
    mass *= F(probability)
    occupancy[node] = mass
    edge_rows.append({'from': before, 'to': node, 'probability': pair(F(probability)),
                      'fee': pair(F(fee))})
if g['initial'] != 0 or occupancy[467] != 1:
    raise ValueError('exact negative-state occupancy')
if (int(old['actions'][467]), int(new['actions'][467]),
        int(old['actions'][500]), int(new['actions'][500])) != (1, 2, 1, 2):
    raise ValueError('saved changed decisions')

# One last-tick expression per action. Each value is an original terminal word,
# not a newly computed downstream policy value.
q = {}
terminal_rows = []
for action in (1, 2):
    terms = []
    for probability, after, fee in g['edges'][500][action - 1]:
        terminal_action = int(old['actions'][after])
        if (g['states'][after]['tick'] != 6 or terminal_action not in (0, 4, 5)
                or terminal_action != int(new['actions'][after])):
            raise ValueError('immediate unchanged terminal boundary')
        reward = F(g['terminal'][after][terminal_action])
        terms.append(F(probability) * (reward - F(fee)))
        terminal_rows.append({'action': action, 'after': after,
                              'terminal_action': terminal_action, 'reward': pair(reward),
                              'probability': pair(F(probability)), 'fee': pair(F(fee))})
    q[action] = sum(terms, F())
positive_a = q[2] - q[1]
positive_c = occupancy[500] * positive_a
delta = rational(cert['initial_delta'])
negative_c = delta - positive_c
negative_a = negative_c / occupancy[467]
if positive_a <= 0 or negative_a >= 0 or delta <= 0:
    raise ValueError('original two-term PDI signs')

out = {
    'schema': 'hepta-four-ray-saved-pdi-decomposition-v1', 'completed': True,
    'fit': 53, 'world_index': 47, 'point_index': 13, 'state_count': 575,
    'sources': {'frozen_protocol': pin(protocol_raw), 'graph_gzip': graph_pin,
                'calibration_archive': pin(prior_raw), 'baseline_policy_frame': pin(old_raw),
                'selected_best_archive': pin(best_raw), 'selected_policy_frame': pin(new_raw),
                'independent_readback': pin(readback_raw)},
    'negative': {'node': 467, 'tick': 2, 'old_action': 1, 'new_action': 2,
                 'occupancy': pair(occupancy[467]), 'advantage': pair(negative_a),
                 'weighted_contribution': pair(negative_c)},
    'positive': {'node': 500, 'tick': 5, 'old_action': 1, 'new_action': 2,
                 'occupancy': pair(occupancy[500]), 'advantage': pair(positive_a),
                 'weighted_contribution': pair(positive_c)},
    'total_positive_contribution': pair(positive_c), 'total_negative_contribution': pair(negative_c),
    'exact_initial_delta': pair(delta), 'exact_residual': pair(delta - positive_c - negative_c),
    'unique_incoming_path': edge_rows, 'last_tick_terminal_terms': terminal_rows,
    'method': 'The saved exact certificate has one reached negative and one reached positive advantage. '
              'Node 467 is named negative and has exact occupancy one. The positive node 500 is '
              'established from original terminal words. Its unique incoming path fixes its mass. '
              'Subtracting its weighted contribution from the original saved exact PDI fixes node 467.',
    'scope': 'Exact stored-DAG algebra; no new policy/occupancy DP, scores, head, optimization or trial. '
             'The large negative contribution is compensated by a larger positive contribution; '
             'it is not a binary64 roundoff-sized event.',
    'work': {'graph_decodes': 1, 'positive_incoming_edge_scans': 5,
             'last_tick_action_expressions': 2, 'terminal_terms': len(terminal_rows),
             'policy_DPs': 0, 'occupancy_DPs': 0, 'model_calls': 0, 'solver_calls': 0},
    'cpu_seconds_before_serialization': time.process_time() - CPU,
    'wall_seconds_before_serialization': time.monotonic() - START,
    'unmeasured_cost': 'Final JSON serialization/write/fsync/exit tail and earlier exploratory read-only '
                       'metadata probes (including two schema/path errors) were not separately timed.'}
raw = (json.dumps(out, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
with (ROOT / 'NEGATIVE_ADVANTAGE.json').open('xb') as f:
    f.write(raw)
    f.flush()
    os.fsync(f.fileno())
print(json.dumps({'result': pin(raw), 'negative': out['negative'], 'positive': out['positive'],
                  'delta': out['exact_initial_delta'], 'cpu': out['cpu_seconds_before_serialization']}))
