"""Cross-document checks and one independent F64 fixture replay. No training."""
from collections import defaultdict
from hashlib import sha256
import json
import math
import statistics
import struct


def transfer(read):
    prefix = 'research/hcsn_rollover_review_20261228/har/'
    source = read(prefix+'SELECTIONS.json')
    sel = json.loads(source)
    test = json.loads(read(prefix+'TEST.json'))
    assert test['selection_sha256'] == sha256(source).hexdigest()
    assert not sel['test_opened'] and test['test_open_attempted'] and test['source_unchanged']
    keys = {(item['arm'],item['seed']) for item in sel['records']}
    arms = {'hcsn_full','hcsn_frozen_head','hcsn_ridge','gru','transformer','raw_ridge','lif'}
    assert keys == {(arm,seed) for arm in arms for seed in range(3)}
    scores = defaultdict(list)
    common = None
    for row in test['records']:
        keys.remove((row['arm'],row['seed']))
        assert row['fit_status'] == row['evaluation_status'] == 'complete'
        assert row['raw']['confusion_matrix'] == row['calibrated']['confusion_matrix']
        values = row['raw']
        m = values['confusion_matrix']
        assert len(m) == 6 and all(len(r)==6 for r in m)
        totals = [sum(r) for r in m]
        if common is None:
            common = totals
        assert common == totals and sum(totals) == 2947
        diag = sum(m[i][i] for i in range(6))
        recall = statistics.mean(m[i][i]/totals[i] for i in range(6))
        subjects = values['subjects']
        assert len(subjects) == 9
        macro = statistics.mean(subjects.values())
        assert abs(diag/2947-values['accuracy']) < 1e-12
        assert abs(macro-values['subject_macro_accuracy']) < 1e-12
        assert abs(recall-values['balanced_accuracy']) < 1e-12
        scores[row['arm']].append((row['seed'],diag,macro,recall))
    assert not keys
    output = {}
    for arm,rows in scores.items():
        hits = [r[1] for r in sorted(rows)]
        output[arm] = dict(correct_by_seed=hits, mean_accuracy=sum(hits)/(3*2947),
                           mean_subject_macro=statistics.mean(r[2] for r in rows),
                           balanced=statistics.mean(r[3] for r in rows))
    return dict(per_seed_windows=2947, activity_counts=common, arms=output,
                full_minus_gru_correct_by_seed=[a-b for a,b in zip(output['hcsn_full']['correct_by_seed'],
                                                                  output['gru']['correct_by_seed'])])


def qvi(read):
    prefix = 'codex-rs/hepta-neuron/fixtures/hcsn_qvi/'
    def get(name):
        return read(prefix+name)
    g = json.loads(get('MANIFEST.json'))
    for item in g['cases']:
        name = item['name']+'.golden'
        content = get(name+'.part1')+get(name+'.part2') if name.startswith('edge192') else get(name)
        assert len(content)==item['bytes'] and sha256(content).hexdigest()==item['sha256']
    export = json.loads(get('TRAINED_EXPORT.json'))
    data = get('development_inputs.bin')
    assert struct.unpack_from('>8sIII', data)==(b'HCSNI01\0',1495,8,10)
    assert len(data)==20+1495*(8*5*4+1)
    gold = data[-1495:]
    assert max(gold)<10 and not export['official_test_used']
    correct = {}
    binding = {}
    for version in export['models']:
        name = version['name']
        logits = get(name+'.torch_logits.bin')
        assert sha256(get(name+'.hcsnq')).hexdigest() == version['model_sha256']
        digest = sha256(logits).hexdigest()
        binding[name] = dict(saved_whole_file_sha256=digest,
                             declared_torch_predictions_sha256=version['torch_predictions_sha256'],
                             whole_file_matches=digest==version['torch_predictions_sha256'])
        assert struct.unpack_from('>8sII', logits)==(b'HCSNP01\0',1495,10)
        rows = list(struct.iter_unpack('<10f', logits[16:]))
        assert len(rows)==len(gold) and all(math.isfinite(x) for row in rows for x in row)
        correct[name] = sum(row.index(max(row))==y for row,y in zip(rows,gold))
        assert abs(correct[name]/len(gold)-version['torch_accuracy']) < 1e-12
    return dict(oracle_sha_matches=len(g['cases']), checkpoint_sha_matches=len(correct), prediction_binding=binding, development_rows=len(gold),
                correct_from_saved_logits=correct, official_test_used=export['official_test_used'])


def scalar32(points, j, embed, bias, grid, pre_gain, rnd):
    # Emulate F32 round points and a single-round FMA via an F64 intermediate.
    def sigmoid(x):
        return rnd(1/rnd(1+rnd(math.exp(-x))))
    def gain(x):
        return x if x > 20 else rnd(math.log1p(rnd(math.exp(x))))
    v = mem = acc = spikes = 0
    decay = rnd(math.exp(-.2))
    for x,y in points:
        z = rnd(rnd(embed[j][0]*x + rnd(embed[j][1]*y)) + bias[j])
        index = 1024*sigmoid(z)
        i = min(int(index),1023)
        t = index-i
        def piece(k):
            slope = rnd(grid[i+1][k]-grid[i][k])
            start = int(t >= .5)
            value = rnd((t-start)*slope+grid[i+start][k])
            return rnd(value*gain(pre_gain[k][j]))
        d = rnd(rnd(.15)+rnd(rnd(1.7)*sigmoid(rnd(piece(1)-piece(0)))))
        free = rnd(d+rnd(rnd(v-d)*decay))
        mem = rnd(mem*decay)
        if free >= .5:
            at = rnd(math.log(rnd(rnd(d-v)/rnd(d-.5))))
            later = rnd(at-rnd(.2))
            v = rnd(-d*rnd(math.expm1(later)))
            mem = rnd(mem+rnd(math.exp(later)))
            spikes += 1
        else:
            v = free
        phase = min(max(2*v,0.),1.)
        div = max(rnd(phase*rnd(1-phase)),rnd(1e-7))
        bump = rnd(math.exp(rnd(4-rnd(1/div))))
        out = rnd(rnd(mem+phase)+rnd(rnd(.2)*bump))
        acc = rnd(acc+out)
    return acc/8,out,spikes


def pen(read):
    prefix = 'codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1'
    model = read(prefix+'.bin')
    fixtures = read(prefix+'-rows.bin')
    assert struct.unpack_from('<8sI',fixtures) == (b'HCPRAW01',8)
    assert len(fixtures) == 12+8*61 and model[:8]==b'HCSNPD01'
    f = struct.unpack('<2664f', model[8:])
    assert all(math.isfinite(x) for x in f)
    position = 0
    def take(k):
        nonlocal position
        position += k
        return f[position-k:position]
    mu, sd = take(2), take(2)
    grid = [take(2) for _ in range(1025)]
    embed, bias = [take(2) for _ in range(24)], take(24)
    pre_gain = [take(24) for _ in range(2)]
    gains = [[math.log1p(math.exp(x)) for x in g] for g in pre_gain]
    rows, offset = [take(48) for _ in range(10)], take(10)
    assert position == len(f) and min(sd)>0
    assert grid[0] == (0.,1.) and grid[-1] == (1.,0.)
    assert all(a[0] <= b[0] and a[1] >= b[1] for a,b in zip(grid,grid[1:]))
    def sigmoid(t):
        return .5+.5*math.tanh(t*.5)
    def cell(points, j):
        mem = voltage = 0.
        spike_count = 0
        trace = []
        for x,y in points:
            pre = bias[j]+x*embed[j][0]+y*embed[j][1]
            index = sigmoid(pre)*1024
            i = min(int(index),1023)
            def interpolate(k):
                return (i+1-index)*grid[i][k]+(index-i)*grid[i+1][k]
            d = .15+1.7*sigmoid(gains[1][j]*interpolate(1)-gains[0][j]*interpolate(0))
            t = math.log1p((.5-voltage)/(d-.5)) if d > .5 else math.inf
            mem *= math.exp(-.2)
            if t <= .2:
                voltage = d*(1-math.exp(t-.2))
                mem += math.exp(t-.2)
                spike_count += 1
            else:
                voltage = d+(voltage-d)*math.exp(-.2)
            phase = min(max(2*voltage,0.),1.)
            trace.append(mem+phase+.2*math.exp(4-1/max(phase*(1-phase),1e-7)))
        return sum(trace)/8,trace[-1],spike_count
    worst = 0.
    matches = 0
    worst32 = 0.
    ties32 = spikes32 = 0
    def rnd(x):
        return struct.unpack('<f',struct.pack('<f',x))[0]
    for record in struct.iter_unpack('<H16BBH10f',fixtures[12:]):
        pts = [[(record[1+i*2+k]-mu[k])/sd[k] for k in range(2)] for i in range(8)]
        values = [cell(pts,j) for j in range(24)]
        feat = [v[k] for k in range(2) for v in values]
        output = [bias_term+sum(a*b for a,b in zip(row,feat)) for bias_term,row in zip(offset,rows)]
        want = record[19:]
        assert sum(v[2] for v in values) == record[18]
        matches += int(output.index(max(output)) == record[17])
        worst = max(worst,max(abs(a-b) for a,b in zip(output,want)))
        p32 = [[rnd(rnd(record[1+i*2+k]-mu[k])/sd[k]) for k in range(2)] for i in range(8)]
        a32 = [scalar32(p32,j,embed,bias,grid,pre_gain,rnd) for j in range(24)]
        f32 = [v[k] for k in range(2) for v in a32]
        got = []
        for row,base in zip(rows,offset):
            dot = 0.
            for w,x in zip(row,f32):
                dot = rnd(w*x+dot)
            got.append(rnd(dot+base))
        ties32 += int(want[got.index(max(got))] == want[record[17]])
        spikes32 += int(sum(v[2] for v in a32) == record[18])
        worst32 = max(worst32,max(abs(a-b) for a,b in zip(got,want)))
    assert matches == 8
    # Report both discrepancies without changing the published numerical threshold.
    return dict(rows=8, matching_spike_counts=8, matching_predicted_classes=matches,
                logits_checked=80, f64_max_difference=round(worst,12),
                f64_within_native_threshold=worst<=.003, approximate_f32_max_difference=round(worst32,12),
                approximate_f32_within_native_threshold=worst32<=.003,
                approximate_f32_tie_aware_matches=ties32, approximate_f32_spike_matches=spikes32)


def stem(load):
    prefix = 'research/hcsn_foundation_20261227/direct_stem/'
    built = load(prefix+'construction_receipt.json')['models']
    counts = {r['preset']:r['counts'] for r in built}
    assert all(r['optimizer_steps']==r['model_forward_calls']==0 for r in built)
    archived = load(prefix+'INDEPENDENT_FUNCTIONAL_REVIEW.json')
    results = {}
    for case in archived['cases']:
        size = case['preset']
        scalars = counts[size]
        assert scalars['parameter_scalars'] == case['parameters'] == scalars['materialized_scalars']
        assert scalars['physical_bytes'] == case['bytes'] == 4*case['parameters']+128*scalars['chunks']
        assert case['functional_checks_passed']==case['functional_checks_total']==18 and not case['exit_code']
        results[size] = dict(scalars=case['parameters'], nonzero=scalars['nonzero_parameter_scalars'],
            chunks=scalars['chunks'], tensors=case['tensors'], bytes=case['bytes'], checks=case['functional_checks_passed'],
            seq_parallel_max_abs=case['seq_parallel_max_abs'], cpu_gpu_diagnostic=case['cpu_gpu_diagnostic_passed'],
            cpu_gpu_max_abs=case['cpu_gpu_max_abs'])
    return results


def editing(load):
    prefix = 'research/hcsn_continuation_20261228/editing/'
    results = {}
    for experiment in ('local_v1','local_v2','pocket4_v1/results_0p1b'):
        base = prefix+'results/'+experiment+'/'
        exe = load(base+'EXECUTION.json')
        assert exe['status']=='passed' and len(exe['stages'])==3
        assert all(s['returncode']==0 for s in exe['stages'])
        reports = {stage:load(base+stage+'/REPORT.json') for stage in ('baseline','adopt','resume')}
        assert all(d['status']=='passed' for d in reports.values())
        checks = [c for d in reports.values() for c in d['checks']]
        assert all(r['passed'] for r in checks)
        cold = [c for c in reports['resume']['checks'] if c['name'].startswith('cold_resume_')]
        assert len(cold)==10 and all(c['maximum_absolute_error']==0 for c in cold)
        adopt = {c['name']:c for c in reports['adopt']['checks']}
        results[experiment] = dict(events=sum(d['work']['forward_event_attempts'] for d in reports.values()),
                 passed=len(checks), identical_cold_outputs=len(cold),
                 head_delta=adopt['actual_requested_output_change']['actual_delta'],
                 max_anchor_delta=adopt['actual_finite_anchor_retention']['maximum_absolute_error'])
    native = load(prefix+'native_bridge/native_qualification/EXECUTION.json')
    results['bridge'] = {k:native[k] for k in ['native_check_count','native_report_passed','new_body_executions']}
    return results


def check(read):
    def load(p):
        return json.loads(read(p))
    return dict(har=transfer(read), qvi=qvi(read), pen=pen(read), stem=stem(load), editing=editing(load), recorded=recorded(load))


def recorded(load):
    cont = 'research/hcsn_continuation_20261228/'
    modeling = 'experiments/multimodal_output_portfolio/'
    initial = load(modeling+'initial_state_hcsn_20261228/QUALIFICATION.json')
    sample = load(modeling+'initial_state_hcsn_sampling_20261228/QUALIFICATION.json')
    scan = load(cont+'scan/results/local_v1/QUALIFICATION.json')
    ratios = load(cont+'scan/GPU_SAVED_ANALYSIS.json')
    assert all(x['passed'] for x in scan['checks']) and len(scan['checks']) == ratios['qualification_checks']
    oscillator = load(cont+'oscillation/results/QUALIFICATION.json')
    assert oscillator['passed'] and all(oscillator['checks'].values())
    unresolved = load('experiments/hcsn_unknown_generator_r19_20261101/ACCEPTANCE.json')
    continuous = load('tools/hcsn/continuous_task_r19_20261101/ACCEPTANCE.json')
    financial = load('tools/hcsn/native_financial_r20_20261101/confirmation_01/SUMMARY.json')
    def take(d,fields):
        return {key:d[key] for key in fields.split()}
    return dict(feature_initial=take(initial,'passed flow_cases path_count sampled_causal_trajectories hidden_target_invariance'),
                feature_path=take(sample['long_horizon'],'horizon sequential_comparison_max_error unselected_states_preserved'),
                recorded_update=take(sample['actual_four_step_training_update'],'sample_count parameter_tensors gradient_tensors parameter_displacement_norm'),
                cpu_scan_checks=len(scan['checks']), archived_gpu_ratios=ratios['comparisons'],
                autonomous_oscillator_checks=len(oscillator['checks']),
                unseen=take(unresolved,'same_population_fractional_reliability untrained_reverse_family untrained_lag_two_family unseen_family_gate analytic_core_D_minus_B_established production_activation'),
                continuous=take(continuous,'original_registered_whole_array_gate attempted_records stable_passing_records unstable_failing_records'),
                financial_confirmed=take(financial,'passed cases cdf_cases all_blockers_closed production_activation'))
