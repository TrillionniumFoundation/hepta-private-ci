"""One frozen Q147 candidate solve, followed by exact acceptance or a witness."""
from fractions import Fraction as F
import gzip
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import time
import traceback

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix, vstack

from exact import controls, corrected_contradiction, evaluate, floor_f64, optimal, terminal_winner, words


N = 147
DELTA = F(1, 2**20)


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def band(value):
    return {'lo': str(value[0]), 'hi': str(value[1]), 'display': [float(x) for x in value]}


def network(model):
    n = model['network']
    return [x for row in n['w1'] for x in row] + n['b1'] + [x for row in n['w2'] for x in row] + n['b2']


def sparse(rows):
    indices, cols, values = [], [], []
    for i, row in enumerate(rows):
        for j, x in row.items():
            if x:
                indices.append(i)
                cols.append(j)
                value = float(x)
                assert F.from_float(value) == x
                values.append(value)
    return csr_matrix((values, (indices, cols)), shape=(len(rows), 2 * N))


def main():
    root = Path(sys.argv[1]).resolve()
    raw_plan = (root / 'PLAN.json').read_bytes()
    assert digest(raw_plan) == sys.argv[2]
    plan = json.loads(raw_plan)
    for name, pin in plan['sources'].items():
        assert digest((root / name).read_bytes()) == pin
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    output = root / 'output'
    output.mkdir(mode=0o700)
    start = time.perf_counter()
    cpu_start = time.process_time()
    report = {'schema': 'hepta.fit53-fixed-belief-q147-compiler.v1', 'status': 'running',
              'plan_sha256': digest(raw_plan), 'candidate_solves': 0, 'witness_solves': 0,
              'gradient_updates': 0, 'native_calls': 0, 'production_adoption': False,
              'all_state_guard_relaxed': False, 'inputs_unchanged': False}
    original_inputs = {}
    try:
        passed_controls = controls()
        (output / 'CONTROL_RESULT.json').write_bytes(encoded({'passed': True, 'checks': passed_controls}))
        for name, pin in plan['inputs'].items():
            p = Path(pin['path'])
            before = p.stat()
            raw = p.read_bytes()
            after = p.stat()
            assert (before.st_ino, before.st_mtime_ns, before.st_size) == (after.st_ino, after.st_mtime_ns, after.st_size)
            assert len(raw) == pin['bytes'] and digest(raw) == pin['sha256'], name
            original_inputs[name] = raw
        old = json.loads(original_inputs['original_model'])
        base = json.loads(original_inputs['belief_candidate'])
        reader = json.loads(original_inputs['native_reader'])
        assert reader['original_sha256'] == digest(original_inputs['original_model'])
        assert reader['candidate_sha256'] == digest(original_inputs['belief_candidate'])
        head = [F.from_float(x) for a in range(3) for x in base['network']['w2'][a] + [base['network']['b2'][a]]]
        assert len(head) == N
        assert all(base['network']['w2'][a] == old['network']['w2'][a] and
                   base['network']['b2'][a] == old['network']['b2'][a] for a in range(3))
        row_coefficients, rhs_without_margin, descriptions, targets = [], [], [], []
        for wi, wid in enumerate(('0000', '0032')):
            rows = reader['worlds'][wi]['rows']
            audit = json.loads(original_inputs['audit_' + wid])
            assert len(rows) == len(audit['rows']) == (442 if wi == 0 else 350)
            chosen, envelope, policy = optimal(rows, True)
            _, unrestricted, _ = optimal(rows, False)
            fixed_policy = evaluate(rows, [row['candidate_action'] for row in rows])
            records = []
            for i, (row, retained) in enumerate(zip(rows, audit['rows'])):
                assert row['native_state_index'] == retained['native_state_index'] == i
                for name in ('state_key_hex', 'state_sha256', 'legal', 'baseline_scores_f64_le_hex', 'verifier_endpoint_f64_le_hex'):
                    assert row[name] == retained[name], (wid, i, name)
                assert digest(bytes.fromhex(row['state_key_hex'])) == row['state_sha256']
                h = words(retained['hidden_f64_le_hex'])
                assert len(h) == 49 and h[-1] == 1 and all(abs(x) <= 1 for x in h)
                scores = words(row['candidate_scores_f64_le_hex'])
                terminal = terminal_winner(row)
                target = chosen[i]
                continuation = [a for a in range(1, 4) if row['legal'][a]]
                exact_base = {a: sum(x*y for x,y in zip(h,head[49*(a-1):49*a])) for a in continuation}
                def append(positive, negative, rhs, competitor):
                    c = {}
                    for action, sign in ((positive, 1), (negative, -1)):
                        if action is not None:
                            for k, x in enumerate(h):
                                j = (action - 1) * 49 + k
                                c[j] = c.get(j, F(0)) + sign * x
                    row_coefficients.append(c)
                    rhs_without_margin.append(rhs)
                    descriptions.append({'world': wid, 'state': i, 'target': target, 'competitor': competitor})
                if target in continuation:
                    append(None, target, exact_base[target] - scores[terminal], terminal)
                    for competitor in continuation:
                        if competitor != target:
                            append(competitor, target, exact_base[target] - exact_base[competitor], competitor)
                else:
                    assert target == terminal
                    for competitor in continuation:
                        append(competitor, None, scores[terminal] - exact_base[competitor], competitor)
                records.append({'state': i, 'state_sha256': row['state_sha256'], 'target': target,
                                'fixed_terminal': terminal, 'old_b49_action': row['candidate_action'],
                                'restricted_optimal_envelope': band(envelope[i]),
                                'selected_policy_value': band(policy[i]),
                                'unrestricted_optimal_envelope': band(unrestricted[i]),
                                'b49_policy_value': band(fixed_policy[i])})
            targets.append({'world': wid, 'public_sha256': reader['worlds'][wi]['public_sha256'],
                            'states': records, 'root_restricted_optimal': band(envelope[0]),
                            'root_selected_policy': band(policy[0]),
                            'root_unrestricted_optimal': band(unrestricted[0]),
                            'root_b49_policy': band(fixed_policy[0]),
                            'selected_action_changes': sum(a != r['candidate_action'] for a,r in zip(chosen,rows)),
                            'maximum_selection_gap_upper': str(max(v[1]-p[0] for v,p in zip(envelope,policy)))})
        (output / 'TARGETS.json').write_bytes(encoded(targets))
        action_count = len(row_coefficients)
        final_rhs = [b - DELTA for b in rhs_without_margin]
        internal_rhs = [b - 2 * DELTA for b in rhs_without_margin]
        for j in range(N):
            row_coefficients += [{j:F(1), N+j:F(-1)}, {j:F(-1), N+j:F(-1)}]
            final_rhs += [F(0), F(0)]
            internal_rhs += [F(0), F(0)]
        row_coefficients.append({N+j:F(1) for j in range(N)})
        final_rhs.append(F(128))
        internal_rhs.append(F(128))
        matrix = sparse(row_coefficients)
        b_internal = np.array([floor_f64(b) for b in internal_rhs])
        cost = np.r_[np.zeros(N), np.ones(N)]
        bounds = [(-16.,16.)] * N + [(0.,16.)] * N
        constraint_archive = {'action_count': action_count, 'descriptions': descriptions,
                              'rows': [{str(j):str(x) for j,x in row.items()} for row in row_coefficients],
                              'final_rhs': [str(b) for b in final_rhs],
                              'internal_rhs': [str(b) for b in internal_rhs]}
        (output / 'CONSTRAINTS.json.gz').write_bytes(gzip.compress(encoded(constraint_archive), mtime=0))
        solve_start = time.perf_counter()
        proposal = linprog(cost, A_ub=matrix, b_ub=b_internal, bounds=bounds, method='highs',
                           options={'time_limit':60., 'primal_feasibility_tolerance':1e-9,
                                    'dual_feasibility_tolerance':1e-9})
        report.update({'candidate_solves':1, 'action_constraints':action_count,
                       'solve_seconds':time.perf_counter()-solve_start,
                       'solver_status':int(proposal.status), 'solver_message':str(proposal.message),
                       'solver_iterations':int(proposal.nit), 'world_roots':[
                           {k:v for k,v in t.items() if k!='states'} for t in targets]})
        if proposal.success:
            candidate = json.loads(original_inputs['belief_candidate'])
            for a in range(3):
                updated = [float(float(head[a*49+k]) + proposal.x[a*49+k]) for k in range(49)]
                candidate['network']['w2'][a] = updated[:48]
                candidate['network']['b2'][a] = updated[48]
            raw_candidate = encoded(candidate)
            (output / 'CANDIDATE_PROPOSAL.json').write_bytes(raw_candidate)
            candidate = json.loads(raw_candidate)
            new_head = [F.from_float(x) for a in range(3) for x in candidate['network']['w2'][a]+[candidate['network']['b2'][a]]]
            delta = [a-b for a,b in zip(new_head,head)]
            violations = []
            internal_violations = []
            for i in range(action_count):
                value = sum(x * delta[j] for j,x in row_coefficients[i].items())
                if value > final_rhs[i]:
                    violations.append({'constraint':i, 'excess':str(value-final_rhs[i])})
                if value > internal_rhs[i]:
                    internal_violations.append({'constraint':i, 'excess':str(value-internal_rhs[i])})
            infinity = max(abs(x) for x in delta)
            l1 = sum(abs(x) for x in delta)
            before = network(base)
            after = network(candidate)
            editable = set(range(4128,4272)) | {4320,4321,4322}
            changed = [i for i,(a,b) in enumerate(zip(before,after)) if struct.pack('<d',a)!=struct.pack('<d',b)]
            assert set(changed) <= editable and len(before)==len(after)==4324
            check = dict(candidate)
            check['network'] = base['network']
            assert check == base
            valid = not violations and infinity <= 16 and l1 <= 128
            report.update({'status':'accepted_affine_candidate' if valid else 'exact_candidate_rejected',
                           'exact_original_delta_feasible':valid,
                           'exact_internal_2delta_feasible':not internal_violations,
                           'exact_final_violations':violations, 'exact_internal_violations':internal_violations,
                           'delta_l1':str(l1), 'delta_l1_display':float(l1),
                           'delta_linf':str(infinity), 'delta_linf_display':float(infinity),
                           'changed_q_words':changed, 'protected_network_words':4324-len(editable),
                           'candidate_sha256':digest(raw_candidate), 'candidate_bytes':len(raw_candidate)})
            if valid:
                (output / 'CANDIDATE_APPROVED.json').write_bytes(raw_candidate)
        elif proposal.status == 2:
            # One witness proposal for the original margin, not another model solve.
            witness_rows = list(row_coefficients)
            witness_rhs = list(final_rhs)
            for j in range(2*N):
                witness_rows += [{j:F(1)}, {j:F(-1)}]
                witness_rhs += [F(16), F(16) if j<N else F(0)]
            am = sparse(witness_rows)
            eq = vstack([am.T, csr_matrix(np.ones((1,len(witness_rows))))]).tocsr()
            started_witness = time.perf_counter()
            witness = linprog(np.array([floor_f64(x) for x in witness_rhs]), A_eq=eq,
                              b_eq=np.r_[np.zeros(2*N),1.], bounds=(0.,None), method='highs',
                              options={'time_limit':60., 'primal_feasibility_tolerance':1e-9,
                                       'dual_feasibility_tolerance':1e-9})
            report.update({'witness_solves':1, 'witness_seconds':time.perf_counter()-started_witness,
                           'witness_solver_status':int(witness.status), 'witness_solver_message':str(witness.message)})
            certificate = {'status':'inconclusive'}
            if witness.success:
                y = [F.from_float(float(x)) for x in witness.x]
                contradiction, objective, correction, residual = corrected_contradiction(witness_rows,witness_rhs,y,N)
                certificate = {'status':'proven_infeasible' if contradiction>0 else 'inconclusive',
                               'contradiction':str(contradiction), 'contradiction_display':float(contradiction),
                               'uncorrected':str(objective), 'residual_correction':str(correction),
                               'sum_y':str(sum(y)), 'multipliers':[{'row':i,'y':str(x)} for i,x in enumerate(y) if x],
                               'residual':[str(x) for x in residual], 'original_margin':str(DELTA)}
            (output / 'FARKAS_WITNESS.json').write_bytes(encoded(certificate))
            report['status'] = certificate['status']
            report['farkas_contradiction_display'] = certificate.get('contradiction_display')
        else:
            report['status'] = 'solver_inconclusive'
        for name, raw in original_inputs.items():
            assert Path(plan['inputs'][name]['path']).read_bytes() == raw
        report['inputs_unchanged'] = True
    except BaseException as error:
        report.update({'status':'execution_failed', 'error':repr(error), 'traceback':traceback.format_exc()})
    finally:
        report['wall_seconds'] = time.perf_counter()-start
        report['cpu_seconds'] = time.process_time()-cpu_start
        report['python'] = sys.version
        report['numpy'] = np.__version__
        (output / 'RESULT.json').write_bytes(encoded(report))
        print(json.dumps({k:v for k,v in report.items() if k not in ('world_roots','exact_final_violations','exact_internal_violations','traceback')},sort_keys=True))
    if report['status'] == 'execution_failed':
        raise SystemExit(2)


if __name__ == '__main__':
    main()
