#!/usr/bin/env python3
"""Package a reviewed replay revision into a self-contained, offline cloud entry."""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import re

SOURCE_SHA = "03cf5c75d4b2c3fd936f0ab7934cd9b0aa20afc54be03f05e9966fedcbf9e05a"
RESULT_SHA = "18b8a3c942e6256028e4dde7d5dc40d5a55a4f23bf7fb15feeabb17f48deb86b"
PROTOCOL_SHA = "48c19bf2ca98c5666b9a07d96784b5627715ccda4c7807fc86b150910d118194"
REQUEST_ID = "ce99-cell-qualification-replay-20261229-v1"

ENTRY = '''
import base64
import contextlib
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import time
import traceback
import unittest
import zipfile

for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
root = Path.cwd() / "qualification-replay-evidence"
root.mkdir(exist_ok=False)
manifest = dict(schema="hepta.qualification-replay-execution.v1", request_id=REQUEST_ID,
                replay_commit=REPLAY_COMMIT, original_commit="8bab0eae0c975322ba5e0313734268f72fa3f01b",
                replay_started=False, interval_started=False, overall_consistent=False,
                new_worlds=0, new_alpha=0, original_history_recovered=False, adoption_changed=False)
started, failure = time.monotonic(), None
try:
    for name, record in FILES.items():
        if name == "inputs/original_results.json":
            if record.get("encoding") != "gzip+base64":
                raise ValueError("reference data transport encoding")
            data = gzip.decompress(base64.b64decode(record["data_base64"], validate=True))
        else:
            data = record["content"].encode("utf-8")
        if hashlib.sha256(data).hexdigest() != record["sha256"]:
            raise ValueError("packaged input identity mismatch: " + name)
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    sys.path.insert(0, str(root / "frozen"))
    import replay_observer
    import interval_verify
    import test_interval_verify
    test_log = io.StringIO()
    tests = unittest.defaultTestLoader.loadTestsFromModule(test_interval_verify)
    checked = unittest.TextTestRunner(stream=test_log, verbosity=2).run(tests)
    (root / "unit-tests.txt").write_text(test_log.getvalue())
    manifest["unit_tests"] = dict(count=checked.testsRun, successful=checked.wasSuccessful(),
                                   failures=len(checked.failures), errors=len(checked.errors))
    if checked.testsRun != 8 or not checked.wasSuccessful():
        raise RuntimeError("independent arithmetic checks failed")
    manifest["replay_started"] = True
    manifest["replay"] = replay_observer.run_replay(root / "inputs/topology_experiment.py",
                root / "inputs/original_results.json", root / "observations")
    index = root / "observations/WITNESS_INDEX.json"
    if index.exists():
        manifest["interval_started"] = True
        manifest["intervals"] = interval_verify.verify_all(index,
                    root / "inputs/original_results.json", root / "intervals")
    manifest["overall_consistent"] = bool(manifest["replay"]["completed"]
        and manifest["replay"]["exact_reference_reproduction"]
        and manifest["replay"]["source_bytes_unchanged"]
        and manifest.get("intervals", {}).get("all_checks_certified", False))
except BaseException as error:
    failure = error
    manifest["failure"] = dict(type=type(error).__name__, message=str(error))
    (root / "failure.txt").write_text(traceback.format_exc())
finally:
    manifest["elapsed_seconds"] = time.monotonic() - started
    manifest["source_inputs_unchanged"] = all((root / name).is_file()
        and hashlib.sha256((root / name).read_bytes()).hexdigest() == record["sha256"]
        for name, record in FILES.items())
    manifest["retained_files"] = {str(path.relative_to(root)): dict(bytes=path.stat().st_size,
        sha256=hashlib.sha256(path.read_bytes()).hexdigest()) for path in sorted(root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts}
    (root / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\\n")
    artifact = Path.cwd() / "qualification-replay-evidence.zip"
    with zipfile.ZipFile(artifact, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(root.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                archive.write(path, str(path.relative_to(root)))
    size = artifact.stat().st_size
    print(json.dumps(dict(request_id=REQUEST_ID, artifact=artifact.name, bytes=size,
        sha256=hashlib.sha256(artifact.read_bytes()).hexdigest(), within_32_mib=size <= 33554432,
        overall_consistent=manifest["overall_consistent"], failure=manifest.get("failure"))))
if failure is not None:
    raise failure
if not manifest["overall_consistent"]:
    raise SystemExit(2)
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--original-protocol", required=True, type=Path)
    parser.add_argument("--replay-commit", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.replay_commit):
        parser.error("a reviewed, frozen replay commit is required")
    if args.output.exists():
        parser.error("refusing to overwrite a cloud wrapper")
    paths = {"inputs/topology_experiment.py": (args.source, SOURCE_SHA),
             "inputs/original_results.json": (args.reference, RESULT_SHA),
             "inputs/ORIGINAL_PROTOCOL.md": (args.original_protocol, PROTOCOL_SHA)}
    package = Path(__file__).parent
    for name in ("replay_observer.py", "interval_verify.py", "test_interval_verify.py",
                 "build_cloud_wrapper.py", "PROTOCOL.md"):
        paths["frozen/" + name] = (package / name, None)
    files = {}
    for name, (path, pin) in paths.items():
        data = path.read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if pin is not None and actual != pin:
            raise ValueError("original input hash mismatch: " + name)
        git_blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        files[name] = dict(content=data.decode("utf-8"), sha256=actual,
                           git_blob_sha1=git_blob, bytes=len(data))
        if name == "inputs/original_results.json":
            packed = gzip.compress(data, compresslevel=9, mtime=0)
            if gzip.decompress(packed) != data:
                raise ValueError("reference data transport roundtrip mismatch")
            del files[name]["content"]
            files[name].update(encoding="gzip+base64", data_base64=base64.b64encode(packed).decode("ascii"))
    wrapper = ("# Frozen observation and numerical replay; no new campaign.\n"
               + "REPLAY_COMMIT = " + repr(args.replay_commit) + "\n"
               + "REQUEST_ID = " + repr(REQUEST_ID) + "\n"
               + "FILES = " + repr(files) + "\n" + ENTRY)
    compile(wrapper, str(args.output), "exec")
    args.output.write_text(wrapper)
    print(json.dumps(dict(wrapper=str(args.output), bytes=args.output.stat().st_size,
                         sha256=hashlib.sha256(args.output.read_bytes()).hexdigest(),
                         replay_commit=args.replay_commit, request_id=REQUEST_ID)))


if __name__ == "__main__":
    main()
