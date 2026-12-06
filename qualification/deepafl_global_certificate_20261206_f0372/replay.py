"""Replay a single sealed global residual input; never fit or select a model."""
import hashlib
from io import BytesIO
import json

import numpy as np

DOMAIN = 'hepta.research.global-residual-target.v1'


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(DOMAIN.encode()+b'\0'+canonical(value)).hexdigest()


def archival_hash(value):
    array = np.ascontiguousarray(value)
    return hashlib.sha256(str(array.dtype).encode()+str(array.shape).encode()+array.tobytes()).hexdigest()


def float_hash(value):
    array = np.ascontiguousarray(value, dtype='<f8')
    header = canonical({'shape': list(array.shape), 'dtype': '<f8'})
    return hashlib.sha256(header+b'\0'+array.tobytes()).hexdigest()


def describe(value):
    return {'dtype': str(value.dtype), 'shape': list(value.shape),
            'bytes': int(value.nbytes), 'archival_sha256': archival_hash(value)}


def bitwise_equal(left, right):
    return (left.dtype == right.dtype and left.shape == right.shape
            and left.tobytes(order='C') == right.tobytes(order='C'))


def floating(value, shape):
    if value.dtype != np.float64 or value.shape != shape or not np.isfinite(value).all():
        raise ValueError('finite binary64 input with fixed shape required')
    # Preserve the archived array's layout for the original floating association.
    return value


def ids(value, size, source_size):
    if (value.dtype != np.int64 or value.shape != (size,) or len(set(value.tolist())) != size
            or np.any(value < 0) or np.any(value >= source_size)):
        raise ValueError('unique in-range original int64 row IDs required')
    return value


def authenticated_bytes(path, expected):
    value = path.read_bytes()
    if hashlib.sha256(value).hexdigest() != expected:
        raise ValueError('loaded archival bytes differ from their fixed source hash')
    return value


def load_archive(value, keys):
    with np.load(BytesIO(value), allow_pickle=False) as saved:
        return {key: saved[key] for key in keys}


def prepare(protocol, paths):
    """Return every reconstructed array and failed identity check for preservation."""
    case = {key: protocol['case'][key] for key in ('seed', 'd', 'r', 'c', 'gamma', 'lambda')}
    expected_case = {'seed': 17, 'd': 32, 'r': 24, 'c': 10, 'gamma': 100., 'lambda': 10.}
    if case != expected_case or protocol['case']['n'] != 1077 or protocol['case']['clients'] != 4:
        raise ValueError('only the predeclared global target is supported')
    blobs = {key: authenticated_bytes(path, protocol['input_sha256'][key]) for key, path in paths.items()}
    setup = json.loads(blobs['setup'])
    split = json.loads(blobs['split'])
    current = json.loads(blobs['current_context'])
    original = json.loads(blobs['case_report'])
    source = load_archive(blobs['source'], ('x', 'labels', 'train', 'test', 'validation',
                                                   'scaler_mean', 'scaler_scale'))
    model = load_archive(blobs['model'], ('left_0', 'u_0', 'left_1', 'u_1', 'ridge_head_1',
                           'client0_original_ids', 'client1_original_ids',
                           'client2_original_ids', 'client3_original_ids'))
    prior = load_archive(blobs['client0'], ('stale_F', 'current_F', 'current_R', 'current_W'))
    legacy = load_archive(blobs['legacy_statistics'], tuple(
        f'residual1_client{i}_{key}' for i in range(4) for key in ('A', 'G')))
    x = floating(source['x'], (1797, 64))
    labels = source['labels']
    if labels.dtype != np.int64 or labels.shape != (1797,) or np.any(labels < 0) or np.any(labels >= 10):
        raise ValueError('fixed ten-class source labels required')
    train = ids(source['train'], 1077, 1797)
    test = ids(source['test'], 360, 1797)
    validation = ids(source['validation'], 360, 1797)
    all_split = np.concatenate((train, test, validation)).tolist()
    if len(set(all_split)) != 1797 or sorted(all_split) != list(range(1797)):
        raise ValueError('source split is not complete and disjoint')
    mean = floating(source['scaler_mean'], (64,))
    scale = floating(source['scaler_scale'], (64,))
    if np.any(scale <= 0):
        raise ValueError('saved positive scaler required')
    for name, shape in [('left_0', (24, 10)), ('u_0', (32, 10)),
                        ('left_1', (24, 10)), ('u_1', (32, 10)), ('ridge_head_1', (32, 10))]:
        floating(model[name], shape)
    checks = []

    def check(name, passed, **detail):
        checks.append({'name': name, 'pass': bool(passed), **detail})

    def equal(name, actual, expected):
        check(name, bitwise_equal(actual, expected), actual=describe(actual), expected=describe(expected))

    check('sealed_case', setup['case'] == case == setup['recipe']['case'] == original['case'])
    check('numpy_recipe_version', np.__version__ == setup['numpy_version']
          == setup['recipe']['numpy_version'] == protocol['replay']['numpy_version'], actual=np.__version__)
    check('recipe', setup['recipe']['generator'] == 'numpy.default_rng.PCG64'
          and setup['activation'] == 'tanh' and setup['class_order'] == list(range(10)))
    check('source_hashes', archival_hash(x) == split['x_sha256']
          and archival_hash(labels) == split['y_sha256'])
    for name in ('train', 'test', 'validation'):
        equal('saved_split_'+name, source[name], np.asarray(split[name], dtype=np.int64))
    equal('saved_scaler_mean', mean, np.asarray(setup['scaler_mean'], dtype=np.float64))
    equal('saved_scaler_scale', scale, np.asarray(setup['scaler_scale'], dtype=np.float64))
    check('split_manifest', setup['split_sha256'] == protocol['input_sha256']['split'])
    broadcast = {row['phase']: row['metadata']['arrays'] for row in original['broadcasts']}
    for name, phase, field in [('left_0', 'residual0', 'L'), ('u_0', 'residual0', 'U'),
                              ('ridge_head_1', 'ridge1', 'W'), ('left_1', 'residual1', 'L'),
                              ('u_1', 'residual1', 'U')]:
        check('saved_broadcast_'+name, archival_hash(model[name]) == broadcast[phase][field]['sha256'])
    ordered = np.lexsort((train, labels[train]))
    partitions = [part.astype(np.int64) for part in np.array_split(ordered, 4)]
    expected_ids = [train[rows] for rows in partitions]
    for i, row_ids in enumerate(expected_ids):
        actual_ids = ids(model[f'client{i}_original_ids'], len(row_ids), 1797)
        equal(f'client{i}_row_order', actual_ids, row_ids)
    saved_ids = np.concatenate([model[f'client{i}_original_ids'] for i in range(4)]).tolist()
    check('complete_disjoint_training_cover', len(saved_ids) == 1077
          and len(set(saved_ids)) == 1077 and sorted(saved_ids) == sorted(train.tolist()))
    equal('current_context_row_ids', expected_ids[0], np.asarray(current['context']['row_ids'], dtype=np.int64))
    context = current['context']['archival_context']
    check('current_context_target', context['case'] == case and context['clients'] == 4
          and context['phase'] == 'residual1' and context['label_order'] == list(range(10))
          and context['incoming_head_sha256'] == archival_hash(model['ridge_head_1'])
          and current['context']['source_archive_sha256'] == protocol['input_sha256']['client0'])
    rng = np.random.default_rng(17)
    initial = rng.uniform(-1/8, 1/8, (64, 32))
    maps = [rng.uniform(-1/np.sqrt(32), 1/np.sqrt(32), (32, 24)) for _ in range(2)]
    map_hashes = [archival_hash(value) for value in (initial, *maps)]
    check('exact_map_hashes', map_hashes == setup['recipe']['map_hashes'] == context['map_hashes'],
          actual=map_hashes, expected=setup['recipe']['map_hashes'])
    arrays = {'initial_map': initial, 'map0': maps[0], 'map1': maps[1],
              'W': model['ridge_head_1'], 'train_ids': train}
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        train_x = x[train].copy()
        train_x -= mean
        train_x /= scale
        y = np.eye(10)[labels[train]]
        for i, rows in enumerate(partitions):
            h0 = np.tanh(train_x[rows] @ initial)
            f0 = np.tanh(h0 @ maps[0])
            h1 = h0+(f0 @ model['left_0']) @ model['u_0'].T
            f = np.tanh(h1 @ maps[1])
            residual = y[rows]-h1 @ model['ridge_head_1']
            for value in (h1, f, residual):
                if not np.isfinite(value).all():
                    raise ValueError('nonfinite replayed input')
            arrays.update({f'client{i}_F': f, f'client{i}_R': residual,
                           f'client{i}_H': h1, f'client{i}_ids': train[rows],
                           f'client{i}_H0': h0, f'client{i}_F0': f0})
            equal(f'client{i}_legacy_A', f.T @ f, legacy[f'residual1_client{i}_A'])
            equal(f'client{i}_legacy_G', f.T @ residual, legacy[f'residual1_client{i}_G'])
            if i == 0:
                equal('client0_original_F0', f0, prior['stale_F'])
                equal('client0_original_F1', f, prior['current_F'])
                equal('client0_original_R1', residual, prior['current_R'])
                equal('client0_original_W', model['ridge_head_1'], prior['current_W'])
                check('client0_current_input_hashes', float_hash(f) == current['f_binary64_hash']
                      and float_hash(residual) == current['r_binary64_hash'])
        arrays['Omega'] = floating(model['left_1'] @ model['u_1'].T, (24, 32))
    target = {'schema': DOMAIN, 'case': protocol['case'], 'objective': protocol['objective']['definition'],
        'gamma': {'numerator': '100', 'denominator': '1'}, 'regularizer_count': 1,
        'source_sha256': protocol['input_sha256'], 'archival_context': context,
        'clients': [{'client': i, 'row_ids': arrays[f'client{i}_ids'].tolist(),
                     'F': describe(arrays[f'client{i}_F']), 'R': describe(arrays[f'client{i}_R'])}
                    for i in range(4)], 'W': describe(arrays['W']), 'map_hashes': map_hashes}
    candidate = {'schema': 'hepta.research.global-residual-candidate.v1',
        'model_archive_sha256': protocol['input_sha256']['model'],
        'left_1': describe(model['left_1']), 'u_1': describe(model['u_1']),
        'semantics': protocol['candidate']['materialization'], 'Omega': describe(arrays['Omega'])}
    return {'arrays': arrays, 'checks': checks, 'admitted': all(row['pass'] for row in checks),
            'target': target, 'target_digest': digest(target),
            'candidate': candidate, 'candidate_digest': digest(candidate)}
