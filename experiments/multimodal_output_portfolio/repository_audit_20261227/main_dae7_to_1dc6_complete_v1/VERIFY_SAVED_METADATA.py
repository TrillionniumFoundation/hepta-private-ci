"""Read saved public metadata only. No imports or execution of audited sources.

This checks identities, declared arithmetic/count relationships, and figure CSV
projections. It does not reopen historical binary archives or reproduce science.
"""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import csv
import hashlib
import json

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / 'repo_audit_main_delta_dae7_1dc6_v1'
CENSUS = json.loads((ROOT / 'CONTENT_CENSUS.json').read_text())
CHECKS = []


def check(name, actual, expected=True):
    CHECKS.append(dict(name=name, actual=actual, expected=expected, passed=actual == expected))


def identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob_sha1=hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest())


FILES = {}
for item in CENSUS['paths']:
    for root in (ROOT, PRIOR):
        path = root / 'read_sources' / item['path']
        if path.is_file():
            FILES[item['path']] = path
            got = identity(path)
            check('git_blob:' + item['path'], got['git_blob_sha1'], item['git_blob_sha1'])
            check('bytes:' + item['path'], got['bytes'], item['bytes'])
            break


def read(name):
    return json.loads(FILES[name].read_text())


W = 'research/wsp_continuation_20261226_29b5/'


def w(name):
    return read(W + name)


catalog = []
descriptors = []
all_identities = {p: identity(f) for p, f in FILES.items()}
by_sha = {}
for p, item in all_identities.items():
    by_sha.setdefault(item['sha256'], []).append(p)


def collect_descriptors(node, where, owner):
    if isinstance(node, dict):
        digest = node.get('sha256')
        size = node.get('bytes')
        if isinstance(digest, str) and len(digest) == 64 and isinstance(size, int):
            matches = by_sha.get(digest, [])
            descriptors.append(dict(owner=owner, pointer=where, bytes=size, sha256=digest,
                matched_saved_public_files=matches,
                scope='same saved public bytes' if matches else 'external, private, binary, or historical identity; not reopened'))
            for p in matches:
                check('descriptor_bytes:' + owner + ':' + where + ':' + p, size, all_identities[p]['bytes'])
        for key, value in node.items():
            collect_descriptors(value, where + '/' + str(key), owner)
    elif isinstance(node, list):
        for i, value in enumerate(node):
            collect_descriptors(value, where + '/' + str(i), owner)


manifest_comparisons = []
for name, file in sorted(FILES.items()):
    if file.suffix != '.json':
        continue
    data = json.loads(file.read_text())
    catalog.append(dict(path=name, **all_identities[name],
        schema=data.get('schema') if isinstance(data, dict) else None,
        top_level=list(data) if isinstance(data, dict) else dict(type='list', length=len(data)),
        scope='full JSON parse; interface/claim review as separately classified'))
    collect_descriptors(data, '', name)
    if 'MANIFEST' not in file.name or not isinstance(data, dict):
        continue
    entries = data.get('files', data.get('changed_files', data))
    if not isinstance(entries, dict):
        continue
    for relative, desc in entries.items():
        if not isinstance(desc, dict) or 'sha256' not in desc:
            continue
        candidates = [str(Path(name).parent / relative), relative]
        target = next((p for p in candidates if p in FILES), None)
        if target:
            got = all_identities[target]
            same = desc['sha256'] == got['sha256'] and desc.get('bytes', got['bytes']) == got['bytes']
            manifest_comparisons.append(dict(manifest=name, member=relative, head_path=target,
                declared=desc, current=got, same_as_head=same,
                interpretation='matches current head' if same else 'historical manifest versus later head; retained for explicit review'))

# Root terminal saved study: scope, named counts, exact displayed statistics.
result = w('root_terminal_32768/RESULT.public.json')
stats = w('root_terminal_32768/STATISTICS.public.json')
check('root.completed', result['completed'])
check('root.worlds', result['counts']['worlds_complete'], 32768)
check('root.generator_attempt_return', result['counts']['generator_attempts'], result['counts']['generator_returns'])
check('root.entropy_bytes', result['entropy_identity']['bytes'], 32768 * 16)
check('root.choices', result['counts']['rng_choices'], 32768 * 6)
check('root.freeze_before_holdout', result['candidate_frozen_unix_ns'] < result['holdout_started_unix_ns'])
for field in ('all_world_implementation_domain_proved', 'external_population_provenance_verified', 'production_eligible', 'pass_latching'):
    check('root.excluded.' + field, result[field], False)
for field in ('new_training', 'old_raw_world_reads_during_run', 'full_PMF_flows', 'source_and_checkpoint_writes'):
    check('root.zero.' + field, result[field], 0)
names = ['b17', 'ball_direct', 'ball_adam', 'full_mlp_adam']
for name in ['e6'] + names:
    n = 32768 if name == 'e6' else 23374
    for suffix in ('attempts', 'returns'):
        check('root.actor.' + name + '.' + suffix, result['Actor_counts'][name + '_predict_' + suffix], n)
for law in ('learned', 'independent'):
    check('root.endpoint.' + law, result['evaluation_counts'][law + '_endpoint_returns'], 23374)
check('root.family_size', len(stats['coordinates']), 10)
check('root.family_alpha', str(sum((F(c['alpha']) for c in stats['coordinates']), F(0))), stats['family_alpha'])
check('root.quality_passes', sum(q['conditional_model_quality_pass'] for q in stats['quality']), result['conditional_model_passes'])
for c in stats['coordinates']:
    tag = c['coordinate'] + ':' + c['law']
    check('coordinate.count:' + tag, c['count'], 32768)
    check('coordinate.threshold:' + tag, str(1 / F(c['alpha'])), c['threshold'])
    check('coordinate.cap:' + tag, F(c['component_cap']) == len(c['bet_fractions']) / F(c['alpha']))
    check('coordinate.final_pass:' + tag, F(c['mixture_lower']) >= F(c['threshold']), c['passed'])
    check('coordinate.scope:' + tag, c['external_provenance_verified'], False)
for q in stats['quality']:
    for law, signs in q['sign_counts'].items():
        check('sign.total:' + q['proposal'] + ':' + law, sum(signs.values()), 32768)
        c = next(c for c in stats['coordinates'] if c['coordinate'] == q['proposal'] and c['law'] == law)
        check('mean.source:' + q['proposal'] + ':' + law, F(q['empirical_OOD_mean'][law]), F(c['empirical_mean']))
rows = list(csv.DictReader(FILES[W + 'root_terminal_32768/figures/Hepta_WSP_Root_Terminal_32768_20261227.csv'].open()))
check('figure.csv_rows', len(rows), 8)
for row in rows:
    q = next(q for q in stats['quality'] if q['proposal'] == row['candidate'])
    tag = row['candidate'] + ':' + row['law']
    check('figure.exact_mean:' + tag, F(row['empirical_OOD_mean_delta_exact']), F(q['empirical_OOD_mean'][row['law']]))
    check('figure.pass:' + tag, row['conditional_model_quality_pass'], str(q['conditional_model_quality_pass']))
    check('figure.signs:' + tag, [int(row[x]) for x in ('positive', 'negative', 'zero')], [q['sign_counts'][row['law']][x] for x in ('positive', 'negative', 'zero')])

# Native control and shared graph claims: arithmetic and exact public pins only.
native = w('native_root_control/NATIVE_QUALIFICATION_RESULT.public.json')
c = native['counters']
check('native.ok', native['ok'])
check('native.call_sum', c['boundary_calls'] + c['saved_phase0_calls'] + c['saved_phase1_calls'], c['actual_native_calls'])
check('native.recorded', c['recorded_calls'], c['actual_native_calls'])
check('native.phase1', c['saved_phase1_calls'], 4 * c['parent_submit_worlds'])
check('native.raw_bytes', native['raw_calls']['bytes'], 64 * c['actual_native_calls'])
check('native.return_code_sum', sum(native['return_code_counts'].values()), c['actual_native_calls'])
for key, path in [('core', 'ROOT_TERMINAL_CONTROL.core.json'), ('edges', 'EDGE_DOMAIN.json'), ('ieee_result', 'IEEE_RESULT.public.json'), ('runner', 'qualify_native_root.py')]:
    check('native.public_binding:' + key, native['bindings'][key]['sha256'], all_identities[W + 'native_root_control/' + path]['sha256'])
ieee = w('native_root_control/IEEE_RESULT.public.json')
check('native.ieee_summary_proved', ieee['proved'])
check('native.ieee_cases', len(ieee['checks']), 20)
integration = w('native_root_control/INTEGRATION_RESULT.public.json')
check('integration.calls', integration['actual_native_calls'], 80 + 4 * 42)
check('integration.bytes', integration['native_call_records']['bytes'], 56 * integration['actual_native_calls'])
check('integration.word_pairs', integration['checks']['F64_word_pairs_exact'], 50 * integration['checks']['full_output_pairs_exact'])
check('integration.scoped_iid', integration['checks']['scope_false_queries'], 16)
shared = w('shared_root_forward/FULL_RESULT.public.json')
sc = shared['full_shared_source_counts']
check('shared.outputs', sc['full_prediction_outputs'], 32768 + 4 * 23374)
check('shared.encoders', sc['encoder_invocations_source_bound'], 32768 + 23374)
check('shared.words', shared['checks']['F64_word_pairs_exact'], sc['full_prediction_outputs'] * 50)
check('shared.gain_tail_sites', shared['checks']['paired_G_tail_equalities'], 32768 * 4 * 2 * 2)
check('shared.no_universal_float_claim', shared['universal_float_equivalence_proved'], False)
costs = w('shared_root_forward/MEASURED_COSTS.public.json')
for row in costs['ABBA']:
    check('ABBA.queries:' + row['workload'], [row[k]['queries'] for k in ('shared', 'unshared')], [512, 512])
    check('ABBA.ratio:' + row['workload'], row['unshared']['graph_CPU'] / row['shared']['graph_CPU'], row['graph_CPU_ratio_unshared_over_shared'])
check('ABBA.negative_preserved', next(x for x in costs['ABBA'] if x['workload'] == 'b17')['graph_CPU_ratio_unshared_over_shared'] < 1)
check('ABBA.non_universal', costs['fixed_ABBA_not_general_hardware_speed_proof'])

# Saved two-world law-relative attainment, distinct from absolute maximin.
attain = w('common_policy_attainment/attainment/RESULT.public.json')
for law, row in attain['laws'].items():
    for kind in ('parent', 'common_policy'):
        vals = {k: F(v['exact']) for k, v in row[kind].items()}
        check('common.J:' + law + ':' + kind, vals['mean'] - vals['CVaR95'] / 4 - vals['calls'] / 100, vals['J'])
    check('common.improvement:' + law, F(row['common_policy']['J']['exact']) - F(row['parent']['J']['exact']), F(row['improvements']['J']['exact']))
    sr = attain['saved_upper_record_checks'][law]
    check('common.threshold_sum:' + law, sr['active_thresholds'] + sr['saved_excluded_thresholds'], sr['saved_thresholds'])
check('common.alias_count', attain['saved_policy_alias_checks'], attain['primitive_classes'] * 17)
robust = attain['robust_minimum_own_parent_J_improvement']
check('common.relative_zero_gap', F(robust['upper']['exact']) - F(robust['lower']['exact']), F(robust['gap']))
check('common.absolute_gap_retained', F(attain['laws']['learned']['inherited_absolute_J_upper']['exact']) > F(attain['laws']['learned']['common_policy']['J']['exact']))
for key in ('population_generalization', 'neural_weight_realizability_proved', 'all_world_implementation_proof', 'independent_repricing_of_old_upper', 'unrestricted_absolute_or_weighted_J_optimum_claim'):
    check('common.excluded:' + key, attain[key], False)

def clean(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    return value


report = dict(schema='repo-audit.saved-public-metadata-consistency.v1',
    base=CENSUS['base'], head=CENSUS['head'],
    scope='saved text metadata and exact rational count/arithmetic consistency; no raw archive/science replay',
    passed=all(c['passed'] for c in CHECKS), check_count=len(CHECKS), checks=clean(CHECKS),
    public_text_files_hashed=len(FILES), json_files_parsed=len(catalog), json_catalog=catalog,
    manifest_current_head_comparisons=manifest_comparisons,
    historical_or_revised_manifest_rows=[r for r in manifest_comparisons if not r['same_as_head']],
    descriptor_count=len(descriptors), descriptor_matches=sum(bool(d['matched_saved_public_files']) for d in descriptors),
    descriptors=descriptors, candidate_imports=0, candidate_execution=0, new_science=0,
    binary_archives_reopened=0, target_payload_reads=0)
out = ROOT / 'SAVED_PUBLIC_METADATA_REVIEW.json'
with out.open('x') as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write('\n')
print(json.dumps(dict(passed=report['passed'], checks=len(CHECKS), json_files=len(catalog),
    text_files=len(FILES), descriptors=len(descriptors), descriptor_matches=report['descriptor_matches'],
    manifest_rows=len(manifest_comparisons), historical_rows=len(report['historical_or_revised_manifest_rows']),
    result=identity(out), failures=[c for c in clean(CHECKS) if not c['passed']]), ensure_ascii=False))
