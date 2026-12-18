"""Independent post-result ledger and exact-statistics audit; no model execution.

This reads retained native responses when --raw-calls is supplied. It never
imports the producer, sampler, statistics module, model, or DP implementation.
It does not repeat the full policy-value DP or certify market generalization.
"""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import gzip
import hashlib
import json
import math
import os
import resource
import signal
import struct
import sys
import time

ROOT = Path(sys.argv[1]).resolve()
RAW_CALLS = '--raw-calls' in sys.argv[2:]
OUTPUT = ROOT / ('RAW_CALL_AUDIT_RESULT.json' if RAW_CALLS else 'RESULT_AUDIT.json')
LABELS = ('joint_q91', 'linear_q79', 'joint_fista', 'joint_adam')
DOMAINS = ('iid', 'ood')
OBJECTIVES = ('linear', 'ndu')
ANCHOR = '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
REFERENCE = '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'
PINS = {
    'EXECUTION_PLAN.json': 'e17d22402db88cdf2e41a0599cab9b1550995c28513a41a3d0f27123224bfcac',
    'readback/EVIDENCE_MANIFEST.json': '4f90e8417ce9ee14c12f3f1af8e5ea73104541441ac8428981f6757145cdb343',
    'draw/SCHEDULES.json': '85065838ac5de3b9f122e2a0b7975aab9248030c896079eda6a84758537f5f47',
    'draw/RESULT.json': '530891a4f5aa537a2cd41ae512cc28734c0551a9f662308799ae3458a3505eb2',
    'draw/ENTROPY.jsonl': '13d859183d8d53ad7e4efc73a556d9038720b6d28a6f087ab49e92619e1d5c9b',
}
RESULT_SHA = '533870bdc0347ed6b04647bd543071a278fc06d447bd37b4f2e8699fc1f07ce8'
PROFILES = {
    'feature': ('hepta.fit53-train64-feature-reader.v1', '052673d78d67935a838974e5716b99763188de4f244746ad9a9d17fa4d2ebeb1'),
    'linear': ('hepta.joint-renewal.fit53-fixed-reference-policy-delta-guard.v1', '67213cb881d05ba45abe67b4384d359c095f91f305aed69e54e414d873dba24b'),
    'ndu': ('hepta.joint-renewal.fit53-fixed-reference-cost-only-ndu-guard.v1', '6fcf62b29e6d1e45a95af1aa83b261af86c12f76e78d83b472de6e06e14d6a6d'),
}
COUNTS = Counter()
READS = {}
start = time.perf_counter()
cpu = time.process_time()


def check(value, name):
    COUNTS[name] += 1
    if not value:
        raise AssertionError(name)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_pinned(relative, expected):
    p = ROOT / relative
    check(p.is_file() and not p.is_symlink(), 'regular_input')
    raw = p.read_bytes()
    check(sha(raw) == expected, 'input_sha256')
    READS[relative] = expected
    return raw


def rational(x):
    if isinstance(x, dict):
        n = int(x['numerator_hex'], 16)
        e = x['binary_exponent']
        d = x['denominator_u64']
        check(type(e) is int and type(d) is int and d > 0, 'exact_scalar_encoding')
        return F(n, d) * (F(2) ** e)
    return F(x)


def band(x):
    lo, hi = rational(x['lo']), rational(x['hi'])
    check(lo <= hi, 'ordered_interval')
    # Native Rust marks its approximate rendering display_only. Its exact
    # numerator/exponent/denominator is the proof value; a double-rounded
    # presentation endpoint must not enter an exact-equality assertion.
    display = x.get('display')
    if display is not None:
        check(display == [float(lo), float(hi)], 'display_is_not_source_of_truth')
    return lo, hi


def sign_counts(x, expected):
    check(x['total'] == expected, 'state_count')
    check(all(type(x[k]) is int and x[k] >= 0 for k in ('strict_positive', 'strict_negative', 'unresolved', 'exact_zero', 'nonnegative_boundary', 'nonnegative')), 'nonnegative_counts')
    check(x['strict_positive'] + x['strict_negative'] + x['unresolved'] + x['exact_zero'] + x['nonnegative_boundary'] == expected, 'complete_sign_partition')
    check(x['nonnegative'] == x['strict_positive'] + x['exact_zero'] + x['nonnegative_boundary'], 'nonnegative_partition')
    check(x['all_nonnegative'] == (x['nonnegative'] == expected), 'all_state_predicate')


def main():
    check(not OUTPUT.exists(), 'create_only_result')
    for path, digest in PINS.items():
        read_pinned(path, digest)
    result_path = 'evaluation/RESULT.json' if RAW_CALLS else 'readback/RESULT.json'
    result = json.loads(read_pinned(result_path, RESULT_SHA))
    plan = json.loads((ROOT / 'EXECUTION_PLAN.json').read_bytes())
    schedules = json.loads((ROOT / 'draw/SCHEDULES.json').read_bytes())['worlds']
    manifest = json.loads((ROOT / 'readback/EVIDENCE_MANIFEST.json').read_bytes())
    files = {e['path']: e for e in manifest['files']}
    check(len(files) == len(manifest['files']) == 5762, 'complete_unique_manifest')
    check(sum(e['bytes'] for e in files.values()) == 751392343, 'all_evaluation_bytes')
    check(result['evidence_bytes_before_result'] + len((ROOT / result_path).read_bytes()) == 751392343, 'result_size_accounted')
    check(result['status'] == 'COMPLETE_ALL_FIXED_CANDIDATES_AND_WORLDS' and result['inputs_unchanged'], 'complete_result')
    check(result['candidate_selection'] is False and result['new_draws'] == result['optimizer_calls'] == 0, 'no_post_draw_adaptation')
    check((result['feature_calls'], result['policy_calls'], result['ndu_calls']) == (128, 512, 512), 'all_fixed_call_counts')
    check(result['plan_sha256'] == PINS['EXECUTION_PLAN.json'] and result['schedules_sha256'] == PINS['draw/SCHEDULES.json'], 'result_bindings')
    check(plan['excluded_count'] == 17396 and len(plan['excluded_schedule13']) == 17396, 'known_history_scope')
    check(list(plan['model_order']) == list(LABELS), 'fixed_model_order')
    check(len(result['worlds']) == len(schedules) == 256, 'complete_worlds')
    check([(w['domain'], w['ordinal']) for w in result['worlds']] == [(d, i) for d in DOMAINS for i in range(128)], 'fixed_world_order')
    for relative, key in (('draw/RESULT.json', 'draw_result'), ('draw/SCHEDULES.json', 'schedules'), ('draw/ENTROPY.jsonl', 'entropy')):
        p = result['draw_binding'][key]
        check(p['sha256'] == PINS[relative] and p['bytes'] == (ROOT / relative).stat().st_size, 'pre_forward_binding')
    check(all(result['draw_binding'][k] == 0 for k in ('feature_calls', 'policy_calls', 'ndu_calls')), 'binding_precedes_calls')
    for i, (w, public) in enumerate(zip(result['worlds'], schedules)):
        check(all(w[k] == public[k] for k in ('domain', 'ordinal', 'public_sha256', 'schedule13_sha256')), 'world_identity')
        check(set(w['models']) == set(LABELS), 'complete_candidate_set')
        band(w['baseline_root_value'])
        for label in LABELS:
            linear = w['models'][label]['linear']
            ndu = w['models'][label]['ndu']
            check(linear['states'] == w['states'] == linear['native']['states_checked'] == linear['native']['states_enumerated'] == ndu['native']['native_states'], 'same_native_state_graph_size')
            check(linear['changed_actions'] == ndu['changed_actions'] == linear['native']['changed_actions'], 'same_selected_actions')
            for objective, entry in (('linear', linear), ('ndu', ndu)):
                native = entry['native']
                check(native['public_sha256'] == w['public_sha256'] and native['world_id'] == public['public']['id'], 'native_world_identity')
                check(native['environment_reference_sha256'] == REFERENCE and native['environment_graph_sha256'] == linear['native']['environment_graph_sha256'], 'fixed_law_graph_identity')
                check(all(native[k] is False for k in ('market_noninferiority', 'external_environment_authenticated', 'population_decoder_authenticated', 'continuous_ctmc_exactness_claimed', 'environment_changed_by_candidate')), 'no_unsupported_external_claims')
                lo, hi = band(entry['independent_gain'])
                if objective == 'linear':
                    a, b = band(native['root_gross_gain'])
                    check(a <= lo <= hi <= b, 'independent_linear_inside_native')
                    band(entry['independent_root_value'])
                else:
                    check((lo, hi) == band(native['root_cost_only_ndu_gain']), 'exact_native_ndu_gain')
                    indie = entry['independent']
                    check((lo, hi) == tuple(F(v) for v in indie['root_gain_exact']), 'exact_independent_ndu_gain')
                    for k in indie:
                        if k != 'root_gain_exact':
                            check(indie[k] == native[k], 'independent_ndu_native_identity')
                    sign_counts(native['all_augmented_states'], entry['states'])
                    sign_counts(native['zero_cost_states'], w['states'])
                    check(entry['negative_states'] == native['all_augmented_states']['strict_negative'] and entry['unresolved_states'] == native['all_augmented_states']['unresolved'], 'ndu_sign_counts')
                    check(native['augmented_states'] == entry['states'] and native['all_legal_states_seeded_at_cost_zero'] and native['complete_native_state_cost_closure'], 'complete_cost_closure')
                check(entry['all_state_retention'] == (native['accepted'] and entry['negative_states'] == entry['unresolved_states'] == 0), 'retention_predicate')
    stats = result['statistics']
    constants = stats['constants']
    root = F(176776696, 10**9)
    check(root * root > F(8, 256) and sum(F(8**k, math.factorial(k)) for k in range(24)) > 1120, 'exact_hoeffding_upper_bounds')
    check(constants['simultaneous_intervals'] == 28 and F(constants['familywise_alpha']) == F(1, 20) and constants['n_per_domain'] == 128 and constants['log_argument'] == 1120 and constants['log_upper'] == 8 and F(constants['sqrt_upper']) == root, 'prespecified_familywise_constants')
    missing = 512 * 128 * (F(1, 3 * 48**6 - 17396 - 128 + 1) + F(1, 3 * 72**6 - 17396 - 128 + 1))
    check(F(constants['conditional_lost_history_collision_upper']) == missing and constants['all_missing_history_excluded'] is False, 'conditional_missing_history_bound')
    summaries = []
    pairs = [(label, 'original') for label in LABELS] + [('joint_q91', label) for label in LABELS[1:]]
    for domain in DOMAINS:
        rows = [w for w in result['worlds'] if w['domain'] == domain]
        check(len(rows) == 128, 'domain_sample_size')
        for objective in OBJECTIVES:
            group = stats['domains'][domain]['objectives'][objective]
            limit = F(2) if objective == 'ndu' else F(2) + {'iid': F(616, 1000), 'ood': F(1201, 1000)}[domain]
            radius = 2 * limit * root
            check([(c['candidate'], c['baseline']) for c in group['contrasts']] == pairs, 'complete_prespecified_contrasts')
            for record, (candidate, baseline) in zip(group['contrasts'], pairs):
                bounds = []
                for w in rows:
                    a, b = band(w['models'][candidate][objective]['independent_gain'])
                    c, d = (F(0), F(0)) if baseline == 'original' else band(w['models'][baseline][objective]['independent_gain'])
                    bounds.append((max(-limit, a-d), min(limit, b-c)))
                lo = sum(a for a, b in bounds) / 128
                hi = sum(b for a, b in bounds) / 128
                check((lo, hi) == band(record['finite_mean_gain']), 'exact_finite_mean')
                check((max(-limit, lo-radius), min(limit, hi+radius)) == band(record['simultaneous_95_percent_population_interval']), 'exact_familywise_interval')
                counts = [sum(a > 0 for a, b in bounds), sum(b < 0 for a, b in bounds), sum(a == b == 0 for a, b in bounds)]
                counts.append(128 - sum(counts))
                check(counts == [record[k] for k in ('positive_roots', 'negative_roots', 'zero_roots', 'unresolved_roots')], 'root_sign_partition')
                check(F(record['half_width_exact']) == radius and record['positive_population_gain_certified'] == (lo-radius > 0), 'population_claim')
                summaries.append({'domain': domain, 'objective': objective, 'candidate': candidate, 'baseline': baseline, 'mean': [float(lo), float(hi)], 'ci': [float(max(-limit, lo-radius)), float(min(limit, hi+radius))], 'root_signs': counts})
            for label in LABELS:
                total = group['models'][label]
                for key in ('states', 'changed_actions', 'negative_states', 'unresolved_states'):
                    check(total[key] == sum(w['models'][label][objective][key] for w in rows), 'all_world_totals')
                check(total['all_state_retention'] == all(w['models'][label][objective]['all_state_retention'] for w in rows), 'all_world_retention')
    calls = result['calls']
    expected = []
    for first in range(0, 256, 2):
        expected.append((first, 'feature', None, f'{first:03d}_features'))
        for label in LABELS:
            expected.extend([(first, 'linear', label, f'{first:03d}_{label}'), (first, 'ndu', label, f'{first:03d}_{label}_ndu')])
    check(len(calls) == len(expected) == 1152, 'all_call_records')
    expected_files = {'evaluation/PRE_FORWARD_BINDING.json', 'evaluation/RESULT.json'}
    previous_started = 0
    raw_request_bytes = raw_response_bytes = 0
    for call, (first, kind, label, stem) in zip(calls, expected):
        check(call['kind'] == kind and call['exit_code'] == 0 and call['child_reaped'], 'completed_ordered_calls')
        names = ['evaluation/' + stem + suffix for suffix in ('.STARTED.json', '.CALL.json', '.request.json.gz', '.response.json.gz', '.stderr')]
        expected_files.update(names)
        for name in names:
            check(name in files, 'complete_call_artifacts')
        for key in ('request', 'response', 'stderr'):
            pin = call[key] if key == 'stderr' else call[key]['compressed']
            rel = 'evaluation/' + Path(pin['path']).name
            check((pin['bytes'], pin['sha256']) == (files[rel]['bytes'], files[rel]['sha256']), 'call_manifest_binding')
        if not RAW_CALLS:
            continue
        retained = {}
        for name in names:
            record = files[name]
            raw = read_pinned(name, record['sha256'])
            check(len(raw) == record['bytes'], 'raw_file_size')
            if name.endswith('.json.gz'):
                key = 'request' if '.request.' in name else 'response'
                with gzip.open(ROOT / name, 'rb') as f:
                    body = f.read(call[key]['raw_bytes'] + 1)
                check(len(body) == call[key]['raw_bytes'] and sha(body) == call[key]['raw_sha256'], 'decompressed_body_identity')
                retained[key] = json.loads(body)
                if key == 'request': raw_request_bytes += len(body)
                else: raw_response_bytes += len(body)
            elif name.endswith('.STARTED.json'):
                retained['started'] = json.loads(raw)
            elif name.endswith('.CALL.json'):
                check(json.loads(raw) == call, 'native_call_record_identity')
            else:
                check(raw == b'', 'no_native_stderr')
        req, res, begun = retained['request'], retained['response'], retained['started']
        candidate = ANCHOR if label is None else plan['models'][label][1]
        check(begun['request_sha256'] == res['request_sha256'] == call['request']['raw_sha256'], 'started_request_response_identity')
        check(begun['candidate_sha256'] == candidate and begun['started_unix_ns'] > previous_started, 'started_order')
        previous_started = begun['started_unix_ns']
        check((req['profile'], req['expected_implementation_sha256']) == PROFILES[kind] and res['profile'] == req['profile'], 'request_profile')
        check(res['source_identity']['implementation_sha256'] == PROFILES[kind][1], 'native_source_implementation')
        for key, expected_sha in (('original', ANCHOR), ('candidate', candidate), ('environment_reference', REFERENCE)):
            check(sha(req[key + '_json'].encode()) == req['expected_' + key + '_sha256'] == res[key + '_sha256'] == expected_sha, 'actual_native_input_bytes')
        check(all(res[k] is False for k in ('production_eligible', 'effect_authorized', 'incumbent_adoption', 'actual_priced_net_claimed')), 'no_native_effect')
        check(res['quality']['complete_requested_cohort_evaluated'] and len(res['quality']['worlds']) == len(req['worlds']) == 2, 'complete_native_pair')
        for position, public in enumerate(schedules[first:first+2]):
            public_raw = req['worlds'][position]['public_json'].encode()
            check(sha(public_raw) == req['worlds'][position]['expected_public_sha256'] == public['public_sha256'] and json.loads(public_raw) == public['public'], 'actual_native_schedule')
            check(res['quality']['worlds'][position]['public_sha256'] == public['public_sha256'], 'native_response_schedule')
            if kind != 'feature':
                check(res['quality']['worlds'][position] == result['worlds'][first+position]['models'][label][kind]['native'], 'raw_native_quality_equals_retained_result')
        if kind != 'ndu':
            check(len(res['worlds']) == 2 and not res['artifacts_published'], 'raw_native_graph_pair')
            for position in (0, 1):
                check(len(res['worlds'][position]['rows']) == result['worlds'][first+position]['states'], 'raw_graph_size')
        else:
            check(res['quality']['worlds_requested'] == res['quality']['worlds_checked'] == 2 and res['quality']['full_requested_cohort_qualified'] == res['quality']['accepted'], 'ndu_pair_coverage')
    check(set(files) == expected_files, 'no_missing_or_extra_evaluation_artifact')
    if RAW_CALLS:
        pre = files['evaluation/PRE_FORWARD_BINDING.json']
        check(json.loads(read_pinned(pre['path'], pre['sha256'])) == result['draw_binding'], 'actual_pre_forward_binding')
    for relative, digest in READS.items():
        check(sha((ROOT / relative).read_bytes()) == digest, 'final_readback_unchanged')
    return {'summaries': summaries, 'call_records': len(calls), 'raw_calls_reopened': 1152 if RAW_CALLS else 0, 'raw_request_bytes': raw_request_bytes, 'raw_response_bytes': raw_response_bytes, 'remote_hash_manifest_records': len(files), 'model_forwards': 0, 'fits': 0, 'new_entropy': 0, 'full_policy_DP_repeated': False, 'full_evaluation_files_reopened': RAW_CALLS, 'market_or_population_gain_certified': False}


if __name__ == '__main__':
    resource.setrlimit(resource.RLIMIT_AS, (1024**3,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (120, 130))
    signal.alarm(300)
    answer = {'schema': 'hepta.joint-q91.blind256.independent-result-audit.v1', 'status': 'RUNNING', 'source_sha256': sha(Path(__file__).read_bytes()), 'post_result_audit': True, 'raw_calls_requested': RAW_CALLS}
    try:
        answer.update(main(), status='PASS')
    except BaseException as exc:
        answer.update(status='FAIL', error=repr(exc))
    finally:
        answer.update(checks=dict(COUNTS), check_count=sum(COUNTS.values()), wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        raw = (json.dumps(answer, sort_keys=True, indent=2) + '\n').encode()
        with OUTPUT.open('xb') as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        print(json.dumps({k: answer[k] for k in ('status', 'check_count', 'wall_seconds', 'cpu_seconds')} | {'error': answer.get('error'), 'result_sha256': sha(raw), 'result_bytes': len(raw)}))
    if answer['status'] != 'PASS':
        raise SystemExit(1)
