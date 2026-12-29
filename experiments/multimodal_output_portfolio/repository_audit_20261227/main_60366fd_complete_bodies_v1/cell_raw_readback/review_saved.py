"""Independent readback of saved T4--T7 originals; executes no candidate/native code."""
from pathlib import Path, PurePosixPath
import collections
import hashlib
import json
import math
import statistics
import tarfile
import time
import traceback

BASE = Path('/workspace/scratch/29c21622cfa1')
SOURCE = BASE/'root_main_60366_complete_bodies_v1/files/research/cell_system_review_20261227'
ROOT = Path(__file__).resolve().parent
ARCHIVES = (
 ('T4_colab','t4/colab/hepta_t4_artifacts.tar.gz'),
 ('T4_local','t4/local/hepta_t4_artifacts.tar.gz'),
 ('T5_local','t5/local/t5_raw_results.tar.gz'),
 ('T6_local','t6/local/t6_raw_results.tar.gz'),
 ('T7_local','t7/local/t7_local_raw_results.tar.gz'),
)
S, I64MIN, I64MAX = 1 << 32, -(1 << 63), (1 << 63)-1

def digest(data):
    return hashlib.sha256(data).hexdigest()

def save(name, value):
    with (ROOT/name).open('x') as out:
        json.dump(value, out, indent=2, sort_keys=True, allow_nan=False)
        out.write('\n')

def strict_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key')
        result[key] = value
    return result

def parse(data):
    def reject(value):
        raise ValueError('Nonfinite JSON constant: '+value)
    return json.loads(data, object_pairs_hook=strict_pairs, parse_constant=reject)

def require(condition, label):
    if not condition:
        raise AssertionError(label)

def exact_delta(args):
    require(len(args)==6 and all(type(x) is int and I64MIN<=x<=I64MAX for x in args), 'six i64 words')
    value = args[0]
    for multiplier in args[1:4]:
        product = value*multiplier
        value = abs(product)//S
        if product < 0:
            value = -value
        require(I64MIN<=value<=I64MAX, 'sequential Q32 intermediate range')
    require(args[4]<=args[5], 'ordered clamp bounds')
    return min(args[5],max(args[4],value))

def key(row):
    return row['seed'], row.get('domain',''), row.get('method',row.get('arm'))

def read_archive(label, relative):
    path = SOURCE/relative
    payload, members = {}, []
    with tarfile.open(path, 'r:gz') as archive:
        infos = archive.getmembers()
        require(sum(m.size for m in infos)<=40_000_000, 'bounded archive size')
        for info in infos:
            rel = PurePosixPath(info.name)
            require(info.isfile() and not rel.is_absolute() and '..' not in rel.parts, 'regular safe archive member')
            require(info.name not in payload, 'unique archive member')
            data = archive.extractfile(info).read()
            require(len(data)==info.size, 'full archive body')
            payload[info.name] = data
            members.append({'name':info.name,'bytes':len(data),'sha256':digest(data)})
    parsed, jsonl_counts = {}, {}
    for name, data in payload.items():
        if name.endswith('.json'):
            parsed[name] = parse(data)
        elif name.endswith('.jsonl'):
            parsed[name] = [parse(line) for line in data.splitlines()]
            jsonl_counts[name] = len(parsed[name])
    manifest_checked = 0
    if 'OUTPUT_MANIFEST.json' in parsed:
        for name, identity in parsed['OUTPUT_MANIFEST.json'].items():
            require(name in payload and len(payload[name])==identity['bytes'] and digest(payload[name])==identity['sha256'], 'output manifest member')
            manifest_checked += 1
    result = parsed['results/RESULT.json']
    receipt = parsed['results/NATIVE_RECEIPT.json']
    journal = parsed['results/NATIVE_CALLS.jsonl']
    raw = payload['results/NATIVE_CALLS.jsonl']
    require(receipt==result['native'], 'result/receipt equality')
    require(len(raw)==receipt['journal']['bytes'] and digest(raw)==receipt['journal']['sha256'], 'full journal identity')
    require(len(journal)==2*receipt['calls'], 'two records per completed call')
    trace = hashlib.sha256()
    last_clock = -1
    projected_calls = []
    for i in range(receipt['calls']):
        intent, returned = journal[2*i:2*i+2]
        require(intent['phase']=='intent' and returned['phase']=='returned', 'ordered intent/return pair')
        require(type(intent['sequence']) is int and type(returned['sequence']) is int and intent['sequence']==returned['sequence']==i+1, 'contiguous exact integer sequence')
        for event in (intent, returned):
            clock = event['monotonic_ns']
            require(type(clock) is int and clock>=last_clock, 'monotonic saved timestamps')
            last_clock = clock
        expected = exact_delta(intent['arguments'])
        require(type(intent['expected']) is int and type(returned['value']) is int and intent['expected']==returned['value']==expected, 'all saved words equal independent integer formula')
        gradient = intent['input_gradient']
        require(type(gradient) in (int,float) and math.isfinite(gradient), 'finite saved wrapper gradient')
        require(intent['arguments'][0]==round(gradient*S), 'saved gradient quantization')
        require(intent['arguments'][1]==-S and intent['arguments'][3]==S, 'fixed modulator and scale')
        trace.update((json.dumps([intent['arguments'],returned['value']],separators=(',',':'))+'\n').encode())
        projected_calls.append([intent['arguments'],intent['expected'],gradient,returned['value']])
    require(trace.hexdigest()==receipt['trace_sha256'], 'independent trace digest')
    require(receipt['journal']['all_intents_completed'] is True and receipt['journal']['intent_sequences']==receipt['journal']['validated_return_sequences']==receipt['calls'], 'complete journal counts')
    curve_name = 'results/TRAINING_CURVES.jsonl' if label.startswith(('T4','T5')) else 'results/CANDIDATE_CURVES.jsonl'
    curves = parsed[curve_name]
    fits = parsed['results/FIT_RESULTS.json']
    require(len(curves)*2==receipt['calls'], 'two scalar calls per recorded proposal')
    last_next, per_fit = {}, collections.Counter()
    for i, curve in enumerate(curves):
        group = key(curve)
        per_fit[group] += 1
        if group in last_next:
            require(curve['parameters_q32']==last_next[group], 'same-fit state continuity')
        last_next[group] = curve['next_parameters_q32']
        for j in range(2):
            intent, returned = journal[4*i+2*j:4*i+2*j+2]
            require(curve['native_delta_q32'][j]==returned['value'], 'curve retains actual scalar return')
            require(curve['native_wrapper_input'][j]==intent['input_gradient'], 'curve retains same wrapper input')
        if 'native_sequence_start' in curve:
            require(curve['native_sequence_start']==2*i+1 and curve['native_sequence_end']==2*i+2, 'explicit curve call interval')
        if 'accepted' in curve:
            expected_next=curve['candidate_parameters_q32'] if curve['accepted'] else curve['parameters_q32']
            require(curve['next_parameters_q32']==expected_next, 'recorded accepted/rejected state transition')
    fit_calls=0
    for fit in fits:
        group=key(fit)
        require(last_next[group]==fit['parameters_q32'], 'final fit state equals complete recorded trajectory')
        count=fit.get('native_calls',fit['logical_counts'].get('native_updates'))
        require(type(count) is int and count==2*per_fit[group], 'fit counts include rejected proposals')
        fit_calls+=count
    require(fit_calls==receipt['calls'] and len(per_fit)==len(fits), 'all fits and calls accounted')
    if 'results/FIT_RESULTS.jsonl' in parsed:
        require(parsed['results/FIT_RESULTS.jsonl']==fits, 'JSON and JSONL fit originals agree')
    barrier_members=0
    if 'results/PREASSESSMENT_BARRIER.json' in parsed:
        barrier=parsed['results/PREASSESSMENT_BARRIER.json']
        require(barrier['completed_fits']==barrier['expected_fits']==len(fits), 'barrier counts')
        for name,sha in barrier['files'].items():
            require(digest(payload['results/'+name])==sha, 'barrier source identity')
            barrier_members+=1
    families=result.get('families',result.get('new_family_results'))
    branch='methods' if 'methods' in result else 'arms'
    value_key='assessment_ndu' if label.startswith('T7') else 'ndu'
    means={}
    for arm,summary in result[branch].items():
        values=[family[branch][arm][value_key] for family in families]
        mean=statistics.mean(values)
        require(math.isclose(mean,summary['mean_assessment_ndu'],rel_tol=1e-12,abs_tol=1e-15), 'saved family mean matches summary')
        means[arm]=mean
    require(result['native_forward_or_gradient'] is False and result['production_nonlinear_ndu_registered'] is False, 'reported scope stays research scalar updates')
    report={'archive':relative,'archive_bytes':path.stat().st_size,'archive_sha256':digest(path.read_bytes()),
      'members':members,'complete_member_count':len(members),'expanded_bytes':sum(m['bytes'] for m in members),
      'strict_jsonl_counts':jsonl_counts,'manifest_members_verified':manifest_checked,
      'native_calls_in_saved_originals':receipt['calls'],'native_trace_recomputed':trace.hexdigest(),
      'new_native_calls':0,'new_world_model_evaluations':0,'candidate_imports':0,
      'all_recorded_returns_and_trajectories_verified':True,'fits':len(fits),'proposals':len(curves),
      'barrier_members_verified':barrier_members,'assessment_families':len(families),'assessment_means':means,
      'source_scope':result['scope'],'no_independent_data_custody_claim':not result['independent_data_custody']}
    save(label+'.READBACK.json',report)
    return report,payload,parsed,projected_calls

start=time.monotonic()
save('REQUEST.json',{'source':'fixed main 60366fd8c451991e185c54c8b2bdc4eb9c125439 bodies','archives':ARCHIVES,
 'read_saved_originals_only':True,'native_execution':0,'model_execution':0,'remote_calls':0,'script_sha256':digest(Path(__file__).read_bytes())})
try:
    reports,all_payloads,all_parsed,all_calls={},{},{},{}
    for label,relative in ARCHIVES:
        reports[label],all_payloads[label],all_parsed[label],all_calls[label]=read_archive(label,relative)
    identical_names=['PROTOCOL.json','SOURCE_LOCK.json','results/TRAINING_INPUTS.json',
      'results/ASSESSMENT_INPUTS.json','results/TRAINING_CURVES.jsonl','results/EXACT_CHECKS.json']
    require(all(all_payloads['T4_colab'][n]==all_payloads['T4_local'][n] for n in identical_names), 'T4 local/cloud fixed data and trajectory equality')
    require(all_calls['T4_colab']==all_calls['T4_local'], 'all T4 local/cloud calls agree excluding clocks')
    t7=all_parsed['T7_local']['results/RESULT.json']
    adaptive=t7['arms']['monotone_backtracking'];control=t7['arms']['fixed_monotone_gate']
    gain=t7['adaptive_minus_control_assessment']['fixed_monotone_gate']['mean']
    extra=adaptive['native_calls']-control['native_calls']
    threshold=gain/(extra/len(t7['families']))
    report={'passed':True,'archives':len(reports),'complete_archive_members':sum(x['complete_member_count'] for x in reports.values()),
      'complete_original_bytes':sum(x['expanded_bytes'] for x in reports.values()),
      'saved_native_calls_fully_checked':sum(x['native_calls_in_saved_originals'] for x in reports.values()),
      'saved_fit_count':sum(x['fits'] for x in reports.values()),'saved_proposals':sum(x['proposals'] for x in reports.values()),
      'new_native_calls':0,'new_world_model_evaluations':0,'candidate_imports':0,
      'T4_local_cloud_equal_named_members':identical_names,'T4_all_call_values_equal_excluding_clocks':True,
      'T7_cost':{'mean_assessment_gain_adaptive_minus_fixed_gate':gain,'adaptive_native_calls':adaptive['native_calls'],
       'fixed_gate_native_calls':control['native_calls'],'native_count_ratio':adaptive['native_calls']/control['native_calls'],
       'extra_native_calls_per_family':extra/len(t7['families']),
       'conditional_linear_fee_break_even_utility_per_native_call':threshold,
       'condition':'Assumes a uniform additive post-output utility charge per scalar call, equal family weights, and all other costs equal. This is not measured cost or established net benefit.'},
      'wall_seconds':time.monotonic()-start,
      'coverage_limit':'Readback verifies saved originals and declared arithmetic/trajectory consistency; it does not rerun native images, regenerate model objectives, establish external custody, or validate production owner adoption.'}
    save('RESULT.json',report)
    print(json.dumps(report,sort_keys=True))
except BaseException as exc:
    save('FAILED_PREFIX.json',{'error':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc(),
       'wall_seconds':time.monotonic()-start,'new_native_calls':0,'new_world_model_evaluations':0})
    raise
