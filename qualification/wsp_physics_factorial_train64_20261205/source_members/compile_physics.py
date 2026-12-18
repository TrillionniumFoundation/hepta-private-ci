"""One frozen raw-block physical compiler; no neural forward or optimization."""
import os
for _name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_name] = '1'
import copy
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import resource
import struct
import sys
import time

import numpy as np
import scipy
from scipy.linalg import expm
from scipy.special import expit, log_ndtr


MODEL_SHA = '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
REFERENCE_SHA = '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'
ARMS = ('LL', 'LR', 'RL', 'RR')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def word_bytes(value):
    if isinstance(value, dict):
        return b''.join(word_bytes(value[k]) for k in sorted(value))
    if isinstance(value, (list, tuple, np.ndarray)):
        return b''.join(word_bytes(x) for x in value)
    return struct.pack('<d', float(value))


def word_changes(old, new):
    a, b = word_bytes(old), word_bytes(new)
    assert len(a) == len(b) and len(a) % 8 == 0
    return {'words': len(a)//8,
            'changed': sum(a[i:i+8] != b[i:i+8] for i in range(0, len(a), 8)),
            'before_f64le_sha256': sha(a), 'after_f64le_sha256': sha(b)}


def network_word_bytes(network):
    # Match b49::parameters exactly, rather than sorting JSON field names.
    return b''.join(word_bytes(network[k]) for k in ('w1','b1','w2','b2'))


def physical(raw):
    r = np.asarray(raw, dtype=np.float64)
    assert r.shape == (8,) and np.isfinite(r).all()
    b = .8 + .4 * expit(r[0])
    return {'boundary': float(b), 'diffusion': float(.35 + .45 * expit(r[1])),
            'gain': float(.9 * np.tanh(r[2])), 'drift_bias': float(.2 * np.tanh(r[3])),
            'reset_plus': float(.6 * b * np.tanh(r[4])),
            'reset_minus': float(.6 * b * np.tanh(r[5])),
            'recovery_rate': float(.25 + 1.75 * expit(r[6])),
            'reset_sd': float(b * (.06 + .06 * expit(r[7])))}


def gaussian_interval(lo, hi):
    right = lo >= 0
    a, b = np.where(right, -hi, lo), np.where(right, -lo, hi)
    small, big = log_ndtr(a), log_ndtr(b)
    return np.exp(big) * (-np.expm1(small-big))


def generator(p, drive):
    b = p['boundary']
    dx = 2*b/32
    mu = p['drift_bias'] + p['gain']*drive
    right = p['diffusion']**2/(2*dx**2) + mu/(2*dx)
    left = p['diffusion']**2/(2*dx**2) - mu/(2*dx)
    assert min(left, right) > 0
    q = np.zeros((33, 33), dtype=np.float64)
    for i in range(31):
        q[i, i] = -right-left
        q[i, i+1 if i < 30 else 32] = right
        q[i, i-1 if i else 31] = left
    grid = np.linspace(-1., 1., 33)[1:-1]
    edges = np.r_[-1., (grid[:-1]+grid[1:])/2, 1.]
    for row, key in ((31, 'reset_minus'), (32, 'reset_plus')):
        z = (edges-p[key]/b)/(p['reset_sd']/b)
        bins = gaussian_interval(z[:-1], z[1:])/gaussian_interval(z[:1], z[-1:])
        q[row, :31] = p['recovery_rate']*bins
        q[row, row] = -p['recovery_rate']
    assert np.isfinite(q).all()
    off = q.copy(); np.fill_diagonal(off, 0.)
    assert (off >= 0).all() and (q.diagonal() < 0).all()
    return q


def exact_row_defect(matrix, target):
    return max(abs(sum((Fraction(float(x)) for x in row), Fraction())-target)
               for row in matrix)


def discrepancy(a, b):
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    delta = np.abs(a-b)
    return {'max_abs_f64_diagnostic': float(delta.max()),
            'max_row_l1_f64_diagnostic': float(delta.sum(axis=1).max()),
            'word_changes': word_changes(a, b)}


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
    with Path(path).open('xb') as f:
        f.write(raw)
    return {'sha256': sha(raw), 'bytes': len(raw)}


def main():
    root = Path(sys.argv[1]).resolve()
    plan_bytes = (root/'PROPOSAL_PLAN.json').read_bytes()
    assert sha(plan_bytes) == sys.argv[2]
    plan = json.loads(plan_bytes)
    for item in plan['inputs']+plan['sources']:
        assert sha((root/item['path']).read_bytes()) == item['sha256'], item['path']
    start, cpu = time.perf_counter(), time.process_time()
    raw_model = (root/'inputs/TRAINED_MODEL.json').read_bytes()
    raw_reference = (root/'inputs/ENVIRONMENT_REFERENCE.json').read_bytes()
    assert sha(raw_model) == MODEL_SHA and sha(raw_reference) == REFERENCE_SHA
    model, reference = json.loads(raw_model), json.loads(raw_reference)
    assert len(network_word_bytes(model['network']))//8 == 4324
    assert word_bytes(model['confusion']) == word_bytes(reference['confusion'])
    expected_coordinates = [(-1+i/16) for i in range(1, 32)]+[-1., 1.]
    assert word_bytes(model['coordinates']) == word_bytes(expected_coordinates)
    assert word_bytes(reference['coordinates']) == word_bytes(expected_coordinates)
    raw = {'L': model['core']['raw'], 'R': reference['environment_law']['raw']}
    assert all(len(v) == 8 for v in raw.values())
    keys = [(t['drive'], t['dt']) for t in model['core']['tables']]
    assert len(keys) == len(set(keys)) == 12
    assert set(keys) == {(d,dt) for d in (-1,0,1) for dt in (.25,.5,.75,1.5)}
    spec = importlib.util.spec_from_file_location('pinned_reference_generator', root/'inputs/joint_law.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    law = module.IndependentLaw(raw['R'], n_grid=31)
    reference_g = {d: law.generator(d) for d in (-1,0,1)}
    reference_t = {(x['drive'],x['dt']): x['matrix'] for x in reference['tables']}
    all_g, all_models, reports = {}, {}, {}
    for arm in ARMS:
        coordinates = list(raw[arm[0]][:4])+list(raw[arm[1]][4:])
        p = physical(coordinates)
        g = {d: generator(p,d) for d in (-1,0,1)}
        candidate = copy.deepcopy(model)
        candidate['core']['raw'] = coordinates
        candidate['core']['physical'] = p
        candidate['core']['generators'] = {str(d): g[d].tolist() for d in (-1,0,1)}
        candidate['core']['tables'] = []
        table_diagnostics = []
        for d,dt in keys:
            t = expm(np.float64(dt)*g[d])
            assert t.dtype == np.float64 and t.shape == (33,33)
            assert np.isfinite(t).all() and (t >= 0).all()
            defect = exact_row_defect(t, Fraction(1))
            assert defect <= Fraction(1, 20_000_000_000), 'native 5e-11 row envelope'
            candidate['core']['tables'].append({'drive':d,'dt':dt,'matrix':t.tolist()})
            table_diagnostics.append({'drive':d, 'dt':dt, 'exact_max_row_defect':str(defect),
                                      'f64le_sha256':sha(t.astype('<f8').tobytes())})
        frozen = copy.deepcopy(candidate)
        for field in ('raw','physical','generators','tables'):
            frozen['core'][field] = copy.deepcopy(model['core'][field])
        assert json.dumps(frozen,sort_keys=True) == json.dumps(model,sort_keys=True)
        network_delta = word_changes(model['network'], candidate['network'])
        assert network_delta['changed'] == 0
        assert word_changes(model['core']['raw'], coordinates)['changed'] == {'LL':0,'LR':4,'RL':4,'RR':8}[arm]
        reports[arm] = {'active_raw_block':arm[0], 'reset_raw_block':arm[1],
                        'network':network_delta,
                        'raw':word_changes(model['core']['raw'],coordinates),
                        'physical':word_changes(model['core']['physical'],p),
                        'generators':word_changes(model['core']['generators'],candidate['core']['generators']),
                        'tables':word_changes([x['matrix'] for x in model['core']['tables']],
                                              [x['matrix'] for x in candidate['core']['tables']]),
                        'generator_exact_max_row_defect':{str(d):str(exact_row_defect(g[d], Fraction())) for d in (-1,0,1)},
                        'tables_identity_and_admission':table_diagnostics}
        all_g[arm], all_models[arm] = g, candidate
    for arm in ARMS:
        reports[arm]['raw_swap_vs_generated_row_splice'] = {
            str(d): discrepancy(all_g[arm][d], np.vstack((all_g[arm[0]*2][d][:31],all_g[arm[1]*2][d][31:])))
            for d in (-1,0,1)}
    reports['LL']['regenerated_vs_original_generator'] = {
        str(d):discrepancy(all_g['LL'][d],model['core']['generators'][str(d)]) for d in (-1,0,1)}
    reports['RR']['regenerated_vs_reference_generator'] = {
        str(d):discrepancy(all_g['RR'][d],reference_g[d]) for d in (-1,0,1)}
    reports['LL']['regenerated_vs_original_tables'] = [
        {'drive':n['drive'],'dt':n['dt'],**discrepancy(n['matrix'],o['matrix'])}
        for n,o in zip(all_models['LL']['core']['tables'],model['core']['tables'],strict=True)]
    reports['RR']['regenerated_vs_reference_tables'] = [
        {'drive':n['drive'],'dt':n['dt'],**discrepancy(n['matrix'],reference_t[(n['drive'],n['dt'])])}
        for n in all_models['RR']['core']['tables']]
    out = root/'proposals'; out.mkdir()
    candidates = [{'arm':'original','sha256':MODEL_SHA,'bytes':len(raw_model),
                   'raw_f64le_hex':word_bytes(raw['L']).hex()}]
    for arm in ARMS:
        identity = write_json(out/(arm+'.json'), all_models[arm])
        candidates.append({'arm':arm, **identity,
                           'raw_f64le_hex':word_bytes(all_models[arm]['core']['raw']).hex()})
        reports[arm]['candidate_identity'] = identity
    menu = {'schema':'hepta.fit53.physics-factorial-menu.v1',
            'original_sha256':MODEL_SHA,'environment_reference_sha256':REFERENCE_SHA,
            'proposal_plan_sha256':sha(plan_bytes),'network_f64le_sha256':sha(network_word_bytes(model['network'])),
            'network_word_order':'w1 row-major, b1, w2 row-major, b2; b49::parameters',
            'candidates':candidates}
    train_manifest = json.loads((root/'inputs/TRAIN64_PUBLIC/MANIFEST.json').read_bytes())
    assert len(train_manifest['files']) == 64
    schedules = []
    for ordinal,item in enumerate(train_manifest['files']):
        assert item['ordinal'] == ordinal
        p = root/'inputs/TRAIN64_PUBLIC'/f'train_fit53_{ordinal:04d}_PUBLIC.json'
        raw_public = p.read_bytes()
        assert sha(raw_public) == item['sha256'] == item['original_source_expected_sha256']
        assert json.loads(raw_public)['id'] == f'train_fit53_{ordinal:04d}'
        schedules.append({'ordinal':ordinal,'sha256':sha(raw_public),'bytes':len(raw_public)})
    menu['train_schedules'] = schedules
    menu_identity = write_json(root/'physics_menu.json', menu)
    report = {'schema':'hepta.fit53.physics-factorial-construction.v1','status':'PASS',
              'proposal_plan_sha256':sha(plan_bytes),'menu_identity':menu_identity,'arms':reports,
              'primary_intervention':'raw eight-coordinate block swap then common F64 physical/G/expm compiler',
              'neural_forwards':0,'optimization_calls':0,'new_random_draws':0,
              'wall_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu,
              'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__}
    identity = write_json(root/'CONSTRUCTION_RESULT.json',report)
    print(json.dumps({'status':'PASS','result_identity':identity,'menu_identity':menu_identity,
                      'wall_seconds':report['wall_seconds'],'neural_forwards':0},sort_keys=True))


if __name__ == '__main__':
    resource.setrlimit(resource.RLIMIT_CPU,(30,30))
    resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
    main()
