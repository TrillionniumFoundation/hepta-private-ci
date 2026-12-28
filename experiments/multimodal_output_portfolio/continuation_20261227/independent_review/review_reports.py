"""Independent arithmetic and provenance review of the already frozen reports.

This reads collected JSON/log originals, not the yet-transferring NPZ payloads.
The separate remote collection audit verified those payloads and their manifests.
No new statistical tests, candidate selection, or dataset preprocessing occurs.
"""
import hashlib
import json
import math
from pathlib import Path
import zipfile

ROOT = Path('/home/agent/ndu_compute_release_r2/paired_analysis_v1')
REPORTS = ROOT / 'reports'
OUT = Path(__file__).parent
SEEDS = (1103, 2207, 3301)
ROUTES = ('STOP', 'T', 'TI', 'I', 'IT')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def local(remote):
    marker = '/audit/extracted/'
    assert marker in remote
    return REPORTS / 'audit/extracted' / remote.split(marker, 1)[1]


def close(a, b, tolerance=2e-12):
    assert math.isfinite(a) and math.isfinite(b)
    error = abs(a - b)
    assert error <= tolerance, (a, b, error)
    return error


def main():
    original_zip = ROOT / 'PAIRED_ANALYSIS_REPORTS.zip'
    assert sha(original_zip) == 'd1f9f0c65186ad435e14e52a45dfab28d0b442602f3bbc87523f87681012920d'
    with zipfile.ZipFile(original_zip) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist()))
        files = [item for item in archive.infolist() if not item.is_dir()]
        for item in files:
            assert (REPORTS / item.filename).read_bytes() == archive.read(item)
    audit = read(REPORTS / 'audit/COLLECTION_AUDIT.json')
    execution = read(REPORTS / 'aggregates/AGGREGATION_RECEIPT.json')
    parity = read(REPORTS / 'aggregates/SHARED_BASELINE_PARITY.json')
    diagnostic = read(REPORTS / 'aggregates/DESCRIPTIVE_DIAGNOSTICS.json')
    assert audit['complete'] and audit['complete_pairs'] == 30 and audit['complete_scientific_shards'] == 60
    assert not audit['missing_pairs'] and len(audit['attempts']) == 9
    assert execution['complete'] and all(x['exit_code'] == 0 for x in execution['receipts'].values())
    assert execution['audit_sha256'] == diagnostic['audit_sha256'] == sha(REPORTS / 'audit/COLLECTION_AUDIT.json')
    assert execution['source_sha256'] == 'cc8c6dae8cfcb57189afd648b9fdd5b190e0b431755438ab92c3d03ae74133c4'
    assert audit['audit_source_sha256'] == 'd10b81f99cc04bc88ba2b2bc01b139d1cc431ab8badc0917061b1be7a6d419c4'
    assert diagnostic['source_sha256'] == '1187d3cc67f9af180f1d1c4b9ecd4c924168e4974fddfba8843db4d291df9859'
    assert parity['passed'] and parity['rows_per_checkpoint'] == 10000 and not parity['actual_rollouts_compared']
    assert parity['validator_source_sha256'] == '6c54356e6f600b60054b83a2fce78ed92e0e837e719236cbc889659915292a9b'
    assert all(x['bitwise_array_equal'] and x['maximum_absolute_difference'] == 0 and x['failed_rows'] == 0
               for seed in parity['checks'].values() for x in seed.values())
    family = audit['conditional_iid_family']
    assert family['comparison_count'] == 21 and family['alpha'] == .05 and not family['iid_assumption_established']
    original_receipts = list((ROOT / 'receipts').glob('*/ndu_eval_paired_*_receipt.json'))
    assert len(original_receipts) == 9
    receipt_hashes = {sha(p): read(p) for p in original_receipts}
    for attempt in audit['attempts']:
        receipt = receipt_hashes[attempt['receipt_sha256']]
        assert receipt['status'] == 'complete' and receipt['exit_code'] == 0
        assert receipt['artifact']['sha256'] == attempt['archive_sha256']
        assert receipt['completed_pairs'] == attempt['completed_pairs']
    summaries = {}
    checked_manifest_json = 0
    for item in audit['shards']:
        key = (item['study'], item['seed'], item['row_start'])
        assert key not in summaries
        directory = local(item['directory'])
        manifest_path = directory / 'FILE_MANIFEST.json'
        assert sha(manifest_path) == item['manifest_sha256']
        manifest = read(manifest_path)
        for name, identity in manifest['files'].items():
            if name.endswith('.json'):
                path = directory / name
                assert path.stat().st_size == identity['bytes'] and sha(path) == identity['sha256']
                checked_manifest_json += 1
        summary = read(directory / ('EVALUATION_SUMMARY.json' if item['study'] == 'r2' else 'JOINT_SUMMARY.json'))
        assert summary['rows'] == 1000 and summary['seed'] == item['seed']
        assert summary['conditional_iid_family'] == family
        summaries[key] = summary
    assert set(summaries) == {(study, seed, first) for study in ('r2', 'r3') for seed in SEEDS for first in range(0,10000,1000)}
    errors = {'root_ce': 0., 'contrast': 0., 'diagnostic_mean': 0., 'summary_actual_mean': 0.}
    model_metrics = {}
    aggregates = {}
    for study, name in [('r2','r2/AGGREGATE.json'),('r3','r3/JOINT_AGGREGATE.json')]:
        aggregate_path = REPORTS / 'aggregates' / name
        aggregate = read(aggregate_path)
        aggregates[study] = aggregate
        for filename, identity in read(aggregate_path.parent / 'FILE_MANIFEST.json')['files'].items():
            if not filename.endswith('.json'):
                continue
            path = aggregate_path.parent / filename
            assert path.stat().st_size == identity['bytes'] and sha(path) == identity['sha256']
        assert aggregate['conditional_iid_family'] == family
        assert aggregate['rows_per_checkpoint'] == 10000 and aggregate['checkpoint_seeds'] == list(SEEDS)
        model_metrics[study] = {}
        for j, strategy in enumerate(aggregate['strategies']):
            values = []
            for i, seed in enumerate(SEEDS):
                chunks = [summaries[study, seed, first] for first in range(0,10000,1000)]
                exact = [chunk['exact'][strategy] for chunk in chunks]
                moment = math.fsum(x['mean_moment'] for x in exact) / 10
                ce = -math.log(moment) / 2
                errors['root_ce'] = max(errors['root_ce'], close(ce, aggregate['exact_benchmark_ce'][i][j]))
                metrics = {'seed': seed, 'root_ce': ce, 'mean_moment': moment}
                for field in ('mean_conditional_ce','mean_macs','mean_net_utility','mean_quality'):
                    metrics[field] = math.fsum(x[field] for x in exact) / 10
                assert metrics['root_ce'] <= metrics['mean_conditional_ce'] + 2e-12
                close(metrics['mean_net_utility'], metrics['mean_quality'] - 5e-6 * metrics['mean_macs'])
                metrics['route_mass'] = {route: math.fsum(x['route_mass'][route] for x in exact) / 10 for route in ROUTES}
                close(math.fsum(metrics['route_mass'].values()), 1.)
                actual = diagnostic['diagnostics'][study][str(seed)][strategy]['all']
                metrics['actual'] = actual
                for source_key, diagnostic_key in [('mean_quality','mean_joint_quality'),('mean_net_utility','mean_actual_net'),
                         ('mean_macs' if study == 'r2' else 'mean_linear_macs','mean_selected_linear_macs')]:
                    value = math.fsum(c['actual'][strategy][source_key] for c in chunks) / 10
                    errors['summary_actual_mean'] = max(errors['summary_actual_mean'], close(value, actual[diagnostic_key], 1e-8 if 'macs' in source_key else 2e-12))
                values.append(metrics)
            model_metrics[study][strategy] = {'per_checkpoint': values,
                'mean_fixed_checkpoint_root_ce': math.fsum(x['root_ce'] for x in values) / 3,
                'mean_expected_linear_macs': math.fsum(x['mean_macs'] for x in values) / 3,
                'mean_expected_quality': math.fsum(x['mean_quality'] for x in values) / 3,
                'mean_actual_token_accuracy': math.fsum(x['actual']['token_accuracy'] for x in values) / 3,
                'mean_actual_weighted_pixel_mse_all_outputs': math.fsum(x['actual']['mean_weighted_pixel_mse_all_outputs'] for x in values) / 3}
        for contrast, entry in aggregate['contrasts'].items():
            left, right = contrast.split('_minus_', 1)
            differences = [a['root_ce'] - b['root_ce'] for a,b in zip(model_metrics[study][left]['per_checkpoint'],model_metrics[study][right]['per_checkpoint'])]
            for a,b in zip(differences,entry['per_checkpoint_ce_difference']):
                errors['contrast'] = max(errors['contrast'], close(a,b))
            close(math.fsum(differences)/3,entry['mean_fixed_checkpoint_ce_difference'])
            assert all(value is False for value in entry.get('conditional_iid_improvement_certified',entry.get('conditional_iid_improvement_bound_negative')))
    # Independently pool every predeclared diagnostic without importing its aggregator.
    diagnostic_chunks = {}
    for item in audit['diagnostics']:
        path = local(item['path'])
        assert sha(path) == item['sha256']
        record = read(path)
        key = (item['study'],item['seed'])
        diagnostic_chunks.setdefault(key,[]).append(record['diagnostics'])
    checked_groups = 0
    for study,seeds in diagnostic['diagnostics'].items():
        for seed,strategies in seeds.items():
            chunks = diagnostic_chunks[study,int(seed)]
            assert len(chunks) == 10
            for strategy, groups in strategies.items():
                assert list(sorted(groups)) == list(sorted(diagnostic['groups']))
                for group,final in groups.items():
                    source = [chunk[strategy][group] for chunk in chunks]
                    count = sum(x['rows'] for x in source)
                    assert count == final['rows']
                    active = [x for x in source if x['rows']]
                    for metric in ('token_accuracy','mean_weighted_pixel_mse_all_outputs','mean_joint_quality','mean_actual_net','mean_selected_linear_macs'):
                        value = math.fsum(x[metric]*x['rows'] for x in active) / count
                        error = close(value,final[metric],1e-8 if metric.endswith('macs') else 2e-12)
                        errors['diagnostic_mean'] = max(errors['diagnostic_mean'],error)
                    for route in ROUTES:
                        assert sum(x['route_counts'][route] for x in active) == final['route_counts'][route]
                    correct = sum(round(x['token_accuracy']*x['rows']) for x in active)
                    assert correct == final['correct_tokens']
                    checked_groups += 1
    assert checked_groups == (9+4)*3*14
    r2, r3 = model_metrics['r2'],model_metrics['r3']
    stop = [x['root_ce'] for x in r2['static_STOP']['per_checkpoint']]
    static_dominates = all(all(s > x['root_ce'] for s,x in zip(stop, model_metrics[study][name]['per_checkpoint']))
         for study,names in [('r2',('direct_root_only','direct_all_heads')),('r3',('joint_moment','joint_expected_net'))] for name in names)
    assert static_dominates
    result = {'schema':'hepta.ndu.independent-collected-report-review.v1','passed':True,
      'source_sha256':sha(Path(__file__)), 'original_report_zip_sha256':sha(original_zip),'original_report_zip_files':len(files),
      'coverage':{'attempts':9,'complete_pairs':30,'scientific_shards':60,'rows_per_checkpoint_per_study':10000,
                  'manifest_bound_json_files_rechecked':checked_manifest_json,'diagnostic_groups_independently_recomputed':checked_groups},
      'remote_raw_npz_audit_passed':True,'local_raw_npz_audit_repeated':False,
      'limitations':'This review rechecks original collected JSON bytes and independent aggregation arithmetic. Full raw NPZ payload verification ran remotely with the frozen collection audit; complete original archives are being preserved/published separately.',
      'arithmetic_max_absolute_errors':errors,'shared_baseline_exact_law_bitwise_equal':True,
      'conditional_iid_family':family,'conditional_iid_certifications':0,
      'model_metrics':model_metrics,
      'registered_primary_contrasts':{study:aggregate['contrasts'] for study,aggregate in aggregates.items()},
      'descriptive_post_result_observations':{'static_STOP_root_ce_above_all_four_new_configurations_for_each_seed':static_dominates,
          'joint_moment_below_expected_net_for_all_three_seeds':all(x<0 for x in aggregates['r3']['contrasts']['joint_moment_minus_joint_expected_net']['per_checkpoint_ce_difference']),
          'new_inferential_test_or_candidate_selection':False},
      'scientific_sources_modified':False,'actual_baseline_streams_differ_between_studies':True,
      'scope':'Digit-class token plus 8x8 image only; frozen MNIST finite benchmark, no writer-independent or natural-media generalization claim.'}
    (OUT/'INDEPENDENT_REPORT_REVIEW.json').write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({'passed':True,'errors':errors,'groups':checked_groups,'static_STOP_above_all_new':static_dominates}))


if __name__ == '__main__':
    main()
