"""Record actual test calls without changing the model's numerical operations."""

import collections
import functools
import hashlib
import importlib
import io
import json
import platform
import sys
import time
import unittest
from pathlib import Path

import numpy as np


def main():
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root / "repo/scripts"))
    models = importlib.import_module("hepta_pred1.models")
    tests = importlib.import_module("hepta_pred1.test_models")
    cells = importlib.import_module("hepta_cells.cfc")
    owner_tests = importlib.import_module("hepta_cells.test_dependency_integration")
    counts = collections.Counter()
    for name in ("__init__", "loss_and_grads", "fit_step", "forward", "observe", "predict_from_state", "save"):
        original = getattr(models.Model, name)

        def instrument(method, method_name):
            @functools.wraps(method)
            def counted(*args, **kwargs):
                label = type(args[0]).__name__ + "." + method_name
                counts[label + ".attempted"] += 1
                value = method(*args, **kwargs)
                counts[label + ".returned"] += 1
                return value

            return counted

        setattr(models.Model, name, instrument(original, name))
    for name in ("__init__", "loss_and_grads"):
        setattr(cells.CfCModel, name, instrument(getattr(cells.CfCModel, name), name))
    names = sys.argv[2:]
    if names:
        suite = unittest.TestSuite(tests.ModelTests(name) for name in names)
    else:
        suite = unittest.TestSuite(
            unittest.defaultTestLoader.loadTestsFromModule(module)
            for module in (tests, owner_tests)
        )
    stream = io.StringIO()
    started = time.perf_counter()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    elapsed = time.perf_counter() - started
    evidence = root / "evidence"
    (evidence / (sys.argv[1] + ".log")).write_text(stream.getvalue())
    metadata = {
        "schema": "hepta.pred1.instrumented-tests.v1",
        "python": platform.python_version(),
        "numpy": np.__version__,
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "success": result.wasSuccessful(),
        "test_names_filter": names,
        "wall_seconds": elapsed,
        "model_method_calls": dict(sorted(counts.items())),
        "source_sha256": {
            str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [root / "repo/scripts/hepta_pred1/models.py", root / "repo/scripts/hepta_pred1/test_models.py", root / "repo/scripts/hepta_cells/cfc.py", root / "repo/scripts/hepta_cells/test_dependency_integration.py", Path(__file__)]
        },
        "scope": "Regression validation; toy training inside the existing tests is not an independent efficacy campaign.",
    }
    (evidence / (sys.argv[1] + ".json")).write_text(json.dumps(metadata, indent=2) + "\n")
    print(json.dumps(metadata))
    sys.exit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
