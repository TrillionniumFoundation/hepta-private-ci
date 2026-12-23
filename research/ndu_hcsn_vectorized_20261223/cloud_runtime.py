"""Self-contained cloud envelope for the frozen full forward comparison."""
import base64
import contextlib
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import runpy
import shutil
import sys
import time
import traceback
import urllib.parse
import urllib.request
import zipfile

for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"
sys.dont_write_bytecode = True
started = time.perf_counter()
cwd = Path.cwd()
work, envelope = cwd/"vectorized_cloud_work", cwd/"vectorized_cloud_evidence"
artifact, status_path = cwd/"vectorized_forward_results.zip", cwd/"execution_status.json"
status = dict(schema="hepta.ndu.hcsn-vectorized.cloud-status.v1", completed=False,
    phase="initial", created_utc=datetime.now(timezone.utc).isoformat(),
    scientific_source_ref=CONFIG["scientific_source_ref"],
    source_bundle_sha256=CONFIG["source_bundle_sha256"], downloads={})
with status_path.open("x") as handle:
    json.dump(status, handle, indent=2, allow_nan=False)
with zipfile.ZipFile(artifact, "x", zipfile.ZIP_DEFLATED) as handle:
    handle.write(status_path, "initial_execution_status.json")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            value.update(block)
    return value.hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")


def save_status(phase=None):
    if phase is not None:
        status["phase"] = phase
    status["total_wall_seconds"] = time.perf_counter()-started
    temporary = cwd/"vectorized_status.tmp"
    write_json(temporary, status)
    temporary.replace(status_path)


def download(name, path, spec):
    save_status("download_"+name)
    request = urllib.request.Request(spec["url"], headers={"User-Agent": "hepta-vectorized-forward-frozen/1"})
    with urllib.request.urlopen(request, timeout=90) as response, path.open("xb") as handle:
        final_url = response.geturl()
        parsed = urllib.parse.urlsplit(final_url)
        if parsed.scheme != "https" or parsed.hostname != "raw.githubusercontent.com":
            raise ValueError("Frozen download redirected outside its public origin")
        count, value = 0, hashlib.sha256()
        for block in iter(lambda: response.read(1 << 20), b""):
            count += len(block)
            if count > spec["bytes"]:
                raise ValueError("Frozen download exceeded its exact length")
            handle.write(block); value.update(block)
    if count != spec["bytes"] or value.hexdigest() != spec["sha256"]:
        raise ValueError("Frozen download identity differs")
    status["downloads"][name] = dict(bytes=count, sha256=value.hexdigest(),
        requested_url=spec["url"], received_url=final_url)
    save_status()


def verify_zip(path):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or archive.testzip() is not None:
            raise ValueError("Scientific ZIP has duplicate members or failed CRC")
        manifest = json.loads(archive.read("FILE_MANIFEST.json"))["files"]
        if set(manifest) != set(names)-{"FILE_MANIFEST.json"}:
            raise ValueError("Scientific manifest member set differs")
        for name, identity in manifest.items():
            raw = archive.read(name)
            if len(raw) != identity["bytes"] or sha(raw) != identity["sha256"]:
                raise ValueError("Scientific member identity differs: "+name)
    return len(names)


def verify_completion(path, receipt):
    if (receipt.get("completed") is not True or receipt.get("passed") is not True
            or receipt["archive"]["bytes"] != path.stat().st_size
            or receipt["archive"]["sha256"] != digest(path)):
        raise ValueError("Scientific archive receipt is not complete and passing")
    member_count = verify_zip(path)
    with zipfile.ZipFile(path) as archive:
        def read(name):
            return json.loads(archive.read(name))
        run, inputs = read("RUN_RECEIPT.json"), read("INPUT_IDENTITIES.json")
        q, b = read("QUALIFICATION_RESULTS.json"), read("BENCHMARK_RESULTS.json")
        protocol = read("candidate_source/QUALIFICATION_PROTOCOL.json")
        if (not run.get("completed") or not run.get("passed") or not run.get("benchmark_requested")
                or not run.get("qualification_passed") or not run.get("benchmark_passed")
                or not run.get("input_identities_unchanged") or not run.get("source_unchanged")
                or run["source_sha256"] != CONFIG["scientific_source_sha256"]):
            raise ValueError("Scientific source/completion identity differs")
        for name, expected in CONFIG["scientific_source_sha256"].items():
            if sha(archive.read("candidate_source/"+name)) != expected:
                raise ValueError("Archived scientific source differs: "+name)
        if (inputs["protocol_sha256"] != CONFIG["scientific_source_sha256"]["QUALIFICATION_PROTOCOL.json"]
                or inputs["training_archive_sha256"] != CONFIG["inputs"]["training"]["sha256"]
                or inputs["original_archive_sha256"] != CONFIG["inputs"]["original"]["sha256"]
                or inputs["decoded_data_keys"] != ["x", "id"]):
            raise ValueError("Scientific input binding differs")
        real = {f"real/{seed}/{arm}/epoch_{epoch}/steps_{steps}"
                for seed in protocol["checkpoints"]["seeds"]
                for arm in protocol["checkpoints"]["arms"] for epoch in [0, 4] for steps in [0, 1, 4, 8]}
        synthetic = {f"synthetic/{body}/steps_{steps}"
                     for body in protocol["synthetic_network"]["bodies"] for steps in [0, 1, 4, 64]}
        if (not q.get("passed") or len(q["real"]) != 48 or {x["case"] for x in q["real"]} != real
                or len(q["synthetic"]) != 16 or {x["case"] for x in q["synthetic"]} != synthetic
                or len(q["invalid"]) != 16 or not q["channel"]["passed"]
                or q["channel"]["point_count"] != 276 or not q["channel"]["endpoint_constants_exact"]
                or not all(x["passed"] for x in q["real"]+q["synthetic"]+q["invalid"])):
            raise ValueError("Full frozen qualification gate failed")
        spec = protocol["performance"]
        timed = {f"timed/round_{repeat}/{seed}/{arm}/batch_{batch}"
                 for repeat in range(3) for seed in spec["seeds"]
                 for arm in spec["arms"] for batch in [1, 32, 128]}
        warmup = {f"warmup/{seed}/{arm}" for seed in spec["seeds"] for arm in spec["arms"]}
        if (not b.get("passed") or len(b["timed"]) != 54 or {x["case"] for x in b["timed"]} != timed
                or len(b["warmup"]) != 6 or {x["case"] for x in b["warmup"]} != warmup
                or not all(x["passed"] for x in b["timed"]+b["warmup"])):
            raise ValueError("Full paired benchmark gate failed")
        for row in b["timed"]+b["warmup"]:
            if set(row["timings"]) != {"reference", "candidate"}:
                raise ValueError("A timed implementation is missing")
            if any(v["error"] is not None or v["wall_ns"] <= 0 or v["cpu_ns"] < 0 for v in row["timings"].values()):
                raise ValueError("A full forward timed call failed")
        retention = run["array_retention_verification"]
        if not retention["passed"] or retention["logical_case_count"] != 126:
            raise ValueError("Complete lossless array retention did not pass")
    return dict(passed=True, scientific_member_count=member_count, real_cases=48, synthetic_cases=16,
                channel_points=276, invalid_cases=16, timed_pairs=54, warmup_pairs=6,
                producer_lossless_verification=retention, scientific_archive_sha256=digest(path),
                scientific_archive_bytes=path.stat().st_size)


def package_envelope():
    files = sorted(p for p in envelope.rglob("*") if p.is_file())
    manifest = {p.relative_to(envelope).as_posix(): dict(bytes=p.stat().st_size, sha256=digest(p)) for p in files}
    temporary = cwd/"vectorized_envelope.tmp"
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in files:
            archive.write(path, path.relative_to(envelope).as_posix())
        archive.writestr("FILE_MANIFEST.json", json.dumps(dict(files=manifest, self_and_archive_excluded=True), indent=2)+"\n")
    verify_zip(temporary)
    temporary.replace(artifact)


source = work/"source"
report = work/"scientific"
try:
    work.mkdir(); envelope.mkdir(); source.mkdir()
    write_json(envelope/"CLOUD_CONFIG.json", CONFIG)
    raw = base64.b64decode(SOURCE_BUNDLE_B64, validate=True)
    if len(raw) != CONFIG["source_bundle_bytes"] or sha(raw) != CONFIG["source_bundle_sha256"]:
        raise ValueError("Embedded source bundle identity differs")
    with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
        if (len(bundle.namelist()) != len(set(bundle.namelist()))
                or set(bundle.namelist()) != set(CONFIG["source_sha256"])):
            raise ValueError("Embedded source member set differs")
        for name, expected in CONFIG["source_sha256"].items():
            if PurePosixPath(name).name != name:
                raise ValueError("Embedded source name is not a plain file")
            body = bundle.read(name)
            if sha(body) != expected:
                raise ValueError("Embedded source digest differs: "+name)
            (source/name).write_bytes(body)
    shutil.copytree(source, envelope/"execution_sources")
    paths = {name: work/(name+"_input.zip") for name in CONFIG["inputs"]}
    for name, path in paths.items():
        download(name, path, CONFIG["inputs"][name])
    save_status("full_qualification_and_benchmark")
    old_argv, old_path = sys.argv[:], sys.path[:]
    sys.path.insert(0, str(source))
    sys.argv = [str(source/"qualify_forward.py"), "--training-archive", str(paths["training"]),
                "--original-archive", str(paths["original"]), "--output", str(report), "--benchmark"]
    runner_error, runner_exit = None, 0
    runner_started = time.perf_counter()
    try:
        with (envelope/"runner_stdout.txt").open("w") as stdout, (envelope/"runner_stderr.txt").open("w") as stderr:
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                try:
                    runpy.run_path(str(source/"qualify_forward.py"), run_name="__main__")
                except SystemExit as error:
                    runner_exit = 0 if error.code in (None, 0) else error.code
                    if runner_exit != 0:
                        runner_error = dict(type="SystemExit", message=str(error.code))
                except Exception as error:
                    runner_exit = 1
                    runner_error = dict(type=type(error).__name__, message=str(error))
                    traceback.print_exc(file=stderr)
    finally:
        sys.argv, sys.path = old_argv, old_path
        status["runner_wall_seconds"] = time.perf_counter()-runner_started
    status["runner_exit_code"], status["runner_error"] = runner_exit, runner_error
    scientific_zip = report.parent/(report.name+".zip")
    scientific_receipt = report.parent/(report.name+".archive_receipt.json")
    if scientific_zip.is_file():
        shutil.copyfile(scientific_zip, envelope/"scientific_results.zip")
    elif report.is_dir():
        shutil.copytree(report, envelope/"partial_scientific_outputs")
    if scientific_receipt.is_file():
        shutil.copyfile(scientific_receipt, envelope/"scientific_archive_receipt.json")
    if runner_exit != 0:
        raise RuntimeError("Frozen scientific runner returned a nonzero exit; original evidence retained")
    receipt = json.loads(scientific_receipt.read_text())
    completion = verify_completion(scientific_zip, receipt)
    if (any(digest(source/name) != expected for name, expected in CONFIG["source_sha256"].items())
            or any(digest(path) != CONFIG["inputs"][name]["sha256"] for name, path in paths.items())):
        raise ValueError("Source or original archive changed during execution")
    status.update(completed=True, phase="completed", artifact_kind="complete_forward_benchmark",
                  completion_gate=completion, source_and_inputs_unchanged=True)
except Exception as error:
    status.update(completed=False, phase="failed", exception=type(error).__name__, message=str(error),
                  artifact_kind="failure_evidence")
    envelope.mkdir(exist_ok=True)
    (envelope/"wrapper_failure_traceback.txt").write_text(traceback.format_exc())
    if report.is_dir() and not (envelope/"scientific_results.zip").exists() and not (envelope/"partial_scientific_outputs").exists():
        shutil.copytree(report, envelope/"partial_scientific_outputs")
finally:
    status["ended_utc"] = datetime.now(timezone.utc).isoformat()
    save_status()
    envelope.mkdir(exist_ok=True)
    write_json(envelope/"WRAPPER_RECEIPT.json", status)
    try:
        package_envelope()
    except Exception as error:
        status.update(completed=False, phase="archive_failed", artifact_kind="initial_status_only_after_archive_failure",
                      archive_error=type(error).__name__+": "+str(error))
    status["artifact_sha256"], status["artifact_bytes"] = digest(artifact), artifact.stat().st_size
    save_status()
    if artifact.stat().st_size+status_path.stat().st_size > CONFIG["artifact_total_byte_limit"]:
        status.update(completed=False, phase="resource_failed", artifact_kind="failure_evidence",
                      resource_failure="Complete retained artifacts exceed the frozen output limit")
        retained = {k: v for k, v in status.items() if k not in ("artifact_sha256", "artifact_bytes")}
        write_json(envelope/"WRAPPER_RECEIPT.json", retained)
        try:
            package_envelope()
        except Exception as error:
            status["resource_receipt_archive_error"] = type(error).__name__+": "+str(error)
        status["artifact_sha256"], status["artifact_bytes"] = digest(artifact), artifact.stat().st_size
        save_status()
    print(json.dumps(status, allow_nan=False), flush=True)
if not status["completed"]:
    raise SystemExit(1)
