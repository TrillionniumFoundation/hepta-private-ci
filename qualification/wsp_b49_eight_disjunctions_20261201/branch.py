"""Finite eight-disjunction calibration; numerical search and exact acceptance differ."""
import copy
from fractions import Fraction as F
import gzip
import hashlib
import heapq
from io import BytesIO
import json
import math
import os
from pathlib import Path
import sys
import time
import zipfile

import numpy as np
from scipy import sparse
from scipy.optimize import linprog

VARIABLES = (31089, 35986, 36228, 38768, 41824, 45719, 53275, 54116)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n'); stream.flush(); os.fsync(stream.fileno())


def exact_solve(matrix, rhs):
    rows = [[F(float(v)) for v in row]+[F(b)] for row, b in zip(matrix, rhs)]
    width = len(rows[0])-1
    for col in range(width):
        pivot = next((i for i in range(col, len(rows)) if rows[i][col]), None)
        if pivot is None:
            raise ArithmeticError('No independent exact dual reconstruction')
        rows[col], rows[pivot] = rows[pivot], rows[col]
        factor = rows[col][col]; rows[col] = [v/factor for v in rows[col]]
        for i in range(len(rows)):
            if i != col and rows[i][col]:
                factor = rows[i][col]
                rows[i] = [v-factor*w for v, w in zip(rows[i], rows[col])]
    assert all(any(row[:width]) or row[-1] == 0 for row in rows)
    return [rows[i][-1] for i in range(width)]


def exact_value(graph, actions):
    result = [None]*len(actions)
    for i in sorted(range(len(actions)), key=lambda j: (-graph['states'][j]['tick'], -j)):
        a = int(actions[i]); assert graph['masks'][i][a]
        result[i] = qvalue(graph, result, i, a)
    return result


def qvalue(graph, values, i, a):
    if a in (0, 4, 5):
        return F(graph['terminal'][i][a])
    return sum((F(p)*(values[j]-F(fee)) for p, j, fee in graph['edges'][i][a-1]), F(0))


def exact_dot(row, vector):
    return sum((F(float(x))*F(float(y)) for x, y in zip(row, vector)), F(0))


def run(root, safe_archive, graph_archive, frozen_input):
    cpu, wall = time.process_time(), time.monotonic()
    protocol = json.loads((Path(__file__).parent/'PROTOCOL.json').read_text())
    out = root/'result'; out.mkdir(mode=0o700, parents=True, exist_ok=False)

    def budget():
        if time.process_time()-cpu > 216 or time.monotonic()-wall > 1500:
            raise TimeoutError('Frozen total search budget exhausted')

    for path, key in ((safe_archive, 'parent_safe_archive_sha256'),
                      (graph_archive, 'parent_graph_archive_sha256'),
                      (frozen_input, 'frozen_input_archive_sha256')):
        assert sha(path.read_bytes()) == protocol[key]
    with zipfile.ZipFile(safe_archive) as z:
        raw_constraints = z.read('evidence/CONSTRAINTS.private.npz')
        prep = json.loads(z.read('evidence/PREPARATION.private.json'))
        provenance = json.loads(z.read('evidence/FARKAS_WITNESS_PROVENANCE.private.json'))
        assert tuple(sorted(r['global_state'] for r in provenance if r['safe_pattern'] == '101')) == VARIABLES
    assert prep['target']['global_state'] == 37424 and prep['target']['desired'] == 5
    assert not prep['threshold_inverse_deviations'] and not prep['KEEP_containment_expansions']
    with np.load(BytesIO(raw_constraints), allow_pickle=False) as a:
        H, old_lo, old_hi, base = (a[k].copy() for k in ('H', 'lower', 'upper', 'original_head'))
    assert H.shape == (59256, 49) and base.shape == (4, 49)
    assert np.isneginf(old_lo[list(VARIABLES)]).all() and np.all(old_hi[list(VARIABLES)] < 0)
    assert old_lo[37424] == 2.**-20 and math.isinf(old_hi[37424])
    source = root/'frozen_reference'; source.mkdir(mode=0o700, exist_ok=False)
    with zipfile.ZipFile(frozen_input) as z:
        keep_raw = z.read('candidates/KEEP.MODEL.json.gz')
        assert sha(keep_raw) == protocol['checkpoint_gzip_sha256']
        model = json.loads(gzip.decompress(keep_raw))
        for name in z.namelist():
            if name.startswith('original/') and name.endswith('.py'):
                assert '..' not in Path(name).parts
                path = source/name; path.parent.mkdir(parents=True, exist_ok=True)
                with path.open('xb') as stream:
                    stream.write(z.read(name)); stream.flush(); os.fsync(stream.fileno())
    assert np.column_stack((model['network']['w2'], model['network']['b2'])).tobytes() == base.tobytes()
    sys.path.insert(0, str(source/'original/authenticated_v1/044/outer/source/reference'))
    import value_graph as vg
    contexts = []
    with zipfile.ZipFile(graph_archive) as z:
        metadata = [json.loads(x) for x in z.read('repair/confirmation/OBSERVATIONS.jsonl').splitlines()]
        assert [m['ordinal'] for m in metadata] == list(range(128))
        offset = 0
        for meta in metadata:
            budget(); prefix = f'repair/confirmation/world_{meta["ordinal"]:03}/'
            raw = gzip.decompress(z.read(prefix+'graph.private.json.gz'))
            assert sha(raw) == meta['graph_sha256']; graph = json.loads(raw)
            with np.load(BytesIO(z.read(prefix+'arrays.private.npz')), allow_pickle=False) as a:
                h, scores, old = (a[k].copy() for k in ('hidden', 'KEEP_scores', 'KEEP_actions'))
            assert h.tobytes() == H[offset:offset+len(h)].tobytes()
            executed = vg.strict_scores(base, h)[0]
            assert executed.tobytes() == scores.tobytes(), 'Environment KEEP forward word mismatch'
            assert np.where(graph['masks'], executed, -np.inf).argmax(1).tobytes() == old.tobytes()
            contexts.append(meta); offset += len(h)
    assert offset == 59256
    save(out/'INPUT_READBACK.json', {'status': 'ALL_59256_KEEP_SCORE_WORDS_AND_ACTIONS_MATCH',
        'source_sha256': sha(Path(__file__).read_bytes()),
        'protocol_sha256': sha((Path(__file__).parent/'PROTOCOL.json').read_bytes()),
        'constraints_sha256': sha(raw_constraints), 'numpy': np.__version__,
        'python': sys.version, 'states': offset, 'worlds': 128, 'new_worlds': 0,
        'cloud512_accessed': False, 'branch_states': list(VARIABLES)})
    counter, lp_calls, certified, unresolved, candidates = 0, 0, [], [], []
    queue, observations = [], []
    accepted = None

    def bounds(assignment):
        lo, hi = old_lo.copy(), old_hi.copy()
        for i, value in zip(VARIABLES, assignment):
            lo[i], hi[i] = -math.inf, math.inf
            if value == 0: hi[i] = old_hi[i]
            elif value == 1: lo[i] = -old_hi[i]
        up, down = np.flatnonzero(np.isfinite(hi)), np.flatnonzero(np.isfinite(lo))
        A = sparse.vstack((sparse.csr_matrix(H[up]), sparse.csr_matrix(-H[down])), format='csr')
        return A, np.r_[hi[up], -lo[down]], up, down

    def certify(node, assignment, A, b, up, down):
        nonlocal lp_calls
        budget(); lp_calls += 1
        matrix = sparse.hstack((A, -sparse.csr_matrix(np.ones((len(b), 1)))), format='csr')
        phase = linprog(np.r_[np.zeros(49), 1.], A_ub=matrix, b_ub=b,
            bounds=[(None, None)]*49+[(0, None)], method='highs-ds',
            options={'primal_feasibility_tolerance': 1e-9, 'dual_feasibility_tolerance': 1e-9, 'time_limit': 120.})
        summary = {'node': node, 'assignment': list(assignment), 'phase_status': int(phase.status), 'exact_verified': False}
        if phase.success and phase.fun > 0:
            support = np.flatnonzero(-phase.ineqlin.marginals > 0)
            normals = A[support].toarray()
            try:
                weights = exact_solve(np.vstack((normals.T, np.ones(len(support)))), [0]*49+[1])
                assert all(w >= 0 for w in weights) and sum(weights, F(0)) == 1
                normal = [sum((w*F(float(row[j])) for w, row in zip(weights, normals)), F(0)) for j in range(49)]
                gap = sum((w*F(float(b[i])) for w, i in zip(weights, support)), F(0))
                assert all(x == 0 for x in normal) and gap < 0
                witnesses = [{'constraint_row': int(i), 'global_state': int(up[i] if i < len(up) else down[i-len(up)]),
                    'side': 'upper' if i < len(up) else 'lower', 'bound_hex': float(b[i]).hex(),
                    'lambda_exact': str(w)} for i, w in zip(support, weights)]
                certificate = {'schema': 'hepta-eight-disjunction-exact-Farkas-v1', 'node': node,
                    'assignment': list(assignment), 'constraint_archive_sha256': sha(raw_constraints),
                    'witnesses': witnesses, 'weighted_bound_exact': str(gap), 'zero_normal_coordinates': 49,
                    'scope': 'stored dyadic component relaxation; no global rounded-sigmoid claim'}
                path = out/f'node_{node:03}.FARKAS.private.json'; save(path, certificate)
                summary.update(exact_verified=True, certificate_sha256=sha(path.read_bytes()),
                    support=len(support), weighted_bound_display=float(gap), witness_global_states=[r['global_state'] for r in witnesses])
                certified.append(node)
            except (AssertionError, ArithmeticError) as error:
                summary['exact_failure'] = type(error).__name__
        save(out/f'node_{node:03}.PHASE_RESULT.json', summary)
        return summary['exact_verified']

    def evaluate(node, vector, assignment):
        budget(); head = base.copy(); head[3] = vector
        proposed = copy.deepcopy(model)
        proposed['network']['w2'][3] = head[3, :48].tolist(); proposed['network']['b2'][3] = float(head[3, 48])
        raw = gzip.compress((json.dumps(proposed, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode(), mtime=0)
        file = out/f'node_{node:03}.PROPOSED.MODEL.json.gz'
        with file.open('xb') as stream: stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        actual = json.loads(gzip.decompress(file.read_bytes()))
        reloaded = np.column_stack((actual['network']['w2'], actual['network']['b2']))
        reverted = copy.deepcopy(actual); reverted['network']['w2'][3] = model['network']['w2'][3]
        reverted['network']['b2'][3] = model['network']['b2'][3]
        assert json.dumps(reverted, sort_keys=True, separators=(',', ':')) == json.dumps(model, sort_keys=True, separators=(',', ':'))
        assert reloaded[:3].tobytes() == base[:3].tobytes()
        delta = sum(((F(float(x))-F(float(y)))**2 for x, y in zip(reloaded[3], base[3])), F(0))
        radius = sum((F(float(x))**2 for x in base[:3].flat), F(0))/4
        record = {'node': node, 'checkpoint_sha256': sha(raw), 'assignment': list(assignment),
            'exact_delta_squared': str(delta), 'exact_radius_squared': str(radius),
            'within_exact_L2_budget': 0 < delta <= radius, 'accepted': False}
        rows = []; all_ni = all_adv = True; target_met = False
        # A failed radius rejects this endpoint only, never the entire component.
        if 0 < delta <= radius:
            for meta in contexts:
                budget(); prefix = f'repair/confirmation/world_{meta["ordinal"]:03}/'
                with zipfile.ZipFile(graph_archive) as archive:
                    graph = json.loads(gzip.decompress(archive.read(prefix+'graph.private.json.gz')))
                    with np.load(BytesIO(archive.read(prefix+'arrays.private.npz')), allow_pickle=False) as arrays:
                        h, scores, old = (arrays[k].copy() for k in ('hidden', 'KEEP_scores', 'KEEP_actions'))
                baseline = exact_value(graph, old)
                new_scores = vg.strict_scores(reloaded, h)[0]
                assert new_scores[:, :4].tobytes() == scores[:, :4].tobytes()
                actions = np.where(graph['masks'], new_scores, -np.inf).argmax(1)
                values = exact_value(graph, actions)
                harmful = [i for i, a in enumerate(actions) if qvalue(graph, baseline, i, int(a)) < baseline[i]]
                worse = [i for i, (v, b) in enumerate(zip(values, baseline)) if v < b]
                all_adv &= not harmful; all_ni &= not worse
                if meta['ordinal'] == 80: target_met = int(actions[0]) == 5
                gain = values[graph['initial']]-baseline[graph['initial']]
                rows.append({'ordinal': meta['ordinal'], 'domain': meta['domain'], 'graph_sha256': meta['graph_sha256'],
                    'root_gain_exact': str(gain), 'root_gain': float(gain), 'changed_actions': int(np.sum(actions != old)),
                    'negative_KEEP_advantage_states': len(harmful), 'worse_value_states': len(worse)})
            record.update(all_state_exact_KEEP_advantage_nonnegative=all_adv, all_state_exact_value_noninferiority=all_ni,
                target_action_met=target_met, accepted=bool(all_adv and all_ni and target_met and any(F(r['root_gain_exact']) > 0 for r in rows)))
        save(out/f'node_{node:03}.CANDIDATE_RESULT.json', record)
        save(out/f'node_{node:03}.OBSERVATIONS.private.json', rows)
        candidates.append(record)
        return record

    def propose(assignment):
        nonlocal counter, lp_calls
        budget()
        if counter >= 510: raise TimeoutError('Frozen combined node-attempt budget exhausted')
        node = counter; counter += 1
        A, b, up, down = bounds(assignment)
        zeros = sparse.csr_matrix((A.shape[0], 49)); eye = sparse.eye(49, format='csr')
        matrix = sparse.vstack((sparse.hstack((A, zeros)), sparse.hstack((eye, -eye)), sparse.hstack((-eye, -eye))), format='csr')
        rhs = np.r_[b, base[3], -base[3]]; lp_calls += 1
        solution = linprog(np.r_[np.zeros(49), np.ones(49)], A_ub=matrix, b_ub=rhs,
            bounds=[(None, None)]*49+[(0, None)]*49, method='highs-ds',
            options={'primal_feasibility_tolerance': 1e-9, 'dual_feasibility_tolerance': 1e-9, 'time_limit': 120.})
        record = {'node': node, 'assignment': list(assignment), 'LP_status': int(solution.status),
            'LP_message': str(solution.message), 'iterations': int(solution.nit), 'objective_used_for_order_only': True}
        if solution.success:
            record['numerical_L1_objective'] = float(solution.fun)
            heapq.heappush(queue, (float(solution.fun), node, assignment, solution.x[:49].copy()))
        elif solution.status == 2:
            record['exact_infeasible'] = certify(node, assignment, A, b, up, down)
            if not record['exact_infeasible']: unresolved.append(node)
        else: unresolved.append(node)
        observations.append(record); save(out/f'node_{node:03}.LP_RESULT.json', record)
        print(json.dumps(record), flush=True)

    reason = 'SEARCH_QUEUE_EXHAUSTED'
    try:
        propose((None,)*8)
        while queue:
            budget(); _, node, assignment, vector = heapq.heappop(queue)
            unassigned = [j for j in range(8) if assignment[j] is None]
            violating = [j for j in unassigned if F(old_hi[VARIABLES[j]]) < exact_dot(H[VARIABLES[j]], vector) < -F(old_hi[VARIABLES[j]])]
            if not violating:
                candidate = evaluate(node, vector, assignment)
                if candidate['accepted']:
                    accepted = candidate; reason = 'ACCEPTED_FINITE_DOMAIN_B49_ENDPOINT'; break
            if not unassigned:
                unresolved.append(node); continue
            j = violating[0] if violating else unassigned[0]
            for value in (0, 1):
                child = list(assignment); child[j] = value; propose(tuple(child))
        if not queue and accepted is None and not unresolved:
            reason = 'EIGHT_DISJUNCTION_FAMILY_EXACTLY_EXCLUDED'
    except TimeoutError:
        reason = 'FROZEN_RESOURCE_LIMIT_UNRESOLVED'
    result = {'schema': 'hepta-eight-disjunction-calibration-result-v1', 'status': reason,
        'worlds': 128, 'states': 59256, 'new_worlds': 0, 'cloud512_accessed': False,
        'nodes': counter, 'LP_calls': lp_calls, 'prior_cancelled_node_attempts_reserved': 1,
        'prior_cancelled_LP_calls_reserved': 2, 'prior_solver_started': 'UNKNOWN', 'prior_CPU_seconds_reserved': 24,
        'exactly_infeasible_nodes': certified,
        'unresolved_nodes': unresolved, 'queued_nodes': [v[1] for v in queue], 'candidates': candidates,
        'accepted_checkpoint': accepted, 'all_family_exactly_excluded': reason == 'EIGHT_DISJUNCTION_FAMILY_EXACTLY_EXCLUDED',
        'cpu_seconds': time.process_time()-cpu, 'wall_seconds': time.monotonic()-wall,
        'model_gradient_steps': 0, 'population_or_market_claim': False}
    save(out/'RESULT.json', result); print(json.dumps(result), flush=True)


if __name__ == '__main__':
    os.umask(0o077)
    run(*(Path(v) for v in sys.argv[1:]))
