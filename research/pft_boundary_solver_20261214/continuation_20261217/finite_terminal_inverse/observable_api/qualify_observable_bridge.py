"""Freeze-aware first execution; never overwrites a previous receipt directory."""
import argparse
import datetime
import hashlib
import importlib
import io
import json
from pathlib import Path
import platform
import sys
import time
import unittest

CORE_SHA256 = "60ca057733951f8eddb1585a275b4a312a90b212cdeba7bee1f95b862d3f79a5"


def identity(path):
    data = path.read_bytes()
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
            "git_blob_sha1":hashlib.sha1(("blob "+str(len(data))+"\0").encode()+data).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--core-directory",required=True)
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    core = Path(args.core_directory).resolve()/"finite_cell_bridge.py"
    output = Path(args.output).resolve()
    output.mkdir(parents=True,exist_ok=False)
    freeze_path = here/"SOURCE_FREEZE.json"
    freeze = json.loads(freeze_path.read_text())
    files = {name:here/name for name in freeze["sources"]}
    files["finite_cell_bridge.py"] = core
    before = {name:identity(path) for name,path in files.items()}
    if before["finite_cell_bridge.py"]["sha256"] != CORE_SHA256:
        raise ValueError("frozen terminal core changed")
    if before != freeze["sources"]:
        raise ValueError("source freeze does not match exact files")
    for path in files.values():
        compile(path.read_bytes(),str(path),"exec")
    sys.path.insert(0,str(core.parent))
    sys.path.insert(0,str(here))
    api = importlib.import_module("observable_cell_bridge")
    baseline = importlib.import_module("finite_cell_bridge")
    if Path(baseline.__file__).resolve() != core:
        raise ValueError("imported terminal core is not the pinned original path")
    tests = importlib.import_module("test_observable_cell_bridge")
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(tests.ObservableBridgeTests)
    log = io.StringIO()
    started = time.perf_counter()
    result = unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    elapsed = time.perf_counter()-started
    after = {name:identity(path) for name,path in files.items()}
    log_bytes = log.getvalue().encode("utf-8")
    (output/"unittest.log").write_bytes(log_bytes)
    receipt = {
        "schema":"hepta.finite-cell-observable-bridge.api-qualification.v1",
        "attempt":1,
        "finished_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "python":sys.version,"platform":platform.platform(),
        "tests_run":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),
        "skipped":len(result.skipped),"successful":result.wasSuccessful(),
        "sources_unchanged":before==after,"source_before":before,"source_after":after,
        "source_freeze_sha256":hashlib.sha256(freeze_path.read_bytes()).hexdigest(),
        "frozen_core_absolute_path":str(core),
        "imported_core_absolute_path":str(Path(baseline.__file__).resolve()),
        "elapsed_seconds":elapsed,
        "unittest_log_sha256":hashlib.sha256(log_bytes).hexdigest(),
        "observations":tests.OBSERVATIONS,
        "failure_details":[{"test":str(t),"traceback":e} for t,e in result.failures],
        "error_details":[{"test":str(t),"traceback":e} for t,e in result.errors],
        "scope":"Finite exact reference API only; no model call, production execution, physical decentralization or historical weight recovery.",
    }
    (output/"OBSERVABLE_BRIDGE_RECEIPT.json").write_text(
        json.dumps(receipt,sort_keys=True,ensure_ascii=False,indent=2)+"\n")
    print(log.getvalue(),end="")
    print(json.dumps({"successful":result.wasSuccessful(),"tests_run":result.testsRun,
                      "sources_unchanged":before==after,"receipt":str(output/"OBSERVABLE_BRIDGE_RECEIPT.json")}))
    return 0 if result.wasSuccessful() and before==after else 1


if __name__ == "__main__":
    raise SystemExit(main())

