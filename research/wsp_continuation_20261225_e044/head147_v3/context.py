"""Pinned definitions-only loading. Evaluation CTMC is imported separately."""
import ast
import copy
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import numpy as np

SOURCE = Path(__file__).resolve().parent / 'source'


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def selected(filename, names, constants, namespace):
    raw = (SOURCE / filename).read_bytes()
    nodes, found = [], set()
    for node in ast.parse(raw, filename=filename).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names:
            nodes.append(node)
            found.add(node.name)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in constants:
                nodes.append(node)
                found.add(node.targets[0].id)
    assert found == set(names) | set(constants)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), filename, 'exec'), namespace)
    return namespace


def load_model_context(model):
    common = dict(np=np, copy=copy, Path=Path, lru_cache=lru_cache, canonical=canonical)
    legacy = selected('legacy_task.py', {'public_features'}, set(), dict(common))
    task = selected('joint_task.py', {'validate_public', 'initial', 'legal', 'due_request',
                    'successor', 'public_features', 'Oracle'}, {'SCHEMA'},
                    dict(common, legacy_public_features=legacy['public_features']))
    deploy = selected('joint_deploy.py', {'NumpyPolicy', 'prior_mass'}, {'SCHEMA', 'THRESHOLDS'},
                      dict(common, public_features=task['public_features']))
    planning = selected('planning.py', {'enumerate_states', 'OwnTableLaw', 'markov_key'}, set(), dict(common))
    ctx = SimpleNamespace(**task)
    ctx.deploy, ctx.checked_mm = deploy, np.matmul
    actor = deploy['NumpyPolicy'](model)
    law = planning['OwnTableLaw'](actor, ctx)
    return ctx, actor, law, planning['enumerate_states']


def load_independent(raw, n_grid):
    from scipy.linalg import expm
    from scipy.special import expit, ndtr
    definitions = selected('joint_law.py', {'IndependentLaw'}, {'RAW_NAMES'},
                           dict(np=np, expm=expm, expit=expit, ndtr=ndtr, lru_cache=lru_cache))
    return definitions['IndependentLaw'](raw, n_grid)


def identities():
    return {str(p.relative_to(SOURCE.parent)): {'bytes': len(p.read_bytes()),
        'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
        for p in sorted(SOURCE.rglob('*.py'))}
