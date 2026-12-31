"""Execute immutable official helper functions against independent exact oracles.

Recreated after temporary-filesystem loss; this run has its own source/result
identity and does not reconstruct the missing earlier raw report.
"""
import ast
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import platform
import time

ROOT = Path(__file__).resolve().parent
PIN = '6f390e8034035280fdc8fd9d7ed673a80feac425e7569479b02999686f260fcc'


def exact_ridge(keys, targets, penalty, weights=None):
    """Independent primal normal equations, solved by exact Gauss-Jordan."""
    k = [[F(x) for x in row] for row in keys]
    y = [F(x) for x in targets]
    w = [F(1)] * len(k) if weights is None else [F(x) for x in weights]
    d = len(k[0])
    a = [[sum(w[n] * k[n][i] * k[n][j] for n in range(len(k)))
          + (F(penalty) if i == j else 0) for j in range(d)]
         + [sum(w[n] * k[n][i] * y[n] for n in range(len(k)))] for i in range(d)]
    for i in range(d):
        pivot = next(j for j in range(i, d) if a[j][i])
        a[i], a[pivot] = a[pivot], a[i]
        divisor = a[i][i]
        a[i] = [x / divisor for x in a[i]]
        for j in range(d):
            if i != j:
                q = a[j][i]
                a[j] = [x - q * z for x, z in zip(a[j], a[i])]
    return [row[-1] for row in a]


def main():
    started = time.perf_counter()
    source = ROOT / 'official/single_row_eos_patch.py'
    raw = source.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PIN
    parsed = ast.parse(raw)
    names = {'fit_ridge', 'fit_eos_row', 'greedy_path'}
    funcs = [n for n in parsed.body if isinstance(n, ast.FunctionDef) and n.name in names]
    assert len(funcs) == len(names)
    module = ast.Module(body=funcs, type_ignores=[])
    namespace = {'math': math}
    exec(compile(module, str(source), 'exec'), namespace)
    cases = [
        ('orthogonal', [[1, 0], [0, 1]], [2, -3], 1, None),
        ('rank_deficient', [[1, 1]] * 10, [1] * 10, 1, None),
        ('weighted', [[1, 0], [0, 3]], [2, 4.5], 1, [4, 4]),
        ('zero_target', [[1, 2], [-2, 1]], [0, 0], 3, None),
    ]
    results = []
    for name, keys, targets, penalty, weights in cases:
        expected = exact_ridge(keys, targets, penalty, weights)
        got = namespace['fit_ridge'](keys, targets, penalty, weights)
        error = max(abs(a - float(b)) for a, b in zip(got, expected))
        assert error < 1e-12, (name, got, expected)
        results.append({'name': name, 'expected_fraction': [str(x) for x in expected],
                        'actual': got, 'max_absolute_error': error, 'passed': True})
    update = namespace['fit_eos_row']([[[1.0]] * 9], [[1.0]], [0.0])
    assert abs(update[0] - float(F(11, 60))) < 1e-12
    states = [[1., 0.], [0., 1.], [1., 0.]]
    head = [[1., 0.], [0., 1.], [-1., -1.]]
    original = namespace['greedy_path'](states, head, 2)
    edited = namespace['greedy_path'](states, head, 2, [0., 3.])
    assert original == [0, 1, 0] and edited == [0]
    rejects = []
    for name, call in [
        ('nonpositive_penalty', lambda: namespace['fit_ridge']([[1]], [1], 0)),
        ('wrong_earlier_count', lambda: namespace['fit_eos_row']([[[1.0]] * 8], [[1.0]], [0.0])),
    ]:
        try:
            call()
        except ValueError:
            rejects.append({'name': name, 'rejected': True})
        else:
            raise AssertionError(name)
    report = {
        'schema': 'hepta.wsp.eos-official-helper-recovery-qualification.v1',
        'completed_at_utc': datetime.now(timezone.utc).isoformat(),
        'source_commit': '83252b7120c8e219239e426214184c7df49f56b0',
        'official_source_sha256': PIN,
        'official_git_blob_sha1': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest(),
        'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'python': platform.python_version(), 'new_execution_after_temporary_filesystem_loss': True,
        'original_missing_report_reconstructed': False,
        'official_functions_unmodified': True, 'ridge_cases': results,
        'soft_preservation_control': {'expected_fraction': '11/60', 'actual_early_change': update[0],
            'meaning': 'zero-change targets are penalized soft constraints, not exact null-space constraints'},
        'fixed_prefix_greedy_control': {'original': original, 'edited': edited, 'passed': True},
        'invalid_input_controls': rejects,
        'model_loads': 0, 'model_forwards': 0, 'backward_passes': 0, 'optimizer_steps': 0,
        'paper_benchmark_reproduced': False,
        'elapsed_seconds': time.perf_counter() - started, 'status': 'passed',
    }
    (ROOT / 'RESULT.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'status': report['status'], 'ridge_cases': len(results),
                      'model_forwards': 0, 'elapsed_seconds': report['elapsed_seconds']}))


if __name__ == '__main__':
    main()
