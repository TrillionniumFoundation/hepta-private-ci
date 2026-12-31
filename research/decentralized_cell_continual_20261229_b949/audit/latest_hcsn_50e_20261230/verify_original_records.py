"""Read original artifacts only. Never import or execute a model/evaluator."""
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

SOURCE = Path('/tmp/hcsn-main-50e8950-delta-review-b949/source')
BASE = Path('/tmp/hcsn-main-b336-review-b949')
OUTPUT = Path(__file__).resolve().parent
HCSN = SOURCE / 'tools/hcsn'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def canonical(value):
    return sha(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode())


def sign(value):
    assert math.isfinite(value)
    return 1 if value > 0 else -1


def manifest_checks(module):
    folder = HCSN / module
    manifest = read(folder / 'MANIFEST.json')
    checked = []
    for row in manifest['files']:
        raw = (folder / row['path']).read_bytes()
        assert len(raw) == row['bytes'] and sha(raw) == row['sha256']
        assert blob(raw) == row['git_blob_sha1']
        checked.append(row['path'])
    index = read(folder / 'results/INDEX.json')
    for row in index['files']:
        name = row.get('stored_filename', row.get('path'))
        raw = (folder / 'results' / name).read_bytes()
        assert len(raw) == row['bytes'] and sha(raw) == row['sha256']
    pins = read(folder / 'results/QUALIFICATION.json')['source_sha256']
    for path, expected in pins.items():
        candidate = SOURCE / path
        if not candidate.exists():
            candidate = BASE / path
        assert sha(candidate.read_bytes()) == expected, path
    return dict(manifest_files=len(checked), index_files=len(index['files']),
                execution_source_pins=len(pins), all_bytes_and_pins_match=True)


def evidence():
    folder = HCSN / 'evidence_cell_20261230/results'
    qualification = read(folder / 'QUALIFICATION.json')
    digest, size, rows = hashlib.sha256(), 0, []
    counts, transitions = {}, {}
    with gzip.open(folder / 'EPISODES.jsonl.gz', 'rb') as stream:
        for raw in stream:
            digest.update(raw)
            size += len(raw)
            row = json.loads(raw)
            assert row['target'] == row['truth_for_evaluation'][-1]
            assert len(row['observations']) == len(row['truth_for_evaluation']) == 64
            assert row['seed'] == {'static':701000, 'markov':702000, 'forced_switch':703000}[row['family']] + row['pair']
            for group in ('all', row['family']):
                for method, score in row['scores'].items():
                    prediction = sign(score)
                    correct = prediction == row['target']
                    assert prediction == row['predictions'][method]
                    assert correct == row['correct'][method]
                    stat = counts.setdefault(group, {}).setdefault(method, Counter())
                    stat.update(episodes=1, correct=int(correct), wrong=int(not correct),
                                ties=int(score == 0), positive_predictions=int(prediction == 1),
                                negative_predictions=int(prediction == -1))
                old, new = row['correct']['hcsn_fast'], row['correct']['hcsn_slow']
                category = 'both_correct' if old and new else 'loss' if old else 'repair' if new else 'both_wrong'
                assert row['fast_to_slow'] == category
                transitions.setdefault(group, Counter())[category] += 1
            for cell in row['cells'].values():
                assert cell['erased_score'] == 0
                for field in ('final', 'erased_final'):
                    assert cell[field]['cursor'] == 65
                    assert float.fromhex(cell[field]['physical_time']) == 65
            rows.append(row)
    assert len(rows) == qualification['episodes'] == 768
    assert digest.hexdigest() == qualification['episode_records_sha256']
    for group, table in counts.items():
        for method, stat in table.items():
            stat['accuracy'] = stat['correct'] / stat['episodes']
            assert dict(stat) == qualification['counts'][group][method]
        assert dict(transitions[group]) == qualification['fast_to_slow'][group]
    for i in range(0, len(rows), 2):
        a, b = rows[i:i+2]
        assert (a['family'], a['pair']) == (b['family'], b['pair'])
        assert (a['mirror'], b['mirror']) == (1, -1)
        assert a['nuisance_hash'] == b['nuisance_hash']
        assert a['observations'] == [-x for x in b['observations']]
        assert a['truth_for_evaluation'] == [-x for x in b['truth_for_evaluation']]
    cold_total = 0
    for name in ('fast', 'slow'):
        cold = read(folder / ('COLD_' + name.upper() + '.json'))
        summary = qualification['cold_consumers'][name]
        assert cold['actual_forward_calls'] == 65 == summary['actual_forward_calls']
        assert sha((folder / summary['receipt_file']).read_bytes()) == summary['receipt_sha256']
        assert len(cold['records']) == 65 and cold['records'][-1] == rows[0]['cells'][name]['final']
        assert cold['artifact_sha256'] == sha((folder / ('evidence_' + name + '.npz')).read_bytes())
        cold_total += cold['actual_forward_calls']
    native = qualification['hia']
    assert native['status'] == 'executed'
    native_events = exports = 0
    for item in native['cells'].values():
        assert item['events_compared'] == len(item['comparisons']) == 65
        assert all(x['numpy'] == x['hia'] and x['bitwise_numeric_match'] for x in item['comparisons'])
        native_events += len(item['comparisons'])
        exports += item['actual_native_exports']
    assert native_events == 130 and exports == native['actual_native_exports'] == 2080
    calls = qualification['actual_forward_calls']
    assert calls == dict(panel_observation=98304, panel_query=1536, panel_ablation_query=1536,
                         native_reference=130, hia_native=130)
    return dict(episodes=len(rows), independent_mirror_pairs=len(rows)//2, raw_bytes=size,
                raw_sha256=digest.hexdigest(), counts_match=True, transitions_match=True,
                all_mirror_pairs_checked=True, cold_recorded_forward_calls=cold_total,
                native_recorded_events=native_events, native_recorded_exports=exports,
                panel_recorded_forward_calls=101376, total_recorded_forward_calls=sum(calls.values())+cold_total,
                correctness=qualification['counts'], forward_calls_executed_by_this_review=0)


def clock():
    folder = HCSN / 'clock_organ_20261230/results'
    qualification = read(folder / 'QUALIFICATION.json')
    losses, briers, correct, terminal, events = Counter(), Counter(), Counter(), Counter(), Counter()
    count = observations = calls = 0
    pairs, first, maximum_loss_delta = [], None, 0.
    file_pins = {x['path']:x for x in qualification['episode_files']}
    all_file_hashes = {}
    for path in sorted(folder.glob('EPISODES_s*.jsonl.gz')):
        digest, size, records = hashlib.sha256(), 0, []
        with gzip.open(path, 'rb') as stream:
            for raw in stream:
                digest.update(raw)
                size += len(raw)
                row = json.loads(raw)
                records.append(row)
                result = row['result']
                if first is None:
                    first = result
                n = result['observations']
                assert n == row['scenario']['n'] == len(row['observations']) == len(result['transcript'])
                assert row['seed'] == 881000 + 1000*row['scenario']['index'] + row['pair']
                assert row['target_for_evaluation'] == row['truth_for_evaluation'][-1]
                per_losses, per_brier, per_correct = Counter(), Counter(), Counter()
                for i, item in enumerate(result['transcript']):
                    forecast, observed = item['forecast'], item['observed']
                    assert forecast['index'] == i and all(x == i for x in forecast['core_cursors_before'].values())
                    assert all(x == i+1 for x in observed['core_cursors_after'].values())
                    assert observed['observation'] == row['observations'][i]
                    for method, p in forecast['probabilities'].items():
                        assert 0 < p < 1 and math.isfinite(p)
                        loss = -math.log(p if observed['observation'] == 1 else 1-p)
                        maximum_loss_delta = max(maximum_loss_delta, abs(loss-observed['losses'][method]))
                        assert math.isclose(loss, observed['losses'][method], rel_tol=0, abs_tol=1e-12)
                        per_losses[method] += observed['losses'][method]
                        per_brier[method] += (p-(observed['observation']+1)/2)**2
                        per_correct[method] += int(sign(p-.5) == observed['observation'])
                assert dict(per_losses) == result['losses']
                assert dict(per_brier) == result['brier_sum']
                assert dict(per_correct) == result['next_observation_correct']
                assert all(result['checks'].values())
                assert result['terminal']['gate_weights_unchanged_by_query']
                assert result['terminal']['actual_forward_calls'] == 2*(n+1)
                for method in per_losses:
                    losses[method] += per_losses[method]
                    briers[method] += per_brier[method]
                    correct[method] += per_correct[method]
                    terminal[method] += int(sign(result['terminal']['scores'][method]) == row['target_for_evaluation'])
                    events[method] += n
                count += 1
                observations += n
                calls += result['terminal']['actual_forward_calls']
        logical = path.name.removesuffix('.gz')
        pin = file_pins[logical]
        assert len(records) == pin['lines'] == 32 and size == pin['bytes'] and digest.hexdigest() == pin['sha256']
        all_file_hashes[logical] = dict(bytes=size, sha256=digest.hexdigest())
        for i in range(0, len(records), 2):
            a, b = records[i:i+2]
            assert a['pair'] == b['pair'] and (a['mirror'], b['mirror']) == (1, -1)
            assert a['nuisance_hash'] == b['nuisance_hash']
            assert a['observations'] == [-x for x in b['observations']]
            assert a['truth_for_evaluation'] == [-x for x in b['truth_for_evaluation']]
            pairs.append({m:(a['result']['losses'][m]+b['result']['losses'][m])/(2*a['scenario']['n']) for m in losses})
    assert (count, observations, calls) == (768, 49152, 99840)
    for method, stat in qualification['tables']['all'].items():
        assert stat['episodes'] == count and stat['observed_events'] == events[method]
        assert stat['sum_log_loss'] == losses[method] and stat['sum_brier'] == briers[method]
        assert stat['next_observation_correct'] == correct[method] and stat['terminal_correct'] == terminal[method]
    cold = read(folder / 'COLD_CONSUMER.json')
    assert canonical(cold['result']) == canonical(first) == cold['result_sha256']
    assert cold['result']['terminal']['actual_forward_calls'] == 66
    failure = read(folder / 'FAILURE_INVENTORY.json')
    prefix = read(folder / 'RECOVERY_PREFIX_CHECK.json')
    for pin in failure['files'][:20]:
        assert all_file_hashes[pin['path']] == dict(bytes=pin['bytes'], sha256=pin['sha256'])
    failed = gzip.decompress((folder / 'FAILED_EPISODES_s20.jsonl.gz').read_bytes())
    recovery = gzip.decompress((folder / 'EPISODES_s20.jsonl.gz').read_bytes())
    assert recovery.startswith(failed)
    pin = failure['files'][20]
    assert len(failed) == pin['bytes'] and sha(failed) == pin['sha256']
    lines = failed.splitlines(keepends=True)
    complete = [json.loads(x) for x in lines[:-1]]
    try:
        json.loads(lines[-1])
    except json.JSONDecodeError:
        partial = len(lines[-1])
    else:
        raise AssertionError('Original incomplete row unexpectedly became valid')
    assert 640 + len(complete) == failure['complete_episodes'] == 664
    assert not lines[-1].endswith(b'\n')
    return dict(episodes=count, independent_mirror_pairs=len(pairs), observed_events=observations,
                original_episode_files=len(all_file_hashes), records_and_primary_totals_match=True,
                maximum_elementary_log_loss_recompute_delta=maximum_loss_delta,
                mean_log_loss={m:losses[m]/observations for m in losses},
                pair_equal_weight_mean_log_loss={m:sum(x[m] for x in pairs)/len(pairs) for m in losses},
                terminal_correct=dict(terminal), main_recorded_forward_calls=calls,
                cold_recorded_forward_calls=66, cold_complete_result_matches=True,
                recovered_complete_failed_files=20, original_failed_complete_rows=664,
                original_failed_partial_row_bytes=partial, failed_bytes_equal_recovery_prefix=True,
                declared_failed_forward_bounds=[failure['actual_forward_calls_lower_bound'],failure['actual_forward_calls_conservative_upper_bound']],
                forward_calls_executed_by_this_review=0)


if __name__ == '__main__':
    result = dict(schema='hepta.root-latest-hcsn-original-record-review.v1',
        source_head='50e89500d0c1b33963646dd19b5f794614865ff4',
        base_head='b33629dd4317cc12ca359cb4fa611385dc905b7d',
        reviewed_at_utc=datetime.now(timezone.utc).isoformat(),
        reviewer_source_sha256=sha(Path(__file__).read_bytes()),
        scope='Original-byte, recorded-count and score recalculation only; no model import, construction, replay, fit or simulation.',
        manifests={m:manifest_checks(m) for m in ('evidence_cell_20261230','clock_organ_20261230')},
        evidence=evidence(), clock=clock())
    output = OUTPUT / 'ORIGINAL_RECORD_REVIEW.json'
    output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+'\n')
    print(json.dumps(dict(output=str(output), evidence_episodes=result['evidence']['episodes'],
        clock_episodes=result['clock']['episodes'], observed_events=result['clock']['observed_events'],
        new_model_calls=0, all_checks_passed=True)))
