"""Append the verified 335 earlier terminal episodes to the frozen 54-row export.

Uses existing data only; all existing v1 evaluation rows stay in their partitions.
Two producer generations are retained in provenance. Value means observed behavior
value after reported commissions, not a counterfactual return or a policy target.
"""
from pathlib import Path
import collections
import hashlib
import json
import os
import numpy as np

OUTPUT = Path('/home/alex/hcsn_stem49878/data')
SOURCE335 = Path('/home/alex/.local/state/heptatrader/neuron-learning/current100k-consumer/61995fcedc2993d7ac33d2ed86c9613068c5a3ecd0d1c377e612639cd5a0958f/incremental-v1/dataset-current.json')
EXPECTED335 = 'af7158b9400a55e77ded1740195ec42b4d0704f39c99e6b2b2c27c3680e0ab46'
SOURCE54 = Path('/home/alex/.local/state/heptatrader/operator-evidence/current100k-weight-study-20261103-r1/snapshot/dataset-selected.json')
EXPECTED54 = 'cfd5d40c9979c5f4a3a4c0b2b14c731ba44663b9e6e3058553cec7feda37aa35'
CUTS = (1793137239082, 1793153231677)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    os.umask(0o077)
    rows = []
    pins = []
    for path, expected, count in ((SOURCE335, EXPECTED335, 335), (SOURCE54, EXPECTED54, 54)):
        raw = path.read_bytes()
        assert sha(raw) == expected
        source = json.loads(raw)
        assert len(source['rows']) == count and source['synthetic_rewards'] == 0
        assert source['behavior_profile'] == 'EURUSD_ORIGINAL_ENTRY_CONF_0.62_USD100K_REFERENCE_NOTIONAL'
        pins.append({'path': str(path), 'bytes': len(raw), 'sha256': expected,
                     'rows': count, 'producer_manifest_sha256': source['producer_manifest_sha256']})
        for row in source['rows']:
            row['_source_sha256'] = expected
            rows.append(row)
    rows.sort(key=lambda r: (r['input_started_at_ms'], r['episode_id']))
    n = len(rows)
    assert n == 389 and len({r['episode_id'] for r in rows}) == n
    assert len({r['request_id'] for r in rows}) == n
    quote = np.empty((n, 24, 3), np.float64)
    times = np.empty((n, 24), np.int64)
    actions = np.empty(n, np.int64)
    events = np.zeros((n, 24, 8), np.float32)
    values = np.zeros((n, 24, 1), np.float32)
    value_mask = np.zeros((n, 24), bool)
    metadata = []
    for i, row in enumerate(rows):
        reward = row['reward']
        assert reward['learning_eligible'] and reward['training_class'] == 'BEHAVIOR_BOUND_VALUE_TARGET_ONLY'
        assert reward['settlement_complete'] and reward['fees_complete']
        assert reward['exact_input_bound'] and reward['flat_to_flat_executed_quantity']
        assert reward['currency'] == 'USD' and not reward['policy_gradient_allowed']
        assert reward['episode_id'] == row['episode_id'] and reward['input_id'] == row['input_id']
        assert float(reward['realized_net_usd']) == float(row['net_usd'])
        assert sha(row['feature_text'].encode()) == row['feature_text_sha256']
        req = row['source_request']['request']
        assert req['instrument'] == 'EUR.USD' and req['request_id'] == row['request_id']
        assert row['source_binding']['request_sha256'] == row['input_id']
        assert row['source_binding']['command']['command_id'] == row['open_command_id']
        assert row['behavior_scope']['reference_notional_usd'] == 100000
        hist = req['history_snapshot']
        assert len(hist) == 24
        quote[i] = [[float(h[k]) for k in ('bid', 'ask', 'mid')] for h in hist]
        times[i] = [h['observed_at_ms'] for h in hist]
        assert np.all(np.diff(times[i]) > 0) and times[i, -1] <= row['input_started_at_ms']
        assert np.all(np.isfinite(quote[i])) and np.all(quote[i] > 0)
        assert np.all(quote[i, :, 0] <= quote[i, :, 1])
        assert np.max(np.abs(quote[i, :, 2] - quote[i, :, :2].mean(axis=1))) < 1e-12
        actions[i] = {'BUY': 0, 'SELL': 1}[row['action']]
        events[i, :, :3] = 10000 * (quote[i] / quote[i, :1] - 1)
        events[i, :, 3] = 10000 * (quote[i, :, 1] - quote[i, :, 0]) / quote[i, :, 2]
        events[i, 1:, 4] = np.log1p(np.diff(times[i]) / 1000)
        events[i, :, 5] = (times[i] - times[i, 0]) / 1000
        events[i, -1, 6] = 1 if actions[i] == 0 else -1
        events[i, -1, 7] = 1
        values[i, -1, 0] = float(row['net_usd'])
        value_mask[i, -1] = True
        metadata.append({
            'episode_id': row['episode_id'], 'row_id': row['row_id'], 'request_id': row['request_id'],
            'reward_id': row['reward_id'], 'input_id': row['input_id'],
            'input_started_at_ms': row['input_started_at_ms'],
            'source_dataset_sha256': row['_source_sha256'],
            'producer_manifest_sha256': row['source_request']['producer_manifest_sha256'],
            'source_record_sha256': row['source_request']['source_record_sha256'],
            'source_prefix': row['source_request']['source_prefix'],
            'behavior_scope': row['behavior_scope'], 'reward_scope': reward['reward_scope'],
            'excluded_costs': reward['excluded_costs'],
            'settlement_timestamp_available_in_frozen_row': False,
        })
    split_names = []
    for ts in times:
        first, last = ts[0], ts[-1]
        name = ('train' if last < CUTS[0] else
                'development' if first >= CUTS[0] and last < CUTS[1] else
                'test' if first >= CUTS[1] else None)
        assert name is not None, 'terminal window crosses time boundary; explicit purge required'
        split_names.append(name)
    splits = {name: np.asarray([i for i, x in enumerate(split_names) if x == name], np.int64)
              for name in ('train', 'development', 'test')}
    assert {k: len(v) for k, v in splits.items()} == {'train': 371, 'development': 9, 'test': 9}
    for left, right in [('train', 'development'), ('train', 'test'), ('development', 'test')]:
        assert not set(times[splits[left]].ravel()) & set(times[splits[right]].ravel())
        assert times[splits[left], -1].max() < times[splits[right], 0].min()
    targets = np.zeros((n, 24, 4), np.float32)
    targets[:, :-1] = events[:, 1:, :4]
    next_mask = np.ones((n, 24), bool)
    next_mask[:, -1] = False
    npz_path = OUTPUT / 'terminal_combined389_retrospective_v2.npz'
    assert not npz_path.exists(), 'immutable export already exists'
    np.savez_compressed(npz_path, events_raw=events, next_observation_raw=targets,
                        next_observation_mask=next_mask, value_usd=values, value_mask=value_mask,
                        quotes_bid_ask_mid=quote, observed_at_ms=times, selected_action=actions,
                        episode_id=np.asarray([r['episode_id'] for r in rows]),
                        request_started_at_ms=np.asarray([r['input_started_at_ms'] for r in rows], np.int64),
                        **{name + '_indices': ids for name, ids in splits.items()})
    metadata_path = OUTPUT / 'terminal_combined389_provenance.private.json'
    metadata_path.write_text(json.dumps(metadata, indent=2) + '\n')
    manifest = {
        'schema': 'hepta.hcsn.stem.paper-execution-history.v2', 'source_files': pins,
        'data_kind': 'existing IB PAPER observed execution and quote history; no synthetic rewards',
        'episodes': n, 'unique_quote_timestamps': len(set(times.ravel())),
        'event_presentations': n * 24, 'next_observation_targets': n * 23, 'value_targets': n,
        'action_targets': 0, 'action_counts': dict(collections.Counter(r['action'] for r in rows)),
        'time_cutpoints_ms': list(CUTS),
        'split': {name: {'episodes': len(ids), 'observation_time_min': int(times[ids].min()),
                         'observation_time_max': int(times[ids].max())} for name, ids in splits.items()},
        'v1_development_and_test_preserved': True,
        'cross_split_observation_overlap': False,
        'historical_exposure': '54 terminal labels previously exposed; prior exposure of earlier335 not exhaustively established; retrospective evaluation only',
        'producer_generations': 'two source manifests, retained per episode; same declared 100k notional behavior profile, not asserted identical executable policy',
        'outcome_availability_limit': 'rows say settlement_complete but omit explicit terminal observed_at; no point-in-time terminal training assertion',
        'normalization': 'none fitted; fit training indices only',
        'events_raw_fields': ['bid_relative_first_bps', 'ask_relative_first_bps', 'mid_relative_first_bps',
                              'spread_bps', 'log1p_delta_seconds', 'age_seconds', 'selected_side_final_only',
                              'selected_action_known_final_only'],
        'next_observation_raw_fields': ['bid_relative_first_bps', 'ask_relative_first_bps', 'mid_relative_first_bps', 'spread_bps'],
        'value_units': 'roundtrip USD after reported execution commissions; excludes financing, tax and unreported charges',
        'value_scope': 'observed selected-side behavior value only; no counterfactual value/policy gradient',
        'artifact': {'path': str(npz_path), 'bytes': npz_path.stat().st_size, 'sha256': sha(npz_path.read_bytes())},
        'private_provenance': {'path': str(metadata_path), 'bytes': metadata_path.stat().st_size, 'sha256': sha(metadata_path.read_bytes())},
    }
    manifest_path = OUTPUT / 'terminal_combined389_retrospective_v2.manifest.json'
    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(manifest))


if __name__ == '__main__':
    main()
