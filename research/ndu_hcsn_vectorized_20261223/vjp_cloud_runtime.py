"""Second VJP qualification after artifact loss; the scientific sources are unchanged."""
import base64
import contextlib
from datetime import datetime, timezone
import hashlib
import io
import json
import math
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
work, envelope = cwd/"vectorized_vjp_cloud_work", cwd/"vectorized_vjp_cloud_evidence"
artifact, status_path = cwd/"vectorized_vjp_results.zip", cwd/"execution_status.json"
stdout_path, stderr_path = cwd/"runner_stdout.txt", cwd/"runner_stderr.txt"
for log_path in (stdout_path, stderr_path):
    log_path.open("x").close()
status = dict(schema="hepta.ndu.hcsn-vectorized.vjp-cloud-status.v1", completed=False,
    execution_identity=CONFIG["execution_identity"], declared_outputs=CONFIG["declared_outputs"],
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
    temporary = cwd/"vectorized_vjp_status.tmp"
    write_json(temporary, status)
    temporary.replace(status_path)


def download(name, path, spec):
    save_status("download_"+name)
    request = urllib.request.Request(spec["url"], headers={"User-Agent": "hepta-vectorized-vjp-revalidation/1"})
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
    required = ("completed", "passed", "science_passed", "artifact_capacity_admissible")
    if (any(receipt.get(k) is not True for k in required)
            or receipt["archive"].get("fits_32MiB") is not True
            or receipt["archive"]["bytes"] != path.stat().st_size
            or receipt["archive"]["sha256"] != digest(path)):
        raise ValueError("Scientific archive receipt is not complete, passing and capacity-admissible")
    member_count = verify_zip(path)
    with zipfile.ZipFile(path) as archive:
        def read(name):
            return json.loads(archive.read(name))
        run, inputs = read("RUN_RECEIPT.json"), read("INPUT_IDENTITIES.json")
        kernel, structural = read("KERNEL_BRIDGE_RESULTS.json"), read("STRUCTURAL_RESULTS.json")
        fd = read("FINITE_DIFFERENCE_RESULTS.json")
        protocol = read("candidate_source/VJP_QUALIFICATION_PROTOCOL.json")
        positive = ("completed", "passed", "qualification_passed", "input_identities_unchanged",
                    "input_identities_unchanged_at_exit", "physical_configuration_unchanged_at_exit",
                    "source_unchanged")
        if (any(run.get(k) is not True for k in positive)
                or run.get("benchmark_requested") is not False or run.get("benchmark_passed") is not None
                or "BENCHMARK_RESULTS.json" in archive.namelist()
                or run["source_manifest_sha256"] != CONFIG["source_manifest_sha256"]
                or run["source_sha256"] != CONFIG["scientific_source_sha256"]):
            raise ValueError("Qualification-only source/completion identity differs")
        expected_sources = CONFIG["scientific_source_sha256"]
        actual_sources = {n[len("candidate_source/"):] for n in archive.namelist()
                          if n.startswith("candidate_source/")}
        if actual_sources != set(expected_sources):
            raise ValueError("Archived scientific source set differs")
        for name, expected in expected_sources.items():
            if sha(archive.read("candidate_source/"+name)) != expected:
                raise ValueError("Archived scientific source differs: "+name)
        forward = inputs["forward_loader_receipt"]
        if (inputs["protocol_sha256"] != expected_sources["VJP_QUALIFICATION_PROTOCOL.json"]
                or inputs["decoded_data_keys"] != ["x", "id", "target", "label"]
                or forward["protocol_sha256"] != expected_sources["QUALIFICATION_PROTOCOL.json"]
                or forward["training_archive_sha256"] != CONFIG["inputs"]["training"]["sha256"]
                or forward["original_archive_sha256"] != CONFIG["inputs"]["original"]["sha256"]
                or forward["decoded_data_keys"] != ["x", "id"]
                or len(inputs["selected_ids"]) != 128
                or len(set(inputs["selected_ids"])) != 128
                or inputs["selected_ids"] != forward["selected_ids"]):
            raise ValueError("Scientific input binding differs")
        models = {(seed, arm, epoch) for seed in protocol["models"]["seeds"]
                  for arm in protocol["models"]["arms"] for epoch in protocol["models"]["epochs"]}
        real = {f"real/{seed}/{arm}/epoch_{epoch}/steps_{steps}"
                for seed, arm, epoch in models for steps in protocol["real_kernel"]["steps"]}
        synthetic = {f"synthetic/{body}/steps_{steps}" for body in protocol["synthetic_kernel"]["bodies"]
                     for steps in protocol["synthetic_kernel"]["steps"]}
        expected_groups = (("real", real, 48), ("synthetic", synthetic, 16),
                           ("bridge", {"bridge/"+name for name in real}, 48))
        if kernel.get("passed") is not True:
            raise ValueError("Kernel/bridge section failed")
        for name, names, count in expected_groups:
            rows = kernel[name]
            if len(rows) != count or {r["case"] for r in rows} != names or not all(r["passed"] for r in rows):
                raise ValueError("Full kernel/bridge coverage differs: "+name)
        suffixes = {"repeat", "zero_seed", "row1_only", "permutation",
                    "row_composition", "time_composition", "zero_time"}
        invalid_names = {"terminal_shape", "margin_shape", "channel_shape", "terminal_nan", "margin_inf",
            "mutable_trace", "owned_readonly_trace", "wrong_signature", "wrong_type", "stage_shape",
            "empty_batch", "cell_epsilon", "cell_gamma", "network_dt", "network_substeps", "network_risk",
            "forward_signature", "forward_network", "scalar_network", "channel_cell", "network_first_cell"}
        structure_names = {"structure/"+"/".join(map(str, key)) for key in models}
        if (structural.get("passed") is not True or len(structural["models"]) != 12
                or {r["case"] for r in structural["models"]} != structure_names):
            raise ValueError("All frozen structural model cases are required")
        for row in structural["models"]:
            if (row.get("passed") is not True or row.get("trace_unchanged") is not True
                    or row["immutable"].get("passed") is not True
                    or len(row["checks"]) != 7
                    or {r["case"] for r in row["checks"]} != {row["case"]+"/"+n for n in suffixes}
                    or len(row["invalid"]) != 21 or {r["case"] for r in row["invalid"]} != invalid_names
                    or not all(r["passed"] for r in row["checks"]+row["invalid"])):
                raise ValueError("A structural comparison/rejection gate failed")
        if (fd.get("passed") is not True or len(fd["models"]) != 12
                or {tuple(row["model"]) for row in fd["models"]} != models
                or fd["planned_directions"] != 204 or fd["directions_retained"] != 204):
            raise ValueError("All fixed finite-difference models and directions are required")
        weight_names = ("encoder.0.weight", "encoder.0.bias", "encoder.2.weight", "encoder.2.bias",
                        "text_head.weight", "text_head.bias", "image_head.weight", "image_head.bias")
        active = protocol["system"]["active_body"]
        for row in fd["models"]:
            prefix = "finite_difference/"+"/".join(map(str, row["model"]))
            kernel_names = {prefix+"/initial_row_0", prefix+"/initial_row_1"}
            kernel_names |= {prefix+"/kernel_body/"+n for n in active}
            bridge_names = {prefix+"/bridge_weights/"+n for n in weight_names}
            bridge_names |= {prefix+"/bridge_body/"+n for n in active}
            bridge_names.add(prefix+"/bridge_inputs")
            if (row.get("passed") is not True or row["errors"]
                    or len(row["kernel"]) != 5 or {r["case"] for r in row["kernel"]} != kernel_names
                    or len(row["bridge"]) != 12 or {r["case"] for r in row["bridge"]} != bridge_names):
                raise ValueError("A finite-difference direction is missing or failed")
            for item in row["kernel"]+row["bridge"]:
                if (item.get("passed") is not True or len(item["stencils"]) != 4
                        or [(s["step"], s["sign"]) for s in item["stencils"]]
                        != [(h, sign) for h in protocol["finite_difference"]["steps"] for sign in (1, -1)]
                        or any(s["error"] is not None or s["branch_labels_unchanged"] is not True
                               or not math.isfinite(s["value"]) for s in item["stencils"])
                        or len(item["scaled_errors"]) != 3
                        or any(not math.isfinite(x) for x in item["scaled_errors"])
                        or max(item["scaled_errors"][:2]) > protocol["finite_difference"]["centered_limit"]
                        or item["scaled_errors"][2] > protocol["finite_difference"]["extrapolated_limit"]):
                    raise ValueError("An original objective/stencil/branch gate failed")
        retention = run["array_retention_verification"]
        if (retention.get("passed") is not True or retention["logical_case_count"] != 1901
                or retention["object_count"] <= 0 or "ARRAYS.zip" not in archive.namelist()):
            raise ValueError("Full lossless array retention did not pass")
    return dict(passed=True, scientific_member_count=member_count, real_kernel_cases=48,
        synthetic_kernel_cases=16, bridge_cases=48, structural_models=12, structural_comparisons=84,
        invalid_rejections=252, finite_difference_directions=204, finite_difference_objectives=816,
        benchmark_executed=False, producer_lossless_verification=retention,
        scientific_archive_sha256=digest(path), scientific_archive_bytes=path.stat().st_size)


def package_envelope():
    files = sorted(p for p in envelope.rglob("*") if p.is_file())
    manifest = {p.relative_to(envelope).as_posix(): dict(bytes=p.stat().st_size, sha256=digest(p)) for p in files}
    temporary = cwd/"vectorized_vjp_envelope.tmp"
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in files:
            archive.write(path, path.relative_to(envelope).as_posix())
        archive.writestr("FILE_MANIFEST.json", json.dumps(dict(files=manifest, self_and_archive_excluded=True), indent=2)+"\n")
    verify_zip(temporary)
    temporary.replace(artifact)


class Transcript(io.TextIOBase):
    """Preserve exact text and mirror it to durable provider logs."""
    def __init__(self, saved, provider):
        self.saved, self.provider = saved, provider

    def write(self, value):
        count = self.saved.write(value)
        self.saved.flush()
        self.provider.write(value)
        self.provider.flush()
        return count

    def flush(self):
        self.saved.flush()
        self.provider.flush()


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
    save_status("qualification_only_revalidation")
    old_argv, old_path = sys.argv[:], sys.path[:]
    sys.path.insert(0, str(source))
    sys.argv = [str(source/"qualify_vjp.py"), "--training-archive", str(paths["training"]),
                "--original-archive", str(paths["original"]), "--output", str(report),
                "--source-manifest-sha256", CONFIG["source_manifest_sha256"]]
    runner_error, runner_exit = None, 0
    runner_started = time.perf_counter()
    try:
        with stdout_path.open("a") as stdout, stderr_path.open("a") as stderr:
            with contextlib.redirect_stdout(Transcript(stdout, sys.stdout)), \
                    contextlib.redirect_stderr(Transcript(stderr, sys.stderr)):
                try:
                    runpy.run_path(str(source/"qualify_vjp.py"), run_name="__main__")
                except SystemExit as error:
                    runner_exit = 0 if error.code in (None, 0) else error.code
                    if runner_exit != 0:
                        runner_error = dict(type="SystemExit", message=str(error.code))
                except Exception as error:
                    runner_exit = 1
                    runner_error = dict(type=type(error).__name__, message=str(error))
                    traceback.print_exc(file=sys.stderr)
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
    status.update(completed=True, phase="completed", artifact_kind="complete_vjp_qualification_revalidation",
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
    for log_path in (stdout_path, stderr_path):
        shutil.copyfile(log_path, envelope/log_path.name)
    write_json(envelope/"WRAPPER_RECEIPT.json", status)
    try:
        package_envelope()
    except Exception as error:
        status.update(completed=False, phase="archive_failed", artifact_kind="initial_status_only_after_archive_failure",
                      archive_error=type(error).__name__+": "+str(error))
    status["artifact_sha256"], status["artifact_bytes"] = digest(artifact), artifact.stat().st_size
    save_status()
    if sum((cwd/name).stat().st_size for name in CONFIG["declared_outputs"]) > CONFIG["artifact_total_byte_limit"]:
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
