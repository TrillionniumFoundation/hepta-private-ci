"""Failure-preserving wrapper for a separately frozen head-ridge diagnostic.

The unchanged stage-one archive is reconstructed from its original four parts.
A small, hash-bound overlay adds reviewed sources without replacing old files.
This wrapper installs nothing and changes no runtime
allocation. The orchestrator, not this membership gate, enforces seed order.
"""

import base64
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time
import zipfile


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True,
                                    allow_nan=False) + "\n")


def _extract_new(archive, destination, expected_files=None):
    """Extract only safe, unique members; never overwrite an existing file."""
    with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
        seen, actual_files = set(), {}
        for member in zipped.infolist():
            name = PurePosixPath(member.filename)
            canonical = name.as_posix() + ("/" if member.is_dir() else "")
            if (name.is_absolute() or ".." in name.parts or "\\" in member.filename
                    or member.filename != canonical or member.filename in seen
                    or stat.S_ISLNK(member.external_attr >> 16)):
                raise ValueError("Unsafe or duplicate archive member.")
            seen.add(member.filename)
            target = destination.joinpath(*name.parts)
            if member.is_dir():
                if target.exists() and (target.is_symlink() or not target.is_dir()):
                    raise ValueError("Archive directory collides with existing state.")
                continue
            if target.exists() or target.is_symlink():
                raise FileExistsError("Overlay may not replace existing files: " + member.filename)
            content = zipped.read(member)
            actual_files[member.filename] = hashlib.sha256(content).hexdigest()
        if expected_files is not None and actual_files != expected_files:
            raise ArithmeticError("Overlay member set or member identity differs from the frozen plan.")
        zipped.extractall(destination)
    return actual_files


def run_seed(seed, specification, overlay_base64):
    started = time.perf_counter()
    started_parent_cpu = time.process_time()
    initial_children = resource.getrusage(resource.RUSAGE_CHILDREN)
    overlay_sha = specification["overlay_sha256"]
    artifact = Path.cwd() / f"audio_population_head_ridge_seed_{seed}.zip"
    work = Path("/content/hcsn_audio_population_head_ridge_runs") / overlay_sha / f"seed_{seed}"
    receipt = {
        "scope": "One exploratory head-only ridge diagnostic; original science and input bytes remain frozen.",
        "seed": seed,
        "original_bundle_sha256": specification["original_bundle_sha256"],
        "overlay_sha256": overlay_sha,
        "original_source_manifest_sha256": specification["original_source_manifest_sha256"],
        "diagnostic_source_manifest_sha256": specification["diagnostic_source_manifest_sha256"],
        "diagnostic_protocol_sha256": specification["diagnostic_protocol_sha256"],
        "wrapper_template_sha256": specification["wrapper_template_sha256"],
        "execution_protocol_sha256": specification["execution_protocol_sha256"],
        "phase": "preflight",
        "preflight_passed": False,
        "scientific_child_started": False,
        "scientific_complete": False,
        "automatic_retry": False,
        "tools_installed": False,
    }
    child, package = None, None
    owned_workspace = False
    try:
        if seed not in specification["seeds_in_order"]:
            raise ValueError("Seed is outside the frozen plan.")
        if artifact.exists() or artifact.is_symlink():
            raise FileExistsError("Refuse to overwrite an existing declared artifact.")
        original_root = (Path("/content/hcsn_audio_population_inputs")
                         / specification["original_bundle_sha256"])
        parts = []
        verified = []
        for chunk in specification["original_chunks"]:
            path = original_root / chunk["name"]
            if path.is_symlink() or not path.is_file():
                receipt["failure_code"] = "ORIGINAL_INPUT_PART_UNAVAILABLE"
                receipt["missing_original_part"] = chunk["name"]
                raise FileNotFoundError("Required original part unavailable: " + chunk["name"])
            content = path.read_bytes()
            if len(content) != chunk["bytes"] or hashlib.sha256(content).hexdigest() != chunk["sha256"]:
                receipt["failure_code"] = "ORIGINAL_INPUT_PART_IDENTITY_MISMATCH"
                raise ArithmeticError("Required original part identity mismatch: " + chunk["name"])
            parts.append(content)
            verified.append(chunk["name"])
        original = b"".join(parts)
        if (len(original) != specification["original_bundle_bytes"]
                or hashlib.sha256(original).hexdigest() != specification["original_bundle_sha256"]):
            receipt["failure_code"] = "ORIGINAL_BUNDLE_IDENTITY_MISMATCH"
            raise ArithmeticError("Reconstructed original bundle differs from the frozen package.")
        receipt["verified_original_parts"] = verified
        receipt["original_bundle_verified"] = True
        compiler = shutil.which("cc")
        receipt["cc_available"] = compiler is not None
        receipt["compiler_probe"] = "shutil.which('cc') only; this probe invokes no compiler"
        if compiler is None:
            receipt["failure_code"] = "CC_UNAVAILABLE"
            raise FileNotFoundError("cc is unavailable; no installation or alternate backend is permitted.")
        overlay = base64.b64decode(overlay_base64, validate=True)
        if (len(overlay) != specification["overlay_bytes"]
                or hashlib.sha256(overlay).hexdigest() != overlay_sha):
            receipt["failure_code"] = "OVERLAY_IDENTITY_MISMATCH"
            raise ArithmeticError("Embedded diagnostic overlay identity mismatch.")
        work.parent.mkdir(parents=True, exist_ok=True)
        work.mkdir(exist_ok=False)
        owned_workspace = True
        _json(work / "RUN_STARTED.json", {
            "seed": seed, "overlay_sha256": overlay_sha,
            "original_bundle_sha256": specification["original_bundle_sha256"],
            "duplicate_execution_forbidden": True,
        })
        package = work / "package"
        package.mkdir()
        _extract_new(original, package)
        old_manifest = package / "audio_population/SOURCE_MANIFEST.json"
        old_protocol = package / "audio_population/TRAINING_PROTOCOL.json"
        if (_sha(old_manifest) != specification["original_source_manifest_sha256"]
                or _sha(old_protocol) != specification["original_training_protocol_sha256"]):
            raise ArithmeticError("Original scientific identities differ from the frozen stage one.")
        legacy = json.loads(old_manifest.read_text())
        for name, expected in legacy["source_sha256"].items():
            if _sha(package / name) != expected:
                raise ArithmeticError("Original source identity mismatch: " + name)
        old_plan = json.loads(old_protocol.read_text())
        for name, expected in old_plan["input_sha256"].items():
            if _sha(package / "inputs" / name) != expected:
                raise ArithmeticError("Original input identity mismatch: " + name)
        _extract_new(overlay, package, specification["overlay_file_sha256"])
        if (_sha(package / specification["diagnostic_source_manifest_path"])
                != specification["diagnostic_source_manifest_sha256"]
                or _sha(package / specification["diagnostic_protocol_path"])
                != specification["diagnostic_protocol_sha256"]):
            raise ArithmeticError("Diagnostic scientific manifest or protocol identity mismatch.")
        receipt["verified_original_source_roles"] = len(legacy["source_sha256"])
        receipt["verified_original_input_names"] = sorted(old_plan["input_sha256"])
        receipt["verified_overlay_files"] = len(specification["overlay_file_sha256"])
        receipt["preflight_passed"] = True
        receipt["preflight_and_assembly_wall_seconds"] = time.perf_counter() - started
        receipt["phase"] = "scientific_child"
        environment = os.environ.copy()
        environment.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
                           MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
        command = [sys.executable, "-B", specification["entrypoint"],
                   "--data", str(package / "inputs"),
                   "--output", str(work / "scientific"),
                   "--build", str(work / "native"), "--seed", str(seed)]
        scientific_start = time.perf_counter()
        with (work / "stdout.log").open("wb") as stdout, (work / "stderr.log").open("wb") as stderr:
            child = subprocess.Popen(command, cwd=package, env=environment,
                                     stdout=stdout, stderr=stderr, start_new_session=True)
            receipt["scientific_child_started"] = True
            try:
                returncode = child.wait(timeout=specification["child_wall_timeout_seconds"])
                receipt["child_timeout"] = False
            except subprocess.TimeoutExpired:
                receipt["child_timeout"] = True
                receipt["timeout_signals"] = []
                for signum, grace in [(signal.SIGINT, specification["interrupt_grace_seconds"]),
                                      (signal.SIGTERM, specification["terminate_grace_seconds"]),
                                      (signal.SIGKILL, specification["kill_grace_seconds"])]:
                    if child.poll() is not None:
                        break
                    os.killpg(child.pid, signum)
                    receipt["timeout_signals"].append(signum.name)
                    try:
                        child.wait(timeout=grace)
                    except subprocess.TimeoutExpired:
                        pass
                returncode = child.poll()
                if returncode is None:
                    raise RuntimeError("Scientific process did not stop within the artifact reserve.")
        receipt["scientific_child_wall_seconds"] = time.perf_counter() - scientific_start
        receipt["child_returncode"] = returncode
        output = work / "scientific"
        receipt["scientific_complete"] = bool(
            returncode == 0 and (output / "RESULTS.json").is_file()
            and not (output / "FAILURE.json").exists())
        receipt["phase"] = "packaging"
    except BaseException as exc:
        receipt["wrapper_exception_type"] = type(exc).__name__
        receipt["wrapper_exception_message"] = str(exc).replace(str(work), "<seed-workspace>")
        receipt["scientific_complete"] = False
    finally:
        if not receipt["scientific_child_started"]:
            receipt["compiler_invocations"] = 0
            receipt["real_calibration_solves"] = 0
        if child is not None and child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait(timeout=5)
            except BaseException:
                receipt["child_cleanup_unconfirmed"] = True
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt["reaped_child_tree_cpu_including_startup_and_compiler"] = (
            usage.ru_utime + usage.ru_stime - initial_children.ru_utime - initial_children.ru_stime)
        receipt["wrapper_wall_until_packaging"] = time.perf_counter() - started
        receipt["wrapper_parent_cpu_until_packaging"] = time.process_time() - started_parent_cpu
        receipt["time_scope"] = ("Child-tree CPU covers the sole scientific child and descendants it reaped, "
                                 "including fresh compilation; the scientific driver supplies separate feature, solve, scoring, "
                                 "compile and full-workflow clocks. Wrapper wall excludes final zip writing "
                                 "and provider transfer/queueing.")
        files = {}
        if owned_workspace:
            for name in ("RUN_STARTED.json", "stdout.log", "stderr.log"):
                path = work / name
                if path.is_file() and not path.is_symlink():
                    files[name] = path
            for subdirectory in ("scientific", "native"):
                output = work / subdirectory
                if output.is_dir():
                    for path in sorted(output.rglob("*")):
                        if path.is_file() and not path.is_symlink():
                            files[subdirectory + "/" + path.relative_to(output).as_posix()] = path
        receipt["artifact_inventory"] = {
            name: {"bytes": path.stat().st_size, "sha256": _sha(path)}
            for name, path in files.items()}
        if artifact.exists() or artifact.is_symlink():
            print(json.dumps({"seed": seed, "artifact_already_exists": True,
                              "scientific_complete": False, "receipt": receipt}, sort_keys=True))
            raise RuntimeError("Existing artifact preserved; no overwrite or duplicate fit.")
        packaging_started = time.perf_counter()
        with zipfile.ZipFile(artifact, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as zipped:
            zipped.writestr("WRAPPER_RECEIPT.json", json.dumps(receipt, indent=2, sort_keys=True) + "\n")
            for name, path in files.items():
                zipped.write(path, name)
        print(json.dumps({"seed": seed, "scientific_complete": receipt["scientific_complete"],
                          "artifact": artifact.name, "artifact_bytes": artifact.stat().st_size,
                          "artifact_sha256": _sha(artifact), "phase": receipt["phase"],
                          "artifact_packaging_wall_seconds": time.perf_counter() - packaging_started,
                          "wrapper_parent_cpu_through_packaging": time.process_time() - started_parent_cpu,
                          "wrapper_wall_through_packaging": time.perf_counter() - started,
                          "clock_scope": "Wrapper imports before run_seed and final JSON stdout write excluded; this stdout record includes archive writing and hashing, beyond the embedded receipt's pre-packaging clock."}, sort_keys=True))
    if not receipt["scientific_complete"]:
        raise RuntimeError("Scientific seed incomplete; failure and partial artifacts retained.")
