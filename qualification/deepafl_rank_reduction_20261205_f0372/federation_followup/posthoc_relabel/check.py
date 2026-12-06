"""Posthoc scope-boundary diagnostic: saved statistics only, no model execution."""
import sys
sys.dont_write_bytecode = True
import copy
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FED = HERE.parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def main():
    if (HERE / 'RESULT.json').exists():
        raise RuntimeError('single execution output already exists')
    protocol, frozen = read(HERE / 'PROTOCOL.json'), read(HERE / 'FROZEN.json')
    for name, expected in frozen['files'].items():
        if sha(HERE / name) != expected:
            raise ValueError('diagnostic freeze mismatch: ' + name)
    for name, expected in protocol['inputs'].items():
        if sha(HERE / name) != expected:
            raise ValueError('source/input mismatch: ' + name)
    spec = importlib.util.spec_from_file_location('frozen_federation_gate', FED / 'run.py')
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    rows = [json.loads(line) for line in (FED / 'results_v1/client_statistics.jsonl').read_text().splitlines()]
    rows = sorted([row for row in rows if row['case'] == protocol['case']
                   and row['phase'] == 'residual1'], key=lambda row: row['metadata']['client'])
    if len(rows) != 4:
        raise ValueError('expected four fixed current packets')
    with gate.np.load(FED / 'results_v1' / (protocol['case'] + '_all_client_statistics.npz'), allow_pickle=False) as raw:
        packets = [{'metadata': copy.deepcopy(row['metadata']),
                    'arrays': {key: raw[f'residual1_client{i}_{key}'].copy() for key in ['A', 'G']}}
                   for i, row in enumerate(rows)]
    with gate.np.load(FED / 'results_v1/source_and_split.npz', allow_pickle=False) as source:
        ids = source['train'].copy()
    index = {int(row): i for i, row in enumerate(ids)}
    partitions = [gate.np.asarray([index[row] for row in p['metadata']['row_ids']], dtype=gate.np.int64)
                  for p in packets]
    current = copy.deepcopy(packets[0]['metadata']['context'])
    shapes = {'A': (24, 24), 'G': (24, 10)}
    gate.validate_packets(packets, current, ids, partitions, shapes)
    old = next(g['attempted_metadata'] for g in read(FED / 'results_v1/negative.json')['guards']
               if g['name'] == 'stale_feature_only')
    with gate.np.load(FED / 'results_v1/stale_feature_negative.npz', allow_pickle=False) as saved:
        arrays = {'A': saved['stale_A'].copy(), 'G': saved['stale_G'].copy()}
    row_ids = gate.np.asarray(old['row_ids'], dtype=gate.np.int64)
    stale = gate.make_packet(0, copy.deepcopy(old['context']), row_ids, arrays)
    if stale['metadata'] != old:
        raise ValueError('saved stale packet does not match the original evidence')
    def fingerprint():
        return gate.digest([{'metadata': p['metadata'],
                             'actual_arrays': {k: gate.array_sha(v) for k, v in p['arrays'].items()}}
                            for p in [*packets, stale]])
    before = fingerprint()
    rejected, reason = False, None
    try:
        gate.validate_packets([stale, *packets[1:]], current, ids, partitions, shapes)
    except ValueError as error:
        rejected, reason = True, str(error)
    # Identical old A/G, but the caller claims the exact current context.
    relabeled = gate.make_packet(0, copy.deepcopy(current), row_ids, arrays)
    accepted, accept_error = True, None
    try:
        gate.validate_packets([relabeled, *packets[1:]], current, ids, partitions, shapes)
    except ValueError as error:
        accepted, accept_error = False, str(error)
    unchanged = before == fingerprint()
    same_arrays = stale['metadata']['arrays'] == relabeled['metadata']['arrays']
    changed_context = sorted(key for key in current if stale['metadata']['context'][key] != current[key])
    inputs_unchanged = all(sha(HERE / name) == value for name, value in protocol['inputs'].items())
    observed = rejected and accepted and unchanged and same_arrays and inputs_unchanged and changed_context == ['feature_version']
    result = {'schema': 'hepta.posthoc-relabel-scope-diagnostic.v1', 'posthoc': True,
              'outside_original_12_case_protocol': True, 'no_fit_features_or_training_rerun': True,
              'case': protocol['case'], 'current_packets_validate': True,
              'original_stale_context_rejected': rejected, 'rejection_reason': reason,
              'same_stale_arrays_relabeled_current_context_accepted': accepted, 'accept_error': accept_error,
              'changed_context_fields': changed_context, 'identical_payload_hashes': same_arrays,
              'stale_array_descriptions': stale['metadata']['arrays'],
              'original_stale_context': stale['metadata']['context'], 'claimed_current_context': current,
              'packets_unchanged': unchanged, 'fingerprint_before': before, 'fingerprint_after': fingerprint(),
              'source_inputs_unchanged': inputs_unchanged, 'input_hashes': protocol['inputs'],
              'frozen_sha256': sha(HERE / 'FROZEN.json'), 'all_expected_observations': observed,
              'limitation': 'Self-described context and hashes do not prove computation or source authority; no Byzantine/source-auth protection.'}
    with (HERE / 'RESULT.json').open('x') as out:
        out.write(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n')
    print(json.dumps({k: result[k] for k in ['posthoc', 'outside_original_12_case_protocol',
          'original_stale_context_rejected', 'same_stale_arrays_relabeled_current_context_accepted',
          'identical_payload_hashes', 'packets_unchanged', 'all_expected_observations', 'limitation']}, sort_keys=True), flush=True)
    return 0 if observed else 1


if __name__ == '__main__':
    raise SystemExit(main())
