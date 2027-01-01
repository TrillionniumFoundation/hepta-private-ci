"""Format and verify already-saved results; no policy, graph, or target import."""
from pathlib import Path
from fractions import Fraction as F
import csv
import hashlib
import json

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'downloaded_output'
DELIVERY = ROOT / 'result_delivery'


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def load(path):
    return json.loads(path.read_text())


def unwrap(path):
    value = load(path)
    return value.get('structuredContent') or json.loads(next(
        x['text'] for x in value['content'] if x['type'] == 'text'))


def mid(values):
    return float((F(values[0]) + F(values[1])) / 2)


def csv_save(name, rows):
    with (DELIVERY / name).open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    DELIVERY.mkdir(exist_ok=True)
    r, bounds, costs, manifest = [load(OUT / name) for name in (
        'RESULT.json', 'POOLED_BOUNDS.json', 'POOLED_EXPECTED_COST_BOUNDS.json',
        'OUTPUT_MANIFEST.json')]
    expected = {
        'RESULT.json': '69c4bb56feec7644cd1b08e772b142db794d70401b8830ec1547e1151769f460',
        'POOLED_BOUNDS.json': 'bba2c7be15f3742c533286cbe4fa4ee40fb5b3b6c9527778bd8c09690c756361',
        'POOLED_EXPECTED_COST_BOUNDS.json': '23d8f3560a040d1c05874eb6b775b03861266c9c34235e8c697fc662be5d92d2',
        'OUTPUT_MANIFEST.json': 'e29f96eda3f5a14b2d36f7160f79d0d4f5e6737e43af5473057d0955e1f9e9a1',
    }
    for name, sha in expected.items():
        assert pin((OUT / name).read_bytes())['sha256'] == sha
    m = {row['name']: row for row in manifest}
    assert len(m) == len(manifest) == 1427
    for file in OUT.iterdir():
        if file.name in m:
            assert pin(file.read_bytes()) == {k: m[file.name][k] for k in ('bytes', 'sha256')}
    e = ROOT / 'execution'
    request = load(e / 'ORIGINAL_SCIENCE_REQUEST.json')
    start = unwrap(e / 'ORIGINAL_SCIENCE_START.json')
    status = unwrap(e / 'ORIGINAL_SCIENCE_STATUS_01.json')
    logs = unwrap(e / 'ORIGINAL_SCIENCE_LOG_READ_01.json')
    job = '1a29d46afea-d253-976e'
    assert start['job']['id'] == status['job_id'] == logs['job_id'] == job
    assert status['state'] == 'succeeded' and status['exit_code'] == 0
    assert all(status[k] for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed'))
    assert not status['cancelled'] and not status['timed_out']
    for stream in ('stdout', 'stderr'):
        row = logs[stream]
        assert row['offset'] == 0 and row['eof']
        body = bytes.fromhex(row['bytes_hex'])
        assert body == row['text'].encode()
        assert len(body) == row['size'] == row['next_offset'] == status['log_bytes'][stream]['seen'] == status['log_bytes'][stream]['stored']
        assert status['log_synced'][stream] and not status['log_truncated'][stream]
        assert status['log_errors'][stream] is None
    assert logs['stderr']['size'] == 0
    terminal = json.loads(logs['stdout']['text'])
    protocol = (ROOT / 'PROTOCOL_FROZEN.json').read_bytes()
    assert terminal['output_bytes_including_lock'] == sum(x['bytes'] for x in manifest) + (OUT / 'OUTPUT_MANIFEST.json').stat().st_size + len(protocol) == 9907427
    assert terminal['output_and_ROOT_directory_fsync_completed'] is True
    index = load(OUT / 'CASE_INDEX.json')
    assert len(index) == 177 and len({x['case_id'] for x in index}) == 177
    assert sum(x['states'] for x in index) == 76984
    assert r['complete'] and r['counts']['root_policy_expansions'] == 2655
    assert r['counts']['parent_PMF_exact_matches'] == 177
    assert r['counts']['all_state_filtered_actions_verified'] == 538888
    assert len(bounds) == len(costs) == len(r['policies']) == 15
    assert set(bounds) == set(costs) == set(r['policies'])
    rows, split_rows, price_rows, policy_rows = [], [], [], []
    signs = ('positive', 'zero', 'negative')
    for arm in r['arms']:
        counts = r['root_comparison_counts'][arm]
        assert counts['worlds'] == counts['all_state_gate_passes'] == 177
        for relation in ('old_vs_parent', 'filtered_vs_parent', 'filtered_vs_old'):
            comp = r['uniform177_pooled_comparisons'][arm][relation]
            row = dict(arm=arm, comparison=relation)
            for field in ('mean', 'cvar95', 'common_eta_hinge'):
                for sign in signs:
                    row[field + '_roots_' + sign] = counts.get(relation + '_' + field + '_delta_' + sign, 0)
                assert sum(row[field + '_roots_' + sign] for sign in signs) == 177
            for field in ('mean', 'cvar95'):
                interval = comp[field + '_delta_interval']
                assert F(interval[0]) <= F(interval[1])
                row[field + '_delta_lower_exact'], row[field + '_delta_upper_exact'] = interval
                row[field + '_delta_display'] = format(mid(interval), '.12g')
            row.update(replaced_old_actions=counts['all_state_changed_vs_old'],
                retained_nonparent_actions=counts['all_state_changed_vs_parent'],
                roots_with_fallback=counts['roots_with_fallback'])
            rows.append(row)
        assert counts.get('filtered_vs_parent_mean_delta_negative', 0) == 0
        assert counts.get('filtered_vs_parent_common_eta_hinge_delta_positive', 0) == 0
        assert counts['filtered_vs_parent_mean_delta_positive'] > 0
        comp = r['uniform177_pooled_comparisons'][arm]['filtered_vs_parent']
        assert F(comp['mean_delta_interval'][0]) > 0
        assert F(comp['cvar95_delta_interval'][1]) < 0
        d = costs['filtered_' + arm]['expected_decisions']['mean_interval']
        g = comp['mean_delta_interval']
        ratio = [F(g[0]) / F(d[1]), F(g[1]) / F(d[0])]
        price_rows.append(dict(arm=arm, pooled_extra_gate_price_lower=str(ratio[0]),
            pooled_extra_gate_price_upper=str(ratio[1]), display=format(mid([str(v) for v in ratio]), '.12g'),
            zero_gain_roots=counts['filtered_vs_parent_mean_delta_zero'],
            all_root_extra_gate_price_threshold_ignoring_other_cost_changes='0',
            scope='hypothetical new gate price only; all other runtime cost changes held at zero'))
        for split, per_arm in r['split_comparison_counts'].items():
            c = per_arm[arm]
            row = dict(arm=arm, split=split, worlds=c['worlds'])
            for field in ('mean', 'cvar95', 'common_eta_hinge'):
                for sign in signs:
                    row[field + '_roots_' + sign] = c.get('filtered_vs_parent_' + field + '_delta_' + sign, 0)
                assert sum(row[field + '_roots_' + sign] for sign in signs) == c['worlds']
            split_rows.append(row)
        for key, value in counts.items():
            assert sum(per_arm[arm].get(key, 0) for per_arm in r['split_comparison_counts'].values()) == value
    for policy in r['policies']:
        row = dict(policy=policy)
        for field in ('reward_mean', 'cvar95'):
            interval = bounds[policy][field + '_interval']
            row[field + '_lower_exact'], row[field + '_upper_exact'] = interval
            row[field + '_display'] = format(mid(interval), '.12g')
        for field, value in costs[policy].items():
            interval = value['mean_interval']
            row[field + '_lower_exact'], row[field + '_upper_exact'] = interval
            row[field + '_display'] = format(mid(interval), '.12g')
        policy_rows.append(row)
    csv_save('All_21_Comparisons.csv', rows)
    csv_save('All_35_Split_Comparisons.csv', split_rows)
    csv_save('All_15_Policy_Costs.csv', policy_rows)
    csv_save('Hypothetical_Gate_Price_Thresholds.csv', price_rows)
    receipt = dict(complete=True, original_job=job, original_request=pin((e / 'ORIGINAL_SCIENCE_REQUEST.json').read_bytes()),
        request_id=request['idempotency_key'], original_result=pin((OUT / 'RESULT.json').read_bytes()),
        original_output_manifest=pin((OUT / 'OUTPUT_MANIFEST.json').read_bytes()),
        all_original_logs_complete=True, terminal=terminal, manifest_listed_files=1427,
        actual_output_files_including_manifest=1428, output_and_lock_bytes=9907427,
        source_publication_commit='32488490e13a9c9f9b76aeaf8d21a71584b71097',
        all_seven_mean_lower_strict_positive=True, all_seven_pooled_CVaR_upper_strict_negative=True,
        scientific_reexecution=0, target_import=0, new_PMF_or_DP=0,
        preserved_result_files={name: pin((OUT / name).read_bytes()) for name in expected},
        interpretation='177 exposed own-law worlds; explicit action-filter controllers; runtime prices unregistered')
    (DELIVERY / 'SAVED_RESULT_DELIVERY_CHECKS.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(dict(complete=True, comparisons=len(rows), split_comparisons=len(split_rows),
        policies=len(policy_rows), hypothetical_price_rows=len(price_rows), new_science=0)))


if __name__ == '__main__':
    main()
