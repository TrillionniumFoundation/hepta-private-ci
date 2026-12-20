"""Run the published finite fixture through the ordinary private Colab route."""

import contextlib
import datetime
import hashlib
import io
import json
import os
import runpy
import sys
import tarfile
import time
import traceback
import zipfile
from pathlib import Path

BUNDLE_SHA = "66749c57f5447218770c39f9fff8e36eaa52557d1d0cb43ce541c7bac7f60241"
SOURCE_PIN = "29fa42ece419d348843e5467317f7a89734ec44594bdf39d6475313b84d5a524"
SOURCE_COMMIT = "0dad4f37988f4ebfcf4b62f44675d9d020c590da"
PROTOCOL_SHA = "24862179ffe42f080af75df64678b1b43f0b7836d966d7e071d56cfb31c79dd7"
sys.dont_write_bytecode = True
work = Path.cwd()
source = work / "fixture-source"
output = work / "fixture-result"
started, cpu_started = time.perf_counter(), time.process_time()
record = {
    "schema": "hepta.colab-known-noise-fixture.v1",
    "source_manifest_sha256": SOURCE_PIN,
    "publication_commit": SOURCE_COMMIT,
    "source_bundle_sha256": BUNDLE_SHA,
    "formal_training_or_evaluation_data": False,
    "scope": "finite fixture interoperability; simulated native failures only",
    "started_utc": datetime.datetime.now(datetime.UTC).isoformat(),
    "python": sys.version,
}
log, failed = io.StringIO(), False


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


try:
    bundle = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]) / "known-noise-source.zip"
    if sha(bundle) != BUNDLE_SHA:
        raise ValueError("private source bundle differs from its published pin")
    source.mkdir(exist_ok=False)
    with zipfile.ZipFile(bundle) as archive:
        inventory = json.loads(archive.read("BUNDLE_MANIFEST.json"))
        names = set(inventory["files"]) | {"BUNDLE_MANIFEST.json"}
        if set(archive.namelist()) != names or len(archive.infolist()) != len(names):
            raise ValueError("source inventory differs")
        for relative, identity in inventory["files"].items():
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
    manifest = source / "SOURCE_MANIFEST.json"
    if sha(manifest) != SOURCE_PIN:
        raise ValueError("source manifest differs")
    declared = json.loads(manifest.read_text())
    expected = {"SOURCE_MANIFEST.json", "LICENSE"} | {
        "source/" + name for name in declared["files"]
    }
    if (
        declared["publication_commit"] != SOURCE_COMMIT
        or len(declared["files"]) != 17
        or set(inventory["files"]) != expected
        or sha(source / "source/protocol.json") != PROTOCOL_SHA
    ):
        raise ValueError("published source closure or protocol differs")
    entry = source / "source/run.py"
    sys.argv = [
        str(entry), "fixture", "--manifest", str(manifest),
        "--source-pin", SOURCE_PIN, "--output", str(output),
        "--authorized-fixture",
    ]
    record["scientific_argv"] = list(sys.argv)
    with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        runpy.run_path(str(entry), run_name="__main__")
    for relative, identity in inventory["files"].items():
        if sha(source / relative) != identity["sha256"]:
            raise AssertionError("fixture changed a frozen input")
    run = json.loads((output / "runs/fixture/RUN.json").read_text())
    if run["status"] != "PASS" or run["source_pin"] != SOURCE_PIN:
        raise AssertionError("fixture did not complete successfully")
    record.update(status="PASS", qualification=run,
                  run_sha256=sha(output / "runs/fixture/RUN.json"))
except BaseException as error:
    failed = True
    record.update(status="FAILED", error=repr(error), traceback=traceback.format_exc())
finally:
    record.update(
        ended_utc=datetime.datetime.now(datetime.UTC).isoformat(),
        wall_seconds_before_packaging=time.perf_counter() - started,
        process_cpu_seconds_before_packaging=time.process_time() - cpu_started,
    )
    with (work / "known-noise-fixture-report.json").open("x") as stream:
        json.dump(record, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    with (work / "fixture.stdout").open("x") as stream:
        stream.write(log.getvalue())
    with tarfile.open(work / "known-noise-fixture-evidence.tar.gz", "x:gz") as archive:
        for path in (work / "known-noise-fixture-report.json", work / "fixture.stdout", output):
            if path.exists():
                archive.add(path, arcname=path.name)
    print(json.dumps({"status": record["status"], "formal_data_generated": False}))
if failed:
    raise SystemExit(1)
