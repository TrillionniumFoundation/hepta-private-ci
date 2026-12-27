"""Extract only observed numeric histories from the existing local attribution log.

All RESPONSE/DECISION content is ignored. No policy imitation or reward inference
is performed. Time partitions match current100k v1 and boundary-crossing windows
are purged. Repeated quotes within a partition are counted explicitly.
"""
from pathlib import Path
import collections
import hashlib
import json
import os
import numpy as np

PERIOD = '61995fcedc2993d7ac33d2ed86c9613068c5a3ecd0d1c377e612639cd5a0958f'
SOURCE = Path('/home/alex/.local/state/heptatrader/neuron-learning/attribution') / PERIOD / 'EUR.USD'
OUTPUT = Path('/home/alex/hcsn_stem49878/data')
CUTS = (1793137239082, 1793153231677)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    os.umask(0o077)
    rows = {}
    pins = []
    kinds = collections.Counter()
    for path in sorted(SOURCE.glob('*.jsonl')):
        before = path.stat()
        raw = path.read_bytes()
        after = path.stat()
        assert (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns)
        assert len(raw) == before.st_size
        pins.append({'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)})
        header = None
        for line in raw.splitlines():
            record = json.loads(line)
            kind = record['kind']
            kinds[kind] += 1
            if kind == 'HEADER':
                header = record['data']
                assert header['execution_domain'] == 'PAPER'
                assert header['instrument'] == 'EUR.USD' and header['period_sha256'] == PERIOD
                continue
            if kind != 'REQUEST':
                continue
            assert header is not None
            req = record['data']
            assert req['instrument'] == 'EUR.USD' and req['period_sha256'] == PERIOD
            hist = req['history_snapshot']
            assert len(hist) == 24
            ts = np.asarray([h['observed_at_ms'] for h in hist], dtype=np.int64)
            q = np.asarray([[h[k] for k in ('bid', 'ask', 'mid')] for h in hist], dtype=np.float64)
            assert np.all(np.diff(ts) > 0) and ts[-1] <= req['started_at_ms']
            assert np.all(np.isfinite(q)) and np.all(q > 0) and np.all(q[:, 0] <= q[:, 1])
            assert np.max(np.abs(q[:, 2] - q[:, :2].mean(axis=1))) < 1e-12
            assert req['request_id'] not in rows
            rows[req['request_id']] = {
                'request_id': req['request_id'], 'started_at_ms': req['started_at_ms'],
                'ts': ts, 'q': q, 'record_sha256': record['sha256'],
                'source_path': str(path), 'source_record_sequence': record['sequence'],
            }
    ordered = sorted(rows.values(), key=lambda row: (row['started_at_ms'], row['request_id']))
    accepted = []
    purged = []
    for row in ordered:
        first, last = row['ts'][0], row['ts'][-1]
        split = ('train' if last < CUTS[0] else
                 'development' if first >= CUTS[0] and last < CUTS[1] else
                 'test' if first >= CUTS[1] else None)
        if split is None:
            purged.append(row['request_id'])
        else:
            row['split'] = split
            accepted.append(row)
    n = len(accepted)
    quote = np.stack([r['q'] for r in accepted])
    times = np.stack([r['ts'] for r in accepted])
    events = np.zeros((n, 24, 8), np.float32)
    events[:, :, :3] = 10000 * (quote / quote[:, :1, :] - 1)
    events[:, :, 3] = 10000 * (quote[:, :, 1] - quote[:, :, 0]) / quote[:, :, 2]
    events[:, 1:, 4] = np.log1p(np.diff(times, axis=1) / 1000)
    events[:, :, 5] = (times - times[:, :1]) / 1000
    targets = np.zeros((n, 24, 4), np.float32)
    targets[:, :-1] = events[:, 1:, :4]
    mask = np.ones((n, 24), bool)
    mask[:, -1] = False
    splits = {name: np.asarray([i for i, row in enumerate(accepted) if row['split'] == name], dtype=np.int64)
              for name in ('train', 'development', 'test')}
    unique_quotes = {}
    for name, ids in splits.items():
        assert len(ids) > 0
        ts_set = set(int(x) for x in times[ids].ravel())
        unique_quotes[name] = ts_set
    for left, right in [('train', 'development'), ('train', 'test'), ('development', 'test')]:
        assert not (unique_quotes[left] & unique_quotes[right])
        assert times[splits[left], -1].max() < times[splits[right], 0].min()
    # Check that any duplicated source timestamp has an identical observed quote.
    source_at_time = {}
    for r in ordered:
        for t, q in zip(r['ts'], r['q']):
            key = int(t)
            val = tuple(float(x) for x in q)
            assert key not in source_at_time or source_at_time[key] == val, 'conflicting quote values at one timestamp'
            source_at_time[key] = val
    OUTPUT.mkdir(parents=True, exist_ok=True)
    npz_path = OUTPUT / 'attribution_observations_retrospective_v2.npz'
    assert not npz_path.exists(), 'immutable export already exists'
    np.savez_compressed(npz_path, events_raw=events, next_observation_raw=targets,
                        next_observation_mask=mask, value_usd=np.zeros((n, 24, 1), np.float32),
                        value_mask=np.zeros((n, 24), bool), quotes_bid_ask_mid=quote,
                        observed_at_ms=times, selected_action=np.full(n, -1, np.int64),
                        episode_id=np.asarray([r['request_id'] for r in accepted]),
                        request_started_at_ms=np.asarray([r['started_at_ms'] for r in accepted], np.int64),
                        **{name + '_indices': ids for name, ids in splits.items()})
    provenance_path = OUTPUT / 'attribution_observations_v2_provenance.private.json'
    provenance = [{key: value for key, value in r.items() if key not in ('ts', 'q')} for r in accepted]
    provenance_path.write_text(json.dumps(provenance, indent=2) + '\n')
    manifest = {
        'schema': 'hepta.hcsn.stem.existing-attribution-observations.v2',
        'source_root': str(SOURCE), 'source_files': pins, 'source_record_kinds': dict(kinds),
        'data_kind': 'existing EUR.USD PAPER-source quote observations; no model response targets',
        'request_windows_before_purge': len(ordered), 'request_windows': n,
        'purged_cross_boundary_windows': len(purged),
        'unique_quote_timestamps_before_purge': len(source_at_time),
        'unique_quote_timestamps_after_purge': len(set().union(*unique_quotes.values())),
        'event_presentations': int(n * 24), 'next_observation_targets': int(n * 23),
        'value_targets': 0, 'action_targets': 0,
        'time_cutpoints_ms': list(CUTS),
        'split': {name: {'windows': int(len(ids)), 'unique_quote_timestamps': len(unique_quotes[name]),
                         'observation_time_min': int(times[ids].min()), 'observation_time_max': int(times[ids].max())}
                  for name, ids in splits.items()},
        'cross_split_timestamp_overlap': False,
        'within_split_overlapping_windows': True,
        'history_exposure': 'historical local records; prior exposure not exhaustively established; no prospective/blind claim',
        'normalization': 'none fitted; fit training indices only',
        'events_raw_fields': ['bid_relative_first_bps', 'ask_relative_first_bps', 'mid_relative_first_bps',
                              'spread_bps', 'log1p_delta_seconds', 'age_seconds', 'selected_side_final_only',
                              'selected_action_known_final_only'],
        'next_observation_raw_fields': ['bid_relative_first_bps', 'ask_relative_first_bps', 'mid_relative_first_bps', 'spread_bps'],
        'unavailable_labels': 'all value_mask false; selected_action=-1; side and action_known zero',
        'artifact': {'path': str(npz_path), 'bytes': npz_path.stat().st_size, 'sha256': sha(npz_path.read_bytes())},
        'private_provenance': {'path': str(provenance_path), 'bytes': provenance_path.stat().st_size,
                               'sha256': sha(provenance_path.read_bytes())},
    }
    manifest_path = OUTPUT / 'attribution_observations_retrospective_v2.manifest.json'
    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({k: v for k, v in manifest.items() if k != 'source_files'}))


if __name__ == '__main__':
    main()
