"""Synthetic evaluator checks; zero calls to any scientific actor."""
from pathlib import Path
import argparse
import io
import json
import time
import unittest

from .panel import ROOT
from .protocol import source_hashes


def run(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    before=source_hashes(ROOT);begin=time.monotonic();stream=io.StringIO()
    suite=unittest.defaultTestLoader.loadTestsFromName("tools.hcsn.renewal_belief_evaluation_20261231.test_protocol")
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    (output/"TESTS.log").write_text(stream.getvalue())
    record=dict(schema="hepta.renewal-evaluator-mechanical.v1",tests_run=result.testsRun,
        failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),
        all_tests_passed=result.wasSuccessful(),source_unchanged=before==source_hashes(ROOT),
        source_hashes=before,elapsed_seconds=time.monotonic()-begin,
        synthetic_outputs_only=True,scientific_actor_calls=0,new_scientific_samples=0,
        gradient_steps=0,optimizer_steps=0,production_adoption=False)
    (output/"QUALIFICATION.json").write_text(json.dumps(record,indent=2,sort_keys=True)+"\n")
    print(json.dumps(record,sort_keys=True),flush=True)
    if not result.wasSuccessful() or before!=source_hashes(ROOT):raise SystemExit(1)


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("output")
    run(parser.parse_args().output)
