"""Record focused mechanical qualification separately from scientific evaluation."""
import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import time
import unittest

from ..numeric_belief_20261231 import compiler as base_compiler
from ..numeric_belief_20261231 import model as base_model
from .compiler import compile_profile


def source_hashes():
    package = Path(__file__).resolve().parent
    root = package.parents[2]
    paths = list(package.glob("*.py"))+[Path(base_compiler.__file__),Path(base_model.__file__)]
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}


def qualify(output):
    output = Path(output).resolve()
    output.mkdir(parents=True,exist_ok=False)
    before = source_hashes()
    candidate, specification = compile_profile()
    start_utc = datetime.now(timezone.utc).isoformat()
    start = time.monotonic()
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromName("tools.hcsn.dyadic_spike_belief_20261231.test_dyadic")
    result = unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    elapsed = time.monotonic()-start
    after = source_hashes()
    log = stream.getvalue().encode()
    (output/"TESTS.log").write_bytes(log)
    record = dict(schema="hepta.dyadic-static-spike-mechanical-qualification.v1",
        started_utc=start_utc,elapsed_seconds=elapsed,
        tests_run=result.testsRun,failures=len(result.failures),errors=len(result.errors),skips=len(result.skipped),
        passed=result.wasSuccessful() and before==after,source_unchanged=before==after,
        source_hashes=before,source_hashes_after=after,
        tests_log_sha256=hashlib.sha256(log).hexdigest(),candidate_model=candidate.identity,
        parent_model=candidate.parent,runtime_id=base_model.RUNTIME_ID,
        raw_f32_sha256=specification["raw_f32_sha256"],task_score_evaluations=0,
        exact_finite_path_enumeration_is_semantic_unit_check=True,
        new_random_samples=0,gradient_steps=0,optimizer_steps=0,production_adoption=False)
    (output/"QUALIFICATION.json").write_text(json.dumps(record,sort_keys=True,indent=2)+"\n")
    print(json.dumps(record,sort_keys=True),flush=True)
    if not record["passed"]:raise SystemExit(1)
    return record


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True)
    qualify(parser.parse_args().output)
