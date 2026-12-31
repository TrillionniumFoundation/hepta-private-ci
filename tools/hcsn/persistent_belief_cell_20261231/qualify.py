"""Write source-bound lifecycle-test evidence without changing active deployments."""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import time
import unittest

from ..numeric_belief_20261231.compiler import compile_bank, replace_component
from . import owner, test_owner


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parents[3]
    dependencies = [Path(__file__), Path(owner.__file__), Path(test_owner.__file__),
        Path(owner.leased.__file__), Path(owner.numeric.__file__), Path(owner.regime.__file__),
        root/"tools/hcsn/numeric_belief_20261231/compiler.py"]
    before = {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in dependencies}
    started = datetime.now(timezone.utc).isoformat()
    clock = time.perf_counter()
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_owner)
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    elapsed = time.perf_counter()-clock
    after = {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
             for path in dependencies}
    (args.output/"TESTS.log").write_text(stream.getvalue())
    base, _ = compile_bank((.6,), (.125,))
    candidate, _ = replace_component(base, 0, reliability=.75)
    (args.output/"calibration_base.npz").write_bytes(base.dumps())
    (args.output/"calibration_candidate.npz").write_bytes(candidate.dumps())
    record = dict(schema="hepta.persistent-belief-qualification.v1", started_utc=started,
        elapsed_seconds=elapsed, command="python -m tools.hcsn.persistent_belief_cell_20261231.qualify --output NEW_DIRECTORY",
        tests_run=result.testsRun, failures=len(result.failures), errors=len(result.errors),
        skipped=len(result.skipped), passed=result.wasSuccessful() and before == after,
        source_sha256=after, sources_unchanged_during_tests=before == after,
        owner_runtime_id=owner.OWNER_RUNTIME_ID, runtime_profile=owner.RUNTIME_PROFILE,
        numeric_runtime_id=owner.numeric.RUNTIME_ID, regime_runtime_id=owner.regime.RUNTIME_ID,
        calibration_fixture=dict(base_model=base.identity, candidate_model=candidate.identity,
            evaluation=asdict(test_owner.calibration_evaluator(base, candidate)),
            origin="explicit reliability correction for a completely specified finite HMM",
            oracle="exact sum over 16 observation and 16 hidden paths; no fitting",
            retention="normalization only, not old-skill task retention",
            populations=1, independent_random_samples=0),
        coverage=["exact leased-parent frontier division", "independent persisted child identities",
            "cold subprocess consumes adopted model", "old leases stay pinned", "new epoch rollback",
            "nested ancestry replay", "failed replay leaves no session", "duplicate event idempotence",
            "historical receipt scope", "atomic adoption with competing writers",
            "real process exit after event insert before state update", "explicit numeric/regime codecs"],
        shared_sqlite_database=True, distributed_ownership=False, external_device_actions=0,
        native_hia_calls=0, production_activation=False, full_rsi_closed=False)
    record["artifacts"] = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                           for path in sorted(args.output.iterdir()) if path.is_file()}
    (args.output/"RESULT.json").write_text(json.dumps(record, ensure_ascii=False, indent=2)+"\n")
    print(json.dumps({key: record[key] for key in
        ("tests_run", "failures", "errors", "passed", "owner_runtime_id")}, indent=2))
    raise SystemExit(0 if record["passed"] else 1)


if __name__ == "__main__":
    main()
