"""Combine frozen observation and terminal exports without changing labels.

Repeated histories remain explicit and are not counted as independent events.
No weights or random labels are introduced. Original v2 files are immutable inputs.
"""
from pathlib import Path
import collections
import hashlib
import json
import os
import numpy as np

ROOT = Path('/home/alex/hcsn_stem49878/data')
INPUTS = (
    ('attribution_observations_retrospective_v2.npz', 'bb3a7dd0eb0171ef5d9233a1fdc552f2e15aab85b22de0da562231719b167f6e', 'observation_request'),
    ('terminal_combined389_retrospective_v2.npz', 'be20b14250a186a342666c9e0c2c84d16bbc25bcbf38f7886da4ff23ff12f88f', 'terminal_episode'),
)
CUTS = (1793137239082, 1793153231677)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    os.umask(0o077)
    arrays = []
    pins = []
    names = ('events_raw', 'next_observation_raw', 'next_observation_mask', 'value_usd',
             'value_mask', 'quotes_bid_ask_mid', 'observed_at_ms', 'selected_action',
             'request_started_at_ms')
    for filename, expected, kind in INPUTS:
        path = ROOT / filename
        raw = path.read_bytes()
        assert sha(raw) == expected
        with np.load(path, allow_pickle=False) as data:
            item = {key: data[key].copy() for key in names}
            n = len(item['events_raw'])
            item['source_id'] = data['episode_id'].copy()
            item['source_kind'] = np.asarray([kind] * n)
            item['source_index'] = np.arange(n, dtype=np.int64)
            item['episode_id'] = np.asarray([kind + ':' + str(x) for x in data['episode_id']])
            original_split = np.full(n, -1, np.int64)
            for code, name in enumerate(('train', 'development', 'test')):
                ids = data[name + '_indices']
                assert np.all(original_split[ids] == -1)
                original_split[ids] = code
            assert np.all(original_split >= 0)
            item['source_partition'] = original_split
            arrays.append(item)
        manifest_path = path.with_suffix('.manifest.json')
        manifest_raw = manifest_path.read_bytes()
        pins.append({'path': str(path), 'sha256': expected, 'bytes': len(raw), 'source_kind': kind,
                     'windows': n, 'manifest_path': str(manifest_path), 'manifest_sha256': sha(manifest_raw)})
    combined = {key: np.concatenate([a[key] for a in arrays], axis=0) for key in arrays[0]}
    n = len(combined['events_raw'])
    assert n == 6665
    order = np.asarray(sorted(range(n), key=lambda i: (int(combined['request_started_at_ms'][i]),
                                                       str(combined['source_kind'][i]), str(combined['source_id'][i]))))
    combined = {key: a[order] for key, a in combined.items()}
    times = combined['observed_at_ms']
    partitions = combined['source_partition']
    splits = {name: np.flatnonzero(partitions == i) for i, name in enumerate(('train', 'development', 'test'))}
    assert {k: len(v) for k, v in splits.items()} == {'train': 5269, 'development': 135, 'test': 1261}
    assert len(set(combined['episode_id'])) == n
    timestamp_sets = {name: set(int(x) for x in times[ids].ravel()) for name, ids in splits.items()}
    for left, right in [('train', 'development'), ('train', 'test'), ('development', 'test')]:
        assert not timestamp_sets[left] & timestamp_sets[right]
        assert times[splits[left], -1].max() < times[splits[right], 0].min()
    assert np.all(np.diff(times, axis=1) > 0)
    assert np.all(times[:, -1] <= combined['request_started_at_ms'])
    assert np.count_nonzero(combined['value_mask']) == 389
    assert not np.any(combined['value_mask'][:, :-1])
    assert not np.any(combined['value_mask'][combined['source_kind'] == 'observation_request'])
    assert np.all(combined['events_raw'][:, :-1, 6:] == 0)
    assert np.all(combined['events_raw'][combined['source_kind'] == 'observation_request', :, 6:] == 0)
    window_hashes = [sha(times[i].astype('<i8').tobytes() + combined['quotes_bid_ask_mid'][i].astype('<f8').tobytes())
                     for i in range(n)]
    window_counts = collections.Counter(window_hashes)
    independent_events = set().union(*timestamp_sets.values())
    duplicates = n - len(window_counts)
    out = ROOT / 'stem_observed_combined_v3.npz'
    assert not out.exists(), 'immutable combined export already exists'
    np.savez_compressed(out, **combined, **{name + '_indices': ids for name, ids in splits.items()})
    manifest = {
        'schema': 'hepta.hcsn.stem.observed-combined.v3', 'source_files': pins,
        'source_window_counts': dict(collections.Counter(str(x) for x in combined['source_kind'])),
        'windows': n, 'timesteps_per_window': 24, 'event_presentations': n * 24,
        'unique_quote_timestamps': len(independent_events),
        'unique_exact_quote_histories': len(window_counts),
        'repeated_exact_quote_history_presentations': duplicates,
        'repeated_exact_quote_history_rate': duplicates / n,
        'quote_event_repeat_presentation_rate': 1 - len(independent_events) / (n * 24),
        'next_observation_targets': int(np.count_nonzero(combined['next_observation_mask'])),
        'value_targets': 389, 'action_targets': 0, 'sample_weights_added': False,
        'time_cutpoints_ms': list(CUTS),
        'split': {name: {'windows': len(ids),
                         'source_counts': dict(collections.Counter(str(x) for x in combined['source_kind'][ids])),
                         'unique_quote_timestamps': len(timestamp_sets[name]),
                         'next_observation_targets': int(np.count_nonzero(combined['next_observation_mask'][ids])),
                         'value_targets': int(np.count_nonzero(combined['value_mask'][ids])),
                         'observation_time_min': int(times[ids].min()), 'observation_time_max': int(times[ids].max())}
                  for name, ids in splits.items()},
        'cross_split_timestamp_intersections': {'train_development': 0, 'train_test': 0, 'development_test': 0},
        'source_binding': 'source_kind + source_id + source_index point into immutable v2 provenance; source_partition preserved',
        'normalization': 'none fitted; fit train only',
        'events_raw_fields': ['bid_relative_first_bps', 'ask_relative_first_bps', 'mid_relative_first_bps',
                              'spread_bps', 'log1p_delta_seconds', 'age_seconds', 'selected_side_final_only',
                              'selected_action_known_final_only'],
        'next_observation_raw_fields': ['bid_relative_first_bps', 'ask_relative_first_bps', 'mid_relative_first_bps', 'spread_bps'],
        'value_units': 'historical IB PAPER roundtrip USD after reported execution commissions',
        'value_scope': 'behavior-bound observed selected-side value only; no policy-gradient/counterfactual claim',
        'outcome_time_limit': 'terminal rows lack explicit settlement observed_at; retrospective partition only',
        'exposure': 'historical corpus; 54 value labels previously exposed; no prospective or blind holdout claim',
        'availability': 'all observation-only windows have value_mask false; no synthetic values or action labels',
        'artifact': {'path': str(out), 'bytes': out.stat().st_size, 'sha256': sha(out.read_bytes())},
    }
    manifest_path = ROOT / 'stem_observed_combined_v3.manifest.json'
    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(manifest))


if __name__ == '__main__':
    main()
