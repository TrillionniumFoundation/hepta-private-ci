"""Run one predeclared seed shard under the private Colab CPU profile.

Both source and configuration are declared private inputs with external hashes.
This entry fits three cases and never seals, calibrates, or confirms them.
"""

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

PROTOCOL_SHA = "8c39225df18c2580ee0d712e44fa9fb0a0c97fb73048530fcbf75602c1192c56"
SOURCE_PIN = "b8e8bf6612b6b003bf0a6d436d09d65c2744a5369682fb2648b0d314460f1e33"
SOURCE_COMMIT = "44083cfacf113ea55df9f14cbfefb1842543ec83"
REL = Path("research/seven_cell_audit_20261220_continuation/learning_method")
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"
sys.dont_write_bytecode = True
started, cpu_started = time.perf_counter(), time.process_time()
work = Path.cwd()
root = work / "fit-root"
log = io.StringIO()
record = {
    "schema": "hepta.colab-macro-fit.v1",
    "python": sys.version,
    "pid": os.getpid(),
    "started_utc": datetime.datetime.now(datetime.UTC).isoformat(),
    "scope": "one predeclared seed and three correlations; fit only",
    "calibration_or_confirmation_performed": False,
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


try:
    inputs = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    config_path = inputs / "macro-fit-job.json"
    config = json.loads(config_path.read_text())
    required = {
        "schema",
        "request_id",
        "source_bundle_sha256",
        "source_manifest_sha256",
        "source_publication_commit",
        "seed_index",
        "seed",
        "case_indices",
        "stage",
    }
    if set(config) != required or config["schema"] != "hepta.colab-macro-fit-job.v1":
        raise ValueError("job configuration schema differs")
    index = config["seed_index"]
    if type(index) is not int or not 0 <= index < 8:
        raise ValueError("seed index is outside the fixed study")
    if (
        config["stage"] != "fit"
        or config["seed"] != 2026122091 + index
        or config["case_indices"] != list(range(3 * index, 3 * index + 3))
        or config["request_id"] != f"cell-1d6d-macro-fit-20261220-seed{index}-v1"
        or config["source_manifest_sha256"] != SOURCE_PIN
        or config["source_publication_commit"] != SOURCE_COMMIT
    ):
        raise ValueError("job differs from the declared seed shard")
    record.update(configuration=config, configuration_sha256=sha(config_path))
    bundle = inputs / "macro-fit-source.zip"
    if sha(bundle) != config["source_bundle_sha256"]:
        raise ValueError("source archive differs from its external binding")
    root.mkdir(exist_ok=False)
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
            if (
                len(content) != identity["bytes"]
                or hashlib.sha256(content).hexdigest() != identity["sha256"]
            ):
                raise ValueError("source member differs: " + relative)
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(content)
    if sha(root / "SOURCE_MANIFEST.json") != SOURCE_PIN:
        raise ValueError("source manifest differs from the published wrapper")
    manifest = json.loads((root / "SOURCE_MANIFEST.json").read_text())
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    if (
        manifest["fixture"]
        or manifest["publication_commit"] != SOURCE_COMMIT
        or manifest["source_protocol_sha256"] != PROTOCOL_SHA
        or sha(root / "source" / REL / "protocol.json") != PROTOCOL_SHA
        or sha(root / "PROTOCOL.json") != manifest["run_protocol_sha256"]
        or protocol["seeds"] != list(range(2026122091, 2026122099))
        or protocol["case_count"] != 24
    ):
        raise ValueError("published formal protocol differs")
    expected = {
        "SOURCE_MANIFEST.json",
        "PROTOCOL.json",
        "INITIALIZATION.json",
        "LICENSE",
    }
    expected |= {"source/" + name for name in manifest["files"]}
    if set(inventory["files"]) != expected:
        raise ValueError("bundle contains unexpected state or data")
    entry = root / "source" / REL / "run.py"
    sys.argv = [
        str(entry),
        "fit",
        "--root",
        str(root),
        "--source-pin",
        SOURCE_PIN,
        "--seed-index",
        str(index),
    ]
    record["scientific_argv"] = list(sys.argv)
    with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        runpy.run_path(str(entry), run_name="__main__")
    for relative, identity in inventory["files"].items():
        if sha(root / relative) != identity["sha256"]:
            raise AssertionError("fit changed a frozen input")
    label = "-".join(str(i) for i in config["case_indices"])
    invocation_path = root / "FIT_RUNS" / ("cases-" + label + ".json")
    invocation = json.loads(invocation_path.read_text())
    if (
        invocation["status"] != "completed"
        or invocation["source_pin"] != SOURCE_PIN
        or invocation["case_indices"] != config["case_indices"]
        or invocation["costs"]["casework_training_dense_mac"] != 364237596
    ):
        raise AssertionError("fit invocation differs from the preset")
    if {p.name for p in (root / "cases").iterdir()} != {
        f"{config['seed']}-{j}" for j in range(3)
    }:
        raise AssertionError("unexpected fit case set")
    forbidden = (
        "CANDIDATE_SEAL.json",
        "CALIBRATION_SEAL.json",
        "RESULT.json",
        "calibration",
        "confirmation",
    )
    if any((root / name).exists() for name in forbidden):
        raise AssertionError("a later study phase was unexpectedly executed")
    record.update(
        status="PASS",
        invocation_sha256=sha(invocation_path),
        cases=invocation["cases"],
        completed_costs=invocation["costs"],
        imported_sources=invocation["imported_sources"],
        numpy=sys.modules["numpy"].__version__,
    )
except BaseException as error:
    record.update(status="FAILED", error=repr(error), traceback=traceback.format_exc())
    raise
finally:
    record.update(
        ended_utc=datetime.datetime.now(datetime.UTC).isoformat(),
        wall_seconds_before_packaging=time.perf_counter() - started,
        process_cpu_seconds_before_packaging=time.process_time() - cpu_started,
    )
    with (work / "macro-fit-report.json").open("x") as stream:
        json.dump(record, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    (work / "fit.stdout").write_text(log.getvalue())
    with tarfile.open(work / "macro-fit-evidence.tar.gz", "x:gz") as archive:
        for path in (work / "macro-fit-report.json", work / "fit.stdout"):
            archive.add(path, arcname=path.name)
        if root.exists():
            for path in sorted(root.iterdir()):
                if path.name not in ("source", "LICENSE"):
                    archive.add(path, arcname="fit-root/" + path.name)
    print(json.dumps({"status": record["status"], "scope": "fit-only"}))
