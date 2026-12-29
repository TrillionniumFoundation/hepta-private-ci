"""Finite fixed-support original four-row GEMV capture, never an edit evaluator."""
import ast
import copy
import hashlib
import struct
from evidence_io import require, pin

JOINT_PIN = {'bytes': 4445, 'sha256': 'c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26'}
SHAPES = {'w1': (48, 85), 'b1': (48,), 'w2': (4, 48), 'b2': (4,)}


def finite_words(raw, length, label):
    require(type(raw) is bytes and len(raw) == 8 * length, label + '_EXTENT')
    words = struct.unpack('<' + 'Q' * length, raw)
    require(all(((word >> 52) & 2047) != 2047 for word in words), label + '_FINITE')
    return words


def layout(np, value, shape, label):
    require(type(value) is np.ndarray and value.dtype.str == '<f8'
            and value.shape == shape and value.flags.c_contiguous
            and value.flags.aligned, label + '_EXACT_ARRAY_LAYOUT')
    expected = (shape[1] * 8, 8) if len(shape) == 2 else (8,)
    require(value.strides == expected, label + '_STRIDES')
    return {'shape': list(value.shape), 'dtype': value.dtype.str,
            'strides': list(value.strides), 'c_contiguous': bool(value.flags.c_contiguous),
            'f_contiguous': bool(value.flags.f_contiguous), 'aligned': bool(value.flags.aligned),
            'writeable': bool(value.flags.writeable),
            'address_mod_64': int(value.__array_interface__['data'][0] % 64)}


def check_network(np, network):
    require(type(network) is dict and set(network) == set(SHAPES), 'EXACT_NETWORK_KEYS')
    result = {}
    for name, shape in SHAPES.items():
        meta = layout(np, network[name], shape, name.upper())
        raw = network[name].tobytes(order='C')
        finite_words(raw, len(raw) // 8, name.upper())
        result[name] = {'layout': meta, 'words': pin(raw)}
    return result


def original_capsule(np, raw, spec, counts):
    """Compile the same checked source bytes; no represent/predict method is loaded."""
    counts['head_capsule_AST_requests'] += 1
    require(pin(raw) == JOINT_PIN and spec['source'] == JOINT_PIN, 'EXACT_ORIGINAL_JOINT_SOURCE')
    tree = ast.parse(raw, filename='pinned-joint_deploy.py')
    cls = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'NumpyPolicy']
    require(len(cls) == 1, 'ONE_ORIGINAL_POLICY_CLASS')
    methods = {n.name: n for n in cls[0].body if isinstance(n, ast.FunctionDef)}
    require('__init__' in methods and 'predict' in methods, 'ORIGINAL_METHODS')
    assignments = [n for n in methods['predict'].body if isinstance(n, ast.Assign)
                   and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                   and n.targets[0].id == 'out']
    require(len(assignments) == 1, 'ONE_ORIGINAL_OUT')
    expression = assignments[0].value
    require(ast.dump(expression, include_attributes=False) == spec['original_head_ast']
            and ast.dump(methods['__init__'], include_attributes=False) == spec['original_init_ast'],
            'FROZEN_ORIGINAL_HEAD_AND_CONSTRUCTOR_AST')
    require(isinstance(expression, ast.BinOp) and isinstance(expression.op, ast.Add)
            and isinstance(expression.left, ast.BinOp) and isinstance(expression.left.op, ast.MatMult),
            'UNFUSED_FOUR_ROW_MATMUL_THEN_ADD')
    constants = [copy.deepcopy(n) for n in tree.body if isinstance(n, ast.Assign)
                 and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                 and n.targets[0].id in ('SCHEMA', 'THRESHOLDS')]
    require(len(constants) == 2, 'ORIGINAL_CONSTRUCTOR_CONSTANTS')
    narrow_class = ast.ClassDef(name='NumpyPolicy', bases=[], keywords=[],
                               body=[copy.deepcopy(methods['__init__'])], decorator_list=[])
    original_mul = copy.deepcopy(expression.left)
    original_mul.right = ast.Name(id='h', ctx=ast.Load())
    original_add = copy.deepcopy(expression)
    original_add.left = ast.Name(id='u', ctx=ast.Load())
    def function(name, names, body):
        return ast.FunctionDef(name=name,
            args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=k) for k in names],
                               vararg=None, kwonlyargs=[], kw_defaults=[], kwarg=None, defaults=[]),
            body=[ast.Return(value=body)], decorator_list=[])
    module = ast.fix_missing_locations(ast.Module(body=constants + [narrow_class,
        function('original_matmul', ('n', 'h'), original_mul),
        function('original_add', ('u', 'n'), original_add)], type_ignores=[]))
    digest = hashlib.sha256(ast.dump(module, include_attributes=False).encode()).hexdigest()
    require(digest == spec['capturing_module_AST_sha256'], 'CAPTURE_AST_TRANSFORM_IDENTITY')
    namespace = {'np': np}
    exec(compile(module, 'checked-four-output-head-capsule', 'exec'), namespace)
    policy = namespace['NumpyPolicy']
    require(not hasattr(policy, 'represent') and not hasattr(policy, 'predict'), 'NO_FULL_ACTOR_METHODS')
    counts['head_capsule_AST_returns'] += 1
    return policy, namespace['original_matmul'], namespace['original_add'], {'source': JOINT_PIN,
        'capturing_module_AST_sha256': digest, 'full_Actor_methods_loaded': False,
        'matrix_rows': 4, 'matrix_columns': 48, 'order': ['full_matmul', 'materialized_add']}


def capture_one(np, network, hidden49, parent4, matmul, add, counts, emit, row_identity):
    """One actual full 4x48 matmul and one materialized four-word add on success."""
    counts['capture_row_requests'] += 1
    require(type(row_identity) is dict and callable(emit), 'ROW_EVIDENCE_IDENTITY')
    network_before = check_network(np, network)
    hidden_words = finite_words(hidden49, 49, 'SAVED_HIDDEN49')
    require(hidden_words[-1] == 0x3ff0000000000000, 'SAVED_HIDDEN_BIAS_ONE')
    finite_words(parent4, 4, 'SAVED_PARENT4')
    h = np.frombuffer(hidden49, dtype='<f8')[:48].copy(order='C')
    h_layout = layout(np, h, (48,), 'CAPTURE_HIDDEN48')
    require(h.tobytes(order='C') == hidden49[:384], 'ACTUAL_HIDDEN_COPY_WORDS')
    common = {'row': row_identity, 'hidden49': pin(hidden49), 'parent4': pin(parent4)}
    emit({**common, 'phase': 'MATMUL_INTENT', 'input_layout': h_layout})
    counts['full_four_row_matmul_attempts'] += 1
    u = matmul(network, h)
    counts['full_four_row_matmul_returns'] += 1
    u_layout = layout(np, u, (4,), 'ACTUAL_U4')
    u_raw = u.tobytes(order='C')
    emit({**common, 'phase': 'MATMUL_RETURN', 'u4_f64le_hex': u_raw.hex(), 'layout': u_layout})
    finite_words(u_raw, 4, 'ACTUAL_U4')
    emit({**common, 'phase': 'ADD_INTENT', 'u4': pin(u_raw)})
    counts['four_element_add_attempts'] += 1
    out = add(u, network)
    counts['four_element_add_returns'] += 1
    out_layout = layout(np, out, (4,), 'ACTUAL_OUT4')
    out_raw = out.tobytes(order='C')
    emit({**common, 'phase': 'ADD_RETURN', 'out4_f64le_hex': out_raw.hex(),
          'layout': out_layout, 'parent_all_four_words_equal': out_raw == parent4})
    finite_words(out_raw, 4, 'ACTUAL_OUT4')
    require(out_raw == parent4, 'ALL_FOUR_PARENT_WORDS_EXACT')
    require(u.tobytes(order='C') == u_raw and h.tobytes(order='C') == hidden49[:384]
            and check_network(np, network) == network_before, 'HEAD_INPUTS_AND_CAPTURE_UNCHANGED')
    counts['capture_rows_verified'] += 1
    return {'u4': u_raw, 'out4': out_raw, 'layout': {'h48': h_layout, 'u4': u_layout, 'out4': out_layout},
            'network': network_before, 'historical_unsaved_U4_identity_claim': False,
            'new_bias_or_full_Actor_verified': False}
