"""Finite read-only 2288-row / 48x21 necessary-condition diagnostics.

Run only inside the reviewed ordinary Colab private-input scientific child.
Actual model/head/tanh/Actor/DP/optimizer/gradient calls are all zero.
Rational coefficient forms and tanh interval endpoints are new mathematics.
"""
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import gzip
import hashlib
import json
import math
import os
import platform
import resource
import struct
import sys
import time
import traceback

START = time.monotonic()
CPU = time.process_time()
COUNTS = {
    'actual_H_rows': 0, 'actual_head_forward': 0, 'Actor': 0, 'represent': 0,
    'DP': 0, 'backward': 0, 'optimizer': 0, 'new_world': 0, 'new_label': 0,
    'parameter_candidates': 0, 'parameter_search': 0, 'policy_selection': 0,
    'saved_score_argmax_checks': 0, 'feature_columns': 0,
    'hidden_domain_column_summaries': 0, 'exact_X85_alias_rows': 0,
    'exact_saved_hidden_coefficient_forms': 0,
    'rational_tanh_endpoint_evaluations': 0, 'unit_target_pairs': 0,
    'pairwise_necessary_upper_bounds': 0,
}
WRITTEN = 0
OUTPUTS = []

def need(value, message):
    if not value:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True,
                       separators=(',', ':'), allow_nan=False)+'\n').encode()

def budget():
    need(time.process_time()-CPU <= 39, 'internal mathematical work CPU39 guard')
    need(time.monotonic()-START <= 49, 'internal mathematical work wall49 guard')

def save(name, obj, check_budget=True):
    global WRITTEN
    if check_budget:
        budget()
    raw = encode(obj)
    uncompressed_bytes = len(raw)
    if name.endswith('.gz'):
        raw = gzip.compress(raw, compresslevel=6, mtime=0)
    need(len(raw) <= 4*1024*1024, 'per-output 4MiB')
    need(WRITTEN+len(raw) <= 8*1024*1024, 'worker-accounted output total8MiB')
    with (OUT/name).open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    WRITTEN += len(raw)
    pin = {'name': name, 'bytes': len(raw), 'sha256': sha(raw),
           'uncompressed_json_bytes': uncompressed_bytes}
    OUTPUTS.append(pin)
    return pin

def read_pin(spec):
    name = spec['name']
    need(Path(name).name == name and name not in ('.', '..'), 'flat input name')
    p = INPUT/name
    need(p.is_file() and not p.is_symlink(), 'regular private input')
    raw = p.read_bytes()
    need(len(raw) == spec['bytes'] and sha(raw) == spec['sha256'], 'pin '+name)
    return raw

def doubles(raw, count):
    need(len(raw) == count*8, 'exact F64LE extent')
    vals = struct.unpack('<'+str(count)+'d', raw)
    need(all(math.isfinite(x) for x in vals), 'finite saved F64 words')
    return vals

def f32_tensors(raw):
    n = struct.unpack('<Q', raw[:8])[0]
    header = json.loads(raw[8:8+n])
    payload = raw[8+n:]
    shapes = {'network.w1': [48,85], 'network.b1': [48],
              'network.w2': [4,48], 'network.b2': [4]}
    need(set(header) == set(shapes), 'complete actual BP4 tensor names')
    net = {}
    for name, shape in shapes.items():
        item = header[name]
        need(item['dtype'] == 'F32' and item['shape'] == shape, 'actual F32 tensor shape')
        lo, hi = item['data_offsets']
        count = math.prod(shape)
        need(0 <= lo <= hi <= len(payload) and hi-lo == 4*count, 'F32 byte extent')
        vals = struct.unpack('<'+str(count)+'f', payload[lo:hi])
        need(all(math.isfinite(v) for v in vals), 'finite stored F32')
        net[name] = tuple(F.from_float(v) for v in vals)
    return net

def descriptive(values):
    n = len(values)
    av = sorted(abs(v) for v in values)
    return {'n': n, 'min': min(values), 'max': max(values), 'max_abs': av[-1],
            'median_abs_order_statistic': av[n//2],
            'rms_display_only': math.sqrt(math.fsum(v*v for v in values)/n),
            'mean_display_only': math.fsum(values)/n,
            'zero_values': sum(v == 0 for v in values),
            'unique_raw_F64_words': len({struct.pack('<d', v) for v in values})}

def feature_scales(X):
    labels = ['tick/6','budget/3','elapsed/9','charges','broken','pending_flag',
              'pending_due_delta/2','last_symbol','last_reliability',
              'latency_price','repair_price','failure_probability']
    for i in range(6):
        labels.extend([f'duration[{i}]/2', f'reliability[{i}]',
                       f'read_price[{i}]', f'read_delay[{i}]/2'])
    labels += [f'drive[{i}]' for i in range(6)]+['prior_distance']
    labels += [f'mass[{i}]' for i in range(33)]+[f'bank[{i}]' for i in range(9)]
    need(len(labels) == 85, 'feature dimensions')
    cols = []
    for j in range(85):
        budget()
        cols.append({'index': j, 'name': labels[j],
                     'group': 'public43' if j < 43 else 'mass33' if j < 76 else 'bank9',
                     **descriptive(X[j::85])})
        COUNTS['feature_columns'] += 1
    return {'columns': cols, 'data_changed_or_normalized': False,
            'floating_summaries_are_descriptive_not_certificates': True}

def hidden_saturation(Hold, Hcur, Z):
    results = []
    domains = [('all',0,2288), ('design161',0,1387), ('fresh128',1387,2288)]
    for source, vals, width in [('LP_original_H',Hold,49), ('current_saved_H',Hcur,48)]:
        for domain, lo, hi in domains:
            cols = []
            for k in range(48):
                budget()
                h = vals[lo*width+k:hi*width:width]
                need(all(abs(v) <= 1 for v in h), 'bounded stored hidden values')
                c = {'unit': k, **descriptive(h), 'abs_equal_1': sum(abs(v) == 1 for v in h),
                     'abs_ge_binary64_0_9': sum(abs(v) >= 0.9 for v in h),
                     'abs_ge_binary64_0_99': sum(abs(v) >= 0.99 for v in h),
                     'abs_ge_binary64_0_999': sum(abs(v) >= 0.999 for v in h)}
                if source == 'current_saved_H':
                    c['saved_preactivation'] = descriptive(Z[lo*48+k:hi*48:48])
                cols.append(c)
                COUNTS['hidden_domain_column_summaries'] += 1
            results.append({'source': source, 'domain': domain, 'columns': cols})
    return {'summaries': results, 'thresholds_are_named_binary64_constants': True,
            'no_tanh_or_derivative_recomputed': True, 'LP_original_H_not_replaced': True}

def cycle_in(edges):
    def dfs(a, path):
        for b in range(6):
            if (a,b) not in edges:
                continue
            if b in path:
                return path[path.index(b):]+[b]
            v = dfs(b, path+[b])
            if v is not None:
                return v
        return None
    for a in range(6):
        v = dfs(a, [a])
        if v is not None:
            return v
    return None

def aliases(Xraw, masks, labels):
    groups = defaultdict(list)
    for i in range(2288):
        groups[Xraw[i*680:(i+1)*680]].append(i)
        COUNTS['exact_X85_alias_rows'] += 1
    result = []
    for row, ids in groups.items():
        budget()
        if len(ids) < 2:
            continue
        edges = {}
        for i in ids:
            a = labels[i]
            for b in range(6):
                if b != a and masks[i*6+b]:
                    edges.setdefault((a,b), {'row': i, 'winner': a,
                                            'competitor': b, 'strict': b < a})
        cycle = cycle_in(edges)
        witness = [] if cycle is None else [edges[(a,b)] for a,b in zip(cycle,cycle[1:])]
        need(not witness or any(e['strict'] for e in witness), 'cycle contains strict edge')
        result.append({'X85_row_sha256': sha(row), 'rows': ids,
                       'fixed_target_labels': sorted({labels[i] for i in ids}),
                       'strict_comparison_cycle': cycle, 'cycle_witness': witness})
    return {'unique_raw_X85_rows': len(groups), 'duplicate_groups': result,
            'fixed_label_conflict_groups': sum(x['strict_comparison_cycle'] is not None for x in result),
            'claim': 'Only exact-byte aliases and the retained fixed labels. A strict cycle excludes these labels for a shared deterministic score vector. It does not exclude alternative NDU-allowed actions or prove global infeasibility.'}

def single_unit_screen(H, weights, biases, masks, labels, old_actions, target_rows, identities):
    from rigorous_tanh import tangent_interval
    B_l1 = abs(biases[3])+sum(map(abs, weights[3]), F(0))
    need(B_l1 < 64 and B_l1 < 700, 'global Belief no-clip and rational interval domain')
    targets = []
    for s in target_rows:
        budget()
        h = [F.from_float(v) for v in H[s*48:(s+1)*48]]
        base = []
        for c in range(4):
            base.append(biases[c]+sum((w*v for w,v in zip(weights[c],h)), F(0)))
            COUNTS['exact_saved_hidden_coefficient_forms'] += 1
        legal = [a for a in range(6) if masks[s*6+a]]
        units = []
        for k in range(48):
            budget()
            alpha = [base[c]-weights[c][k]*h[k] for c in range(3)]
            beta = [weights[c][k] for c in range(3)]
            gamma = base[3]-weights[3][k]*h[k]
            delta = weights[3][k]
            zl, zu = gamma-abs(delta), gamma+abs(delta)
            need(-B_l1 <= zl <= zu <= B_l1, 'state Belief range within global L1')
            tl = tangent_interval(zl)['t_lo']
            COUNTS['rational_tanh_endpoint_evaluations'] += 1
            tu = tangent_interval(zu)['t_hi']
            COUNTS['rational_tanh_endpoint_evaluations'] += 1
            ac, bc = [F(0)]+alpha, [F(0)]+beta
            lows = [a-abs(b) for a,b in zip(ac,bc)]+[-tu,tl]
            highs = [a+abs(b) for a,b in zip(ac,bc)]+[-tl,tu]
            actions = []
            for a in legal:
                witnesses = []
                minimum = None
                minimum_b = None
                for b in legal:
                    if a == b:
                        continue
                    if a <= 3 and b <= 3:
                        upper = ac[a]-ac[b]+abs(bc[a]-bc[b])
                    elif a == 4 and b == 5:
                        upper = -2*tl
                    elif a == 5 and b == 4:
                        upper = 2*tu
                    else:
                        upper = highs[a]-lows[b]
                    COUNTS['pairwise_necessary_upper_bounds'] += 1
                    strict = b < a
                    excluded = upper <= 0 if strict else upper < 0
                    if minimum is None or upper < minimum:
                        minimum, minimum_b = upper, b
                    if excluded:
                        witnesses.append({'competitor': b, 'strict': strict, 'upper': str(upper)})
                actions.append({'action': a, 'excluded_ideal_single_unit_relaxation': bool(witnesses),
                                'witnesses': witnesses,
                                'smallest_pair_upper': None if minimum is None else str(minimum),
                                'smallest_pair_competitor': minimum_b})
            units.append({'unit': k, 'continuation_alpha': list(map(str,alpha)),
                          'Belief_gamma': str(gamma), 'Belief_delta': str(delta),
                          'Belief_logit_interval': [str(zl),str(zu)],
                          'T_interval': [str(tl),str(tu)],
                          'all_legal_action_screens': actions,
                          'not_excluded_legal_actions': [a['action'] for a in actions if not a['excluded_ideal_single_unit_relaxation']]})
            COUNTS['unit_target_pairs'] += 1
        targets.append({'row': s, 'identity': identities[s], 'old_saved_BP4_action': old_actions[s],
                        'previous_fixed_target_action_metadata': labels[s], 'legal_actions': legal,
                        'current_saved_exact_coefficient_forms': list(map(str,base)), 'units': units})
    return {'schema': 'hepta.single-hidden-unit-necessary-relaxation-screen.v1',
            'targets': targets, 'Belief_global_L1_exact': str(B_l1),
            'T_definition': 'ideal real tanh(B_logit/2); unchanged actual BP4 output weights',
            'hidden_domain_relaxation': 'each examined state may choose an independent t in closed [-1,1]; shared86D-edit coupling and finite parameter budget ignored',
            'exclusion_scope': 'Ideal head on current saved H, with other47 stored values fixed. The original binary64 exp/tanh/head rounding implementation is not certified by these rational bounds.',
            'not_excluded_is_feasible': False, 'NDU_allowed_action_set_inferred': False,
            'all_legal_actions_retained_for_later_NDU_intersection': True,
            'unit_or_policy_or_parameter_selected': False, 'new_value_claim': False}

def main():
    global INPUT, OUT
    need(len(sys.argv) == 2, 'exact protocol SHA argument')
    INPUT = Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT']).resolve()
    OUT = Path.cwd()
    raw = (INPUT/'PROTOCOL_FROZEN.json').read_bytes()
    need(sha(raw) == sys.argv[1], 'protocol identity')
    P = json.loads(raw)
    need(P['scientific_key'] == 'wsp601614-singleunit-necessary-colab-20261220-v1', 'fixed scientific key')
    need(P['schema'] == 'hepta.singleunit-readonly-colab-diagnostic.v1', 'protocol schema')
    observed = {name: list(resource.getrlimit(kind)) for name,kind in
                [('CPU',resource.RLIMIT_CPU), ('AS',resource.RLIMIT_AS),
                 ('FSIZE',resource.RLIMIT_FSIZE), ('NOFILE',resource.RLIMIT_NOFILE)]}
    need(0 < observed['CPU'][0] <= 45 and 0 < observed['CPU'][1] <= 46, 'v14 child CPU limit installed')
    need(0 < observed['AS'][0] <= 1024**3 and 0 < observed['AS'][1] <= 1024**3, 'v14 child AS limit installed')
    need(0 < observed['FSIZE'][0] <= 4*1024**2 and 0 < observed['FSIZE'][1] <= 4*1024**2, 'v14 child FSIZE limit installed')
    need(0 < observed['NOFILE'][0] <= 64 and 0 < observed['NOFILE'][1] <= 64, 'v14 child NOFILE limit installed')
    need(len(os.sched_getaffinity(0)) == 1 and os.getpriority(os.PRIO_PROCESS,0) >= 15, 'v14 single affinity and nice')
    claim = {'scientific_key': P['scientific_key'], 'protocol_sha256': sha(raw),
             'automatic_retry': False, 'pid': os.getpid(), 'resource_limits_observed': observed,
             'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.getpriority(os.PRIO_PROCESS,0),
             'python': sys.version, 'machine': platform.machine(),
             'no_old_numpy_or_BLAS_profile_required': True,
             'resources_are_process_limits_not_cgroup_or_aggregate': True}
    save('WSP_READONLY_EXECUTION_CLAIM.json', claim)
    exit_code = 0
    try:
        for spec in P['sources'].values():
            read_pin(spec)
        read_pin(P['method'])
        data = {k: read_pin(v) for k,v in P['inputs'].items()}
        sys.path.insert(0,str(INPUT))
        X = doubles(data['X85'],2288*85)
        Hold = doubles(data['H_original'],2288*49)
        need(all(v == 1 for v in Hold[48::49]), 'original H49 bias ones')
        Hcur = doubles(data['H_current'],2288*48)
        Z = doubles(data['Z_current'],2288*48)
        Qold = doubles(data['Q_original'],2288*6)
        masks, labels = data['masks'], data['labels']
        need(len(masks) == 2288*6 and all(v in (0,1) for v in masks), 'all frozen masks')
        need(len(labels) == 2288 and all(v < 6 for v in labels), 'all fixed label metadata')
        identities = json.loads(data['row_identities'])['rows']
        need(len(identities) == 2288 and all(v['domain'] == ('design161' if i < 1387 else 'fresh128') for i,v in enumerate(identities)), 'same complete row order')
        previous = json.loads(data['current_H_result'])
        need(previous['status'] == 'FINITE_BASELINE_H_MISMATCH_DO_NOT_ADOPT_RUNTIME' and previous['counts']['hidden_rows_completed'] == 2288, 'retained finite readback identity')
        old_outputs = {v['path']:v for v in previous['outputs']}
        need(old_outputs['ACTUAL_H48.f64le']['sha256'] == sha(data['H_current']) and old_outputs['ACTUAL_PREACTIVATION48.f64le']['sha256'] == sha(data['Z_current']), 'same saved H/Z')
        old_actions = []
        for i in range(2288):
            legal = [a for a in range(6) if masks[i*6+a]]
            need(legal and labels[i] in legal, 'legal original metadata')
            old_actions.append(max(legal,key=lambda a:Qold[i*6+a]))
            COUNTS['saved_score_argmax_checks'] += 1
        changes = [i for i in range(2288) if old_actions[i] != labels[i]]
        need(changes == P['target_rows'] and len(changes) == 21, 'same predeclared21 target metadata')
        net = f32_tensors(data['BP4'])
        W = [net['network.w2'][c*48:(c+1)*48] for c in range(4)]
        B = net['network.b2']
        save('WSP_FEATURE_SCALES.json',feature_scales(X))
        save('WSP_HIDDEN_SATURATION.json',hidden_saturation(Hold,Hcur,Z))
        save('WSP_EXACT_X_ALIAS.json',aliases(data['X85'],masks,labels))
        save('WSP_SINGLE_UNIT_NECESSARY_SCREEN.json.gz',single_unit_screen(Hcur,W,B,masks,labels,old_actions,changes,identities))
        need(COUNTS['feature_columns'] == 85 and COUNTS['hidden_domain_column_summaries'] == 288, 'complete diagnostic summaries')
        need(COUNTS['exact_saved_hidden_coefficient_forms'] == 84 and COUNTS['rational_tanh_endpoint_evaluations'] == 2016 and COUNTS['unit_target_pairs'] == 1008, 'exact planned mathematical scope')
        need(COUNTS['pairwise_necessary_upper_bounds'] <= 30240, 'frozen comparison cap')
        for spec in list(P['inputs'].values())+list(P['sources'].values())+[P['method']]:
            read_pin(spec)
        answer = {'schema': 'hepta.singleunit-readonly-diagnostic-result.v1',
                  'status': 'COMPLETE_READONLY_DIAGNOSTICS_NO_CANDIDATE',
                  'target_rows': changes, 'counts': COUNTS,
                  'LP_H_replaced': False, 'runtime_adopted': False,
                  'candidate_or_policy_selected': False, 'NDU_quality_proved': False,
                  'actual_head_or_sigmoid_rounding_certified': False,
                  'input_pins_rechecked_after': True, 'outputs': OUTPUTS.copy()}
    except BaseException as exc:
        exit_code = 1
        answer = {'schema': 'hepta.singleunit-readonly-diagnostic-result.v1',
                  'status': 'READONLY_DIAGNOSTIC_FAILURE_NO_RETRY', 'counts': COUNTS,
                  'error': type(exc).__name__+': '+str(exc), 'traceback': traceback.format_exc(),
                  'outputs_completed_before_failure': OUTPUTS.copy()}
    answer.update({'protocol_sha256':sha(raw), 'CPU_seconds':time.process_time()-CPU,
                   'wall_seconds':time.monotonic()-START, 'output_bytes_before_result':WRITTEN,
                   'automatic_retry':False, 'exit_code':exit_code})
    save('WSP_READONLY_RESULT.json',answer,check_budget=False)
    print(json.dumps({'status':answer['status'],'result':'WSP_READONLY_RESULT.json',
                      'counts':COUNTS,'outputs':OUTPUTS,'exit_code':exit_code},sort_keys=True))
    return exit_code

if __name__ == '__main__':
    sys.exit(main())
