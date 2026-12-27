"""Retain a fresh numerical qualification receipt; never overwrite a run."""
import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import platform
import subprocess
import time
import unittest
import numpy as np
import scipy
import preserved
import test_preserved


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    output = io.StringIO()
    begin = time.perf_counter()
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_preserved)
    result = unittest.TextTestRunner(stream=output, verbosity=2).run(suite)
    elapsed = time.perf_counter() - begin
    here = Path(__file__).resolve().parent
    sources = dict(preserved.source_manifest())
    for name in ('test_preserved.py', 'qualify.py'):
        sources[str((here / name).relative_to(preserved.BASE))] = hashlib.sha256((here / name).read_bytes()).hexdigest()
    report = dict(schema='hepta.hcsn.sequential-preserved-edit.qualification.v1',
        recorded_at_utc=datetime.now(timezone.utc).isoformat(),
        base_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=here, text=True).strip(),
        source_hashes=sources, passed=result.wasSuccessful(), tests=result.testsRun,
        failures=len(result.failures), errors=len(result.errors), skipped=len(result.skipped),
        environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
        unittest_wall_seconds=elapsed, test_log=output.getvalue(), observations=test_preserved.OBSERVATIONS,
        scope=dict(real_dataset_examples=0, task='deterministic moving-implicit synthetic fixtures',
                   learned_internal_targets=False, production_store=False,
                   timing='test execution only; not a training-time comparison',
                   evaluator_contract='caller owns fixed replay panel and version stamps'))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write('\n')
    print(json.dumps(dict(passed=report['passed'], tests=result.testsRun, output=str(args.output))))
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
