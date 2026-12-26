"""Compile one frozen deterministic continuation into the original risk159 head.

The root random coin is external. HiGHS proposes real affine edits; the original
single-state F64 actor, exact inequalities, Q96 admission and exact original L2
ball all independently gate the saved parameter words. No model backpropagation.
"""
import os
for _variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_variable] = '1'

import argparse
import ast
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import time
import traceback
import zipfile

COUNTS = Counter()
ZERO = F(0)


def require(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path, identity):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'regular input: ' + str(path))
    raw = path.read_bytes()
    require(pin(raw) == identity, 'input identity: ' + str(path))
    return raw


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def save(root, name, value, binary=False):
    raw = value if binary else encoded(value)
    require(len(raw) <= 8 * 1024**2, 'per-artifact limit')
    require(COUNTS['saved_artifact_bytes']+len(raw) <= 64 * 1024**2, 'total-artifact limit')
    path = root / name
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(0o600)
    COUNTS['saved_artifact_bytes'] += len(raw)
    return {'file': name, **pin(raw)}


def load_module(path, name):
    specification = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def fixed_definitions(raw, names, namespace, filename):
    tree = ast.parse(raw.decode(), filename=filename)
    nodes = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names]
    require(len(nodes) == len(names) and {node.name for node in nodes} == set(names), 'original definition closure')
    require(all(not node.decorator_list for node in nodes), 'no definition decorators')
    exec(compile(ast.Module(body=nodes, type_ignores=[]), filename, 'exec'), namespace)
    return namespace


def original_actor(np, files, model):
    legacy = fixed_definitions(files['legacy_task.py'], ('public_features',), {'np': np}, 'legacy_task.py')['public_features']
    public = fixed_definitions(files['joint_task.py'], ('public_features',),
        {'np': np, 'legacy_public_features': legacy}, 'joint_task.py')['public_features']
    tree = ast.parse(files['joint_deploy.py'].decode())
    nodes = [node for node in tree.body if getattr(node, 'name', None) in ('prior_mass', 'NumpyPolicy') or isinstance(node, ast.Assign)]
    actor_class = next(node for node in nodes if isinstance(node, ast.ClassDef))
    predict = next(node for node in actor_class.body if isinstance(node, ast.FunctionDef) and node.name == 'predict')
    require(sum(isinstance(node, ast.MatMult) for node in ast.walk(predict)) == 2, 'unchanged original predictor MatMult')
    namespace = {'np': np, 'public_features': public}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), 'joint_deploy.py', 'exec'), namespace)
    COUNTS['original_actor_AST_loads'] += 1
    return namespace['NumpyPolicy'](model)


def fresh_feature(np, actor, world, state):
    prediction = actor.predict(world['public'], world['states'][state])
    COUNTS['new_original_Actor_predict_calls'] += 1
    mass, bank, public = actor.represent(world['public'], world['states'][state])
    COUNTS['new_feature_represent_calls'] += 1
    network = actor.network
    hidden = np.tanh(network['w1'] @ np.r_[public, mass, bank] + network['b1'])
    output = network['w2'] @ hidden + network['b2']
    COUNTS['new_explicit_hidden_and_readout_calls'] += 1
    parent = np.asarray(prediction['q'][1:4], dtype='<f8')
    require(output[:3].tobytes() == parent.tobytes(), 'original Actor vs extracted readout identity')
    require(float(output[3]) == prediction['logit'], 'original logit identity')
    return np.r_[hidden, 1.0].astype('<f8'), parent


def occupancy(nodes, target):
    mass = [ZERO for _ in nodes]
    mass[0] = F(1)
    for index, node in enumerate(nodes):
        if not mass[index]:
            continue
        action = 1 if index == 0 else target[index]
        require(action in node['legal'], 'legal frozen target action')
        for probability, child in node['edges'].get(action, ()):
            mass[child] += mass[index] * probability
            COUNTS['support_edge_products'] += 1
    require(all(0 <= value <= 1 for value in mass), 'DAG occupancy bounds')
    COUNTS['conditioned_support_traversals'] += 1
    return mass


def row_feature(np, risk, hidden, node, eta):
    scale, shift, _ = risk.terms(node['fee'], eta)
    return np.r_[hidden, float(node['fee']), float(F(6-node['tick'], 6)), float(shift), float(scale)].astype('<f8')


def fixed_scores(np, parent, phi, posterior):
    belief, shift = float(2 * posterior - 1), float(phi[51])
    return np.asarray([0.0, *parent, -belief-shift, belief-shift], dtype='<f8')


def exact_row(phi, scores, desired, other):
    coefficient = [ZERO] * 159
    for action, sign in ((desired, 1), (other, -1)):
        if action in (1, 2, 3):
            for column, word in enumerate(phi):
                coefficient[(action-1)*53+column] += sign*F(float(word))
    gap = F(float(scores[other])) - F(float(scores[desired]))
    return coefficient, gap


def candidate_check(np, policy, codec, parameters, rows, radius):
    raw = parameters.astype('<f8').tobytes()
    numbers = [F(float(word)) for word in parameters.ravel()]
    norm2 = sum((value*value for value in numbers), ZERO)
    l1 = sum(map(abs, numbers), ZERO)
    report = {'parameters': pin(raw), 'squared_L2': str(norm2), 'L1': str(l1),
        'L2_display': math.sqrt(float(norm2)), 'within_original_L2_ball': norm2 <= radius*radius,
        'nonzero_coordinates': int(np.count_nonzero(parameters)),
        'changed_F64_words_from_positive_zero': sum(word != bytes(8) for word in (raw[i:i+8] for i in range(0, len(raw), 8))),
        'F64_action_mismatches': [], 'exact_action_mismatches': [], 'exact_inequality_violations': [],
        'codec_failures': [], 'all_F64_scores_finite': True, 'ties_differ_between_arithmetic': 0}
    scores_evidence, strict_margins, weak_margins = [], [], []
    for row in rows:
        action, f64_scores = policy.action(np, row['base'][1:4], 0.0, row['phi'], row['posterior'], row['mask'], 'direct159', parameters)
        COUNTS['new_original_risk159_action_calls'] += 1
        report['all_F64_scores_finite'] &= bool(np.isfinite(f64_scores).all())
        exact_scores = [F(float(word)) for word in row['base']]
        for selected in (1, 2, 3):
            exact_scores[selected] += sum((numbers[(selected-1)*53+k]*F(float(value)) for k, value in enumerate(row['phi'])), ZERO)
        legal = [index for index, permitted in enumerate(row['mask']) if permitted]
        exact_action = max(legal, key=lambda index: (exact_scores[index], -index))
        exact_ties = sum(1 << index for index in legal if exact_scores[index] == exact_scores[exact_action])
        f64_ties = sum(1 << index for index in legal if f64_scores[index] == f64_scores[action])
        report['ties_differ_between_arithmetic'] += exact_ties != f64_ties
        if action != row['target']:
            report['F64_action_mismatches'].append({'node': row['node'], 'actual': action, 'target': row['target']})
        if exact_action != row['target']:
            report['exact_action_mismatches'].append({'node': row['node'], 'actual': exact_action, 'target': row['target']})
        for other in legal:
            if other == row['target']:
                continue
            margin = exact_scores[row['target']] - exact_scores[other]
            strict = other < row['target']
            (strict_margins if strict else weak_margins).append(margin)
            if margin < 0 or (strict and margin == 0):
                report['exact_inequality_violations'].append({'node': row['node'], 'other': other, 'strict': strict, 'margin': str(margin)})
        try:
            codec.pack(raw, row['phi'].tobytes(), row['base'].tobytes(), row['tick'], sum(1 << index for index in legal))
            COUNTS['candidate_Q96_row_admissions'] += 1
        except codec.TransportRefused as error:
            report['codec_failures'].append({'node': row['node'], 'code': error.code, 'word': error.index})
        scores_evidence.append({'node': row['node'], 'F64_action': action, 'F64_scores_hex': f64_scores.tobytes().hex(),
            'F64_ties': f64_ties, 'exact_action': exact_action, 'exact_scores': list(map(str, exact_scores)), 'exact_ties': exact_ties})
    report['minimum_strict_margin'] = str(min(strict_margins)) if strict_margins else None
    report['minimum_weak_margin'] = str(min(weak_margins)) if weak_margins else None
    report['accepted'] = (report['within_original_L2_ball'] and report['all_F64_scores_finite'] and
        not any(report[key] for key in ('F64_action_mismatches', 'exact_action_mismatches', 'exact_inequality_violations', 'codec_failures')))
    return report, scores_evidence, raw


def main(options):
    cpu_start, wall_start = time.process_time(), time.monotonic()
    sys.set_int_max_str_digits(100000)
    protocol_raw = Path(options.protocol).read_bytes()
    protocol = json.loads(protocol_raw)
    root = Path(options.output)
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    result = {'schema': 'hepta.frozen-lp-continuation159-realization.v1', 'completed': False,
        'protocol': pin(protocol_raw), 'source': pin(Path(__file__).read_bytes()), 'status': 'started',
        'production_adoption': False, 'random_root_is_existing159_parameter': False,
        'native_execution_performed': False, 'new_worlds': 0, 'model_backward_calls': 0, 'original_model_updates': 0,
        'full_parameter_class_global_NDU_optimality_claim': False, 'population_quality_claim': False,
        'joint_K_parameters_atomic_adoption_qualified': False}
    save(root, 'PROTOCOL.json', protocol)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (protocol['limits']['CPU_soft'], protocol['limits']['CPU_hard']))
    resource.setrlimit(resource.RLIMIT_AS, (protocol['limits']['AS_bytes'],) * 2)
    signal.signal(signal.SIGALRM, lambda _signal, _frame: (_ for _ in ()).throw(TimeoutError('wall limit')))
    signal.alarm(protocol['limits']['wall_seconds'])
    try:
        import numpy as np
        import scipy
        from scipy.optimize import linprog
        from scipy import sparse
        result['environment'] = {'Python': platform.python_version(), 'NumPy': np.__version__, 'SciPy': scipy.__version__,
            'machine': platform.machine(), 'platform': platform.platform(), 'BLAS_threads': 1, 'solver': 'highs-ds'}
        try:
            from scipy.optimize._highspy._core import HIGHS_VERSION_MAJOR, HIGHS_VERSION_MINOR, HIGHS_VERSION_PATCH
            result['environment']['HiGHS'] = '.'.join(map(str, (HIGHS_VERSION_MAJOR, HIGHS_VERSION_MINOR, HIGHS_VERSION_PATCH)))
        except ImportError:
            result['environment']['HiGHS'] = 'bundled version unavailable through stable constants'
        graph_raw = read(options.graph_source, protocol['graph_source'])
        graph = load_module(options.graph_source, 'frozen_continuation_graph')
        graph_files, graph_identity = graph.archive_read(options.graph_input, protocol['graph_input'])
        nodes = graph.primary_nodes(graph_files)
        secondary, _ = graph.secondary_nodes(graph_files, nodes)
        world = json.loads(gzip.decompress(graph_files['world.json.gz']))
        original_policy = json.loads(read(options.target_policy, protocol['target_policy']))
        require(len(original_policy['rows']) == len(nodes), 'complete policy')
        require([action for action, _ in original_policy['rows'][0]] == [1, 4], 'fixed root actions')
        root_p = F(original_policy['rows'][0][0][1])
        require((root_p.numerator * 2**32) // root_p.denominator == protocol['native_K32'], 'fixed independent K')
        target = [None]
        for row in original_policy['rows'][1:]:
            require(len(row) == 1 and F(row[0][1]) == 1, 'all continuation rows deterministic')
            target.append(row[0][0])
        primary_mass, secondary_mass = occupancy(nodes, target), occupancy(secondary, target)
        support = [index for index in range(1, len(nodes)) if primary_mass[index] > 0 or secondary_mass[index] > 0]
        require(support, 'nonempty conditional continuation')
        support_rows = [{'node': index, 'state': nodes[index]['state'], 'fee': str(nodes[index]['fee']),
            'tick': nodes[index]['tick'], 'target': target[index], 'primary_occupancy': str(primary_mass[index]),
            'secondary_occupancy': str(secondary_mass[index])} for index in support]
        result['target_rows'] = save(root, 'TARGET_ROWS.private.json', support_rows)
        result['support'] = {'union_rows': len(support), 'primary_rows': sum(value > 0 for value in primary_mass[1:]),
            'secondary_rows': sum(value > 0 for value in secondary_mass[1:]),
            'root_excluded': True, 'unconstrained_off_path_rows': len(nodes)-1-len(support),
            'target_action_counts': dict(Counter(target[index] for index in support)),
            'no_probability_cutoff': True, 'both_laws_previously_exposed': True}
        reference = Path(options.reference)
        reference_files = {name: read(reference/name, identity) for name, identity in protocol['reference_files'].items()}
        scientific = json.loads(reference_files['PROTOCOL.json'])
        require(F(scientific['risk']['eta']) == F(protocol['eta']) and F(scientific['fit']['radius']) == F(protocol['radius']), 'original control profile')
        risk = load_module(reference/'risk_graph.py', 'continuation_risk')
        policy = load_module(reference/'policy.py', 'continuation_policy')
        codec = load_module(reference/'codec.py', 'continuation_codec')
        eta, radius = F(protocol['eta']), F(protocol['radius'])
        cache_raw = read(options.cached_inputs, protocol['cached_inputs'])
        with zipfile.ZipFile(io.BytesIO(cache_raw)) as archive:
            require(set(archive.namelist()) == {'ARRAYS.npz', 'META.json'}, 'cached input members')
            cache_meta = json.loads(archive.read('META.json'))
            arrays_raw = archive.read('ARRAYS.npz')
        require(pin(arrays_raw) == cache_meta['arrays'], 'cached arrays pin')
        require(cache_meta['sources'][0]['world'] == dict(file='worlds/development_000.json.gz', **pin(graph_files['world.json.gz'])), 'same first development world')
        require(pin(encoded(cache_meta['risk_protocol']))['sha256'] == pin(encoded(scientific))['sha256'], 'same scientific risk contract')
        with np.load(io.BytesIO(arrays_raw), allow_pickle=False) as cache:
            cache_phi, cache_base = cache['phi'].copy(), cache['base'].copy()
            cache_masks = cache['masks'].copy()
        cache_index = {}
        for index, (world_number, augmented, state) in enumerate(cache_meta['origins']):
            if world_number == 0:
                require(augmented not in cache_index and nodes[augmented]['state'] == state, 'unique cached state identity')
                cache_index[augmented] = index
        missing = [index for index in support if index not in cache_index]
        result['feature_origin'] = {'cached_first_world_rows': len(cache_index), 'target_rows_cached': len(support)-len(missing),
            'target_rows_requiring_original_forward': len(missing), 'new_hidden_feature_definition': False,
            'cached_inputs': pin(cache_raw), 'new_model_weights': False}
        fresh = {}
        if missing:
            model_raw = read(reference/'e6.json.gz', protocol['model'])
            actor = original_actor(np, reference_files, json.loads(gzip.decompress(model_raw)))
            needed = sorted({nodes[index]['state'] for index in set(missing) | set(cache_index)})
            for state in needed:
                fresh[state] = fresh_feature(np, actor, world, state)
            for index, location in cache_index.items():
                hidden, parent = fresh[nodes[index]['state']]
                require(hidden.tobytes() == cache_phi[location, :49].astype('<f8').tobytes(), 'original hidden cache word mismatch')
                require(parent.tobytes() == cache_base[location, 1:4].astype('<f8').tobytes(), 'original parent cache word mismatch')
                COUNTS['fresh_vs_cached_first_world_rows'] += 1
        rows, fixed_conflicts = [], []
        for index in support:
            node, state = nodes[index], nodes[index]['state']
            posterior = F(float(world['raw_laws']['learned']['posterior'][state]))
            mask = world['masks'][state]
            require({action for action, legal in enumerate(mask) if legal} == set(node['legal']), 'source legal mask')
            if index in cache_index:
                location = cache_index[index]
                phi = cache_phi[location].astype('<f8').copy()
                base = cache_base[location].astype('<f8').copy()
                require(F(cache_meta['posterior'][location]) == posterior, 'cached analytic posterior')
                require(cache_masks[location].tolist() == mask, 'cached masks')
            else:
                hidden, parent = fresh[state]
                phi = row_feature(np, risk, hidden, node, eta)
                base = fixed_scores(np, parent, phi, posterior)
            require(phi.shape == (53,) and base.shape == (6,) and np.isfinite(phi).all() and np.isfinite(base).all(), 'complete feature row')
            require(phi[48] == 1 and np.max(np.abs(phi[:48])) <= 1, 'frozen hidden plus bias')
            expected_phi = row_feature(np, risk, phi[:49], node, eta)
            require(phi.tobytes() == expected_phi.tobytes(), 'original four risk features')
            require(base.tobytes() == fixed_scores(np, base[1:4], phi, posterior).tobytes(), 'fixed analytic terminal decoder')
            codec.pack(bytes(1272), phi.tobytes(), base.tobytes(), node['tick'], sum(1 << action for action in node['legal']))
            COUNTS['fixed_input_Q96_admissions'] += 1
            row = {'node': index, 'state': state, 'tick': node['tick'], 'target': target[index], 'posterior': posterior,
                'phi': phi, 'base': base, 'mask': mask}
            rows.append(row)
            for other in node['legal']:
                if other == target[index] or target[index] in (1,2,3) or other in (1,2,3):
                    continue
                margin = F(float(base[target[index]]))-F(float(base[other]))
                if margin < 0 or (other < target[index] and margin == 0):
                    fixed_conflicts.append({'node': index, 'state': state, 'target': target[index], 'other': other,
                        'target_score': str(F(float(base[target[index]]))), 'other_score': str(F(float(base[other]))),
                        'margin': str(margin), 'strict_required': other < target[index],
                        'mask': mask, 'phi_hex': phi.tobytes().hex(), 'parent_scores_hex': base.tobytes().hex()})
        buffer = io.BytesIO()
        np.savez_compressed(buffer, phi=np.stack([row['phi'] for row in rows]), base=np.stack([row['base'] for row in rows]),
            masks=np.asarray([row['mask'] for row in rows]), target=np.asarray([row['target'] for row in rows], dtype='u1'))
        result['fixed_rows'] = save(root, 'FIXED_ROWS.private.npz', buffer.getvalue(), binary=True)
        result['fixed_decoder_conflicts'] = fixed_conflicts
        result['fixed_decoder_conflict_is_exact_F64_unreachable_witness'] = bool(fixed_conflicts)
        if fixed_conflicts:
            result.update(completed=True, status='fixed_decoder_unreachable', all_saved_target_actions_representable=False)
            return
        aliases, alias_conflicts = {}, []
        for row in rows:
            signature = row['phi'].tobytes()+row['base'].tobytes()+bytes(row['mask'])
            previous = aliases.setdefault(signature, row)
            if previous['target'] != row['target']:
                alias_conflicts.append({'first_node':previous['node'],'second_node':row['node'],
                    'first_target':previous['target'],'second_target':row['target'],
                    'common_input_sha256':hashlib.sha256(signature).hexdigest()})
        result['identical_input_conflicts'] = alias_conflicts
        if alias_conflicts:
            result.update(completed=True,status='identical_input_unreachable',all_saved_target_actions_representable=False)
            return
        coefficients, gaps, comparison_rows = [], [], []
        for row in rows:
            for other, legal in enumerate(row['mask']):
                if not legal or other == row['target']:
                    continue
                coefficient, gap = exact_row(row['phi'], row['base'], row['target'], other)
                if not any(coefficient):
                    continue
                coefficients.append(coefficient)
                gaps.append(gap)
                comparison_rows.append({'node': row['node'], 'target': row['target'], 'other': other, 'strict': other < row['target']})
        result['comparisons'] = {'adjustable': len(coefficients), 'strict': sum(row['strict'] for row in comparison_rows),
            'weak': sum(not row['strict'] for row in comparison_rows), 'fixed_comparisons_checked': sum(sum(row['mask'])-1 for row in rows)-len(coefficients)}
        identities = save(root, 'COMPARISONS.private.json', [dict(row, gap=str(gap)) for row,gap in zip(comparison_rows,gaps)])
        result['comparison_identity'] = identities
        matrix = np.asarray([[float(value) for value in row] for row in coefficients], dtype='<f8').reshape(-1,159)
        upper = sparse.vstack((sparse.hstack((-sparse.csr_matrix(matrix), sparse.csr_matrix((len(matrix),159)))),
            sparse.hstack((sparse.eye(159),-sparse.eye(159))), sparse.hstack((-sparse.eye(159),-sparse.eye(159))))).tocsr()
        objective = np.r_[np.zeros(159), np.ones(159)]
        bounds = [(-float(radius),float(radius))]*159+[(0,None)]*159
        reports, valid = [], []
        for arm, reserve in enumerate(map(F, protocol['LP_reserves'])):
            rhs = np.r_[-np.asarray([float(gap+reserve) for gap in gaps]), np.zeros(318)]
            started = time.process_time()
            solution = linprog(objective, A_ub=upper, b_ub=rhs, bounds=bounds, method='highs-ds',
                options={'primal_feasibility_tolerance':1e-10,'dual_feasibility_tolerance':1e-10,'time_limit':15.0})
            COUNTS['LP_calls'] += 1
            report = {'arm':arm,'reserve':str(reserve),'status':int(solution.status),'message':solution.message,
                'CPU_seconds':time.process_time()-started,'success':bool(solution.success),
                'minimum_L1_claim':'numerical proposal only; no exact solver optimality claim',
                'infeasibility_proof':False,'candidates':[]}
            if solution.success:
                direct = np.asarray(solution.x[:159],dtype='<f8').reshape(3,53)
                quantized = np.asarray([float(F(round(F(float(word))*2**48),2**48)) for word in direct.ravel()],dtype='<f8').reshape(3,53)
                for representation, parameters in (('F64',direct),('Q48',quantized)):
                    checked, scores, raw = candidate_check(np,policy,codec,parameters,rows,radius)
                    name = 'PARAMETERS_'+str(arm)+'_'+representation+'.f64le'
                    checked['artifact'] = save(root,name,raw,binary=True)
                    checked['scores'] = save(root,'SCORES_'+str(arm)+'_'+representation+'.private.json',scores)
                    checked['representation'] = representation
                    report['candidates'].append(checked)
                    if checked['accepted']:
                        valid.append((F(checked['squared_L2']),F(checked['L1']),arm,representation,name,checked))
            reports.append(report)
        result['proposals'] = save(root,'PROPOSALS.json',reports)
        result['accepted_candidates'] = len(valid)
        result['all_saved_target_actions_representable'] = bool(valid)
        if valid:
            winner = min(valid)
            result['selected'] = {'arm':winner[2],'representation':winner[3],'file':winner[4],
                'parameters':winner[5]['parameters'],'squared_L2':str(winner[0]),'L1':str(winner[1]),
                'L2_display':winner[5]['L2_display'],'nonzero_coordinates':winner[5]['nonzero_coordinates'],
                'minimum_strict_margin':winner[5]['minimum_strict_margin'],'minimum_weak_margin':winner[5]['minimum_weak_margin']}
            result['selected_probability_gate'] = {'threshold':protocol['native_K32'],'draw_space':'uniform u32 supplied externally','comparison':'draw < threshold'}
            result['quality_certificate_reuse'] = {'exact_two_law_action_induction':True,
                'conditional_C_actions_unchanged_on_all_positive_support':True,'source_coin_result':protocol['coin_result'],
                'root_CVaR_margin_covers_new_physical_cost':False,'new_pmfs_computed':0,
                'requirements':['identical source DAG and laws','identical root identity and one gate per episode','uniform u32',
                    'fixed parameters and feature/profile identity','no additional charged action or fee']}
            result['status'] = 'actual_F64_and_exact_affine_realization_qualified'
        else:
            result['status'] = 'no_qualified_proposal_no_unreachability_claim'
        result['completed'] = True
    except Exception as error:
        result['status']='failed'
        result['error']={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
    finally:
        signal.alarm(0)
        result['counts'] = dict(COUNTS)
        result['CPU_seconds_before_final_serialization'] = time.process_time()-cpu_start
        result['wall_seconds_before_final_serialization'] = time.monotonic()-wall_start
        result['max_RSS_KiB'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        save(root,'RESULT.json',result)
        summary = {key:result.get(key) for key in ('completed','status','support','feature_origin','comparisons','accepted_candidates','selected','counts','error')}
        save(root,'SUMMARY.json',summary)
        print(json.dumps(summary,sort_keys=True,allow_nan=False),flush=True)
    if not result['completed']:
        raise SystemExit(1)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    for field in ('protocol','graph-source','graph-input','target-policy','reference','cached-inputs','output'):
        parser.add_argument('--'+field,required=True)
    main(parser.parse_args())
