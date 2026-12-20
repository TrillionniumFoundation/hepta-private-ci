"""Receive one completed Torch diagnostic; do not import or rerun its model."""
import hashlib
import io
import json
import math
import struct
import time
import zipfile
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

BASE = Path(__file__).resolve().parent
FROZEN = BASE.parent / 'continuous_policy_two_stage_torch_observable_transport_v5'
ACTUAL = BASE / 'original' / 'run_01'
checks = 0
started = time.monotonic()


def check(ok, label):
    global checks
    checks += 1
    if not ok:
        raise AssertionError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def rational(x):
    check(isinstance(x, list) and len(x) == 2, 'rational pair')
    value = F(int(x[0]), int(x[1]))
    check(value.denominator > 0, 'positive denominator')
    return value


def unwrap(value):
    while isinstance(value, dict) and 'value' in value and value.get('status') == 'fulfilled':
        value = value['value']
    if value.get('structuredContent') is not None:
        return value['structuredContent']
    if 'content' in value:
        return json.loads(next(x['text'] for x in value['content'] if x['type'] == 'text'))
    return value


transport = read(BASE / 'ROOT_TRANSPORT.json')
launch = unwrap(transport['original_launch'])
status = unwrap(transport['original_status'])
log = unwrap(transport['original_read'])
job = '1a29461e12c-d253-17a'
check(launch['job']['id'] == status['job_id'] == log['job_id'] == job, 'same original job')
check(launch['job']['request_digest'] == '12b18eb12048c452066672201b9ed28d57d98d622da879dc1e2ce41b641c0987', 'original request identity')
check(launch['job']['idempotency_key'] == 'ndu-two-stage-index3-torch-observable-science-v5' and not launch['reused'], 'one original launch')
check(status['state'] == 'succeeded' and status['exit_code'] == 0 and not status['automatic_retry'], 'normal terminal')
check(status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed'], 'complete durable original terminal')
check(not status['timed_out'] and not status['cancelled'], 'no timeout or cancellation')
for name in ('stdout', 'stderr'):
    row = log[name]
    check(row['offset'] == 0 and row['next_offset'] == row['size'] and row['eof'], name + ' full log')
    check(bytes.fromhex(row['bytes_hex']) == row['text'].encode(), name + ' bytes agree')
summary = json.loads(log['stdout']['text'])
check(summary['complete'] and summary['exit_code'] == 0 and summary['scientific_start_attempts'] == 1 and summary['unit_stopped_observed'], 'carrier stdout')

carrier = read(BASE / 'original/carrier/RECEIPT.json')
carrier_source = read(BASE / 'ROOT_CARRIER_TRANSPORT.json')
check(not carrier_source['truncated'] and len(carrier_source['files']) == 14, 'all remaining carrier originals')
for row in carrier_source['files']:
    name = Path(row['path']).name
    raw = row['text'].encode()
    pin = carrier['carrier_files_before_receipt'][name]
    check(row['eof'] and len(raw) == row['size'] == pin['bytes'], name + ' complete bytes')
    check(sha(raw) == row['sha256'] == pin['sha256'], name + ' exact hash')
    path = BASE / 'original/carrier' / name
    with path.open('xb') as stream:
        stream.write(raw)
    check(path.read_bytes() == raw, name + ' materialized original')
check(carrier['complete'] and carrier['process_exit_code'] == carrier['service_client_exit'] == 0, 'carrier completed')
check(carrier['scientific_start_attempts'] == 1 and carrier['scientific_retries'] == 0 and carrier['unit_stopped_observed'] and not carrier['unknown_lifecycle'], 'single scientific lifecycle')
final = dict(x.split('=', 1) for x in (BASE / 'original/carrier/unit_final.stdout').read_text().splitlines())
check(final['Id'] == 'hepta-two-stage-index3-torch-observable-v5.service' and final['MainPID'] == '0' and final['LoadState'] == 'not-found' and final['ActiveState'] == 'inactive', 'exact collected unit stopped')

manifest = read(ACTUAL / 'ARTIFACT_MANIFEST.json')
for name, pin in manifest['files'].items():
    raw = (ACTUAL / name).read_bytes()
    check(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'received scientific original ' + name)
admission, words, counts, quality, result, runtime = [read(ACTUAL / n) for n in ('ADMISSION.json', 'POLICY_WORDS.json', 'COUNTS_AND_DIFFERENCES.json', 'QUALITY_AND_NDU.json', 'RESULT.json', 'RUNTIME.json')]
check(result['complete'] and result['baseline_exact'] and result['candidate_origin']['selected_index'] == 3, 'fixed completed diagnostic')
check(not result['adopted'] and not result['generalization_verified'] and not result['actual_fresh_encoder_head_or_full_T'], 'no broader completion')
check(runtime['initial_head_advance_codec_scoring_autograd_optimizer_sampling_calls'] == runtime['subprocesses_started_by_source'] == 0, 'saved-node-only scope')
check(runtime['all_input_originals_after_equal'] and admission['input_pins'] == runtime['input_after'], 'all originals unchanged')
for role, pin in admission['input_pins'].items():
    if role == 'runtime_executable':
        check(pin['sha256'] == runtime['runtime']['executable_sha256'], 'observed executable identity')
        continue
    if role == 'checkpoint':
        path = BASE.parent / 'full_checkpoint_677d_reception_v1/incumbent_677d.f32le'
    else:
        path = FROZEN / Path(pin['path']).relative_to(transport['prefix'])
    raw = path.read_bytes()
    check(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'original input locally rebound ' + role)
check(runtime['runtime']['torch_before_queries']['version'] == runtime['runtime']['torch_after_queries']['version'] == '2.14.1+cpu', 'actual Torch version')
check(runtime['runtime']['before']['limits'] == runtime['runtime']['after']['limits'] == {'cpu.max': '100000 100000', 'memory.max': '1073741824', 'memory.swap.max': '0'}, 'unchanged science cgroup bounds')
for key, expected in {'policy_entered': 144, 'policy_returned': 144, 'hamilton_returned': 144, 'fine64_allocations': 144, 'recursive_root_evaluations': 144, 'recursive_local_evaluations': 1152, 'implicit_local_evaluations': 384}.items():
    check(result['counters'][key] == runtime['counters'][key] == expected, 'complete call count ' + key)

bundle = (FROZEN / 'inputs/original_inputs_v2.zip').read_bytes()
check(len(bundle) == 670503 and sha(bundle) == '74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d', 'frozen saved catalog')
with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
    members = {n: archive.read(n) for n in archive.namelist()}
contract = json.loads(members['INPUT_CONTRACT.json'])
for name, pin in contract['original_files'].items():
    check(len(members[name]) == pin['bytes'] and sha(members[name]) == pin['sha256'], 'saved catalog original ' + name)
mapping = json.loads(members['mapping.json'])
controller = json.loads(members['controller.json'])
trees = [json.loads(members['tree_%02d.json' % i]) for i in range(8)]
floors = {(r['context'], r['modality']): rational(r['rhs']) for r in mapping['greater_equal_inequalities'] if r['kind'] == 'quality'}
check(len(floors) == 32, 'all original quality floors')
checkpoint = (BASE.parent / 'full_checkpoint_677d_reception_v1/incumbent_677d.f32le').read_bytes()
candidate = (FROZEN / 'inputs/POLICY_CANDIDATE.f32le').read_bytes()
candidate_record = read(FROZEN / 'inputs/CANDIDATE.json')
check(words['candidate_policy_words']['hex'] == candidate.hex() and words['candidate_policy_words']['sha256'] == sha(candidate), 'actual installed candidate words')
check(checkpoint[57088:57548] == members['policy_original.f32le'], 'baseline parameter slice')
for i, raw_policy in enumerate((members['policy_original.f32le'], candidate)):
    complete = checkpoint[:57088] + raw_policy + checkpoint[57548:]
    parameter = words['parameters'][i]
    changed = [j for j in range(115) if raw_policy[4*j:4*j+4] != checkpoint[57088+4*j:57092+4*j]]
    check(parameter['checkpoint_sha256'] == sha(complete) and parameter['policy_sha256'] == sha(raw_policy), 'complete parameter identity')
    check(parameter['generator_changed_words'] == 0 and parameter['generator_word_count'] == 827008 and parameter['actual_total_words'] == 827123 and not parameter['checkpoint_published'], 'unchanged generator scope')
    check(parameter['changed_policy_word_indices'] == changed, 'exact policy word difference set')


def apportion(probabilities, total):
    quotas = [p * total for p in probabilities]
    weights = [v.numerator // v.denominator for v in quotas]
    remaining = total - sum(weights)
    for i in sorted(range(5), key=lambda j: (-(quotas[j] - weights[j]), j))[:remaining]:
        weights[i] += 1
    return weights


def leaf_weights(rows):
    output = [rows[0][4]]
    for n in range(1, 9):
        first = rows[0][(n-1)//2] / 2
        output.append(first * rows[n][4])
        for action in range(4):
            output.extend([first * rows[n][action] / 2] * 2)
    check(len(output) == 73 and sum(output) == 1, 'complete 73-leaf law')
    return output


labels = [r['label'] for r in counts['laws']]
check(len(set(labels)) == 2 and labels[0] == 'incumbent_677d', 'two fixed labels')
all_actions = {}
for index, row in enumerate(counts['laws']):
    check(len(row['records']) == 72 and not row['mismatches'], 'complete actual policy records')
    public_seen, feature_seen = {}, {}
    for r in row['records']:
        c, n = r['context'], r['node']
        node = trees[c]['policy_nodes'][n]
        raw = bytes.fromhex(r['actual_probability_f32_hex'])
        probability = [F(v) for v in struct.unpack('<5f', raw)]
        probability = [v / sum(probability) for v in probability]
        check(all(v > 0 for v in probability), 'actual positive probabilities')
        q = [(1 + 11*v)/16 for v in probability]
        integers = [v+1 for v in apportion(probability, 11)]
        fine_weights = apportion(probability, 2**60)
        fine = [F(2**60+11*v, 2**64) for v in fine_weights]
        tv = sum(abs(a-b) for a,b in zip(q, fine))/2
        check([rational(v) for v in r['actual_normalized_p']] == probability, 'actual normalized F32 probabilities')
        check(r['actual_counts'] == integers == row['counts'][c][n], 'actual Hamilton16 recomputation')
        check(list(map(int, r['fine64_weights_N2p60'])) == fine_weights, 'actual fine64 weights')
        check(list(map(int, r['fine64_action_numerators_2p64'])) == [2**60+11*v for v in fine_weights], 'fine64 numerator construction')
        check(rational(r['fine64_TV_from_continuous_q']) == tv and tv <= F(33, 40*2**60), 'exact finite allocation error')
        for kind, values in (('continuous_q', q), ('fine64_q', fine), ('legacy_hamilton16', [F(v,16) for v in integers])):
            check([rational(v) for v in row['action_probabilities'][kind][c][n]] == values, 'full action-law record')
            if kind in r:
                check([rational(v) for v in r[kind]] == values, 'node action-law record')
            all_actions.setdefault((row['label'], kind), {}).setdefault(c, {})[n] = values
        check(r['public_history_sha256'] == node['public_history_sha256'] and r['remaining_refines'] == node['remaining_refines'], 'same saved public decision')
        feature = words['original_inputs'][c]['actor_feature_f32_hex'][n]
        check(sha(bytes.fromhex(feature)) == r['actor_feature_sha256'], 'same actual feature identity')
        for mapping_seen, key in ((public_seen, r['public_history_sha256']), (feature_seen, feature)):
            check(mapping_seen.setdefault(key, raw) == raw, 'one shared actor on repeated input')
        check(words['policies'][index]['actual_probability_f32_hex'][9*c+n] == raw.hex(), 'two original output files agree')
        if index == 0:
            check(raw.hex() == node['policy_f32_hex'] == r['reference_probability_f32_hex'] and integers == node['integer_counts'] == r['reference_counts'], 'all baseline words and actions reproduced')
            check(not r['different_word_indices'] and not r['different_count_indices'], 'no hidden baseline mismatch')
        else:
            target = [rational(v) for v in candidate_record[('root' if n == 0 else 'child')+'_q']]
            check([rational(v) for v in r['selected_exact_stage_q']] == target, 'original index3 target')
            check([rational(v) for v in r['actual_continuous_q_minus_selected_stage_q']] == [x-y for x,y in zip(q,target)], 'actual represented-policy differences')
    check(len(public_seen) == row['unique_public_inputs'] == 64 and len(feature_seen) == row['unique_actor_features'] == 40, 'fixed information domains')
changes = [{'context':c, 'node':n, 'old':counts['laws'][0]['counts'][c][n], 'new':counts['laws'][1]['counts'][c][n]} for c in range(8) for n in range(9) if counts['laws'][0]['counts'][c][n] != counts['laws'][1]['counts'][c][n]]
check(changes == counts['candidate_vs_incumbent_count_changes'], 'all count changes enumerated')


def decimal_fraction(x):
    return Decimal(x.numerator) / Decimal(x.denominator)


def local_utility(values, weights, profile):
    mass = sum(weights)
    q = [decimal_fraction(w / mass) for w in weights]
    mean = sum(p*x for p,x in zip(q, values))
    if profile == 'mean':
        return mean
    variance = sum(p*(x-mean)**2 for p,x in zip(q, values))
    rhs = mean - variance/4
    if profile == 'recursive_mean_variance':
        return rhs
    low, high = Decimal(0), rhs * 8/9
    for _ in range(190):
        mid = (low+high)/2
        if Decimal(9)*mid/8 + mid**3/64 <= rhs:
            low = mid
        else:
            high = mid
    return (low+high)/2


profiles = ('mean', 'recursive_mean_variance', 'implicit_cubic_q8over9')
modes = ('text', 'image', 'audio', 'video')
verified = {}
max_decimal_error = Decimal(0)
with localcontext() as ctx:
    ctx.prec = 80
    for entry in quality['laws']:
        label, kind = entry['label'], entry['law_kind']
        check((label, kind) not in verified and len(entry['roots']) == 8, 'unique full cohort')
        values = {p:[] for p in profiles}
        failed = []
        for c, actual in enumerate(entry['roots']):
            tree = trees[c]
            law = leaf_weights([all_actions[label, kind][c][n] for n in range(9)])
            check([rational(v) for v in actual['leaf_probabilities']] == law and actual['context'] == c and actual['video_id'] == tree['video_id'], 'complete original root law')
            expected_counts = [int(v*1024) for v in law] if kind == 'legacy_hamilton16' else None
            check(actual['leaf_counts_1024'] == expected_counts, 'legacy integer leaf counts')
            leaf_q = [[rational(tree['payloads'][pid]['quality']) for pid in leaf['payload_ids']] for leaf in tree['leaves']]
            baseline_law = [F(leaf['count'],1024) for leaf in tree['leaves']]
            for m, mode in enumerate(modes):
                mean = sum(p*row[m] for p,row in zip(law,leaf_q))
                baseline_mean = sum(p*row[m] for p,row in zip(baseline_law,leaf_q))
                measured = actual['quality'][mode]
                floor = floors[c,m]
                check(rational(measured['mean']) == mean and rational(measured['kappa']) == floor, 'quality from original payloads')
                check(rational(measured['margin']) == mean-floor and measured['pass'] == (mean >= floor), 'exact original floor classification')
                check(rational(actual['quality_delta_from_saved_original_Hamilton16'][mode]) == mean-baseline_mean, 'quality delta comparator')
                if mean < floor:
                    failed.append({'context':c, 'mode':mode, 'margin':str(float(mean-floor))})
            root_state = bytes.fromhex(tree['policy_nodes'][0]['state_f32_hex'])
            root_key = (len(root_state).to_bytes(8,'big')+root_state+(16).to_bytes(8,'big')+struct.pack('<4f',1,1,1,1)).hex()
            public = controller['domains']['public_history'][root_key]['observations']
            groups = {}
            for n in range(1,9):
                groups.setdefault(public[n], []).extend(range(1+9*(n-1),1+9*n))
            check(len(groups) == 7, 'seven public-history continuation groups')
            phi = [Decimal(leaf['reward_q32_raw'])/Decimal(2**32) for leaf in tree['leaves']]
            for profile in profiles:
                child_values, child_weights = [phi[0]], [law[0]]
                for group in groups.values():
                    child_values.append(local_utility([phi[i] for i in group],[law[i] for i in group],profile))
                    child_weights.append(sum(law[i] for i in group))
                independent = local_utility(child_values, child_weights, profile)
                observed = actual['recursive_profiles'][profile]
                error = abs(independent - Decimal.from_float(observed['value']))
                max_decimal_error = max(max_decimal_error, error)
                check(error < Decimal('2e-14'), 'independent 80-digit recursive utility')
                check(struct.pack('<d', observed['value']).hex() == observed['f64_hex'] and observed['local_count'] == 8, 'original binary64 value and graph size')
                values[profile].append(observed['value'])
        averages = {p:math.fsum(v)/8 for p,v in values.items()}
        check(averages == entry['three_profile_binary64_means'] and entry['all_32_floors_pass'] == (not failed), 'original complete cohort summaries')
        verified[label,kind] = {'means':averages, 'failed_floors':failed}
for kind in ('continuous_q','fine64_q','legacy_hamilton16'):
    delta = {p:verified[labels[1],kind]['means'][p]-verified[labels[0],kind]['means'][p] for p in profiles}
    check(delta == quality['candidate_minus_baseline_same_law_binary64'][kind], 'same-law NDU delta')
    observed = result['candidate_action_laws'][kind]
    check(observed['three_profile_binary64_means'] == verified[labels[1],kind]['means'] and observed['binary64_delta_from_actual_baseline_same_law'] == delta and observed['all_32_saved_law_quality_floors_pass'] == (not verified[labels[1],kind]['failed_floors']), 'result exact agreement')

out = {'schema':'hepta.root.actual-torch-v5.independent-reception.v1', 'normal':True, 'checks':checks,
       'original_job':job, 'scientific_start_attempts':1, 'original_normal_exit':0,
       'scientific_files':7, 'scientific_bytes':597743, 'actual_policy_calls':144,
       'independently_checked_quality_rows':192, 'independently_checked_recursive_roots':144,
       'decimal_working_precision':80, 'maximum_recursive_binary64_difference':str(max_decimal_error),
       'scope':'Actual fixed index3 Torch policy forward on saved states; exact received-law reconstruction and independent higher-precision NDU check.',
       'summaries':[{'label':label,'law':kind,**v} for (label,kind),v in verified.items()],
       'actual_cpu_seconds':runtime['whole_process_cpu_seconds'], 'actual_wall_seconds':runtime['whole_process_wall_seconds'],
       'actual_peak_process_rss_bytes':runtime['max_rss_bytes'], 'aggregate_memory_claimed':False,
       'new_training':False, 'new_media_or_encoder_forward':False, 'actual_fine64_sampling':False,
       'strict_global_optimality_or_CE_enclosure':False, 'generalization':False, 'adopted':False,
       'receiver_cpu_only_no_candidate_import':True, 'receiver_wall_seconds':time.monotonic()-started}
with (BASE/'ROOT_NORMAL.json').open('x') as stream:
    stream.write(json.dumps(out,indent=2)+'\n')
print(json.dumps(out))
