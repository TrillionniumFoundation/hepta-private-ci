"""One bounded run of the reviewed frozen report-schema unit tests."""
from pathlib import Path
import hashlib, io, json, resource, sys, time, unittest
ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
started = time.monotonic()
freeze = json.loads((ROOT / "SOURCE_FREEZE.json").read_text())
def identities():
    rows = []
    for expected in freeze["files"]:
        raw = (ROOT / expected["path"]).read_bytes()
        row = {"path": expected["path"], "bytes": len(raw),
               "sha256": hashlib.sha256(raw).hexdigest()}
        if row != expected:
            raise ValueError("frozen source changed: " + expected["path"])
        rows.append(row)
    return rows
before = identities()
sys.path.insert(0, str(ROOT))
stream = io.StringIO()
suite = unittest.defaultTestLoader.discover(str(ROOT), pattern="test_qualification_success.py", top_level_dir=str(ROOT))
result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
after = identities()
record = {"schema": "ndu.frozen-report-contract.unit-actual.v1",
          "tests_run": result.testsRun, "success": result.wasSuccessful(),
          "failures": [(str(test), trace) for test, trace in result.failures],
          "errors": [(str(test), trace) for test, trace in result.errors],
          "skipped": [(str(test), why) for test, why in result.skipped],
          "source_before": before, "source_after": after,
          "log": stream.getvalue(), "elapsed_seconds": time.monotonic() - started,
          "new_scientific_model_solver_H_calls": 0, "pipeline_dispatched": False,
          "scope": "Pure registered-producer/schema/success-field admission only; no numerical qualification or historical result changed.",
          "memory_cap_bytes": 256 * 1024 * 1024, "cpu_cap_seconds": 20}
record["passed"] = (result.wasSuccessful() and result.testsRun == 8
                    and not result.skipped and before == after)
with (ROOT / "RESULT.json").open("x") as out:
    json.dump(record, out, ensure_ascii=False, indent=2)
    out.write("\n")
print(json.dumps(record, ensure_ascii=False))
raise SystemExit(0 if record["passed"] else 1)
