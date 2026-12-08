"""One NNLS multiplier proposal and exact residual-penalty certificate."""
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
import time
import traceback

N = 147
DELTA = F(1, 2**20)
M = F(16)


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, value):
    with path.open('xb') as stream:
        stream.write(encoded(value))


def snapshot(pin):
    path = Path(pin['path'])
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    attrs = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    assert tuple(getattr(before, k) for k in attrs) == tuple(getattr(after, k) for k in attrs)
    assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], pin['path']
    return raw


def words(hexadecimal):
    raw = bytes.fromhex(hexadecimal)
    assert len(raw) % 8 == 0
    result = struct.unpack('<' + 'd' * (len(raw) // 8), raw)
    assert all(math.isfinite(x) for x in result)
    return [F.from_float(x) for x in result]


def head(model):
    out = [F.from_float(x) for a in range(3)
           for x in model['network']['w2'][a] + [model['network']['b2'][a]]]
    assert len(out) == N
    return out


def network(model):
    n = model['network']
    return [x for row in n['w1'] for x in row] + n['b1'] + [x for row in n['w2'] for x in row] + n['b2']


def sparse_dot(row, vector):
    return sum((x * vector[j] for j, x in row.items()), F())


def lower_bound(rows, rhs, y):
    assert len(rows) == len(rhs) == len(y) and all(v >= 0 for v in y)
    s = [F() for _ in range(N)]
    for row, multiplier in zip(rows, y, strict=True):
        if multiplier:
            for j, value in row.items():
                s[j] += value * multiplier
    nominal = -sum((b * v for b, v in zip(rhs, y, strict=True)), F())
    penalty = M * sum((max(F(), abs(v) - 1) for v in s), F())
    return {'lower': nominal - penalty, 'nominal': nominal, 'penalty': penalty, 's': s}


def controls():
    a = [{0:F(-1)}]
    assert lower_bound(a, [F(-2)], [F(1)])['lower'] == 2
    wrong = lower_bound(a, [F(-2)], [F(2)])
    assert wrong['nominal'] == 4 and wrong['penalty'] == 16 and wrong['lower'] == -12
    assert lower_bound(a, [F(-2)], [F()])['lower'] == 0
    assert lower_bound([{0:F(-1), 1:F(-1)}], [F(-1)], [F(1)])['lower'] == 1
    try:
        lower_bound(a, [F(-2)], [F(-1)])
    except AssertionError:
        pass
    else:
        raise AssertionError('negative witness accepted')
    # Uncorrected nominal is not a valid bound for d=2; residual correction is.
    assert wrong['nominal'] > 2 >= wrong['lower']
    return {'passed': True, 'positive_checks': 7, 'negative_controls': 2}


def reconstruct(data):
    base = json.loads(data['belief_candidate'])
    old = json.loads(data['original_model'])
    candidate = json.loads(data['candidate'])
    h0, h1 = head(base), head(candidate)
    assert head(old) == h0
    d = [x-y for x, y in zip(h1, h0, strict=True)]
    before, after = network(base), network(candidate)
    assert len(before) == len(after) == 4324
    editable = set(range(4128, 4272)) | {4320, 4321, 4322}
    changed = [i for i, (a, b) in enumerate(zip(before, after, strict=True))
               if struct.pack('<d', a) != struct.pack('<d', b)]
    assert set(changed) <= editable
    assert {k:v for k,v in base.items() if k != 'network'} == {k:v for k,v in candidate.items() if k != 'network'}
    reader = json.loads(data['native_reader'])
    targets = json.loads(data['targets'])
    assert reader['original_sha256'] == sha(data['original_model'])
    assert reader['candidate_sha256'] == sha(data['belief_candidate'])
    archive = json.loads(gzip.decompress(data['constraints']))
    rows, final, internal, desc = [], [], [], []
    for wi, wid in enumerate(('0000', '0032')):
        native = reader['worlds'][wi]['rows']
        audit = json.loads(data['audit_' + wid])['rows']
        target_rows = targets[wi]['states']
        assert len(native) == len(audit) == len(target_rows) == (442 if wi == 0 else 350)
        assert targets[wi]['world'] == wid
        for i, (r, a, target_row) in enumerate(zip(native, audit, target_rows, strict=True)):
            assert r['native_state_index'] == a['native_state_index'] == target_row['state'] == i
            for field in ('state_key_hex', 'state_sha256', 'legal', 'baseline_scores_f64_le_hex', 'verifier_endpoint_f64_le_hex'):
                assert r[field] == a[field]
            assert r['state_sha256'] == target_row['state_sha256'] == sha(bytes.fromhex(r['state_key_hex']))
            h = words(a['hidden_f64_le_hex'])
            assert len(h) == 49 and h[-1] == 1 and all(abs(v) <= 1 for v in h)
            scores = words(r['candidate_scores_f64_le_hex'])
            terminals = [k for k in (0, 4, 5) if r['legal'][k]]
            terminal = max(terminals, key=lambda k: (scores[k], -k))
            assert target_row['fixed_terminal'] == terminal
            target = target_row['target']
            assert r['legal'][target]
            cont = [k for k in (1, 2, 3) if r['legal'][k]]
            values = {k: sum((x*y for x,y in zip(h,h0[(k-1)*49:k*49],strict=True)),F()) for k in cont}
            comparisons = ([terminal] + [k for k in cont if k != target]) if target in cont else cont
            if target not in cont:
                assert target == terminal
            for competitor in comparisons:
                coeff = {}
                for action, sign in ((competitor, 1), (target, -1)):
                    if action in cont:
                        for j, value in enumerate(h):
                            index = 49 * (action - 1) + j
                            coeff[index] = coeff.get(index, F()) + sign * value
                target_old = values[target] if target in cont else scores[terminal]
                competitor_old = values[competitor] if competitor in cont else scores[terminal]
                b0 = target_old - competitor_old
                rows.append(coeff)
                final.append(b0 - DELTA)
                internal.append(b0 - 2 * DELTA)
                desc.append({'world':wid,'state':i,'target':target,'competitor':competitor})
    assert len(rows) == archive['action_count'] == 651
    archived = [{int(j):F(x) for j,x in row.items()} for row in archive['rows']]
    assert archived[:651] == rows and archive['descriptions'] == desc
    assert [F(x) for x in archive['final_rhs'][:651]] == final
    assert [F(x) for x in archive['internal_rhs'][:651]] == internal
    # Bind the exact epigraph rows as well, even though the conjugate bound
    # eliminates them analytically.
    epigraph = []
    for j in range(N):
        epigraph += [{j:F(1),N+j:F(-1)}, {j:F(-1),N+j:F(-1)}]
    epigraph += [{N+j:F(1) for j in range(N)}]
    assert archived[651:] == epigraph
    assert [F(x) for x in archive['final_rhs'][651:]] == [F()] * 294 + [F(128)]
    assert archive['final_rhs'][651:] == archive['internal_rhs'][651:]
    return rows, final, internal, d, changed


def pack_bound(value):
    return {k: [str(x) for x in v] if isinstance(v, list) else str(v) for k,v in value.items()}


def main():
    root = Path(sys.argv[1]).resolve()
    plan_raw = (root/'PLAN.json').read_bytes()
    assert sha(plan_raw) == sys.argv[2]
    plan = json.loads(plan_raw)
    for name, pin in plan['sources'].items():
        assert sha((root/name).read_bytes()) == pin
    output = root/'output'
    output.mkdir()
    start, cpu = time.perf_counter(), time.process_time()
    result = {'schema':'hepta-q147-fixed-candidate-l1-certificate-v1', 'status':'running',
              'plan_sha256':sha(plan_raw), 'candidate_solves':0, 'witness_nnls_calls':0,
              'gradient_steps':0, 'model_forward_calls':0, 'native_calls':0,
              'production_admission':False, 'input_bytes_unchanged':False}
    write_new(output/'STARTED.json', {'plan_sha256':sha(plan_raw),'started_ns':time.time_ns()})
    data = {}
    try:
        write_new(output/'CONTROL_RESULT.json',controls())
        for name, pin in plan['inputs'].items():
            data[name] = snapshot(pin)
        rows, rhs, internal_rhs, d, changed = reconstruct(data)
        final_violations = []
        internal_violations = []
        residuals = []
        for i, (row, b, bi) in enumerate(zip(rows, rhs, internal_rhs, strict=True)):
            value = sparse_dot(row,d)
            if value > b:
                final_violations.append({'row':i,'excess':str(value-b)})
            if value > bi:
                internal_violations.append({'row':i,'excess':str(value-bi)})
            residuals.append(bi-value)
        U = sum(map(abs,d),F())
        linf = max(map(abs,d))
        assert not final_violations and linf <= M and U <= 128
        prior_result = json.loads(data['producer_result'])
        assert F(prior_result['delta_l1']) == U and F(prior_result['delta_linf']) == linf
        assert prior_result['changed_q_words'] == changed
        assert prior_result['exact_internal_violations'] == [
            {'constraint':v['row'],'excess':v['excess']} for v in internal_violations]
        support = [j for j,v in enumerate(d) if v]
        active = [i for i,r in enumerate(residuals) if abs(r) <= F(1,2**30)]
        assert len(support) == 46 and len(active) == 47
        import numpy as np
        import scipy
        from scipy.optimize import nnls
        matrix = np.asarray([[float(rows[i].get(j,F())) for i in active] for j in support])
        target = np.asarray([-1. if d[j] > 0 else 1. for j in support])
        t0 = time.perf_counter()
        result['witness_nnls_calls'] = 1
        yy, residual = nnls(matrix, target, maxiter=10000)
        nnls_seconds = time.perf_counter()-t0
        assert yy.shape == (len(active),) and np.all(np.isfinite(yy)) and np.all(yy >= 0)
        y = [F() for _ in rows]
        for i,v in zip(active,yy,strict=True):
            y[i] = F.from_float(float(v))
        raw_bound = lower_bound(rows,rhs,y)
        scales = sorted({F(),F(1)} | {1/abs(v) for v in raw_bound['s'] if v})
        trials = []
        for scale in scales:
            lower = scale*raw_bound['nominal']-M*sum((max(F(),scale*abs(v)-1) for v in raw_bound['s']),F())
            trials.append((lower,scale))
        best, scale = max(trials,key=lambda item:(item[0],-item[1]))
        scaled_y = [scale*v for v in y]
        witness = {'schema':'hepta-q147-l1-nonnegative-witness-v1','plan_sha256':sha(plan_raw),
                   'source':'one_new_nnls_not_recovered_highs_marginals', 'row_count':len(rows),
                   'active_row_indices':active,'support_indices':support,
                   'raw_y':[str(v) for v in y], 'selected_scale':str(scale),
                   'selected_y':[str(v) for v in scaled_y],
                   'scalar_trials':[{'scale':str(a),'lower':str(v)} for v,a in trials]}
        write_new(output/'WITNESS.json',witness)
        # Only reloaded serialized evidence is certified.
        reloaded = json.loads((output/'WITNESS.json').read_bytes())
        check = lower_bound(rows,rhs,[F(v) for v in reloaded['selected_y']])
        assert check['lower'] == best and F(reloaded['selected_scale']) == scale
        assert best <= U and best >= 0
        gap = U-best
        result.update({'status':'certified_fixed_affine_l1_bounds','dimensions':N,'action_rows':len(rows),
                       'reconstructed_rows_and_archive_identical':True,'protected_network_words':4177,
                       'changed_q_words':changed,'support_count':len(support),'active_row_count':len(active),
                       'nonzero_raw_multipliers':sum(bool(v) for v in y),
                       'nonzero_selected_multipliers':sum(bool(v) for v in scaled_y),
                       'exact_original_delta_feasible':True,'original_delta':str(DELTA),
                       'exact_internal_2delta_feasible':not internal_violations,
                       'exact_internal_violations':internal_violations,
                       'candidate_upper':str(U),'candidate_upper_display':float(U),
                       'candidate_linf':str(linf),'candidate_linf_display':float(linf),
                       'lower':str(best),'lower_display':float(best),
                       'gap_upper':str(gap),'gap_upper_display':float(gap),
                       'gap_over_candidate_upper':str(gap/U),'gap_over_candidate_upper_display':float(gap/U),
                       'diagnostic_gap_target':'1/1000','diagnostic_target_pass':gap <= F(1,1000),
                       'raw_bound':pack_bound(raw_bound),'selected_bound':pack_bound(check),
                       'selected_scale':str(scale),'scalar_trials_count':len(trials),
                       'nnls_residual_float_diagnostic':float(residual),'nnls_seconds':nnls_seconds,
                       'numpy':np.__version__,'scipy':scipy.__version__,
                       'witness_sha256':sha((output/'WITNESS.json').read_bytes()),
                       'source_baseline_is_derived_not_original_trained':True,
                       'joint_belief_q_optimality_claimed':False,'minimum_l0_claimed':False,
                       'unrestricted_native_policy_minimum_claimed':False})
    except BaseException as error:
        result.update(status='execution_failed',error=repr(error),traceback=traceback.format_exc())
    finally:
        for name, raw in data.items():
            assert snapshot(plan['inputs'][name]) == raw
        result['input_bytes_unchanged'] = bool(data) and len(data) == len(plan['inputs'])
        result['wall_seconds'] = time.perf_counter()-start
        result['cpu_seconds'] = time.process_time()-cpu
        result['python'] = sys.version
        write_new(output/'RESULT.json',result)
        print(json.dumps({k:v for k,v in result.items() if k not in ('raw_bound','selected_bound','exact_internal_violations','traceback','changed_q_words')},sort_keys=True))
    if result['status'] == 'execution_failed':
        raise SystemExit(2)


if __name__ == '__main__':
    main()
