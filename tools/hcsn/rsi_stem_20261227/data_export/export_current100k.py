"""Export existing paper-execution episodes for isolated HCSN research.

No provider calls, orders, production changes, invented rewards, or label fitting.
The original dataset has already been inspected in earlier research.  Chronological
partitions are this campaign's retrospective partitions, not a fresh blind test.
"""
from pathlib import Path
import collections
import hashlib
import json
import os

import numpy as np

SOURCE = Path('/home/alex/.local/state/heptatrader/operator-evidence/current100k-weight-study-20261103-r1/snapshot/dataset-selected.json')
EXPECTED = 'cfd5d40c9979c5f4a3a4c0b2b14c731ba44663b9e6e3058553cec7feda37aa35'
OUTPUT = Path('/home/alex/hcsn_stem49878/data')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    os.umask(0o077)
    raw = SOURCE.read_bytes()
    assert sha(raw) == EXPECTED, 'frozen source identity changed'
    source = json.loads(raw)
    rows = sorted(source['rows'], key=lambda r: (r['input_started_at_ms'], r['episode_id']))
    assert len(rows) == 54 and len({r['episode_id'] for r in rows}) == 54
    quote = np.empty((54, 24, 3), np.float64)
    times = np.empty((54, 24), np.int64)
    actions = np.empty(54, np.int64)
    values = np.empty((54, 24, 1), np.float32)
    values.fill(0)
    value_mask = np.zeros((54, 24), bool)
    events = np.zeros((54, 24, 8), np.float32)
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
        request = row['source_request']['request']
        assert request['instrument'] == 'EUR.USD' and request['request_id'] == row['request_id']
        history = request['history_snapshot']
        assert len(history) == 24
        quote[i] = [[float(h[k]) for k in ('bid', 'ask', 'mid')] for h in history]
        times[i] = [h['observed_at_ms'] for h in history]
        assert np.all(np.diff(times[i]) > 0)
        assert times[i, -1] <= row['input_started_at_ms']
        assert np.all(np.isfinite(quote[i])) and np.all(quote[i] > 0)
        assert np.all(quote[i, :, 0] <= quote[i, :, 1])
        assert np.max(np.abs(quote[i, :, 2] - quote[i, :, :2].mean(axis=1))) < 1e-12
        actions[i] = {'BUY': 0, 'SELL': 1}[row['action']]
        events[i, :, :3] = 10000.0 * (quote[i] / quote[i, :1] - 1.0)
        events[i, :, 3] = 10000.0 * (quote[i, :, 1] - quote[i, :, 0]) / quote[i, :, 2]
        dt = np.r_[0.0, np.diff(times[i]) / 1000.0]
        events[i, :, 4] = np.log1p(dt)
        events[i, :, 5] = (times[i] - times[i, 0]) / 1000.0
        # The action was selected only after this history: it must not enter earlier
        # event states or their next-observation targets.
        events[i, -1, 6] = 1.0 if actions[i] == 0 else -1.0
        events[i, -1, 7] = 1.0
        values[i, -1, 0] = float(row['net_usd'])
        value_mask[i, -1] = True
        metadata.append({
            'episode_id': row['episode_id'], 'row_id': row['row_id'],
            'request_id': row['request_id'], 'reward_id': row['reward_id'],
            'input_id': row['input_id'], 'input_started_at_ms': row['input_started_at_ms'],
            'source_record_sha256': row['source_request']['source_record_sha256'],
            'source_prefix': row['source_request']['source_prefix'],
            'label_class': row['label_class'],
            'reward_scope': reward['reward_scope'],
            'excluded_costs': reward['excluded_costs'],
            'settlement_timestamp_available_in_frozen_row': False,
        })
    splits = {'train': np.arange(36), 'development': np.arange(36, 45), 'test': np.arange(45, 54)}
    # Keep entire episodes together and require non-overlapping observation spans.
    for left, right in [('train', 'development'), ('development', 'test')]:
        assert times[splits[left], -1].max() < times[splits[right], 0].min(), 'cross-partition observation overlap; purge required'
    assert len({int(t) for t in times.ravel()}) == times.size
    targets = np.zeros((54, 24, 4), np.float32)
    targets[:, :-1] = events[:, 1:, :4]
    next_mask = np.ones((54, 24), bool)
    next_mask[:, -1] = False
    OUTPUT.mkdir(parents=True, exist_ok=True)
    npz_path = OUTPUT / 'current100k_stem_retrospective_v1.npz'
    assert not npz_path.exists(), 'immutable export already exists'
    np.savez_compressed(npz_path, events_raw=events, next_observation_raw=targets,
                        next_observation_mask=next_mask, value_usd=values,
                        value_mask=value_mask, quotes_bid_ask_mid=quote,
                        observed_at_ms=times, selected_action=actions,
                        episode_id=np.asarray([r['episode_id'] for r in rows]),
                        request_started_at_ms=np.asarray([r['input_started_at_ms'] for r in rows], np.int64),
                        **{f'{name}_indices': value for name, value in splits.items()})
    metadata_path = OUTPUT / 'current100k_episode_provenance.private.json'
    metadata_path.write_text(json.dumps(metadata, indent=2) + '\n')
    manifest = {
        'schema': 'hepta.hcsn.stem.paper-execution-history.v1',
        'source': {'path': str(SOURCE), 'sha256': sha(raw), 'bytes': len(raw),
                   'original_schema': source['schema'], 'original_automatic_training': source['automatic_training'],
                   'original_trade_authority': source['trade_authority']},
        'usage': 'isolated offline research under current explicit user instruction; no live or automatic publishing',
        'data_kind': 'IB PAPER observed execution and quote history; no synthetic rewards',
        'episodes': 54, 'unique_quote_events': 1296, 'next_observation_targets': 1242,
        'value_targets': 54, 'action_counts': dict(collections.Counter(r['action'] for r in rows)),
        'split': {name: {'episodes': len(ids), 'indices': ids.tolist(),
                         'observation_time_min': int(times[ids].min()), 'observation_time_max': int(times[ids].max())}
                  for name, ids in splits.items()},
        'cross_split_observation_overlap': False,
        'historical_exposure': 'all 54 terminal labels exposed in earlier research; new retrospective partitions only',
        'outcome_availability_limit': 'frozen reward has settlement_complete but no explicit terminal observed_at; no point-in-time terminal training assertion',
        'events_raw_fields': ['bid_relative_first_bps', 'ask_relative_first_bps', 'mid_relative_first_bps',
                              'spread_bps', 'log1p_delta_seconds', 'age_seconds', 'selected_side_final_only',
                              'selected_action_known_final_only'],
        'next_observation_raw_fields': ['bid_relative_first_bps', 'ask_relative_first_bps', 'mid_relative_first_bps', 'spread_bps'],
        'value_units': 'roundtrip USD after reported execution commissions; excluded financing, tax and unreported charges',
        'value_scope': 'observed selected-side behavior value only; not counterfactual action value and not policy gradient',
        'normalization': 'none fitted in export; fit any normalization on train_indices only',
        'artifact': {'path': str(npz_path), 'bytes': npz_path.stat().st_size, 'sha256': sha(npz_path.read_bytes())},
        'private_provenance': {'path': str(metadata_path), 'bytes': metadata_path.stat().st_size, 'sha256': sha(metadata_path.read_bytes())},
    }
    manifest_path = OUTPUT / 'current100k_stem_retrospective_v1.manifest.json'
    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(manifest))


if __name__ == '__main__':
    main()
