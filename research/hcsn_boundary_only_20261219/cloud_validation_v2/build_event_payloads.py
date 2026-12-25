"""Build immutable event/meanfield Colab capsules without science calls.

Inventories come from each published QUALIFICATION_READY.json, not imports of
scientific modules. Real commit/tree/blob objects remain available to the frozen
runners. Both controller and runner-internal Git commands have 30-second limits.
"""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
import zlib


ROOT = Path(__file__).resolve().parents[3]
PREFIX = "research/hcsn_boundary_only_20261219/"
SPECS = {
    "event_id": {"directory": "qvi_dynamic_event_id_v1", "seconds": 1800,
                 "summary": "SUMMARY.json", "passed": "passed",
                 "ready_schema": "hcsn.event-id.ready-to-freeze.v1", "source_count": 12},
    "dynamic_edit": {"directory": "qvi_dynamic_edit_v1", "seconds": 1800,
                     "summary": "summary.json", "passed": "all_passed",
                     "ready_schema": "hcsn.dynamic-event-edit.qualification-ready.v1", "source_count": 13},
    "meanfield_allcoords": {"directory": "qvi_meanfield_allcoords_v1", "seconds": 2400,
                           "summary": "summary.json", "passed": "passed",
                           "ready_schema": "hcsn.meanfield.allcoords.ready.v1", "source_count": 7},
    "stationary_bp": {"directory": "qvi_stationary_bp_v1", "seconds": 1800,
                      "summary": "SUMMARY.json", "passed": "passed", "runner": "run_validation.py",
                      "ready_schema": "hcsn.stationary-bp.ready.v1", "source_count": 9},
}


BOOTSTRAP = r'''
import base64, hashlib, json, os, pathlib, platform, shutil, signal, subprocess, sys, tarfile, time, traceback, zlib

started = time.perf_counter()
verify_only = "--verify-capsule-only" in sys.argv[1:]
suffix = "source_verification" if verify_only else "qualification"
base = pathlib.Path.cwd()
record = base / (CAPSULE_KIND + "_" + suffix + "_record")
record.mkdir(exist_ok=False)
checkout = base / (CAPSULE_KIND + "_" + suffix + "_checkout")
child = None
receipt = {"schema": "hcsn.colab-event-qualification-controller.v2", "kind": CAPSULE_KIND,
           "mode": "source_verification_only" if verify_only else "qualification",
           "execution_route": "local_source_verification" if verify_only else "google_colab_via_hepta_runtime",
           "provider_receipt_required_separately": not verify_only, "capsule_verified": False,
           "science_subprocess_started": False, "science_exit_code": None, "scientific_pass": False,
           "python": sys.version, "platform": platform.platform(), "cpu_count": os.cpu_count(),
           "git_subcommand_timeout_seconds": 30}
(record / "embedded_payload.base64.txt").write_text(PAYLOAD + "\n")

def write(name, value):
    (record / name).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")

def stop_child():
    if child is not None and child.poll() is None:
        try:
            os.killpg(child.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            child.wait(timeout=5)

def interrupted(signum, frame):
    stop_child()
    raise InterruptedError("Event qualification controller received signal " + str(signum))

signal.signal(signal.SIGTERM, interrupted)
signal.signal(signal.SIGINT, interrupted)
try:
    payload = json.loads(zlib.decompress(base64.b64decode(PAYLOAD, validate=True)))
    if payload["kind"] != CAPSULE_KIND:
        raise ValueError("Capsule kind differs")
    commit = payload["source_commit"]
    receipt.update({"source_commit": commit, "timeout_seconds": payload["seconds"],
                    "builder_sha256": payload["builder_sha256"]})
    original_script = payload["script_prefix"] + repr(PAYLOAD) + "\n" + payload["bootstrap_source"]
    (record / "controller_source.py").write_text(original_script)
    receipt["controller_code_sha256"] = hashlib.sha256(original_script.encode()).hexdigest()
    checkout.mkdir(exist_ok=False)
    originals = record / "published_sources"
    all_files = dict(payload["files"])
    all_files[payload["ready_path"]] = payload["ready_sha256"]
    if set(payload["sources"]) != set(all_files):
        raise ValueError("Source and readiness inventories differ")
    for relative, encoded in payload["sources"].items():
        path = pathlib.PurePosixPath(relative)
        if path.is_absolute() or str(path) != relative or ".." in path.parts or ".git" in path.parts or not relative.startswith("research/"):
            raise ValueError("Invalid capsule source path")
        data = base64.b64decode(encoded, validate=True)
        if hashlib.sha256(data).hexdigest() != all_files[relative]:
            raise ValueError("Source digest mismatch: " + relative)
        for root in (checkout, originals):
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
    packed = base64.b64decode(payload["git_object_pack"], validate=True)
    if hashlib.sha256(packed).hexdigest() != payload["git_pack_sha256"]:
        raise ValueError("Git object pack changed")
    (record / "source_objects.pack").write_bytes(packed)
    real_git = shutil.which("git")
    if not real_git:
        raise FileNotFoundError("Git is required to verify the actual published objects")

    def git(*arguments, input_data=None):
        return subprocess.run([real_git, *arguments], cwd=checkout, input=input_data,
                              capture_output=True, check=True, timeout=30).stdout

    git("init", "-q")
    git("index-pack", "--stdin", input_data=packed)
    git("update-ref", "--no-deref", "HEAD", commit)
    if git("rev-parse", "HEAD").decode().strip() != commit:
        raise ValueError("Detached checkout HEAD does not match the published commit")
    for relative in all_files:
        if git("show", commit + ":" + relative) != (checkout / relative).read_bytes():
            raise ValueError("Actual published Git source differs: " + relative)
    manifest = {"source_commit": commit, "files": payload["files"]}
    write("published_source_manifest.json", manifest)
    write("capsule_identity.json", {"kind": CAPSULE_KIND, "source_commit": commit,
        "files": payload["files"], "ready_path": payload["ready_path"], "ready_sha256": payload["ready_sha256"],
        "git_pack_sha256": payload["git_pack_sha256"], "git_objects": payload["git_objects"],
        "scope": "Exact published commit and required ancestor trees/source blobs; partial object capsule, not repository history"})
    # Frozen runners invoke 'git' without their own timeout. This transparent
    # wrapper bounds those subprocesses while preserving every scientific byte.
    executable_dir = record / "execution_bin"
    executable_dir.mkdir()
    wrapper = ("#!" + sys.executable + "\nimport subprocess,sys\ntry:\n"
               "    result=subprocess.run([" + repr(real_git) + "]+sys.argv[1:],timeout=30)\n"
               "    raise SystemExit(result.returncode)\nexcept subprocess.TimeoutExpired:\n"
               "    print('Git subcommand exceeded 30 seconds',file=sys.stderr)\n"
               "    raise SystemExit(124)\n")
    (executable_dir / "git").write_text(wrapper)
    (executable_dir / "git").chmod(0o755)
    receipt["runner_git_timeout_wrapper_sha256"] = hashlib.sha256(wrapper.encode()).hexdigest()
    environment = os.environ.copy()
    environment["PATH"] = str(executable_dir) + os.pathsep + environment.get("PATH", "")
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        environment[variable] = "1"
    receipt["thread_settings"] = {name: environment[name] for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}
    output = record / "output"
    runner = checkout / payload["runner"]
    if CAPSULE_KIND in ("event_id", "meanfield_allcoords", "stationary_bp"):
        arguments = [sys.executable, str(runner), "--output", str(output),
                     "--source-manifest", str(record / "published_source_manifest.json")]
        if CAPSULE_KIND == "stationary_bp":
            arguments += ["--mode", "qualification"]
    else:
        publication = {"authorization": "root explicitly authorizes this fresh qualification",
                       "published_commit": commit, "source_sha256": payload["files"],
                       "attestation_scope": "Prepared at parent instruction; scientific execution occurs only when parent launches this capsule"}
        write("dynamic_edit_publication_receipt.json", publication)
        arguments = [sys.executable, str(runner), "--out", str(output),
                     "--publication-receipt", str(record / "dynamic_edit_publication_receipt.json")]
    receipt["science_arguments"] = arguments
    receipt["capsule_verified"] = True
    receipt["source_setup_seconds"] = time.perf_counter()-started
    if not verify_only:
        before = time.perf_counter()
        with (record / "stdout.txt").open("xb") as stdout, (record / "stderr.txt").open("xb") as stderr:
            child = subprocess.Popen(arguments, cwd=checkout, stdout=stdout, stderr=stderr,
                                     env=environment, start_new_session=True)
            receipt["science_subprocess_started"] = True
            try:
                child.wait(timeout=payload["seconds"])
            except subprocess.TimeoutExpired:
                receipt["timed_out"] = True
                stop_child()
            receipt["science_exit_code"] = child.returncode
        receipt["science_subprocess_seconds"] = time.perf_counter()-before
        summary_path = output / payload["summary"]
        if summary_path.is_file():
            summary = json.loads(summary_path.read_text())
            receipt["scientific_pass"] = summary.get(payload["passed"]) is True and child.returncode == 0
            receipt["summary_sha256"] = hashlib.sha256(summary_path.read_bytes()).hexdigest()
            receipt["science_summary_path"] = "output/" + payload["summary"]
    receipt["sources_unchanged"] = all(hashlib.sha256((checkout / path).read_bytes()).hexdigest() == digest
                                       for path, digest in all_files.items())
    receipt["scientific_pass"] = receipt["scientific_pass"] and receipt["sources_unchanged"]
except BaseException as error:
    stop_child()
    receipt["controller_error"] = {"type": type(error).__name__, "message": str(error)}
    (record / "controller_failure.txt").write_text(traceback.format_exc())
finally:
    receipt["wall_before_archive_seconds"] = time.perf_counter()-started
    write("controller_receipt.json", receipt)
    inventory = [{"path": str(path.relative_to(record)), "bytes": path.stat().st_size,
                  "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                 for path in sorted(record.rglob("*")) if path.is_file()]
    write("FILES.json", inventory)
    archive = base / (CAPSULE_KIND + "_" + suffix + "_v2.tar.gz")
    with tarfile.open(archive, "x:gz") as stream:
        for path in sorted(record.rglob("*")):
            if path.is_file():
                stream.add(path, arcname=str(path.relative_to(record)), recursive=False)
    receipt["archive_bytes"] = archive.stat().st_size
    receipt["archive_sha256"] = hashlib.sha256(archive.read_bytes()).hexdigest()
    receipt["bootstrap_wall_seconds"] = time.perf_counter()-started
    (base / (CAPSULE_KIND + "_" + suffix + "_cloud_receipt_v2.json")).write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt), flush=True)
raise SystemExit(0 if (receipt.get("capsule_verified") and receipt.get("sources_unchanged") and verify_only)
                 or receipt["scientific_pass"] else 1)
'''


def git(*arguments, input_data=None):
    return subprocess.run(["git", *arguments], cwd=ROOT, input=input_data,
                          capture_output=True, check=True, timeout=30).stdout


def valid_path(path):
    normalized = PurePosixPath(path)
    return (isinstance(path, str) and path.startswith("research/") and str(normalized) == path
            and not normalized.is_absolute() and ".." not in normalized.parts and ".git" not in normalized.parts)


def ready_inventory(kind, readiness):
    specification = SPECS[kind]
    if readiness.get("schema") != specification["ready_schema"]:
        raise ValueError("Unexpected readiness schema")
    if kind in ("event_id", "meanfield_allcoords", "stationary_bp"):
        rows = readiness["source_inventory"]
        files = {row["path"]: row["sha256"] for row in rows}
        if len(files) != len(rows) or readiness.get("fresh_seed_generation_count") != 0:
            raise ValueError("Duplicate source path or non-fresh declaration")
        if kind == "meanfield_allcoords" and readiness.get("scientific_model_evaluation_count") != 0:
            raise ValueError("Meanfield readiness must precede every scientific model evaluation")
        if kind == "stationary_bp" and readiness.get("fresh_qualification_execution_count") != 0:
            raise ValueError("Stationary-BP readiness must precede qualification execution")
    else:
        files = readiness["source_sha256"]
        if readiness.get("qualification_run") is not False or readiness.get("fresh_seeds_generated") is not False:
            raise ValueError("Dynamic-edit readiness does not declare a fresh unexecuted protocol")
    if len(files) != specification["source_count"] or any(
            not valid_path(path) or not re.fullmatch("[0-9a-f]{64}", digest) for path, digest in files.items()):
        raise ValueError("Invalid source inventory")
    return files


def build(kind, commit, destination):
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("A full published Git commit is required")
    specification = SPECS[kind]
    directory = PREFIX + specification["directory"] + "/"
    ready_path = directory + "QUALIFICATION_READY.json"
    ready_bytes = git("show", commit + ":" + ready_path)
    if (ROOT / ready_path).read_bytes() != ready_bytes:
        raise ValueError("Local readiness differs from the published Git object")
    readiness = json.loads(ready_bytes)
    identities = ready_inventory(kind, readiness)
    contents = {ready_path: ready_bytes}
    for path, expected in identities.items():
        data = git("show", commit + ":" + path)
        if hashlib.sha256(data).hexdigest() != expected or (ROOT / path).read_bytes() != data:
            raise ValueError("Source differs from its published readiness inventory: " + path)
        if len(data) > 2_000_000:
            raise ValueError("Unexpectedly large scientific source")
        contents[path] = data
    runner = directory + specification.get("runner", "run_qualification.py")
    if runner not in identities:
        raise ValueError("Qualification runner is absent from the frozen inventory")
    objects = {commit, git("rev-parse", commit + "^{tree}").decode().strip()}
    for path in contents:
        components = path.split("/")
        for stop in range(1, len(components)+1):
            objects.add(git("rev-parse", commit + ":" + "/".join(components[:stop])).decode().strip())
    packed = git("pack-objects", "--stdout", input_data=("\n".join(sorted(objects)) + "\n").encode())
    prefix = ("# Immutable published source capsule; building it executes no science.\n"
              "CAPSULE_KIND = " + repr(kind) + "\nPAYLOAD = ")
    payload = {"kind": kind, "source_commit": commit, "runner": runner, "files": identities,
               "ready_path": ready_path, "ready_sha256": hashlib.sha256(ready_bytes).hexdigest(),
               "sources": {path: base64.b64encode(data).decode() for path, data in contents.items()},
               "git_object_pack": base64.b64encode(packed).decode(),
               "git_pack_sha256": hashlib.sha256(packed).hexdigest(), "git_objects": sorted(objects),
               "builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "script_prefix": prefix, "bootstrap_source": BOOTSTRAP,
               **{key: specification[key] for key in ("seconds", "summary", "passed")}}
    encoded = base64.b64encode(zlib.compress(json.dumps(payload).encode(), 9)).decode()
    script = (prefix + repr(encoded) + "\n" + BOOTSTRAP).encode()
    compile(script, kind + "_colab_v2.py", "exec")
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    script_name = kind + "_colab_v2.py"
    (destination / script_name).write_bytes(script)
    manifest = {"source_commit": commit, "files": identities}
    (destination / "published_source_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (destination / "published_ready.json").write_bytes(ready_bytes)
    (destination / "source_objects.pack").write_bytes(packed)
    capsule_archive = destination / (kind + "_source_capsule_originals_v2.tar.gz")
    with tarfile.open(capsule_archive, "x:gz") as stream:
        records = {"published_sources/"+path: data for path, data in contents.items()}
        records.update({script_name: script, "source_objects.pack": packed,
                        "published_source_manifest.json": (json.dumps(manifest, indent=2)+"\n").encode()})
        for name, data in sorted(records.items()):
            member = tarfile.TarInfo(name)
            member.size = len(data)
            member.mode = 0o644
            stream.addfile(member, io.BytesIO(data))
    identity = {"schema": "hcsn.event-source-capsule-builder.v2", "kind": kind, "source_commit": commit,
                "readiness_path": ready_path, "readiness_sha256": payload["ready_sha256"], "files": identities,
                "source_file_count": len(identities), "provenance_file_count": 1,
                "git_pack_sha256": payload["git_pack_sha256"], "git_object_count": len(objects),
                "script": script_name, "code_sha256": hashlib.sha256(script).hexdigest(), "code_bytes": len(script),
                "builder_sha256": payload["builder_sha256"], "science_timeout_seconds": specification["seconds"],
                "git_subcommand_timeout_seconds": 30, "qualifications_executed_by_builder": 0,
                "scientific_inputs_generated_by_builder": 0, "scientific_modules_imported_by_builder": 0,
                "publication_attestation": "Published commit supplied by parent; exact local Git objects verified, remote network publication not independently queried",
                "source_capsule_archive": capsule_archive.name, "source_capsule_archive_bytes": capsule_archive.stat().st_size,
                "source_capsule_archive_sha256": hashlib.sha256(capsule_archive.read_bytes()).hexdigest(),
                "cloud_result_archive": kind + "_qualification_v2.tar.gz",
                "source_only_check": "Run generated script --verify-capsule-only in a new empty directory; this path never starts the science subprocess."}
    (destination / "identity.json").write_text(json.dumps(identity, indent=2) + "\n")
    return identity


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--kind", choices=tuple(SPECS), required=True)
    parser.add_argument("--published-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    print(json.dumps(build(arguments.kind, arguments.published_commit, arguments.output), indent=2))


if __name__ == "__main__":
    main()
