"""Install the fixed v2 wheelhouse after correcting top-level METADATA selection."""
import argparse
import hashlib
import json
from email.parser import BytesParser
from email.policy import default
from pathlib import Path
import re
import stat
import sys
import time
import traceback
import types
from urllib.parse import unquote, urlsplit
import zipfile

START = time.monotonic()
DEADLINE = START + 600
COMMON_SHA = "b8584781a91e088e9f882a6a57f2368afb590d3dfcae205d79699b8fcd80bc5c"
PLAN_SOURCE_SHA = "d0fb2ec7261e45d44001ea489f9325ff6817ecf0fc0c83aca373daaac7011c86"
PLAN_RUNTIME_SHA = "b8584781a91e088e9f882a6a57f2368afb590d3dfcae205d79699b8fcd80bc5c"
IMPORT_SHA = "e725591f643a262db65db15fd57b0653f13dbd1be142716cf3dc86e930d39104"


def load_runtime():
    raw = (Path(__file__).resolve().parent / "preparation_runtime.py").read_bytes()
    if len(raw) > 32768 or hashlib.sha256(raw).hexdigest() != COMMON_SHA:
        raise ValueError("Frozen preparation runtime")
    module = types.ModuleType("preparation_runtime")
    exec(compile(raw, "preparation_runtime.py", "exec"), module.__dict__)
    return module, raw


def hashed_wheel(path, expected, cap):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > cap:
        raise ValueError("Ordinary bounded wheel required")
    digest = hashlib.sha256()
    count = 0
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 ** 2), b""):
            if time.monotonic() >= DEADLINE:
                raise TimeoutError("Wheel hashing deadline")
            count += len(block)
            if count > cap:
                raise ValueError("Wheel byte cap")
            digest.update(block)
    if count != info.st_size or digest.hexdigest() != expected:
        raise ValueError("Actual wheel SHA256")
    return {"bytes": count, "sha256": digest.hexdigest()}


def main(args):
    R, common_raw = load_runtime()
    source_raw = R.read(__file__)
    import_raw = R.read(Path(__file__).resolve().parent / "verify_installed_dependencies.py", IMPORT_SHA)
    R.directory(R.ROOT)
    folder = R.ROOT / "dependencies_install_v3"
    folder.mkdir(mode=0o700)
    report = {"schema": "muni-desktop-dependency-install-v3", "complete": False, "commands": [],
              "source": R.identity(source_raw), "runtime": R.identity(common_raw),
              "import_verifier": R.identity(import_raw), "science_launches": 0, "model_forwards": 0,
              "automatic_retry": False, "declared_wall_seconds": 600, "cleanup_seconds": 2}
    try:
        if not sys.flags.isolated or sys.flags.optimize or sys.version_info[:2] != (3, 12):
            raise RuntimeError("CPython 3.12 -I required")
        report["host"] = R.host(4 * 1024 ** 3)
        phase = R.directory(R.ROOT / "dependencies_resolution_v2")
        if not re.fullmatch(r"[0-9a-f]{64}", args.resolution_receipt_sha256):
            raise ValueError("Explicit completed resolution receipt SHA256")
        receipt_raw = R.read(phase / "receipt.json", args.resolution_receipt_sha256)
        prior = json.loads(receipt_raw)
        if (prior["schema"] != "muni-desktop-dependency-resolution-v2"
                or prior["complete"] is not True or prior["source"]["sha256"] != PLAN_SOURCE_SHA
                or prior["runtime"]["sha256"] != PLAN_RUNTIME_SHA):
            raise ValueError("Successful exact metadata-resolution source receipt")
        if any(not row.get("group_absent") or row.get("returncode") != 0 for row in prior["commands"]):
            raise ValueError("Original preparation command closure")
        plan_raw = R.read(phase / "frozen_wheels.json", prior["frozen_wheels"]["sha256"])
        lock_raw = R.read(phase / "requirements_desktop.lock", prior["requirements"]["sha256"])
        plan = json.loads(plan_raw)
        if plan["complete"] is not True or plan["quality_output_observed"] is not False:
            raise ValueError("Prospective frozen wheel plan")
        R.read(phase / "pip_report.json", plan["pip_report"]["sha256"], cap=16 * R.MIB)
        R.read(phase / "torchvision_metadata.json", plan["torchvision_metadata"]["sha256"])
        rows = {row["name"]: row for row in plan["wheels"]}
        if len(rows) != len(plan["wheels"]) or not 14 <= len(rows) <= 64:
            raise ValueError("Frozen wheel count")
        if rows["torch"]["version"] != "2.14.1+cpu" or rows["torch"]["sha256"] != "5a6363570c753812540a05eb82380e329469cbe668643e88111414c12627711f":
            raise ValueError("Old exact Torch wheel")
        if (R.ROOT / "science").exists() and any((R.ROOT / "science").iterdir()):
            raise RuntimeError("Dependencies must be frozen before quality output")
        failed = R.directory(R.ROOT / "dependencies_install_v2")
        failed_raw = R.read(failed / "receipt.json", "d56848ce2ebbce7321ac9c52fc091e2a4763fb752821d5217732cfd8af5a9beb")
        previous = json.loads(failed_raw)
        if (previous["schema"] != "muni-desktop-dependency-install-v2"
                or previous["complete"] is not False
                or previous["source"]["sha256"] != "5d93e6b91398df303077ad747eb5a37a1e6a5c87b77924ff5acfe280366faa92"
                or len(previous["commands"]) != 1 or previous["commands"][0]["label"] != "download"
                or previous["commands"][0]["returncode"] != 0
                or previous["commands"][0]["group_absent"] is not True):
            raise ValueError("Exact failed v2 receipt with successful completed wheel download")
        wheelhouse = R.directory(failed / "wheelhouse")
        report.update(prior_failed_install=R.identity(failed_raw), downloads_performed=0,
                      reused_wheelhouse=str(wheelhouse), metadata_selection="one top-level dist-info/METADATA")
        R.new_bytes(folder / "frozen_wheels.json", plan_raw)
        R.new_bytes(folder / "requirements_desktop.lock", lock_raw)
        R.new_bytes(folder / "verify_installed_dependencies.py", import_raw)
        for name in ("tmp", "wheel_metadata"):
            (folder / name).mkdir(mode=0o700)
        venv = R.directory(R.ROOT / "venv")
        env = R.public_environment(folder / "tmp", phase / "pip_cache")
        python = str(venv / "bin/python")
        pip = [python, "-I", "-B", "-m", "pip", "--isolated", "--require-virtualenv", "--disable-pip-version-check",
               "--no-input", "--keyring-provider", "disabled", "--retries", "0", "--timeout", "20",
               "--cache-dir", str(phase / "pip_cache")]
        monitored = [folder, failed, phase, venv, R.ROOT / "dependencies_plan",
                     R.ROOT / "torch_wheel_recovery_v1", R.ROOT / "torch_wheel_recovery_v2"]
        expected = {unquote(urlsplit(row["url"]).path.rsplit("/", 1)[1]): row for row in rows.values()}
        if len(expected) != len(rows) or {p.name for p in wheelhouse.iterdir()} != set(expected):
            raise ValueError("Exact complete wheelhouse file set")
        wheels = []
        local_lock = []
        total = 0
        for filename in sorted(expected):
            row = expected[filename]
            path = wheelhouse / filename
            observed = hashed_wheel(path, row["sha256"], 512 * R.MIB)
            total += observed["bytes"]
            if total > 2 * 1024 ** 3:
                raise ValueError("Two-GiB complete wheelhouse cap")
            with zipfile.ZipFile(path) as archive:
                entries = [x for x in archive.infolist()
                           if x.filename.count("/") == 1 and x.filename.endswith(".dist-info/METADATA")]
                if len(entries) != 1 or entries[0].file_size > 2 * R.MIB or entries[0].flag_bits & 1:
                    raise ValueError("One bounded top-level wheel METADATA")
                raw = archive.read(entries[0])
            metadata = BytesParser(policy=default).parsebytes(raw)
            canonical = re.sub(r"[-_.]+", "-", str(metadata["Name"])).lower()
            if canonical != row["name"] or str(metadata["Version"]) != row["version"]:
                raise ValueError("Wheel archive disagrees with resolver METADATA")
            R.new_bytes(folder / "wheel_metadata" / (row["name"] + ".METADATA"), raw)
            wheels.append({"name": row["name"], "version": row["version"], **observed,
                           "metadata": R.identity(raw)})
            local_lock.append(row["name"] + " @ " + path.as_uri() + " --hash=sha256:" + row["sha256"])
        R.new_bytes(folder / "local_install.lock", ("\n".join(local_lock) + "\n").encode())
        R.command(pip + ["install", "--require-hashes", "--no-deps", "--only-binary=:all:",
                         "--no-index", "--force-reinstall", "--no-compile",
                         "--report", str(folder / "pip_install_report.json"),
                         "-r", str(folder / "local_install.lock")],
                  "install", folder, env, DEADLINE, monitored, report["commands"])
        R.command(pip + ["check"], "pip_check", folder, env, DEADLINE, monitored, report["commands"])
        R.command([python, "-I", "-B", str(folder / "verify_installed_dependencies.py"),
                   "--plan", str(folder / "frozen_wheels.json"), "--plan-sha256", R.identity(plan_raw)["sha256"],
                   "--venv", str(venv), "--output", str(folder / "actual_imports.json")],
                  "five_imports", folder, env, min(DEADLINE, time.monotonic() + 120),
                  monitored, report["commands"])
        actual_raw = R.read(folder / "actual_imports.json")
        if json.loads(actual_raw)["complete"] is not True:
            raise ValueError("Five actual isolated imports")
        R.command(pip + ["freeze", "--all"], "pip_freeze", folder, env, DEADLINE, monitored, report["commands"])
        used = R.tree_bytes(monitored)
        if used > R.DISK_CAP - 512 * 1024 or R.read(__file__) != source_raw:
            raise RuntimeError("Final observed disk/source bound")
        if R.read(phase / "receipt.json") != receipt_raw or R.read(phase / "frozen_wheels.json") != plan_raw:
            raise RuntimeError("Frozen input changed")
        if R.read(folder / "verify_installed_dependencies.py") != import_raw:
            raise RuntimeError("Import verifier changed")
        if R.read(failed / "receipt.json") != failed_raw:
            raise RuntimeError("Original failed receipt changed")
        report.update(complete=True, completed_resolution_receipt=R.identity(receipt_raw),
                      plan=R.identity(plan_raw), wheelhouse=wheels, wheelhouse_bytes=total,
                      actual_imports=R.identity(actual_raw), actual_imports_content=json.loads(actual_raw),
                      install_report=R.identity(R.read(folder / "pip_install_report.json", cap=16 * R.MIB)),
                      final_preparation_bytes=used)
    except BaseException:
        report["error"] = traceback.format_exc()
    return R.finish(folder, report, START, DEADLINE)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--resolution-receipt-sha256", required=True)
    raise SystemExit(main(parser.parse_args()))
