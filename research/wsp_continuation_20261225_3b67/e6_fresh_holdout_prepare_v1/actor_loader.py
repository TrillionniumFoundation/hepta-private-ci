"""Select complete pinned original NumPy Actor definitions; do not edit predict.

AST comparison is between nodes parsed by the same required runtime. No AST
dump produced by the preparation host is presented as a Python 3.11 identity.
"""
import ast
import copy
import hashlib

PINS = {
    'legacy_task.py': (12163, 'd8e88364932bb344e4df811f40163550e9c198b8e34778b5664c72367f4bde06'),
    'joint_task.py': (12845, '51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5'),
    'joint_deploy.py': (4445, 'c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26'),
    'graph.py': (2578, '1c47ce09de5d42defbccdd59cf64e0d84d78b952bfaddef539a07ffb0134d12d'),
}


def need(value, message):
    if not value:
        raise ValueError(message)


def selected(raw, filename, definitions, constants, namespace, counts):
    need(type(raw) is bytes and (len(raw), hashlib.sha256(raw).hexdigest()) == PINS[filename],
         'ORIGINAL_DEFINITION_SOURCE_BYTES')
    tree = ast.parse(raw, filename=filename)
    chosen, found, segments = [], set(), {}
    for node in tree.body:
        name = None
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in definitions:
            name = node.name
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in constants:
                ast.literal_eval(node.value)
                name = target.id
        if name is not None:
            need(name not in found, 'UNIQUE_SELECTED_DEFINITION')
            found.add(name)
            chosen.append(copy.deepcopy(node))
            segment = ast.get_source_segment(raw.decode('utf-8'), node).encode('utf-8')
            segments[name] = {'bytes': len(segment), 'sha256': hashlib.sha256(segment).hexdigest()}
    need(found == set(definitions) | set(constants), 'EXACT_ORIGINAL_DEFINITION_SET')
    module = ast.fix_missing_locations(ast.Module(body=chosen, type_ignores=[]))
    counts['original_definition_capsule_compile_attempts'] += 1
    exec(compile(module, filename, 'exec'), namespace)
    counts['original_definition_capsule_compile_returns'] += 1
    return segments


def load(np, raw, counts):
    need(type(raw) is dict and set(raw) == set(PINS), 'FOUR_ORIGINAL_SOURCE_BYTES')
    legacy = {'np': np}
    legacy_segments = selected(raw['legacy_task.py'], 'legacy_task.py',
                               ('public_features',), (), legacy, counts)
    joint = {'np': np, 'legacy_public_features': legacy['public_features']}
    joint_segments = selected(raw['joint_task.py'], 'joint_task.py',
                              ('public_features', 'legal'), (), joint, counts)
    deployed = {'np': np, 'public_features': joint['public_features']}
    deploy_segments = selected(raw['joint_deploy.py'], 'joint_deploy.py',
                               ('prior_mass', 'NumpyPolicy'), ('SCHEMA', 'THRESHOLDS'), deployed, counts)
    policy = deployed['NumpyPolicy']
    need(callable(policy.predict) and callable(policy.represent), 'COMPLETE_ORIGINAL_ACTOR_LOADED')
    graph = raw['graph.py']
    need((len(graph), hashlib.sha256(graph).hexdigest()) == PINS['graph.py'], 'ORIGINAL_ACTION_SOURCE')
    tree = ast.parse(graph, filename='graph.py')
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'actor_features']
    need(len(functions) == 1, 'ONE_ORIGINAL_ACTOR_FEATURES')
    values = []
    for node in ast.walk(functions[0]):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name) and node.func.value.id == 'actions'
                and node.func.attr == 'append'):
            need(len(node.args) == 1 and not node.keywords, 'ORIGINAL_ACTION_APPEND_SHAPE')
            values.append(node.args[0])
    need(len(values) == 1, 'ONE_ORIGINAL_NUMPY_ARGMAX')
    wrapper = ast.parse('def original_action(prediction, mask):\n'
                        '    return int(np.argmax(np.where(mask, prediction["q"], -np.inf)))\n')
    need(ast.dump(values[0], include_attributes=False) ==
         ast.dump(wrapper.body[0].body[0].value, include_attributes=False),
         'SAME_RUNTIME_EXACT_ACTION_EXPRESSION')
    namespace = {'np': np}
    counts['original_action_capsule_compile_attempts'] += 1
    exec(compile(wrapper, 'original-graph-action-expression', 'exec'), namespace)
    counts['original_action_capsule_compile_returns'] += 1
    return policy, joint['legal'], namespace['original_action'], {
        'source_pins': {k: {'bytes': n, 'sha256': h} for k, (n, h) in PINS.items()},
        'selected_original_segments': {'legacy': legacy_segments, 'joint': joint_segments,
                                       'deploy': deploy_segments},
        'predict_represent_methods_unchanged': True,
        'head_matmul_shape_not_reduced': True,
        'no_duplicate_head_or_hidden_reconstruction': True,
        'action_expression': 'int(np.argmax(np.where(mask, prediction["q"], -np.inf)))',
        'original_module_top_level_effects_or_teacher_loaded': False,
        'preparation_host_AST_digest_used_as_target_digest': False,
    }
