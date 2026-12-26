"""Build source-only and aggregate evidence from completed, immutable replays."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import shutil


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def aggregate(value):
    if isinstance(value, list):
        return [aggregate(x) for x in value]
    if not isinstance(value, dict):
        return value
    out = {}
    for key, item in value.items():
        if key == 'failure_witness':
            out['witness_summary'] = {k: item[k] for k in ['prefix_state_count', 'suffix_state_count',
                                    'cycle_start', 'witness_rows_truncated']}
            out['witness_canonical_json_sha256'] = sha(json.dumps(item, sort_keys=True, separators=(',', ':')).encode())
            out['witness_complete_in_retained_evidence'] = True
        elif key not in ['exact_value_by_position', 'stored_float_words_linear_system_solution']:
            out[key] = aggregate(item)
    return out


def main(args):
    root, out = args.root.resolve(), Path(__file__).resolve().parent
    replay_raw = (root / 'coolmc_replay_v2/cloud_v2/RESULT.json').read_bytes()
    precision_raw = (root / 'coolmc_precision_v1/cloud_v1/RESULT.json').read_bytes()
    assert sha(replay_raw) == 'b94bf0f54e465ae5d11c415eb7c088b11c2e8c72a67f8da2d03a43b93d448cca'
    assert sha(precision_raw) == '012186845de0da44de20f4ce213a6b3a823a21ebf1e74398fdb5ac04abeae7d1'
    r, p = json.loads(replay_raw), json.loads(precision_raw)
    assert r['completed'] and p['completed']
    # Rebuild from immutable records, including all failed stages and extra queries.
    audit = {
        'schema': 'hepta-coolmc-retained-weights-public-analysis-v1',
        'paper': 'https://arxiv.org/abs/2611.11604v1',
        'upstream_commit': r['upstream_commit'],
        'replay_result_sha256': sha(replay_raw), 'precision_result_sha256': sha(precision_raw),
        'retained_runs': aggregate(r['run_results']), 'counts': r['counts'],
        'additional_property_checks': aggregate(r['additional_property_checks']),
        'mismatches_original_unchanged': r['mismatches'],
        'precision_audit': {key: aggregate(p[key]) for key in ['exact_optimum',
            'unique_policy_results', 'stage_results', 'counts']},
        'costs': {f'{name}_{key}': value[key] for name, value in [('replay', r), ('precision', p)]
                  for key in ['CPU_seconds', 'dependency_children_CPU_seconds', 'wall_seconds']},
        'new_agent_calls': 0, 'new_parameter_edits': 0,
        'scope': '24 retained author runs, not a new LLM-editor replication or causal edit comparison',
        'raw_upstream_weights_vendored': False, 'raw_Hepta_data_included': False,
    }
    audit['precision_audit']['all_five_policies_exactly_optimal'] = all(
        int(x['exact_initial_optimality_gap']['numerator']) == 0 and len(x['full_state_bellman_violations']) == 0
        for x in p['unique_policy_results'])
    audit['precision_audit']['historical_author_solver_configuration_verified'] = False
    audit['precision_audit']['default_float_MDP_optimum'] = p['default_float_optimum']
    audit['precision_audit']['solver_configuration'] = p['default_solver_configuration']
    error = Fraction.from_float(p['default_float_optimum']) - Fraction(
        int(p['exact_optimum']['numerator']), int(p['exact_optimum']['denominator']))
    audit['precision_audit']['default_float_MDP_minus_exact'] = {
        'numerator': str(error.numerator), 'denominator': str(error.denominator), 'display': float(error)}
    audit['costs']['replay_peak_RSS_KiB'] = r['peak_RSS_KiB']
    failed = json.loads((root / 'coolmc_replay_v1/cloud_v1/SUMMARY.json').read_text())
    audit['retained_initial_dependency_failure'] = failed
    dump(out / 'ANALYSIS.json', audit)
    lineage = []
    for stage, name in [('coolmc_replay_v1', 'COLLECT_RECEIPT.private.json'),
                        ('coolmc_replay_v2', 'CLOUD_COLLECTED.private.json'),
                        ('coolmc_precision_v1', 'CLOUD_COLLECTED.private.json')]:
        record = json.loads((root / stage / name).read_text())['result']
        assert record['state'] == 'COLLECTED'
        release = record['receipts']['release']
        assert release['phase'] == 'released'
        lineage.append({'stage': stage, 'request_id': record['request_id'], 'provider': record['provider'],
            'resource_profile': record['intent']['colab_resource_profile'],
            'source_sha256': record['intent']['source_sha256'], 'state': record['state'],
            'updated_at': record['updated_at'], 'release_phase': release['phase'],
            'release_submit_attempts': release.get('release_submit_attempts'),
            'effects': {key: record['effects'][key]['status'] for key in ['allocate', 'run', 'release']},
            'artifact_manifest': {key: value for key, value in record['artifact_manifest'].items()
                                  if key.endswith(('.zip', '.json'))},
            'private_provider_session_bindings_omitted': True})
    dump(out / 'CLOUD_LINEAGE.json', lineage)
    copies = {
        'UPSTREAM_SOURCE_PINS.json': 'coolmc_replay_v1/UPSTREAM_SOURCE_PINS.json',
        'replay_v1/replay.py': 'coolmc_replay_v1/replay.py',
        'replay_v1/PROTOCOL.json': 'coolmc_replay_v1/PROTOCOL.json',
        'replay_v1/SUMMARY.json': 'coolmc_replay_v1/cloud_v1/SUMMARY.json',
        'replay_v1/PACKING_REVISION.json': 'coolmc_replay_v1/PACKING_REVISION.json',
        'replay_v2/replay.py': 'coolmc_replay_v2/replay.py',
        'replay_v2/PROTOCOL.json': 'coolmc_replay_v2/PROTOCOL.json',
        'replay_v2/SUMMARY.json': 'coolmc_replay_v2/cloud_v2/SUMMARY.json',
        'precision_v1/precision.py': 'coolmc_precision_v1/precision.py',
        'precision_v1/PROTOCOL.json': 'coolmc_precision_v1/PROTOCOL.json',
        'precision_v1/SUMMARY.json': 'coolmc_precision_v1/cloud_v1/SUMMARY.json',
        'precision_v1/INPUT_MANIFEST.json': 'coolmc_precision_v1/INPUT_MANIFEST.json',
        'precision_v1/LOCAL_QUALIFICATION.json': 'coolmc_precision_v1/LOCAL_QUALIFICATION.json',
    }
    for destination, source in copies.items():
        target = out / destination
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(root / source, target)
    rows = ['| 固定 run | step1：准确率 / 概率 | step2：准确率 / 概率 | 作者保存 best：准确率 / 概率 |',
            '|---|---:|---:|---:|']
    for run in audit['retained_runs']:
        cells = [f"{x['dataset_accuracy_percent']:.6f}% / {x['q']:.12g}" for x in run['stages']]
        rows.append('| ' + run['run'] + ' | ' + ' | '.join(cells) + ' |')
    (out / 'ALL_RETAINED_STAGES.md').write_text('# 全部固定阶段\n\n' + '\n'.join(rows) + '\n')
    print(json.dumps({'completed_runs': len(r['run_results']), 'stages': sum(len(x['stages']) for x in r['run_results']),
                      'extra_queries': len(r['additional_property_checks']), 'published_provider_lineages': len(lineage),
                      'new_scientific_executions': 0, 'analysis_sha256': sha((out / 'ANALYSIS.json').read_bytes())}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    main(parser.parse_args())
