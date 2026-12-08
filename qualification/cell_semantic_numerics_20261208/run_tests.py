"""Focused semantic regressions and the existing non-temporal owner contract."""

import hashlib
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
    from hepta_cells.semantic import LocalHead, LocalObjective
    from hepta_cells.test_dependency_integration import DependencyIntegrationTests, SemanticObjectiveTests

    calls = {"loss_attempted": 0, "loss_returned": 0, "head_gradient_step_attempted": 0}
    original_loss, original_step = LocalObjective.loss_and_gradient, LocalHead.gradient_step

    def counted_loss(*args, **kwargs):
        calls["loss_attempted"] += 1
        value = original_loss(*args, **kwargs)
        calls["loss_returned"] += 1
        return value

    def counted_step(*args, **kwargs):
        calls["head_gradient_step_attempted"] += 1
        return original_step(*args, **kwargs)

    LocalObjective.loss_and_gradient = counted_loss
    LocalHead.gradient_step = counted_step
    suite = unittest.TestSuite([
        unittest.defaultTestLoader.loadTestsFromTestCase(SemanticObjectiveTests),
        DependencyIntegrationTests("test_non_temporal_population_executes_and_cold_replays"),
    ])
    stream = io.StringIO()
    started = time.perf_counter()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    elapsed = time.perf_counter() - started
    evidence = root / "evidence"
    (evidence / (sys.argv[1] + ".log")).write_text(stream.getvalue())
    sources = [root / "repo/scripts/hepta_cells/semantic.py", root / "repo/scripts/hepta_cells/test_dependency_integration.py", Path(__file__)]
    report = {"schema": "hepta.semantic-objective-focused-tests.v1", "python": platform.python_version(), "numpy": np.__version__,
              "tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors), "skipped": len(result.skipped),
              "success": result.wasSuccessful(), "wall_seconds": elapsed, "calls": calls,
              "source_sha256": {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
              "scope": "Seven objective tests and existing SQLite owner execution/replay; no temporal training rerun. Owner test uses three identity-feature callback calls, not LLM forwards."}
    (evidence / (sys.argv[1] + ".json")).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    sys.exit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
