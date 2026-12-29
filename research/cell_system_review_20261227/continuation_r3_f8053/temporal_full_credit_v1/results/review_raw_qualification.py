"""Audit retained heads/full evidence; never execute native code."""
from pathlib import Path
import base64, hashlib, importlib, json, math, struct, sys, time
from fractions import Fraction
import numpy as np

ROOT = Path('/home/qian-qi/hepta-cell-hia-r2-f8053/full_credit_v1')
OUT = ROOT / 'root_result_review_0001'
Q, P, S, INPUT, H = 1 << 40, 37212, 256, 32, 28
FWD, INIT, FEATURE, LOSS, WORDS = 42696, 79908, 80164, 80676, 80677
checks = 0
FROZEN_BINDINGS = {
    'heads':'66da2b2e59eba43d23a2132556d7d997f45eab37ce3c586c5d532178bf66a9ed',
    'all':'df02bd0567a4f9593ce717f50f43f08f82f4461e59bb9b12e3a7bbaf05fe4249',
}

def require(condition, label):
    global checks
    checks += 1
    if not condition:
        raise AssertionError(label)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read_json(path):
    return json.loads(path.read_text())

def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]

def integers(raw):
    require(len(raw) % 8 == 0, 'integer byte extent')
    return list(struct.unpack('<' + 'q' * (len(raw) // 8), raw))

def request_words(params, case):
    result = [5, len(case['rows']), 64, 2, 32, 28, P, 40] + params + case['state']
    for reset, features in case['rows']:
        result.extend([reset] + features)
    for target in case['targets']:
        result.extend(target)
    return result

def direction_value(values, direction):
    kind = direction['kind']
    if kind == 'parameter_coordinate':
        return float(values['gradient'][direction['parameter_index']])
    if kind == 'state_coordinate':
        return float(values['initial_adjoint'][direction['index']])
    if kind == 'feature_coordinate':
        return float(values['input_adjoint'][direction['event']][direction['index']])
    require(kind == 'parameter_direction', 'known direction kind')
    bits = bytes.fromhex(direction['positive_bits_little_endian_hex'])
    start = direction['start']
    return math.fsum(float(values['gradient'][start+j]) * (1 if (bits[j//8] >> (j%8)) & 1 else -1)
                     for j in range(direction['count'])) / direction['normalization']

def finite_numbers(obj):
    if isinstance(obj, float):
        require(math.isfinite(obj), 'finite recorded floating-point value')
    elif isinstance(obj, dict):
        for value in obj.values(): finite_numbers(value)
    elif isinstance(obj, list):
        for value in obj: finite_numbers(value)

def review(scope):
    run = ROOT / ('runs/rog_' + scope + '_0001')
    source, result = run / 'source', run / 'qualification'
    require(sha((run/'PREEXECUTION_BINDING.json').read_bytes()) == FROZEN_BINDINGS[scope], 'preexecution binding identity')
    binding = read_json(run / 'PREEXECUTION_BINDING.json')
    for name, expected in binding['files'].items():
        raw = (source / name).read_bytes()
        require(len(raw) == expected['bytes'] and sha(raw) == expected['sha256'], 'frozen input ' + name)
    manifest, summary = read_json(result/'manifest.json'), read_json(result/'summary.json')
    require(manifest['scope'] == scope and summary['scope'] == scope, 'profile identity')
    require(manifest['premeasurement_commit'] == '22314480f689a5a986ea2bcd7c6f73f85e4c487c', 'premeasurement commit')
    require(sha((source/'event_credit.so').read_bytes()) == manifest['artifact_sha256'], 'native artifact identity')
    require(sha((source/'receipt.json').read_bytes()) == manifest['build_receipt_sha256'], 'build identity')
    snapshot_path = result/'SOURCE_SNAPSHOT.json'
    require(sha(snapshot_path.read_bytes()) == manifest['source_snapshot_sha256'], 'executed source snapshot')
    for name, text in read_json(snapshot_path).items():
        require(text.encode() == (source/'forward'/name).read_bytes(), 'executed source ' + name)
    parameter = read_json(source/'parameters.json')
    qb, fb = (base64.b64decode(parameter[key], validate=True) for key in ('q40_base64','f32_base64'))
    require(sha(qb) == binding['q40_sha256'] and sha(fb) == binding['f32_sha256'], 'original parameter bytes')
    params = integers(qb)
    require(len(params) == P and len(fb) == 4*P, 'complete parameter vectors')
    original = struct.unpack('<'+'f'*P, fb)
    for quantized, value in zip(params, original):
        require(quantized == round(Fraction(value)*Q), 'original F32 to exact Q40 quantization')
    design_name = 'FULL_DESIGN.json' if scope == 'all' else 'HEAD_SLICE_DESIGN.json'
    design_path = source/'preregistration_0001'/design_name
    require(sha(design_path.read_bytes()) == manifest['design_sha256'], 'frozen design identity')
    design = read_json(design_path)
    cases = {x['name']:x for x in design['primary_cases']}
    alternate = dict(cases['first_reset_4']); alternate['state'] = design['first_reset_replay_state']
    cases['first_reset_alternate_initial'] = alternate
    reset = cases['every_reset_4']
    for t in range(4):
        cases['all_reset_component_'+str(t)] = {'rows':[reset['rows'][t]], 'targets':[reset['targets'][t]], 'state':reset['state']}
    records, dispatch = rows(result/'cases.jsonl'), rows(result/'dispatch.jsonl')
    require(len(records) == 25 and len(dispatch) == 22, 'complete record/dispatch inventory')
    finite_numbers(records); finite_numbers(summary)
    by_name = {row['case']:row for row in records}
    require(len(by_name) == len(records), 'unique case names')
    require(all(row['ok'] is True for row in records), 'all recorded cases accepted')
    require(summary['ok'] is True and summary['failed'] == [], 'successful summary')
    for index, row in enumerate(dispatch, 1):
        name = row['case']; recorded = by_name[name]
        request, output = (result/(name+'.request.bin')).read_bytes(), (result/(name+'.output.bin')).read_bytes()
        require(row['call_number'] == index, 'continuous original dispatch order')
        require(len(request) == row['request_bytes'] and len(output) == row['output_bytes'], 'complete call bytes')
        require(sha(request) == row['request_sha256'] == recorded['request_sha256'], 'request binding')
        require(sha(output) == recorded['output_sha256'], 'output binding')
        if name not in cases:
            require(output == b'\xa5'*len(output), 'refusal preserves complete output')
            require(recorded['status'] == (3 if name == 'preregistered_hidden_adjoint_guard' else 1), 'original refusal status')
    sys.path[:0] = [str(source/'forward/full_credit_v1'), str(source/'forward/eligibility_v1'), str(source/'forward')]
    integer_reference = importlib.import_module('full_integer_reference')
    require(sha(Path(integer_reference.__file__).read_bytes()) == binding['files']['forward/full_credit_v1/full_integer_reference.py']['sha256'], 'review integer reference identity')
    layout = read_json(source/'preregistration_0001/PARAMETER_LAYOUT.json')
    observations, outputs, block_metrics = {}, {}, {}
    for name, case in cases.items():
        n = len(case['rows']); record = by_name[name]
        request = (result/(name+'.request.bin')).read_bytes()
        require(integers(request) == request_words(params, case), 'exact frozen request '+name)
        raw = (result/(name+'.output.bin')).read_bytes(); actual = integers(raw)
        require(len(actual) == WORDS and record['status'] == 0, 'complete successful output')
        replay = integer_reference.integer_full(params, case['rows'], case['state'], case['targets'], scope)
        expected = [0]*WORDS; expected[:8] = [5,n,64,2,32,28,P,40]
        for t, event in enumerate(replay['trace']):
            flat = [v for station in event[0] for v in station] + event[1] + event[2]
            require(len(flat) == 2652, 'forward trace extent')
            expected[8+2652*t:8+2652*(t+1)] = flat
        expected[FWD-S:FWD] = replay['state']
        expected[FWD:INIT] = replay['gradient']; expected[INIT:FEATURE] = replay['initial_adjoint']
        flat = [v for event in replay['input_adjoint'] for v in event]
        expected[FEATURE:FEATURE+len(flat)] = flat; expected[LOSS] = replay['loss']
        for index, (left,right) in enumerate(zip(actual,expected)):
            require(left == right, 'integer reference word '+name+':'+str(index))
        require(len(expected) == len(actual), 'reference output length')
        outputs[name] = actual
        native = {'gradient':np.asarray(actual[FWD:INIT],dtype=np.float64)/Q,
                  'initial_adjoint':np.asarray(actual[INIT:FEATURE],dtype=np.float64)/Q,
                  'input_adjoint':np.asarray(actual[FEATURE:FEATURE+n*INPUT],dtype=np.float64).reshape(n,INPUT)/Q}
        npz_path = result/(name+'.continuous.npz')
        require(sha(npz_path.read_bytes()) == record['continuous_arrays_sha256'], 'original continuous arrays')
        with np.load(npz_path,allow_pickle=False) as saved:
            real = {key:np.array(saved[key],copy=True) for key in ('gradient','initial_adjoint','input_adjoint')}
            require(np.isfinite(saved['loss']).all(), 'finite continuous loss')
        for key in real:
            require(real[key].shape == native[key].shape and np.isfinite(real[key]).all(), 'finite complete adjoint '+key)
            require(np.all(np.abs(native[key]-real[key]) <= 2e-6+2e-4*np.abs(real[key])), 'original coordinate gate '+key)
        metrics = {}
        for block, spec in layout.items():
            start, stop = spec['start'], spec['start']+spec['words']
            norm = float(np.linalg.norm(real['gradient'][start:stop]))
            other = float(np.linalg.norm(native['gradient'][start:stop]))
            relative = float(np.linalg.norm(native['gradient'][start:stop]-real['gradient'][start:stop]))/norm if norm else None
            active = scope == 'all' or block.startswith('head.')
            gate = name in design['ordinary_episodes'] and active and norm > 1e-10
            if gate: require(other > 0 and relative <= 1e-3, 'nontrivial block '+name+'/'+block)
            if not active: require(norm == 0 and other == 0, 'inactive head-slice parameter block')
            metrics[block] = {'reference_l2':norm,'native_l2':other,'relative_l2':relative,'gate_applied':gate}
        if name in design['ordinary_episodes']: block_metrics[name] = metrics
        observations[name] = (native,real)
    fd_rows = rows(result/'finite_differences.jsonl')
    expected_grid = []
    for name in design['ordinary_episodes']:
        expected_grid.extend((name,j,d,step,2e-9,step==design['ordinary_steps'][-1])
                             for j,d in enumerate(design['ordinary_directions']) for step in design['ordinary_steps'])
    expected_grid.extend((design['low_rms_episode'],j,d,step,2e-8,step==design['low_rms_steps'][-1])
                         for j,d in enumerate(design['low_rms_directions']) for step in design['low_rms_steps'])
    require(len(fd_rows) == len(expected_grid) == (912 if scope=='all' else 384), 'complete frozen FD grid')
    maximum_ratio = 0.0
    for row, (name,index,direction,step,absolute,finest) in zip(fd_rows,expected_grid):
        finite_numbers(row)
        require((row['case'],row['direction_number'],row['direction'],row['step']) ==
                (name,index,direction,step), 'exact FD sample and direction')
        native, real = observations[name]
        fixed, analytic = direction_value(native,direction), direction_value(real,direction)
        fd = (row['objective_plus']-row['objective_minus'])/(2*step)
        bound = absolute+2e-4*abs(fd)
        require(fd == row['central_difference'] and bound == row['bound'], 'FD objective arithmetic')
        require(fixed == row['native_derivative'] and analytic == row['continuous_derivative'], 'FD derivative from complete original vectors')
        require(abs(fixed-fd) == row['native_absolute_error'] and abs(analytic-fd) == row['continuous_absolute_error'], 'FD error arithmetic')
        require(row['finest_gate_applied'] == finest and row['ok'] is True, 'original finest gate assignment')
        if finest:
            require(abs(fixed-fd) <= bound and abs(analytic-fd) <= bound, 'original FD acceptance')
            maximum_ratio = max(maximum_ratio,max(abs(fixed-fd),abs(analytic-fd))/bound)
    require(outputs['first_reset_4'] == outputs['first_reset_alternate_initial'], 'reset erases complete initial-state dependence')
    require(not any(outputs['first_reset_4'][INIT:FEATURE]), 'first reset zero initial adjoint')
    pieces = [outputs['all_reset_component_'+str(i)] for i in range(4)]
    trunc4 = lambda value: value//4 if value>=0 else -((-value)//4)
    for i in list(range(FWD,INIT))+[LOSS]:
        require(outputs['every_reset_4'][i] == trunc4(sum(piece[i] for piece in pieces)), 'weighted reset composition')
    require(summary['bitexact_scalar_checks'] == 13*WORDS and summary['actual_native_calls'] == 22, 'original native count')
    require(summary['finite_difference_rows'] == len(fd_rows), 'original FD count')
    require(summary['finite_difference_objective_evaluations'] == 2*len(fd_rows), 'original FD objective count')
    require(summary['integer_forward_reverse_evaluations'] == 13 and summary['continuous_forward_reverse_evaluations'] == 13, 'original reference counts')
    require(summary['independent_eligibility_evaluations'] == (13 if scope=='all' else 0), 'original independent eligibility count')
    for cost in ('native_wall_ns','native_cpu_ns'):
        require(summary[cost] == sum(row.get(cost,0) for row in records), 'original cost accounting')
    details = {'scope':scope,'native_artifact_sha256':manifest['artifact_sha256'],
               'actual_resource':manifest['resource'],
               'preexecution_binding_sha256':sha((run/'PREEXECUTION_BINDING.json').read_bytes()),
               'summary_sha256':sha((result/'summary.json').read_bytes()),
               'cases_sha256':sha((result/'cases.jsonl').read_bytes()),
               'finite_difference_sha256':sha((result/'finite_differences.jsonl').read_bytes()),
               'original_summary':summary,'integer_reference_replays':13,
               'replayed_integer_words':13*WORDS,'finite_difference_rows_reviewed':len(fd_rows),
               'maximum_finest_acceptance_ratio_recomputed':maximum_ratio,
               'ordinary_block_metrics_recomputed':block_metrics}
    return details, outputs, result

def main():
    OUT.mkdir(exist_ok=False)
    start = time.perf_counter_ns(); cpu = time.process_time_ns()
    heads, ho, hp = review('heads'); full, fo, fp = review('all')
    require(set(ho) == set(fo), 'same two-profile valid-case inventory')
    require({p.name for p in hp.glob('*.request.bin')} == {p.name for p in fp.glob('*.request.bin')}, 'same two-profile dispatch inputs')
    for request in hp.glob('*.request.bin'):
        require(request.read_bytes() == (fp/request.name).read_bytes(), 'two-profile input bytes '+request.name)
    cross_words = 0
    for name in ho:
        # Both exports use the same primal model and head derivative. The full
        # export additionally propagates credit into internal parameters/state.
        for i in list(range(FWD))+list(range(FWD+35392,INIT))+[LOSS]:
            require(ho[name][i] == fo[name][i], 'two-profile common output '+name+':'+str(i)); cross_words += 1
        require(not any(ho[name][INIT:LOSS]), 'head slice has zero published boundary adjoints')
    result = {'schema':'hepta.full-credit.root-raw-review.v1','ok':True,'assertions':checks,
              'profiles':[heads,full],'cross_profile_equal_words':cross_words,
              'new_native_calls':0,'new_scientific_samples':0,'integer_reference_replays':26,
              'new_continuous_model_evaluations':0,
              'scope':'Replays the already frozen independent integer reference; independently binds every original raw request/output, checks all stored F64 vectors and FD arithmetic, and compares common outputs across the two native exports. No native rerun or new training sample.',
              'wall_ns':time.perf_counter_ns()-start,'cpu_ns':time.process_time_ns()-cpu}
    (OUT/'ROOT_RAW_REVIEW.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:result[k] for k in ('ok','assertions','cross_profile_equal_words','new_native_calls','integer_reference_replays','wall_ns','cpu_ns')}))

if __name__ == '__main__':
    try:
        main()
    except BaseException:
        import traceback
        if OUT.exists(): (OUT/'FAILURE.txt').write_text(traceback.format_exc())
        raise
