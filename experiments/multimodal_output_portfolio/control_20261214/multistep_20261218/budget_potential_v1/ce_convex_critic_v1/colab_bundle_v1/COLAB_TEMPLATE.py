"""Expand frozen source bytes and call its once wrapper; no installs or scientific retries."""

import base64
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback
import zipfile

SCIENCE_COMMIT = "f24f5f5be086312d4b77fcf35850957786c86838"
PROTOCOL_SHA256 = "73a547868ab00cb90ae4309c3fedfe05248fc506e9369dc6c90c7dedac6c4881"
FROZEN_ZIP_SHA256 = "4cbd29d2c3363f80b777fa2e1171455d75d9112ad72f57d1a83b0f17e4f5c431"
FROZEN_ZIP_B64 = "__FROZEN_ZIP_B64__"
EXPECTED_FILES = json.loads(r"""__EXPECTED_FILES_JSON__""")
FOLDER = "convex_f24f5f5b_v1"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def entry(name):
    item = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
    item.create_system = 3
    item.external_attr = 0o100644 << 16
    item.compress_type = zipfile.ZIP_DEFLATED
    return item


def stop(child):
    if child is not None and child.poll() is None:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        child.wait(timeout=5)


def main():
    base = Path.cwd() / FOLDER
    base.mkdir(exist_ok=False)
    started, clock = datetime.now(timezone.utc).isoformat(), time.monotonic()
    original = Path(__file__).resolve().read_bytes()
    with (base / "COLAB_BUNDLE.original.py").open("xb") as handle:
        handle.write(original)
        handle.flush()
        os.fsync(handle.fileno())
    save(
        base / "CLAIM.json",
        {
            "source_commit": SCIENCE_COMMIT,
            "protocol_sha256": PROTOCOL_SHA256,
            "bundle_sha256": digest(original),
            "started_utc": started,
            "automatic_retry": False,
            "scientific_wrapper_wall_seconds": 90,
            "wrapper_supervision_seconds": 105,
            "provider_timeout_with_archival_grace_seconds": 120,
        },
    )
    source = base / "science"
    source.mkdir()
    status = {
        "source_commit": SCIENCE_COMMIT,
        "started_utc": started,
        "wrapper_exit_code": None,
        "outer_timed_out": False,
        "fatal": None,
        "scientific_complete": False,
        "no_installations": True,
    }
    child = None
    try:
        packed = base64.b64decode(FROZEN_ZIP_B64, validate=True)
        if digest(packed) != FROZEN_ZIP_SHA256 or len(EXPECTED_FILES) != 19:
            raise ValueError("Frozen source archive identity differs")
        with zipfile.ZipFile(io.BytesIO(packed)) as archive:
            if (
                sorted(archive.namelist()) != sorted(EXPECTED_FILES)
                or archive.testzip() is not None
            ):
                raise ValueError("Frozen archive member/CRC mismatch")
            for name, expected in sorted(EXPECTED_FILES.items()):
                if Path(name).name != name or archive.getinfo(name).is_dir():
                    raise ValueError(
                        "Frozen source filename is not a single regular filename"
                    )
                raw = archive.read(name)
                git_blob = hashlib.sha1(
                    b"blob " + str(len(raw)).encode() + b"\0" + raw
                ).hexdigest()
                if (
                    digest(raw) != expected["sha256"]
                    or len(raw) != expected["bytes"]
                    or git_blob != expected["git_blob"]
                ):
                    raise ValueError("Frozen source bytes differ: " + name)
                with (source / name).open("xb") as handle:
                    handle.write(raw)
                    handle.flush()
                    os.fsync(handle.fileno())
        save(
            base / "SOURCE_BINDING.json",
            {
                "source_commit": SCIENCE_COMMIT,
                "archive_sha256": FROZEN_ZIP_SHA256,
                "files": EXPECTED_FILES,
                "all_exact_git_bytes": True,
            },
        )
        command = [
            sys.executable,
            "-B",
            "-u",
            str(source / "RUN_ONCE.py"),
            "--source-commit",
            SCIENCE_COMMIT,
        ]
        environment = dict(os.environ)
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        environment.pop("PYTHONPATH", None)
        for key in (
            "OMP_NUM_THREADS",
            "OPENBLAS_NUM_THREADS",
            "MKL_NUM_THREADS",
            "NUMEXPR_NUM_THREADS",
            "BLIS_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS",
        ):
            environment[key] = "1"
        with (
            (base / "WRAPPER_STDOUT.raw.txt").open("x") as out,
            (base / "WRAPPER_STDERR.raw.txt").open("x") as err,
        ):
            child = subprocess.Popen(
                command,
                cwd=source,
                env=environment,
                stdout=out,
                stderr=err,
                start_new_session=True,
            )
            save(
                base / "DISPATCH.json",
                {
                    "utc": datetime.now(timezone.utc).isoformat(),
                    "pid": child.pid,
                    "owned_process_group": child.pid,
                    "command": command,
                },
            )
            try:
                status["wrapper_exit_code"] = child.wait(timeout=105)
            except subprocess.TimeoutExpired:
                stop(child)
                status["wrapper_exit_code"] = child.returncode
                status["outer_timed_out"] = True
            for handle in (out, err):
                handle.flush()
                os.fsync(handle.fileno())
    except BaseException:
        status["fatal"] = traceback.format_exc()
    finally:
        stop(child)
        unchanged = all(
            (source / name).is_file()
            and digest((source / name).read_bytes()) == expected["sha256"]
            for name, expected in EXPECTED_FILES.items()
        )
        status["all_frozen_sources_unchanged"] = unchanged
        status["bundle_unchanged"] = Path(__file__).resolve().read_bytes() == original
        end_path = source / "execution_v1" / "END.json"
        status["wrapper_end"] = None
        if end_path.is_file():
            try:
                status["wrapper_end"] = json.loads(end_path.read_bytes())
            except Exception:
                status["wrapper_end_read_error"] = traceback.format_exc()
        status["scientific_complete"] = bool(
            status["fatal"] is None
            and status["wrapper_exit_code"] == 0
            and not status["outer_timed_out"]
            and unchanged
            and status["bundle_unchanged"]
            and status["wrapper_end"]
            and status["wrapper_end"].get("complete") is True
        )
        status["ended_utc"] = datetime.now(timezone.utc).isoformat()
        status["bundle_wall_seconds_before_archival"] = time.monotonic() - clock
        save(base / "RUN_STATUS.json", status)
    files = {}
    for path in sorted(base.rglob("*")):
        if path.is_symlink():
            raise ValueError("Output symlink is outside the archive contract")
        if path.is_file():
            raw = path.read_bytes()
            files[path.relative_to(base).as_posix()] = {
                "bytes": len(raw),
                "sha256": digest(raw),
            }
    if len(files) > 128 or sum(item["bytes"] for item in files.values()) > 16777216:
        raise ValueError(
            "Bounded raw archive contract exceeded; originals remain in place"
        )
    save(
        base / "ARTIFACT_MANIFEST.json",
        {
            "files": files,
            "count": len(files),
            "all_original_bytes": True,
            "manifest_excludes_itself": True,
        },
    )
    archive_members = [*sorted(files), "ARTIFACT_MANIFEST.json"]
    archive_path = base / "DELIVERY.zip"
    with zipfile.ZipFile(
        archive_path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for name in archive_members:
            archive.writestr(
                entry(name),
                (base / name).read_bytes(),
                compress_type=zipfile.ZIP_DEFLATED,
                compresslevel=9,
            )
    with zipfile.ZipFile(archive_path) as archive:
        if archive.testzip() is not None:
            raise ValueError("Delivery archive CRC failure")
        for name in archive_members:
            if archive.read(name) != (base / name).read_bytes():
                raise ValueError("Delivery archive byte roundtrip differs")
    with archive_path.open("rb") as handle:
        os.fsync(handle.fileno())
    delivery = {
        "source_commit": SCIENCE_COMMIT,
        "protocol_sha256": PROTOCOL_SHA256,
        "bundle_sha256": digest(original),
        "archive_file": FOLDER + "/DELIVERY.zip",
        "archive_bytes": archive_path.stat().st_size,
        "archive_sha256": digest(archive_path.read_bytes()),
        "archive_members": len(archive_members),
        "exact_roundtrip": True,
        "scientific_complete": status["scientific_complete"],
        "run_status_sha256": digest((base / "RUN_STATUS.json").read_bytes()),
        "artifact_manifest_sha256": digest(
            (base / "ARTIFACT_MANIFEST.json").read_bytes()
        ),
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "bundle_wall_seconds_with_archival": time.monotonic() - clock,
        "scientific_reruns": 0,
    }
    delivery["delivery_within_provider_budget"] = (
        delivery["bundle_wall_seconds_with_archival"] <= 120
    )
    save(base / "DELIVERY.json", delivery)
    print(json.dumps(delivery, sort_keys=True, allow_nan=False), flush=True)
    return (
        0
        if status["scientific_complete"] and delivery["delivery_within_provider_budget"]
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
