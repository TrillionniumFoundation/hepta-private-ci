"""AST-whitelisted original definitions. No truth loader or evaluation input."""
import ast
import copy
import hashlib
import json
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
import numpy as np


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def definitions(root, filename, names, constants, namespace, transform=None):
    raw = (Path(root)/filename).read_bytes()
    tree = ast.parse(raw, filename=filename)
    selected, found = [], set()
    for node in tree.body:
        name = getattr(node, 'name', None)
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and name in names:
            selected.append(node); found.add(name)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in constants:
                selected.append(node); found.add(target.id)
    if found != set(names)|set(constants):
        raise ValueError(('missing exact AST whitelist', filename, found))
    module = ast.Module(body=selected, type_ignores=[])
    if transform is not None:
        module = transform().visit(module)
    module = ast.fix_missing_locations(module)
    namespace.setdefault('_source_pins', {})[filename] = dict(
        bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
        definitions=sorted(names), constants=sorted(constants),
        selected_ast_sha256=hashlib.sha256(ast.dump(module).encode()).hexdigest())
    exec(compile(module, filename, 'exec'), namespace)
    return namespace


def load_allowed(root):
    audit = definitions(root, 'checked_replay.py', {'checked_mm', 'MM'}, {'AUDIT'},
                        dict(np=np, ast=ast))
    transform = audit['MM']
    common = dict(np=np, copy=copy, Path=Path, lru_cache=lru_cache,
                  checked_mm=audit['checked_mm'])
    legacy = definitions(root, 'legacy_task.py', {'public_features'}, set(), dict(common), transform)
    task = definitions(root, 'joint_task.py',
        {'validate_public', 'initial', 'legal', 'due_request', 'successor',
         'public_features', 'Oracle'}, {'SCHEMA'},
        dict(common, legacy_public_features=legacy['public_features']), transform)
    deploy = definitions(root, 'joint_deploy.py', {'prior_mass', 'NumpyPolicy'},
                         {'SCHEMA', 'THRESHOLDS'},
                         dict(common, public_features=task['public_features']), transform)
    ctx = SimpleNamespace(**{k: task[k] for k in ('initial', 'legal', 'due_request', 'successor', 'Oracle')},
                          deploy=deploy, checked_mm=audit['checked_mm'])
    outcome = definitions(root, 'run_head_edit.py', {'outcomes'}, set(),
                          dict(common, due_request=ctx.due_request), transform)
    ctx.outcomes = outcome['outcomes']
    plan = definitions(root, 'planning.py', {'OwnTableLaw', 'enumerate_states', 'markov_key'},
                       set(), dict(common, canonical=canonical), transform)
    graph = definitions(root, 'run_audit.py', {'law_graph'}, set(),
                        dict(common, canonical=canonical), transform)
    pins = {}
    for ns in (audit, legacy, task, deploy, outcome, plan, graph):
        pins.update(ns['_source_pins'])
    return SimpleNamespace(ctx=ctx, Actor=deploy['NumpyPolicy'],
                           OwnTableLaw=plan['OwnTableLaw'], law_graph=graph['law_graph'],
                           enumerate_states=plan['enumerate_states'],
                           source_pins=pins, arithmetic_audit=audit['AUDIT'])


def own_graph(interfaces, checkpoint, allowed_world):
    if set(allowed_world) != {'public', 'states', 'masks', 'root'}:
        raise ValueError('candidate input has non-allowed keys')
    ctx, public, states = interfaces.ctx, allowed_world['public'], allowed_world['states']
    if allowed_world['root'] != 0 or states[0] != ctx.initial(public):
        raise ValueError('initial state identity')
    if [ctx.legal(public, state) for state in states] != allowed_world['masks']:
        raise ValueError('legal-mask identity')
    # Enumerate all formal failure/0/1 completions, including zero-probability
    # branches. No evaluation-law support is consulted by this enumeration.
    support = interfaces.enumerate_states(ctx, public, True, 5461)
    if set(support) != {canonical(state) for state in states}:
        raise ValueError('public-successor full-support identity')
    indices = {canonical(state): i for i, state in enumerate(states)}
    if len(indices) != len(states):
        raise ValueError('duplicate full state')
    policy = interfaces.Actor(checkpoint)  # Construction only; no predict/represent.
    law = interfaces.OwnTableLaw(policy, ctx)
    oracle = ctx.Oracle(public, law, policy.confusion)
    graph = interfaces.law_graph(ctx, public, states, indices, oracle)
    return {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in graph.items()}
