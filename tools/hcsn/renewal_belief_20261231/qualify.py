"""Capture bounded semantic qualification separately from scientific task scores."""
from pathlib import Path
import argparse
import hashlib
import io
import json
import time
import unittest

from .model import RUNTIME_ID

ROOT=Path(__file__).resolve().parents[3]


def hashes():
    paths=list(Path(__file__).parent.glob("*.py"))+[ROOT/"tools/hcsn/numeric_belief_20261231/model.py"]
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}


def run(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    before=hashes();begin=time.monotonic();stream=io.StringIO()
    suite=unittest.defaultTestLoader.loadTestsFromName("tools.hcsn.renewal_belief_20261231.test_model")
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    (output/"TESTS.log").write_text(stream.getvalue())
    record=dict(schema="hepta.renewal-semantic-qualification.v1",tests_run=result.testsRun,
        failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),
        all_tests_passed=result.wasSuccessful(),source_unchanged=before==hashes(),
        source_hashes=before,runtime_id=RUNTIME_ID,elapsed_seconds=time.monotonic()-begin,
        full_matrix_fraction_oracle=True,cold_process_required=True,
        scientific_samples=0,new_candidate_task_scores=0,native_calls=0,
        training_or_optimization_steps=0,production_adoption=False)
    (output/"QUALIFICATION.json").write_text(json.dumps(record,indent=2,sort_keys=True)+"\n")
    print(json.dumps(record,sort_keys=True),flush=True)
    if not result.wasSuccessful() or before!=hashes():raise SystemExit(1)


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("output")
    run(parser.parse_args().output)
