"""One bounded scalar-only recount of fixed public results; no model imports."""
import time
START = time.monotonic()
import hashlib
import json
import math
import os
from pathlib import Path
from fractions import Fraction as F
import resource
import signal

ROOT = Path(__file__).resolve().parent
ARMS = ('unchanged', 'joint', 'uniform', 'project', 'prior', 'candidate')
LIMITS = {'target_error': F(1,10), 'worst_identity': F(1,5),
          'fit_residual': F(1,20), 'probe_residual': F(1,2), 'size': F(5,4)}

def require(value, name):
    if not value: raise ValueError(name)

def digest(raw): return hashlib.sha256(raw).hexdigest()

def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()

def save(path, raw):
    require(len(raw) <= 262144, 'output extent')
    with path.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return {'bytes': len(raw), 'sha256': digest(raw)}

def atom(value):
    require(type(value) in (int, F) and value >= 0, 'nonnegative exact decimal scalar')
    return F(value)

def total(values, length):
    require(type(values) is list and len(values) == length, 'complete declared vector')
    return sum(map(atom, values), F(0))

def ratio(a, b):
    a, b = atom(a), atom(b)
    require(b > 0, 'positive reference denominator')
    return a/b

def protected(data):
    require(set(data['models']) == {'Qwen3.5-4B', 'SmolLM2-360M'}, 'two frozen models')
    answer = {}
    for name, model in data['models'].items():
        arms = model['arms']; require(set(arms) == set(ARMS), 'six frozen arms')
        ref = arms['joint']; tr = total(model['reserved_reference_sq'],12)
        pr = total(ref['probe_sq'],108); rows = {}
        for label in ARMS:
            arm = arms[label]
            errors = arm['reserved_error_sq']; total(errors,12)
            shifts = arm['probe_sq']; total(shifts,108)
            squared = {
                'fit_error': ratio(arm['fit_error_sq'], model['fit_reference_sq']),
                'target_error': ratio(sum(errors,F(0)),tr),
                'worst_identity': max(ratio(a,b) for a,b in zip(errors,model['reserved_reference_sq'])),
                'fit_residual': ratio(arm['guard_sq'],ref['guard_sq']),
                'probe_residual': ratio(sum(shifts,F(0)),pr),
                'size': ratio(arm['update_sq'],ref['update_sq'])}
            rows[label] = {'squared_ratios_exact': {k:str(v) for k,v in squared.items()},
                'display_ratios': {k:math.sqrt(float(v)) for k,v in squared.items()},
                'probes_worse_than_reference':sum(a>b for a,b in zip(shifts,ref['probe_sq']))}
        require(all(F(rows['joint']['squared_ratios_exact'][k]) == 0 for k in ('fit_error','target_error')), 'reference target identity')
        require(all(F(rows['unchanged']['squared_ratios_exact'][k]) == 1 for k in ('fit_error','target_error')), 'no-op target identity')
        require(all(F(rows['unchanged']['squared_ratios_exact'][k]) == 0 for k in ('fit_residual','probe_residual','size')), 'no-op protection identity')
        candidate = rows['candidate']['squared_ratios_exact']
        failures = [k for k,bound in LIMITS.items() if F(candidate[k]) > bound*bound]
        if F(candidate['probe_residual']) >= F(rows['uniform']['squared_ratios_exact']['probe_residual']):
            failures.append('uniform_control')
        if model['restored'] is not True: failures.append('rollback')
        require(set(failures) == {'target_error','worst_identity','probe_residual','uniform_control'}, 'published rejection reproduction')
        answer[name] = {'arms':rows,'failed_gates':failures,'admitted':False,
            'rollback_is_only_reported_scalar_flag_not_independently_verified':True}
    return answer

def openwsp(data):
    n,c,fn,fc = (data[k] for k in ('n','correct','finished_n','finished_correct'))
    require(all(type(x) is int for x in (n,c,fn,fc)), 'integer sample counts')
    require(0 <= fc <= fn <= n and fc <= c <= n and 0 <= c-fc <= n-fn, 'consistent completed and capped counts')
    require(F(c,n) == data['accuracy'] and F(n-fn,n) == data['cut_share'], 'public exact accuracy and cap share')
    return {'n':n,'correct':c,'accuracy_exact':str(F(c,n)),
        'samples_per_problem':data['samples_per_problem'], 'finished_n':fn,
        'finished_correct':fc, 'finished_accuracy_exact':str(F(fc,fn)),
        'cap_count':n-fn,'correct_among_cap_samples':c-fc,
        'reported_resource_seconds':str(data['seconds']),
        'reported_evaluation_cost_USD':str(data['cost_usd']),
        'discovery_cost_not_inferred_from_evaluation_cost':True,
        'raw_predictions_not_replayed':True,
        'per_sample_binomial_standard_error_not_an_independent_problem_interval':True}

def main():
    resource.setrlimit(resource.RLIMIT_CPU,(3,4))
    resource.setrlimit(resource.RLIMIT_AS,(128 << 20,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(262144,)*2)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    signal.alarm(8)
    raw = (ROOT/'PROTOCOL_FROZEN.json').read_bytes()
    p = json.loads(raw)
    source = Path(__file__).read_bytes()
    require(p['status']=='FROZEN_BEFORE_RECOUNT' and p['source']=={'bytes':len(source),'sha256':digest(source)},'source and protocol identity')
    out = ROOT/'completed'; out.mkdir(exist_ok=False)
    save(out/'START.json',encode({'protocol_sha256':digest(raw),'source_sha256':digest(source)}))
    data = {}; bytes_read=0
    for name,pin in p['inputs'].items():
        require(Path(name).name==name and 0<pin['bytes']<=65536,'fixed small input')
        body=(ROOT/name).read_bytes(); bytes_read+=len(body)
        require(len(body)==pin['bytes'] and digest(body)==pin['sha256'] and bytes_read<=131072,'exact input bytes')
        data[name]=json.loads(body,parse_float=F)
    result={'schema':'hepta.public-controls-scalar-recount.v1','complete':True,
        'protected_write':protected(data['protected_evidence.json']),
        'openwsp_live':openwsp(data['openwsp_live_summary.json']),
        'openwsp_released_edit_calibration':openwsp(data['openwsp_calibration_summary.json']),
        'input_bytes':bytes_read,'input_count':3,'model_calls':0,'tensor_edits':0,
        'raw_prediction_calls':0,'training_steps':0,'policy_or_PMF_calls':0,
        'scope':'public saved scalar arithmetic only; no matrix, model, rollback, or generalization reproduction',
        'source_sha256':digest(source),'protocol_sha256':digest(raw),
        'CPU_before_result':time.process_time(),'wall_before_result':time.monotonic()-START}
    pin=save(out/'RESULT.json',encode(result))
    print(json.dumps({'complete':True,'result':pin,'CPU_after_fsync':time.process_time(),
        'wall_after_fsync':time.monotonic()-START,'model_calls':0},sort_keys=True),flush=True)

if __name__=='__main__': main()
