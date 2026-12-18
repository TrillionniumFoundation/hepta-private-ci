"""Independent arithmetic/identity audit; never import or run recovered code."""
from collections import Counter
from datetime import datetime
from fractions import Fraction as Q
import hashlib
import json
import math
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REC = ROOT / 'neuron_audit/fit53_new_schedule_existing_execution_audit_20261204/recovered'
LABELS = ('trained_q_trained_b', 'trained_q_compiled_b', 'derived_q_trained_b',
          'derived_q_compiled_b', 'compiled_q_trained_b', 'compiled_q_compiled_b',
          'derived_q_gradient_b', 'gradient_q_compiled_b')
PAIRS = [(x, LABELS[0]) for x in LABELS[1:]] + [
    ('derived_q_gradient_b', 'derived_q_compiled_b'),
    ('gradient_q_compiled_b', 'compiled_q_compiled_b')]
FIELDS = ('schema', 'deadline', 'initial_budget', 'target_tick', 'duration', 'drive',
          'reliability', 'read_price', 'read_delay', 'prior_distance', 'latency_price',
          'repair_price', 'failure_probability')
CHECKS = Counter()
ROUNDING_EXCESSES = []


def ok(cond, tag):
    CHECKS[tag] += 1
    if not cond:
        raise AssertionError(tag)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def encoded(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def read(rel):
    return json.loads((REC / rel).read_bytes())


def pin(path):
    b = path.read_bytes()
    return {'bytes': len(b), 'sha256': sha(b)}


def rational(x):
    if isinstance(x, bool):
        raise ValueError('boolean scalar')
    if isinstance(x, float):
        if not math.isfinite(x):
            raise ValueError('nonfinite scalar')
        a, b = x.as_integer_ratio()
        return Q(a, b)
    return Q(x)


def bounds(x, suffix=''):
    a, b = rational(x['lo' + suffix]), rational(x['hi' + suffix])
    ok(a <= b, 'ordered_interval')
    return a, b


def sign(x):
    a, b = x
    return (int(b < 0), int(a >= 0), int(a < 0 <= b))


def decimal100_outer(x):
    if x == 0:
        return Q(0), Q(0)
    n, den = abs(x.numerator), x.denominator
    exponent = len(str(n)) - len(str(den))
    below = n < den * 10**exponent if exponent >= 0 else n * 10**(-exponent) < den
    if below:
        exponent -= 1
    step = Q(10**(exponent-99)) if exponent >= 99 else Q(1, 10**(99-exponent))
    lower = (x // step) * step
    upper = -((-x) // step) * step
    ok(lower <= x <= upper and x-lower < step and upper-x < step, 'integer_directed_decimal_quantization')
    return lower, upper


def check_coupled(coupled, direct, tag):
    outward = decimal100_outer(direct[0])[0], decimal100_outer(direct[1])[1]
    ok(outward[0] <= coupled[0] <= coupled[1] <= outward[1], tag)
    ok(max(direct[0], coupled[0]) <= min(direct[1], coupled[1]), 'coupled_exact_difference_intersection')
    excess = max(Q(0), direct[0]-coupled[0], coupled[1]-direct[1])
    if excess:
        ROUNDING_EXCESSES.append(excess)


def band(a, b):
    return {'lo_exact': str(a), 'hi_exact': str(b),
            'lo_float_diagnostic': float(a), 'hi_float_diagnostic': float(b)}


def check_band(actual, expected):
    ok(bounds(actual, '_exact') == expected, 'exact_reported_band')
    ok(actual['lo_float_diagnostic'] == float(expected[0]) and
       actual['hi_float_diagnostic'] == float(expected[1]), 'diagnostic_float')


def identity(plan):
    for path, expected in plan['inputs'].items():
        ok(pin(Path(path)) == expected, 'frozen_input')
    for name, expected in plan['sources'].items():
        ok(pin(HERE / name) == expected, 'audit_source')


def main():
    wall, cpu = time.perf_counter(), time.process_time()
    plan = json.loads((HERE / 'PLAN.json').read_bytes())
    identity(plan)
    result, stat, summary = (read('evidence/' + n) for n in
                             ('RESULTS.json', 'STATISTICS.json', 'SUMMARY.json'))
    schedules, seal, freeze, binding = (read(n) for n in
        ('evidence/SCHEDULES.json', 'source/DESIGN_SEAL.json',
         'source/EXECUTION_FREEZE.json', 'source/INPUT_BINDING.json'))
    start, done = read('evidence/DRAW_STARTED.json'), read('evidence/DRAW_COMPLETE.json')
    manifest = read('evidence/EVIDENCE_MANIFEST.json')
    manifest_paths = {x['path']: x for x in manifest['files']}
    ok(len(manifest_paths) == len(manifest['files']), 'manifest_unique_paths')
    ok(sum(x['bytes'] for x in manifest['files']) == manifest['complete_evidence_bytes'], 'manifest_bytes')
    for name, expected in seal['files'].items():
        ok(pin(REC / 'source' / name) == expected, 'original_source_seal')
    sealsha, freezesha = sha((REC/'source/DESIGN_SEAL.json').read_bytes()), sha((REC/'source/EXECUTION_FREEZE.json').read_bytes())
    for record in [freeze, schedules, start, done]:
        ok(record['design_seal_sha256'] == sealsha, 'design_chain')
    for record in [schedules, result, stat, start, done]:
        ok(record['execution_freeze_sha256'] == freezesha, 'execution_chain')
    for record, field, name in [(stat, 'results_sha256', 'RESULTS.json'),
                                (stat, 'schedules_sha256', 'SCHEDULES.json'),
                                (result, 'schedule_manifest_sha256', 'SCHEDULES.json'),
                                (done, 'schedule_sha256', 'SCHEDULES.json'),
                                (done, 'entropy_log_sha256', 'ENTROPY.jsonl')]:
        ok(record[field] == sha((REC/'evidence'/name).read_bytes()), 'evidence_chain')
    ok(result['model_sha256'] == binding['model_sha256'], 'model_hash_map')
    ok(result['environment_reference_sha256'] == binding['artifacts']['environment_reference']['sha256'], 'reference_hash')
    for label in LABELS:
        item = binding['artifacts']['model_' + label]
        ok(pin(Path(item['path'])) == {k:item[k] for k in ('bytes','sha256')}, 'actual_model_bytes')
        ok(item['sha256'] == result['model_sha256'][label], 'model_identity')
    ok(binding['model_order'] == list(LABELS) == stat['models'], 'model_order')
    ok(result['status'] == summary['status'] == 'COMPLETE' and result['fully_completed'], 'complete')
    ok(not result['failures'] and not result['quality_rejections_skipped'], 'complete_not_skipping')
    ok(result['parameter_fits'] == summary['new_fits'] == 0 and
       not result['effect_authorized'] and not result['live_source_modified'] and not result['model_selection'], 'no_effect_or_fit')

    # Decode no new randomness: reconstruct each logged rank from public values.
    known_pin = binding['artifacts']['known_schedule_hashes']
    protocol_pin = binding['artifacts']['original_protocol']
    known = set(json.loads(Path(known_pin['path']).read_bytes()))
    protocol = json.loads(Path(protocol_pin['path']).read_bytes())
    ok(len(known) == 17076, 'known_count')
    logs = [json.loads(line) for line in (REC/'evidence/ENTROPY.jsonl').read_bytes().splitlines()]
    ok(len(logs) == 128 and done['entropy_requests'] == 64, 'logged_request_count')
    schedule_map = {}
    for j, w in enumerate(schedules['worlds']):
        d, i = w['domain'], w['ordinal']
        ok((d,i) == (('iid',j) if j < 32 else ('ood',j-32)), 'fixed_world_order')
        ok((d,i) not in schedule_map, 'unique_world_key')
        schedule_map[d,i] = w
        public = w['public']
        ok(sha(encoded(public)+b'\n') == w['public_json_sha256'], 'public_hash')
        ok(len(encoded(public)+b'\n') == w['public_json_bytes'], 'public_size')
        semsha = sha(encoded({k:public[k] for k in FIELDS}))
        ok(semsha == w['schedule13_sha256'] and semsha not in known, 'semantic_exclusion')
        menu = protocol['train_domain' if d == 'iid' else 'ood_domain']
        rank, population = 0, 1
        for field, key in [('duration','durations'),('drive','drives'),('reliability','reliabilities'),('read_price','prices'),('read_delay','delays')]:
            choices = menu[key]
            ok(len(choices) == len(set(choices)), 'distinct_menu')
            ok(len(public[field]) == 6, 'six_ticks')
            for value in public[field]:
                rank = rank * len(choices) + choices.index(value)
                population *= len(choices)
        choices = protocol['prior_distances']
        rank = rank * len(choices) + choices.index(public['prior_distance'])
        population *= len(choices)
        ok(population == (3*(48**6) if d=='iid' else 3*(72**6)), 'population_count')
        e, decision = logs[2*j:2*j+2]
        word = int.from_bytes(bytes.fromhex(e['hex']), 'little')
        ok(len(bytes.fromhex(e['hex'])) == 32 and e['kind'] == 'entropy', 'logged_word')
        ok(word < ((1<<256)//population)*population, 'integer_rejection_threshold')
        ok(rank == word % population == decision['rank'] == w['rank'], 'rank_reconstruction')
        ok(decision['reason'] == 'accepted' and decision['schedule13_sha256'] == semsha, 'accepted_logged')
        ok(e['request'] == decision['request'] == w['entropy_request'] == j, 'request_sequence')
        ok(e['domain'] == decision['domain'] == d and decision['ordinal'] == i, 'logged_domain')
    ok(len(schedule_map) == 64 and len({w['schedule13_sha256'] for w in schedules['worlds']}) == 64, 'all_64_distinct')

    # Recorded call coverage, not a replay of remote model execution.
    ok(len(result['native_calls']) == summary['native_calls'] == 256, 'call_count')
    event_lo, event_hi = datetime.fromisoformat(result['started_utc']), datetime.fromisoformat(result['finished_utc'])
    for j, call in enumerate(result['native_calls']):
        batch, label = divmod(j, 8)
        d = 'iid' if batch < 16 else 'ood'
        k = 2 * (batch % 16)
        ok(call['batch'] == batch and call['domain'] == d and call['model'] == LABELS[label] and call['ordinals'] == [k,k+1], 'call_coverage')
        ok(call['runtime_called'] and call['exit_code'] == 0, 'call_success_receipt')
        lo, hi = datetime.fromisoformat(call['started_utc']), datetime.fromisoformat(call['finished_utc'])
        ok(event_lo <= lo <= hi <= event_hi, 'call_time_in_run')
        for name in ('request','response','stderr'):
            item = call[name]
            ok(item == manifest_paths[item['path']], 'remote_metadata_matches_manifest')
        ok(call['stderr']['bytes'] == 0, 'empty_stderr')
    for name in ('child_cpu_seconds','self_cpu_seconds','wall_seconds'):
        ok(summary[name] == result[name], 'cost_summary_matches')
    ok(summary['evidence_bytes'] == result['evidence_bytes_accounted'], 'accounted_bytes')

    rows = {(w['domain'],w['ordinal']):w for w in result['worlds']}
    ok(len(rows) == len(result['worlds']) == 64 and set(rows) == set(schedule_map), 'all_world_results')
    aggregate = {d:[] for d in ('iid','ood')}
    for (d,i), w in rows.items():
        target = schedule_map[d,i]
        ok(w['schedule13_sha256'] == target['schedule13_sha256'] and w['public_json_sha256'] == target['public_json_sha256'], 'world_binding')
        ok(w['all_requested_models_evaluated'] and w['independent_environment_law_verified'] and w['no_model_forward_in_readback'], 'reported_full_readback')
        ok(set(w['root_values']) == set(w['model_state_summaries']) == set(LABELS), 'all_eight_models')
        n = w['states']
        ok(type(n) is int and 0<n<=20000, 'state_count')
        ok(w['independent_detail'] == manifest_paths[w['independent_detail']['path']], 'detail_metadata')
        for label in LABELS:
            base = bounds(w['root_values'][LABELS[0]])
            value = bounds(w['root_values'][label])
            state = w['model_state_summaries'][label]
            independent = state['independent']
            ok(independent['states'] == n, 'model_state_count')
            neg, unresolved = independent['negative_state_indices'], independent['unresolved_state_indices']
            ok(len(neg) == len(set(neg)) == independent['negative_states'], 'negative_index_count')
            ok(len(unresolved) == len(set(unresolved)) == independent['unresolved_states'], 'unresolved_index_count')
            ok(not set(neg).intersection(unresolved) and all(type(k) is int and 0<=k<n for k in neg+unresolved), 'valid_disjoint_state_indices')
            ok(independent['all_state_noninferiority'] == (not neg and not unresolved), 'independent_allstate_flag')
            nn, nu = state['native_negative_states'], state['native_unresolved_states']
            ok(0<=nn<=len(neg) and 0<=nu<=n and nn+nu<=n, 'native_state_count_range')
            ok(state['native_all_state_noninferiority'] == (nn==0 and nu==0), 'native_allstate_flag')
            coupled = bounds(independent['root_delta'])
            direct = (value[0]-base[1], value[1]-base[0])
            native = bounds(state['native_root_gain'])
            check_coupled(coupled, direct, 'coupled_within_decimal100_subtraction')
            ok(native[0] <= coupled[0] <= coupled[1] <= native[1], 'independent_root_within_native')
        ok(len(w['matched_gradient_state_contrasts']) == 2, 'two_matched_state_contrasts')
        for item, pair in zip(w['matched_gradient_state_contrasts'],PAIRS[-2:],strict=True):
            ok((item['candidate'],item['baseline']) == pair and item['states']==n, 'matched_identity')
            neg, un = item['negative_state_indices'], item['unresolved_state_indices']
            ok(len(neg)==len(set(neg))==item['negative_states'] and len(un)==len(set(un))==item['unresolved_states'], 'matched_state_counts')
            ok(not set(neg)&set(un) and all(0<=k<n for k in neg+un), 'matched_indices')
            ok(item['all_state_noninferiority'] == (not neg and not un), 'matched_allstate_flag')
    for d in ('iid','ood'):
        dom = summary['domains'][d]
        ok(dom['states_per_model'] == sum(rows[d,i]['states'] for i in range(32)), 'total_states')
        ok(len(dom['models'])==8, 'summary_model_count')
        for expected, label in zip(dom['models'],LABELS,strict=True):
            ss = [rows[d,i]['model_state_summaries'][label] for i in range(32)]
            actual={'model':label,'states':dom['states_per_model'],
              'native_negative_states':sum(s['native_negative_states'] for s in ss),
              'native_unresolved_states':sum(s['native_unresolved_states'] for s in ss),
              'independent_negative_states':sum(s['independent']['negative_states'] for s in ss),
              'independent_unresolved_states':sum(s['independent']['unresolved_states'] for s in ss),
              'native_all_state_noninferiority_worlds':sum(s['native_all_state_noninferiority'] for s in ss),
              'independent_all_state_noninferiority_worlds':sum(s['independent']['all_state_noninferiority'] for s in ss)}
            ok(actual==expected,'summary_state_aggregate')
            aggregate[d].append(actual)

    # The tail inequality is independently certified with exact positive terms.
    term, series = Q(1), Q(1)
    for k in range(1,11):
        term *= Q(7,k)
        series += term
    sqrt_bound = Q(165359457,500000000)
    ok(series>720 and sqrt_bound*sqrt_bound>Q(7,64),'exact_confidence_constants')
    constants=stat['constants']
    ok(Q(constants['exp7_positive_series_lower_bound'])==series and Q(constants['square_root_upper_bound'])==sqrt_bound,'stored_constants')
    ok(constants['n_per_domain']==32 and constants['simultaneous_contrasts']==18 and constants['log_argument']==720 and Q(constants['familywise_error'])==Q(1,20),'familywise_definition')
    lost=512*32*(Q(1,3*48**6-17076-31)+Q(1,3*72**6-17076-31))
    ok(Q(constants['collision_bound_for_documented_512_lost_exact'])==lost and not stat['all_512_lost_history_excluded'],'lost_history_scope')
    contrasts={d:[] for d in ('iid','ood')}
    max_direct_width=Q(0)
    for d in ('iid','ood'):
        D=Q(327,125) if d=='iid' else Q(3201,1000)
        radius=2*D*sqrt_bound
        report=stat['domain_results'][d]
        ok(report['count']==32 and Q(report['difference_radius_exact'])==D and Q(report['return_lower_bound_exact'])==1-D and Q(report['return_upper_bound_exact'])==1,'domain_ranges')
        ok(len(report['contrasts'])==len(PAIRS)==9,'contrast_count')
        for c,(a,b) in zip(report['contrasts'],PAIRS,strict=True):
            ok((c['candidate'],c['baseline'])==(a,b),'fixed_contrast_identity')
            ds, cs=[] , []
            for i in range(32):
                w=rows[d,i]
                av,bv=bounds(w['root_values'][a]),bounds(w['root_values'][b])
                direct=(av[0]-bv[1],av[1]-bv[0]);ds.append(direct)
                max_direct_width=max(max_direct_width,direct[1]-direct[0])
                if b==LABELS[0]:
                    coupled=bounds(w['model_state_summaries'][a]['independent']['root_delta'])
                else:
                    item=next(x for x in w['matched_gradient_state_contrasts'] if (x['candidate'],x['baseline'])==(a,b))
                    coupled=bounds(item['root_delta'])
                check_coupled(coupled, direct, 'matched_coupled_within_decimal100_subtraction')
                cs.append(coupled)
                item=c['all_32_world_gains'][i]
                ok(item['ordinal']==i,'paired_ordinal')
                check_band(item['gain'],direct)
                ns,ps,us=sign(direct)
                ok((item['definitely_negative'],item['certified_nonnegative'],item['unresolved_sign'])==(bool(ns),bool(ps),bool(us)),'paired_signs')
            mean=(sum(x[0] for x in ds)/32,sum(x[1] for x in ds)/32)
            ci=(max(-D,mean[0]-radius),min(D,mean[1]+radius))
            check_band(c['paired_mean'],mean)
            check_band(c['simultaneous_95_percent_finite_population_CI'],ci)
            ok(Q(c['confidence_half_width_exact'])==radius,'radius')
            ns,ps,us=(sum(sign(x)[j] for x in ds) for j in range(3))
            ok((c['definitely_negative_worlds'],c['certified_nonnegative_worlds'],c['unresolved_sign_worlds'])==(ns,ps,us),'paired_count_totals')
            ok(c['positive_mean_lower_confidence_bound']==(ci[0]>0),'confidence_benefit_flag')
            srow=next(x for x in summary['domains'][d]['contrasts'] if (x['candidate'],x['baseline'])==(a,b))
            ok(srow=={k:v for k,v in c.items() if k!='all_32_world_gains'},'compact_contrast_summary')
            cmean=(sum(x[0] for x in cs)/32,sum(x[1] for x in cs)/32)
            cn,cp,cu=(sum(sign(x)[j] for x in cs) for j in range(3))
            contrasts[d].append({'candidate':a,'baseline':b,'paired_mean':band(*mean),
              'original_confidence_interval':band(*ci),'original_root_sign_counts':{'negative':ns,'nonnegative':ps,'unresolved':us},
              'coupled_root_mean_diagnostic':band(*cmean),'coupled_root_sign_counts':{'negative':cn,'nonnegative':cp,'unresolved':cu},
              'coupled_diagnostic_does_not_replace_frozen_statistics':True})
    ok(not stat['primary_mean_benefit_qualified_both_domains'] and not summary['primary_mean_benefit_qualified_both_domains'],'primary_no_benefit_qualification')
    for name,key in [('RESULTS.json','frozen_evaluation'),('STATISTICS.json','statistics'),('INDEPENDENT_SAMPLING_AUDIT.json','sampling_audit')]:
        expected=summary[key]
        ok(pin(REC/'evidence'/name)=={k:expected[k] for k in ('bytes','sha256')},'summary_identity')
    identity(plan)
    out={'schema':'hepta-fixed64-independent-aggregate-audit-v1','status':'PASS',
         'plan_sha256':sha((HERE/'PLAN.json').read_bytes()),'source_sha256':sha(Path(__file__).read_bytes()),
         'checks':dict(CHECKS),'check_count':sum(CHECKS.values()),'worlds':64,'model_worlds':512,'call_receipts':256,
         'paired_intervals':576,'simultaneous_intervals':18,'model_state_aggregates':aggregate,'contrasts':contrasts,
         'maximum_direct_subtraction_width':str(max_direct_width),'inputs':plan['inputs'],
         'decimal100_endpoint_outer_rounding':{'observations_including_repeated_primary_checks':len(ROUNDING_EXCESSES),'maximum_exact_excess':str(max(ROUNDING_EXCESSES,default=Q(0))),'all_verified_by_integer_directed_rounding':True},
         'original_initiating_actor':'UNKNOWN; not established by this audit',
         'original_execution_limits':freeze['limits'],'original_created_utc':{'design':seal['created_utc'],'freeze':freeze['created_utc'],'evaluation_start':result['started_utc'],'evaluation_finish':result['finished_utc']},
         'original_execution_costs':{k:result[k] for k in ('self_cpu_seconds','child_cpu_seconds','wall_seconds','evidence_bytes_accounted')},
         'new_entropy_requests':0,'new_model_forwards':0,'new_native_calls':0,'parameter_fits':0,
         'remote_response_contents_rehashed':False,'external_entropy_authenticity_proven':False,
         'all_state_intervals_independently_recomputed':False,'original_arithmetic_verified_not_population_benefit':True,
         'wall_seconds':time.perf_counter()-wall,'cpu_seconds':time.process_time()-cpu}
    with (HERE/'output/RESULT.json').open('x') as f:
        json.dump(out,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
    print(json.dumps({k:out[k] for k in ('status','check_count','worlds','model_worlds','wall_seconds','cpu_seconds')},sort_keys=True))


if __name__=='__main__':
    main()
