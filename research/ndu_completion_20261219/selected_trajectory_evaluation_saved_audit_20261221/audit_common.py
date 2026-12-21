"""Independent saved-output audit utilities; no original scientific imports."""
import hashlib
import json
import os
from pathlib import Path
import numpy as np

SEEDS = (1103, 2207, 3301)
POLICIES = ('path_zero', 'path_loo', 'event_bound_loo')
BASELINES = ('initial_dynamic', 'actor_only', 'generator_only', 'joint', 'static_T', 'initial_static_T')
METRICS = ('quality', 'utility', 'macs', 'text_accuracy', 'foreground_mse')
ROUTES = ('STOP', 'T', 'TI', 'I', 'IT')
COSTS = (6080, 9568, 14496, 11296, 14496)
N, FEE = 359, 5e-6
SOURCES = ('audit_common.py', 'audit_gate.py', 'audit_math.py', 'audit_paths.py', 'audit_tables.py', 'audit.py', 'PROTOCOL_ZH.md')
PLAN = dict(seeds=list(SEEDS), policies=list(POLICIES), baselines=list(BASELINES), rows=N,
    new_groups=27, retained_groups=48, law_batches=54, actual_paths=3231, paired_rows=216,
    paired_class_rows=2160, train_development_rows=36, fee=FEE, budget=18000,
    metric_atol=3e-12, metric_rtol=2e-12, mac_atol=5e-9, mac_rtol=2e-13,
    probability_atol=2e-13, image_atol=2e-11, path_probability_atol=2e-10,
    strict_sign_tolerance=0, independent_pixel_sum='math.fsum', independent_leaf_sum='math.fsum',
    model_rerun=False, scorer_imported=False, rng_transition_replayed=False, old_scores_recomputed_from_images=False)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'Expected regular file: '+str(path))
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            digest.update(block)
    return dict(bytes=path.stat().st_size, sha256=digest.hexdigest())


def read(path):
    return json.loads(Path(path).read_bytes())


def dump(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        stream.write('\n'); stream.flush(); os.fsync(stream.fileno())


def arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {name: archive[name].copy() for name in archive.files}


def closed(root, digest):
    root = Path(root)
    require(identity(root/'MANIFEST.json')['sha256'] == digest, 'Manifest changed: '+str(root))
    wanted = read(root/'MANIFEST.json')
    paths = {p.relative_to(root).as_posix(): p for p in root.rglob('*') if p.is_file() and p != root/'MANIFEST.json'}
    require(set(paths) == set(wanted) and all(not p.is_symlink() for p in root.rglob('*')), 'Unclosed file inventory')
    for name, path in paths.items():
        require(path.resolve().is_relative_to(root.resolve()) and identity(path) == wanted[name], 'Changed member: '+name)
    return wanted


def modes(policy):
    return ('fixed', 'actual') if policy in ('static_T', 'initial_static_T') else ('stochastic', 'greedy', 'actual')


class Checks:
    def __init__(self, root, stream):
        self.root, self.stream, self.count, self.maximum = root, stream, 0, {}

    def condition(self, name, passed, **details):
        self.count += 1
        row = dict(number=self.count, name=name, passed=bool(passed), **details)
        self.stream.write(json.dumps(row, sort_keys=True, allow_nan=False)+'\n')
        self.stream.flush(); os.fsync(self.stream.fileno())
        require(bool(passed), 'Saved audit failed: '+name)

    def numeric(self, name, actual, expected, kind='metric', exact=False):
        a, b = np.asarray(actual), np.asarray(expected)
        valid = a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all()
        error = np.abs(a.astype(np.float64)-b.astype(np.float64)) if valid else None
        atol, rtol = ((PLAN['mac_atol'], PLAN['mac_rtol']) if kind == 'macs' else
                      (PLAN['probability_atol'], 0) if kind == 'probability' else
                      (PLAN['image_atol'], 0) if kind == 'image' else
                      (PLAN['path_probability_atol'], 0) if kind == 'path_probability' else
                      (PLAN['metric_atol'], PLAN['metric_rtol']))
        passed = valid and (np.array_equal(a, b) if exact else np.all(error <= atol+rtol*np.abs(b)))
        maximum = None if error is None else float(error.max(initial=0))
        if maximum is not None:
            self.maximum[kind] = max(self.maximum.get(kind, 0.0), maximum)
        if not passed:
            with (self.root/f'FAILED_{self.count+1:06d}.npz').open('xb') as stream:
                np.savez_compressed(stream, actual=a, expected=b)
        self.condition(name, passed, maximum_error=maximum, exact=exact, atol=atol, rtol=rtol)
