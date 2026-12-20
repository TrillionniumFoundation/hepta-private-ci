"""Run the fixed numerical fixture under the declared private Colab CPU profile.

This checks transport and functional interoperability; it does not create any
of the formal study's seed-2091..2098 training or confirmation data.
"""
import contextlib
import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tarfile
import time
import traceback
import zipfile

BUNDLE_SHA = "98cc8c9defdb852611722575481c0cfb1cd82c1cda95e38fe25fa62f1256f014"
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"
started = time.perf_counter()
cpu_started = time.process_time()
record = {
    "schema": "hepta.colab-fixed-fixture.v1",
    "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "python": sys.version,
    "pid": os.getpid(),
    "formal_seed_data": False,
    "scope": "functional and transfer qualification of a previously fixed fixture",
    "source_bundle_sha256": BUNDLE_SHA,
}
work = Path.cwd()
result = work / "fixture-result"
source = work / "fixture-source"
log = io.StringIO()
failed = False
try:
    input_root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    bundle = input_root / "macro-fixture-source.zip"
    raw = bundle.read_bytes()
    if hashlib.sha256(raw).hexdigest() != BUNDLE_SHA:
        raise ValueError("private source bundle differs from its external pin")
    source.mkdir(exist_ok=False)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        manifest = json.loads(archive.read("BUNDLE_MANIFEST.json"))
        names = set(manifest["files"]) | {"BUNDLE_MANIFEST.json"}
        if set(archive.namelist()) != names or len(archive.infolist()) != len(names):
            raise ValueError("source bundle inventory differs")
        for relative, identity in manifest["files"].items():
            name = Path(relative)
            if name.is_absolute() or ".." in name.parts:
                raise ValueError("invalid relative source path")
            content = archive.read(relative)
            if len(content) != identity["bytes"] or hashlib.sha256(content).hexdigest() != identity["sha256"]:
                raise ValueError("source member differs: " + relative)
            target = source / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(content)
    module = source / "research/seven_cell_audit_20261220_continuation/learning_method"
    sys.path[:0] = [str(source / "scripts"), str(module)]
    sys.argv = [str(module / "verify_fixture.py"), "--output", str(result)]
    with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        runpy.run_path(sys.argv[0], run_name="__main__")
    import numpy as np
    record["numpy"] = np.__version__
    for relative, identity in manifest["files"].items():
        if hashlib.sha256((source / relative).read_bytes()).hexdigest() != identity["sha256"]:
            raise AssertionError("fixture changed a frozen source")
    origins = {}
    for name, loaded in tuple(sys.modules.items()):
        if name in ("learning_core", "neural_fit", "hepta_pred1") or name.startswith("hepta_pred1."):
            relative = str(Path(loaded.__file__).resolve().relative_to(source.resolve()))
            if relative not in manifest["files"]:
                raise AssertionError("loaded module is outside the frozen inventory")
            origins[name] = relative
    qualification = json.loads((result / "RESULT.json").read_text())
    if qualification["status"] != "PASS":
        raise AssertionError("fixture did not report PASS")
    record.update(status="PASS", qualification=qualification, source_manifest=manifest,
                  loaded_source_origins=origins)
except BaseException as error:
    failed = True
    record.update(status="FAILED", error=repr(error), traceback=traceback.format_exc())
finally:
    record.update(
        ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        wall_seconds_before_packaging=time.perf_counter() - started,
        process_cpu_seconds_before_packaging=time.process_time() - cpu_started,
    )
    with (work / "macro-fixture-report.json").open("x") as stream:
        json.dump(record, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    with (work / "fixture.stdout").open("x") as stream:
        stream.write(log.getvalue())
    with tarfile.open(work / "macro-fixture-evidence.tar.gz", "x:gz") as archive:
        for path in (work / "macro-fixture-report.json", work / "fixture.stdout", result):
            if path.exists():
                archive.add(path, arcname=path.name)
    print(json.dumps({"status": record["status"], "formal_seed_data": False}))
if failed:
    raise SystemExit(1)
