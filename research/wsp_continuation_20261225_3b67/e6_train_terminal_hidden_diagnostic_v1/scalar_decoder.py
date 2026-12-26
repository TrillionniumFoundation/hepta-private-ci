"""Extract the original scalar statements, never the model/representation path."""
import ast
import copy
import hashlib
import struct
from geometry import exact_argmax, finite_words, legal_actions, need

JOINT_SHA = 'c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26'
GRAPH_SHA = '1c47ce09de5d42defbccdd59cf64e0d84d78b952bfaddef539a07ffb0134d12d'


def original_scalar_capsule(np, joint_raw, graph_raw, counts):
    counts['scalar_source_AST_requests'] += 1
    need(type(joint_raw) is bytes and hashlib.sha256(joint_raw).hexdigest() == JOINT_SHA
         and type(graph_raw) is bytes and hashlib.sha256(graph_raw).hexdigest() == GRAPH_SHA,
         'EXACT_ORIGINAL_SCALAR_SOURCE')
    tree = ast.parse(joint_raw)
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'NumpyPolicy']
    need(len(classes) == 1, 'ONE_ORIGINAL_POLICY_CLASS')
    methods = {node.name: node for node in classes[0].body if isinstance(node, ast.FunctionDef)}
    sigmoid, predict = copy.deepcopy(methods['sigmoid']), methods['predict']
    need(len(sigmoid.decorator_list) == 1 and isinstance(sigmoid.decorator_list[0], ast.Name)
         and sigmoid.decorator_list[0].id == 'staticmethod', 'ORIGINAL_STATIC_SIGMOID')
    assignment, returned = predict.body[-2:]
    need(isinstance(assignment, ast.Assign) and isinstance(assignment.targets[0], ast.Name)
         and assignment.targets[0].id == 'p' and isinstance(returned, ast.Return)
         and isinstance(returned.value, ast.Call) and isinstance(returned.value.func, ast.Name)
         and returned.value.func.id == 'dict', 'ORIGINAL_P_AND_Q_STATEMENTS')
    fields = {keyword.arg: keyword.value for keyword in returned.value.keywords}
    projected_return = ast.Return(value=ast.Dict(keys=[ast.Constant(k) for k in ('q', 'belief', 'logit')],
                                                  values=[copy.deepcopy(fields[k]) for k in ('q', 'belief', 'logit')]))
    args = ast.arguments(posonlyargs=[], args=[ast.arg(arg='self'), ast.arg(arg='out')],
                         vararg=None, kwonlyargs=[], kw_defaults=[], kwarg=None, defaults=[])
    method = ast.FunctionDef(name='decode_saved', args=args, body=[copy.deepcopy(assignment), projected_return],
                             decorator_list=[], returns=None, type_comment=None)
    capsule = ast.ClassDef(name='FrozenScalarProjection', bases=[], keywords=[], body=[sigmoid, method], decorator_list=[])
    module = ast.fix_missing_locations(ast.Module(body=[capsule], type_ignores=[]))
    namespace = {'np': np}
    exec(compile(module, 'original_joint_deploy.py:scalar_projection', 'exec'), namespace)
    graph = ast.parse(graph_raw)
    features = next(node for node in graph.body if isinstance(node, ast.FunctionDef) and node.name == 'actor_features')
    statements = [node.value for node in ast.walk(features)
                  if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
                  and isinstance(node.value.func, ast.Attribute) and node.value.func.attr == 'append'
                  and isinstance(node.value.func.value, ast.Name) and node.value.func.value.id == 'actions']
    need(len(statements) == 1 and len(statements[0].args) == 1, 'ORIGINAL_ARGMAX_STATEMENT')
    argmax_args = ast.arguments(posonlyargs=[], args=[ast.arg(arg='mask'), ast.arg(arg='prediction')],
                               vararg=None, kwonlyargs=[], kw_defaults=[], kwarg=None, defaults=[])
    selected = ast.FunctionDef(name='saved_argmax', args=argmax_args,
        body=[ast.Return(value=copy.deepcopy(statements[0].args[0]))], decorator_list=[], returns=None, type_comment=None)
    selection = ast.fix_missing_locations(ast.Module(body=[selected], type_ignores=[]))
    exec(compile(selection, 'original_graph.py:argmax_projection', 'exec'), namespace)
    counts['scalar_source_AST_returns'] += 1
    return namespace['FrozenScalarProjection'](), namespace['saved_argmax'], {
        'joint_source_sha256': JOINT_SHA, 'graph_source_sha256': GRAPH_SHA,
        'scalar_projection_ast_sha256': hashlib.sha256(ast.dump(module, include_attributes=False).encode()).hexdigest(),
        'argmax_projection_ast_sha256': hashlib.sha256(ast.dump(selection, include_attributes=False).encode()).hexdigest()}


def decode_saved(np, capsule, argmax, parent_raw, actions, counts):
    finite_words(parent_raw, 4)
    legal = legal_actions(actions)
    need(any(a in (0, 4, 5) for a in legal), 'LEGAL_TERMINAL_EXISTS')
    out = np.frombuffer(parent_raw, dtype='<f8')
    need(out.shape == (4,) and out.dtype == np.dtype('<f8'), 'ORIGINAL_SCALAR_DTYPE')
    counts['numpy_parent_row_views'] += 1
    counts['scalar_sigmoid_calls'] += 1
    prediction = capsule.decode_saved(out)
    counts['scalar_decode_returns'] += 1
    need(type(prediction) is dict and set(prediction) == {'q', 'belief', 'logit'}
         and type(prediction['q']) is list and len(prediction['q']) == 6
         and all(type(x) is float for x in prediction['q']) and type(prediction['belief']) is float,
         'ORIGINAL_PYTHON_SCALAR_RETURN_TYPES')
    score_raw = struct.pack('<6d', *prediction['q'])
    finite_words(score_raw, 6)
    need(score_raw[8:32] == parent_raw[:24] and 0 <= prediction['belief'] <= 1,
         'UNCHANGED_CACHED_Q_WORDS')
    mask = [a in legal for a in range(6)]
    counts['numpy_original_argmax_calls'] += 1
    selected = argmax(mask, prediction)
    terminal = [a for a in legal if a in (0, 4, 5)]
    counts['numpy_terminal_argmax_calls'] += 1
    winner = argmax([a in terminal for a in range(6)], prediction)
    need(selected == exact_argmax(score_raw, list(legal))
         and winner == exact_argmax(score_raw, terminal), 'LOWEST_INDEX_TIE_CONTRACT')
    return {'scores_raw': score_raw, 'belief_raw': struct.pack('<d', prediction['belief']),
            'original_action': selected, 'terminal_winner': winner}
