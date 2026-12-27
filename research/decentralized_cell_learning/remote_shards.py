"""Prepare public worker requests or verify retained real-host replies against NumPy integers."""
import argparse
import base64
import copy
import json
from pathlib import Path
import zlib
import numpy as np
from remote_shard_worker import SCHEMA, Q24, canonical, sha256, compute

ROOT = Path(__file__).resolve().parent
HOSTS = ('main', 'ai395', 'desktop', 'pocket4')

def prepare():
    provenance = json.loads((ROOT / 'fixture_provenance.json').read_text())
    assert sha256((ROOT / 'massive_fixture.npz').read_bytes()) == provenance['fixture_sha256']
    with np.load(ROOT / 'massive_fixture.npz', allow_pickle=False) as f:
        data = {key: f[key] for key in f.files}
    digest = lambda v: sha256(canonical(v))
    contract = {'feature_width': 63, 'action_ids': data['action_ids'].tolist(),
        'encoder_digest': digest([provenance['encoder_source'], provenance['feature_axes']]),
        'feature_schema_digest': digest(['MASSIVE-m-frozen-PCA', 63]),
        'normalization_digest': digest(['int8/31 -> Q24 nearest even', 1]),
        'target_units_digest': digest('one-hot action utility in common score units'),
        'generation': 1, 'objective': 'unit-sample-sum-squared-unregularized-moments'}
    xq = np.rint(data['features_int8'].astype(float) / 31 * Q24).astype(np.int64)
    requests = {}
    for language, host in enumerate(HOSTS):
        selected = np.flatnonzero((data['split'] == 0) & (data['support'] != 0) &
                                 (data['language'] == language))
        rows = [{'sample_id': digest([provenance['panel_sha256'], int(data['source_id'][i]),
                                     str(data['locales'][data['language'][i]])]),
                 'features_q24': xq[i].tolist(),
                 'targets_q24': [Q24 * int(data['labels'][i] == k) for k in range(60)]}
                for i in selected]
        requests[host] = {'schema': SCHEMA, 'contract': contract, 'participant': host, 'rows': rows}
    return requests

def verify(reply_dir):
    requests = prepare()
    merged_g = np.zeros((64, 64), dtype=object)
    merged_h = np.zeros((64, 60), dtype=object)
    ids, all_x, all_y, records = set(), [], [], []
    for host in HOSTS:
        reply = json.loads((reply_dir / (host + '.json')).read_text())
        wire = base64.b64decode(reply['payload_zlib_base64'], validate=True)
        raw = zlib.decompress(wire)
        moments = json.loads(raw)
        expected = requests[host]
        assert reply['schema'] == moments['schema'] == SCHEMA
        assert reply['request_sha256'] == sha256(canonical(expected))
        assert reply['moments_sha256'] == sha256(raw)
        assert reply['compressed_bytes'] == len(wire) and reply['moments_json_bytes'] == len(raw)
        assert moments['contract'] == expected['contract'] and moments['participant'] == host
        samples = [r['sample_id'] for r in expected['rows']]
        assert moments['sample_ids'] == sorted(samples) and not ids.intersection(samples)
        assert len(samples) == reply['sample_count'] == moments['sample_count']
        assert moments['regularization_added'] is False
        x = np.array([r['features_q24'] + [Q24] for r in expected['rows']], dtype=object)
        y = np.array([r['targets_q24'] for r in expected['rows']], dtype=object)
        g, h = np.array(moments['gram_q48'], dtype=object), np.array(moments['rhs_q48_feature_major'], dtype=object)
        assert np.array_equal(g, x.T @ x) and np.array_equal(h, x.T @ y)
        merged_g += g
        merged_h += h
        ids.update(samples)
        all_x.extend(x.tolist())
        all_y.extend(y.tolist())
        records.append({key: value for key, value in reply.items() if key != 'payload_zlib_base64'} |
                       {'host_alias': host, 'request_bytes': len(canonical(expected)),
                        'reply_bytes': (reply_dir / (host + '.json')).stat().st_size})
    x, y = np.array(all_x, dtype=object), np.array(all_y, dtype=object)
    assert len(ids) == 114
    assert np.array_equal(merged_g, x.T @ x) and np.array_equal(merged_h, x.T @ y)
    a = np.asarray(merged_g, dtype=float) / Q24**2 + 4.0 * np.eye(64)
    b = np.asarray(merged_h, dtype=float) / Q24**2
    parameters = np.linalg.solve(a, b)
    central = np.linalg.solve(np.asarray(x.T @ x, dtype=float) / Q24**2 + 4.0 * np.eye(64),
                              np.asarray(x.T @ y, dtype=float) / Q24**2)
    assert np.array_equal(parameters, central)
    controls = []
    base = requests[HOSTS[0]]
    for name in ('duplicate_sample', 'out_of_range', 'boolean_not_integer', 'wrong_dimension'):
        bad = copy.deepcopy(base)
        if name == 'duplicate_sample':
            bad['rows'].append(copy.deepcopy(bad['rows'][0]))
        elif name == 'out_of_range':
            bad['rows'][0]['features_q24'][0] = 8 * Q24 + 1
        elif name == 'boolean_not_integer':
            bad['rows'][0]['features_q24'][0] = True
        else:
            bad['rows'][0]['features_q24'].pop()
        try:
            compute(bad)
        except ValueError as error:
            controls.append({'case': name, 'rejected': True, 'reason': str(error)})
        else:
            raise AssertionError('negative control was accepted: ' + name)
    np.savez_compressed(reply_dir / 'merged_parameters.npz', parameters_f64=parameters)
    report = {'schema': 'hepta-research-q48-four-host-readback-v1',
              'status': 'executed', 'sample_count': 114, 'records': records,
              'moments_exactly_match_centralized': True,
              'pooled_parameter_max_difference': float(np.max(abs(parameters - central))),
              'negative_controls': controls, 'worker_sha256': sha256((ROOT / 'remote_shard_worker.py').read_bytes()),
              'independent_users_verified': False, 'privacy_verified': False,
              'production_transport_admission_verified': False,
              'retained_native_solver_consumed_this_transport': False,
              'scope': 'Four configured hosts under one operator; public cached frozen features; actual replies retained.'}
    (reply_dir / 'verification.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    return report

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--requests', action='store_true')
    parser.add_argument('--verify', type=Path)
    args = parser.parse_args()
    if args.requests:
        print(json.dumps({'worker': (ROOT / 'remote_shard_worker.py').read_text(),
                          'requests': {host: canonical(value).decode() for host, value in prepare().items()}}))
    elif args.verify:
        print(json.dumps(verify(args.verify), indent=2, sort_keys=True))
    else:
        parser.error('choose --requests or --verify')
