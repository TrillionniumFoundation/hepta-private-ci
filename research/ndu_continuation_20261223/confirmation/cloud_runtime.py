"""Runtime template: CONFIG and PAYLOAD are prepended by build_cloud.py."""

import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "2"
import base64
import hashlib
import io
import json
import pathlib
import shutil
import sys
import tarfile
import time
import traceback
import urllib.request
import zipfile

started = time.perf_counter()
cwd = pathlib.Path.cwd()
work = cwd / "confirmation_work"
status_path = cwd / "execution_status.json"
artifact_path = cwd / "confirmation_results.zip"
status = dict(schema="hepta.ndu.confirmation.cloud-status.v1", started=True,
              completed=False, phase="initializing", source_bundle_sha256=CONFIG["source_bundle_sha256"],
              embedded_source_sha256=CONFIG["source_sha256"], parent_source_ref=CONFIG["parent_source_ref"],
              confirmation_protocol_sha256=CONFIG["confirmation_protocol_sha256"],
              v2_artifact_ref=CONFIG["v2_artifact_ref"], downloads={})
with status_path.open("x", encoding="utf-8") as handle:
    json.dump(status, handle, indent=2, allow_nan=False)
with zipfile.ZipFile(artifact_path, "x", zipfile.ZIP_DEFLATED) as archive:
    archive.write(status_path, "execution_status.json")


def digest(path):
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(1048576)
            if not block:
                break
            hasher.update(block)
    return hasher.hexdigest()


def save_status(phase=None):
    if phase is not None:
        status["phase"] = phase
    status["total_wall_seconds"] = time.perf_counter() - started
    temporary = cwd / "execution_status.tmp"
    temporary.write_text(json.dumps(status, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(status_path)


def download(name, url, path, limit, expected_sha256=None, expected_bytes=None):
    save_status("download_" + name)
    received = 0
    with urllib.request.urlopen(url, timeout=60) as response, path.open("xb") as target:
        received_url = response.url
        while True:
            block = response.read(1048576)
            if not block:
                break
            received += len(block)
            if received > limit:
                raise ValueError("Public download exceeded its byte bound: " + name)
            target.write(block)
    identity = digest(path)
    status["downloads"][name] = dict(requested_url=url, received_url=received_url,
                                     bytes=received, sha256=identity)
    if expected_sha256 is not None and identity != expected_sha256:
        raise ValueError("Public download SHA256 mismatch: " + name)
    if expected_bytes is not None and received != expected_bytes:
        raise ValueError("Public download byte count mismatch: " + name)
    save_status()


def extract_old_bundle(archive_path, bundle, wanted):
    seen = set()
    with tarfile.open(archive_path, "r:xz") as archive:
        for member in archive:
            parts = pathlib.PurePosixPath(member.name).parts
            if not parts or parts[0] != "hepta-ndu-joint-20261220":
                raise ValueError("Unexpected old archive root")
            relative = "/".join(parts[1:])
            if relative in wanted:
                if not member.isfile() or relative in seen or member.size > 67108864:
                    raise ValueError("Unsafe, duplicate or oversized old bundle member")
                destination = bundle / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(member) as incoming, destination.open("xb") as target:
                    shutil.copyfileobj(incoming, target)
                seen.add(relative)
    if seen != set(wanted):
        raise ValueError("Old bundle is incomplete")


def extract_v2_selection(archive_path, output):
    wanted = {"policies.json", "SELECTION_FIXED_BEFORE_TEST.json", "training_split.json", "environment.json"}
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate V2 ZIP member")
        for name in wanted:
            member = archive.getinfo("study_outputs/" + name)
            if member.file_size > 8388608:
                raise ValueError("Oversized selected policy file")
            with (output / name).open("xb") as handle:
                handle.write(archive.read(member))


failure_text = None
try:
    work.mkdir(exist_ok=False)
    source = work / "source"
    source.mkdir()
    payload = base64.b64decode(PAYLOAD)
    if hashlib.sha256(payload).hexdigest() != CONFIG["source_bundle_sha256"]:
        raise ValueError("Embedded source bundle identity mismatch")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        if (set(archive.namelist()) != set(CONFIG["source_sha256"])
                or len(archive.namelist()) != len(CONFIG["source_sha256"])):
            raise ValueError("Embedded source member set differs")
        for name, expected in CONFIG["source_sha256"].items():
            relative = pathlib.PurePosixPath(name)
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Unsafe embedded source path")
            raw = archive.read(name)
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError("Embedded source digest differs: " + name)
            destination = source / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as handle:
                handle.write(raw)
    protocol = json.loads((source / "confirmation/PROTOCOL.json").read_text())
    if digest(source / "confirmation/PROTOCOL.json") != CONFIG["confirmation_protocol_sha256"]:
        raise ValueError("Confirmation protocol identity mismatch")
    old_archive = work / "prior.tar.xz"
    download("old_archive", CONFIG["old_archive_url"], old_archive, 16777216,
             CONFIG["old_archive_sha256"], CONFIG["old_archive_bytes"])
    bundle = work / "bundle"
    bundle.mkdir()
    extract_old_bundle(old_archive, bundle, protocol["provenance"]["old_bundle_files_sha256"])
    v2_archive = work / "v2_results.zip"
    download("v2_archive", CONFIG["v2_archive_url"], v2_archive, 4194304,
             CONFIG["v2_archive_sha256"], CONFIG["v2_archive_bytes"])
    selection = work / "v2_selection"
    selection.mkdir()
    extract_v2_selection(v2_archive, selection)
    sys.path.insert(0, str(source))
    sys.path.insert(0, str(source / "confirmation"))
    import confirmation
    import confirmation_data
    checked_protocol = confirmation_data.load_protocol()
    confirmation_data.verify_sources_and_bundle(checked_protocol, bundle)
    confirmation_data.load_sealed_policies(selection, bundle, checked_protocol)
    save_status("frozen_inputs_verified")
    # The official ZIP is first requested after all frozen identities pass.
    official_zip = work / "official_uci.zip"
    download("official_zip", CONFIG["official_zip_url"], official_zip, 8388608)
    save_status("confirmation_evaluation")
    output = work / "confirmation_outputs"
    result = confirmation.run(bundle, selection, official_zip, output)
    produced = output / "confirmation_results.zip"
    archive_receipt = result["archive"]
    if produced.stat().st_size != archive_receipt["bytes"] or digest(produced) != archive_receipt["sha256"]:
        raise ValueError("Confirmation output differs from its archive receipt")
    if produced.stat().st_size > CONFIG["artifact_byte_limit"]:
        raise ValueError("Complete scientific output exceeds the resource profile; no pruning is allowed")
    temporary_archive = cwd / "confirmation_results.tmp"
    with produced.open("rb") as incoming, temporary_archive.open("xb") as target:
        shutil.copyfileobj(incoming, target)
    temporary_archive.replace(artifact_path)
    status.update(completed=True, phase="completed", source_relation_passed=True,
                  primary_mean_gap=result["results"]["primary_mean_gap"],
                  paired_image_bootstrap_95=result["results"]["paired_image_bootstrap_95"],
                  all_row_count=result["results"]["all_row_count"], actual_path_count=3*2*3823,
                  archive_receipt=archive_receipt, artifact_kind="complete_scientific_output")
except Exception as error:
    failure_text = traceback.format_exc()
    status.update(completed=False, exception=type(error).__name__, message=str(error),
                  artifact_kind="failure_diagnostics_only")
    status["source_relation_passed"] = (work / "confirmation_outputs/SOURCE_RELATION_PASSED.json").exists()
    print(failure_text, file=sys.stderr, flush=True)
finally:
    save_status()
    if not status["completed"]:
        # Failure diagnostics never represent a completed or trimmed experiment.
        inventory = {}
        if work.exists():
            for path in sorted(work.rglob("*")):
                if path.is_file():
                    inventory[str(path.relative_to(work))] = dict(bytes=path.stat().st_size, sha256=digest(path))
        temporary_failure = cwd / "confirmation_failure.tmp"
        with zipfile.ZipFile(temporary_failure, "x", zipfile.ZIP_DEFLATED) as archive:
            archive.write(status_path, "execution_status.json")
            archive.writestr("failure_traceback.txt", failure_text or "Execution did not complete.\n")
            archive.writestr("partial_file_inventory.json", json.dumps({
                "partial_scientific_payload_not_in_this_diagnostic_archive": True,
                "interpretation": "Failure diagnostics only. No confirmation result is asserted.",
                "files": inventory}, indent=2))
            for name in ("FAILURE.json", "SOURCE_RELATION_PASSED.json"):
                path = work / "confirmation_outputs" / name
                if path.exists():
                    archive.write(path, "confirmation_outputs/" + name)
        temporary_failure.replace(artifact_path)
    status["collected_archive_sha256"] = digest(artifact_path)
    status["collected_archive_bytes"] = artifact_path.stat().st_size
    save_status()
    print(json.dumps(status, allow_nan=False), flush=True)
if not status["completed"]:
    raise SystemExit(1)
