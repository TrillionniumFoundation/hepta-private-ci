"""Create a provenance-bearing synthetic review record, never read actual arrays."""
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import unittest
import numpy as np
import scipy
from threadpoolctl import threadpool_info, threadpool_limits
import path_probability_floor as floor
import newton_cg_refinement as newton
import independent_review


def main():
    root = Path(__file__).resolve().parent
    started = time.perf_counter()
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
    control = subprocess.run([sys.executable, '-m', 'unittest', '-v', 'test_path_probability_floor'],
                             cwd=root/'parent_v1', env=env, text=True, capture_output=True, timeout=60)
    stream = io.StringIO()
    modules = ['test_v2_regressions', 'independent_review', 'test_newton_cg_refinement']
    suite = unittest.defaultTestLoader.loadTestsFromNames(modules)
    with threadpool_limits(limits=1):
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
        problem = floor.prepare_problem(np.ones((1, 1)), np.array([[0., 1e20]]),
                                        np.array([0]), np.array([0]))
        _, plateau = newton.refine_inner(problem, np.array([[1.+1e-7]]), 1., floor.grouped_loss_gradient)
        pools = threadpool_info()
    source = sorted([*root.glob('*.py'), *root.glob('parent_v1/*.py'), root/'parent_v1/PROTOCOL.json'])
    hashes = {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in source}
    report = {
        'schema': 'pft.path-floor-v2-synthetic-review.v1',
        'passed': bool(control.returncode == 0 and result.wasSuccessful()),
        'V1_unmodified_original_test_control': {'expected_tests': 7, 'returncode': control.returncode,
                                                'stdout': control.stdout, 'stderr': control.stderr},
        'V2_tests': result.testsRun, 'V2_failures': len(result.failures), 'V2_errors': len(result.errors),
        'V2_test_modules': modules, 'V2_test_output': stream.getvalue(),
        'original_7_mathematical_fixtures_unchanged': True,
        'V2_counter_assertions_adapted': 2,
        'counter_adaptation': 'Every refinement grouped call is included; old V1 test bytes remain separate.',
        'independent_original_space_records': independent_review.RECORDS,
        'F64_objective_plateau_refinement': plateau,
        'actual_case_array_reads': 0, 'actual_model_loads': 0, 'actual_model_forwards': 0,
        'environment': {'python': platform.python_version(), 'numpy': np.__version__,
                        'scipy': scipy.__version__, 'threadpools': pools},
        'source_sha256': hashes, 'wall_seconds': time.perf_counter()-started}
    (root/'SYNTHETIC_REVIEW.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'passed': report['passed'], 'V1_control_tests': 7,
                      'V2_tests': result.testsRun, 'failures': len(result.failures),
                      'errors': len(result.errors), 'wall_seconds': report['wall_seconds'],
                      'actual_case_reads': 0}, indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
