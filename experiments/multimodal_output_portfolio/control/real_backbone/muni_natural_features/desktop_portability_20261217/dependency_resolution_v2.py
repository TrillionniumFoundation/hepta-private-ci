"""Continue metadata resolution only after supervised v2 wheel recovery; no venv recreation."""
import argparse
import hashlib
import json
import platform
import re
import sys
import time
import traceback
import types
from pathlib import Path
from urllib.parse import unquote, urlsplit, urlunsplit

START = time.monotonic()
DEADLINE = START + 1200
COMMON_SHA = "b8584781a91e088e9f882a6a57f2368afb590d3dfcae205d79699b8fcd80bc5c"
LOCK_SHA = "3de3095b88055a3f36418d27e007c579f18bb4f04548ec84f0232b8cfb69184c"
RECOVERY_SOURCE_SHA = "888f975c0b93e58626f464e3a846b0cea3b0b308bf52052e2fa1fc553481aaa2"
RECOVERY_WORKER_SHA = "83e376c573c08d19960ce7b6ca761427a61b3e42c797e39bd8c81b3d9345ea90"
FAILURE_SHA = "3079f23761b67bae0fc37cd74d19b62b6a8cab824686e93c3133135a1b6299b8"
TORCH_SHA = "5a6363570c753812540a05eb82380e329469cbe668643e88111414c12627711f"
ALLOWED_HOSTS = {"files.pythonhosted.org", "download.pytorch.org", "download-r2.pytorch.org"}
DIRECT = {"torch", "torchvision", "numpy", "pillow", "einops"}
META_CHECK = r"""
import json, re, sys
from pathlib import Path
from pip._vendor.packaging.requirements import Requirement
report = json.loads(Path(sys.argv[1]).read_text())
rows = {re.sub(r"[-_.]+", "-", x["metadata"]["name"]).lower(): x for x in report["install"]}
torch = rows["torch"]["metadata"]["version"]
seen = []
for raw in rows["torchvision"]["metadata"].get("requires_dist", []):
    req = Requirement(raw)
    if re.sub(r"[-_.]+", "-", req.name).lower() != "torch":
        continue
    active = req.marker is None or req.marker.evaluate({**report["environment"], "extra": ""})
    fits = torch in req.specifier
    seen.append({"requires_dist": raw, "active": active, "fixed_torch_satisfies": fits})
    if active and not fits:
        raise RuntimeError("Actual torchvision METADATA rejects fixed Torch")
if not any(x["active"] and x["fixed_torch_satisfies"] for x in seen):
    raise RuntimeError("No active torchvision Torch requirement was verified")
value = {"complete": True, "torch": torch, "torchvision": rows["torchvision"]["metadata"]["version"],
         "requires_dist_checks": seen, "pip_version": report["pip_version"],
         "basis": "Actual resolver METADATA and its installed PEP440 implementation",
         "package_imports_performed": False}
with Path(sys.argv[2]).open("x") as handle:
    json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
    handle.write("\n")
"""


def canonical(name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name):
        raise ValueError("Package name")
    return re.sub(r"[-_.]+", "-", name).lower()


def wheel_url(value):
    p = urlsplit(value)
    if (p.scheme != "https" or p.hostname not in ALLOWED_HOSTS or p.username or p.password
            or p.port not in (None, 443) or p.query or not unquote(p.path).endswith(".whl")):
        raise ValueError("Only official public binary wheel URLs are admitted")
    return urlunsplit((p.scheme, p.netloc, p.path, "", ""))


def load_runtime():
    raw = (Path(__file__).resolve().parent / "preparation_runtime.py").read_bytes()
    if len(raw) > 32768 or hashlib.sha256(raw).hexdigest() != COMMON_SHA:
        raise ValueError("Frozen preparation runtime")
    module = types.ModuleType("preparation_runtime")
    exec(compile(raw, "preparation_runtime.py", "exec"), module.__dict__)
    return module, raw


def main(args):
    R, common_raw = load_runtime()
    source_raw = R.read(__file__)
    R.directory(R.ROOT.parent)
    R.directory(R.ROOT, create=True)
    folder = R.ROOT / "dependencies_resolution_v2"
    folder.mkdir(mode=0o700)
    report = {"schema": "muni-desktop-dependency-resolution-v2", "complete": False, "commands": [],
              "source": R.identity(source_raw), "runtime": R.identity(common_raw),
              "science_launches": 0, "scientific_dependencies_installed": False,
              "venv_creations": 0,
              "declared_wall_seconds": 1200, "cleanup_seconds": 2, "automatic_retry": False}
    try:
        if not sys.flags.isolated or sys.flags.optimize or sys.version_info[:2] != (3, 12):
            raise RuntimeError("CPython 3.12 -I with assertions enabled is required")
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise RuntimeError("Frozen CPU wheel platform requires Linux x86_64")
        libc_name, libc_version = platform.libc_ver()
        if libc_name != "glibc" or tuple(map(int, libc_version.split(".")[:2])) < (2, 28):
            raise RuntimeError("Frozen Torch wheel requires glibc >= 2.28")
        report["host"] = R.host(1024 ** 3)
        report["python"] = sys.version
        report["libc"] = [libc_name, libc_version]
        if (R.ROOT / "science").exists() and any((R.ROOT / "science").iterdir()):
            raise RuntimeError("Resolve before any quality output")
        if not re.fullmatch(r"[0-9a-f]{64}", args.wheel_receipt_sha256):
            raise ValueError("Explicit complete recovery receipt SHA256 required")
        original = R.ROOT / "dependencies_plan"
        failure_raw = R.read(original / "receipt.json", FAILURE_SHA)
        if json.loads(failure_raw)["complete"] is not False:
            raise ValueError("Original failed plan must remain failed")
        recovery_dir = R.directory(R.ROOT / "torch_wheel_recovery_v2")
        recovery_raw = R.read(recovery_dir / "receipt.json", args.wheel_receipt_sha256)
        recovery = json.loads(recovery_raw)
        if (recovery["schema"] != "muni-desktop-fixed-torch-wheel-supervised-v2"
                or recovery["complete"] is not True or recovery["original_prefix_unchanged"] is not True
                or recovery["source"]["sha256"] != RECOVERY_SOURCE_SHA
                or recovery["worker_source"]["sha256"] != RECOVERY_WORKER_SHA
                or recovery["runtime"]["sha256"] != COMMON_SHA
                or recovery["parent_independent_hashes_complete"] is not True
                or recovery["source_and_observation_bytes_unchanged"] is not True
                or recovery["owned_worker_cleanup_verified"] is not True
                or recovery["network_workers_launched"] != 1
                or recovery["expected_complete_bytes"] != 196253677
                or recovery["expected_complete_sha256"] != TORCH_SHA
                or any(recovery[name] != 0 for name in ("model_forwards", "pip_invocations", "venv_creations"))):
            raise ValueError("Exact successful supervised v2 data-only wheel recovery")
        commands = recovery["commands"]
        if (len(commands) != 1 or commands[0].get("returncode") != 0
                or commands[0].get("group_absent") is not True
                or commands[0].get("cleanup_deadline_met") is not True):
            raise ValueError("Original v2 worker must have exited and been reaped")
        observed = recovery["external_original_observations"]
        anchors = {
            "v1_timeout_status.json": "0f8efda74a12287561457b44c452b39dc7d3d3946c73202246aed1837a332a3d",
            "v1_partial_file_info.json": "b1ae46f523bb11ad7929fa8d3bb07452509fe06e0198a7e06da8d5e117de5a16",
            "v1_original_launch.json": "960151e9c62f0b4bf8f013c0e99fd908fabd40c947b8d77e8a817986858b6264",
        }
        if any(observed[name]["sha256"] != sha for name, sha in anchors.items()):
            raise ValueError("Original v1 external-observation lineage")
        worker_raw = R.read(recovery_dir / "worker_receipt.json", recovery["worker_receipt"]["sha256"])
        worker = json.loads(worker_raw)
        if worker["complete"] is not True or worker["source"]["sha256"] != RECOVERY_WORKER_SHA:
            raise ValueError("Original pinned successful v2 worker receipt")
        wheel = recovery_dir / "torch-2.14.1+cpu-cp312-cp312-manylinux_2_28_x86_64.whl"
        if str(wheel) != recovery["complete_wheel"]["path"] or wheel.is_symlink():
            raise ValueError("Fixed recovered wheel path")
        digest, total = hashlib.sha256(), 0
        with wheel.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 ** 2), b""):
                if time.monotonic() >= DEADLINE:
                    raise TimeoutError("Local wheel admission deadline")
                digest.update(block)
                total += len(block)
                if total > 256 * 1024 ** 2:
                    raise ValueError("Local fixed wheel cap")
        if total != 196253677 or total != recovery["complete_wheel"]["bytes"] or digest.hexdigest() != TORCH_SHA:
            raise ValueError("Actual complete local Torch wheel")
        report.update(original_failed_receipt=R.identity(failure_raw),
                      wheel_recovery_receipt=R.identity(recovery_raw),
                      admitted_local_torch={"path": str(wheel), "bytes": total, "sha256": TORCH_SHA})
        lock_raw = R.read(original / "original_cpu.lock", LOCK_SHA, cap=65536)
        R.new_bytes(folder / "original_cpu.lock", lock_raw)
        old = {}
        lines = []
        pattern = r"([A-Za-z0-9_.-]+) @ (\S+) --hash=sha256:([0-9a-f]{64})"
        for line in lock_raw.decode().splitlines():
            if not line or line.startswith("#"):
                continue
            match = re.fullmatch(pattern, line)
            if not match:
                raise ValueError("Frozen lock syntax")
            name, url, digest = match.groups()
            name, url = canonical(name), wheel_url(url)
            if name in old:
                raise ValueError("Duplicate original dependency")
            version = unquote(urlsplit(url).path.rsplit("/", 1)[1]).split("-")[1]
            old[name] = {"url": url, "sha256": digest, "version": version}
            install_url = wheel.as_uri() if name == "torch" else url
            lines.append(name + " @ " + install_url + "#sha256=" + digest)
        if len(old) != 11 or old["torch"]["version"] != "2.14.1+cpu":
            raise ValueError("Original eleven exact wheel identities")
        lines += ["torchvision", "Pillow", "einops"]
        R.new_bytes(folder / "resolve.in", ("\n".join(lines) + "\n").encode())
        for name in ("tmp", "pip_cache"):
            (folder / name).mkdir(mode=0o700)
        env = R.public_environment(folder / "tmp", folder / "pip_cache")
        venv = R.directory(R.ROOT / "venv")
        if "include-system-site-packages = false" not in (venv / "pyvenv.cfg").read_text():
            raise ValueError("Original ordinary isolated venv")
        monitored = [folder, venv, original, recovery_dir, R.ROOT / "torch_wheel_recovery_v1"]
        python = str(venv / "bin/python")
        pip = [python, "-I", "-B", "-m", "pip", "--isolated", "--require-virtualenv", "--disable-pip-version-check",
               "--no-input", "--keyring-provider", "disabled", "--retries", "0", "--timeout", "20",
               "--cache-dir", str(folder / "pip_cache")]
        R.command(pip + ["install", "--dry-run", "--ignore-installed", "--only-binary=:all:",
                         "--index-url", "https://pypi.org/simple",
                         "--extra-index-url", "https://download.pytorch.org/whl/cpu",
                         "--report", str(folder / "pip_report.json"), "-r", str(folder / "resolve.in")],
                  "resolve", folder, env, DEADLINE, monitored, report["commands"])
        raw = R.read(folder / "pip_report.json", cap=16 * R.MIB)
        resolved = json.loads(raw)
        if resolved["version"] != "1" or not 14 <= len(resolved["install"]) <= 64:
            raise ValueError("Stable pip report v1 and bounded complete wheel closure")
        wheels = {}
        for item in resolved["install"]:
            name = canonical(item["metadata"]["name"])
            info = item["download_info"]
            digest = info.get("archive_info", {}).get("hashes", {}).get("sha256")
            if name in wheels or item.get("is_yanked") or not re.fullmatch(r"[0-9a-f]{64}", digest or ""):
                raise ValueError("Unique non-yanked sha256 wheel")
            if name == "torch":
                install_url = info["url"].split("#", 1)[0]
                if install_url != wheel.as_uri():
                    raise ValueError("Do not redownload or replace the completed local Torch wheel")
                origin_url = old["torch"]["url"]
            else:
                origin_url = install_url = wheel_url(info["url"])
            wheels[name] = {"url": origin_url, "install_url": install_url, "sha256": digest,
                            "version": item["metadata"]["version"],
                            "requires_dist": item["metadata"].get("requires_dist", []),
                            "requires_python": item["metadata"].get("requires_python")}
        if not DIRECT <= set(wheels):
            raise ValueError("All five direct dependencies must be resolved")
        for name, expected in old.items():
            if any(wheels[name][key] != value for key, value in expected.items()):
                raise ValueError("Resolver changed frozen CPU wheel: " + name)
        R.new_bytes(folder / "check_metadata.py", META_CHECK.encode())
        R.command([python, "-I", "-B", str(folder / "check_metadata.py"),
                   str(folder / "pip_report.json"), str(folder / "torchvision_metadata.json")],
                  "metadata", folder, env, DEADLINE, monitored, report["commands"])
        metadata_raw = R.read(folder / "torchvision_metadata.json")
        if json.loads(metadata_raw)["complete"] is not True:
            raise ValueError("Actual compatibility result")
        frozen = {"schema": "muni-desktop-frozen-wheels-v1", "complete": True,
                  "original_lock": R.identity(lock_raw), "pip_report": R.identity(raw),
                  "torchvision_metadata": R.identity(metadata_raw),
                  "environment": resolved["environment"], "pip_version": resolved["pip_version"],
                  "wheels": [{"name": name, **wheels[name]} for name in sorted(wheels)],
                  "quality_output_observed": False, "torch_fixed": "2.14.1+cpu",
                  "local_torch_recovery_receipt": R.identity(recovery_raw)}
        frozen_raw = R.json_bytes(frozen)
        R.new_bytes(folder / "frozen_wheels.json", frozen_raw)
        locked = "".join(name + " @ " + wheels[name]["install_url"] + " --hash=sha256:"
                         + wheels[name]["sha256"] + "\n" for name in sorted(wheels)).encode()
        R.new_bytes(folder / "requirements_desktop.lock", locked)
        report.update(frozen_wheels=R.identity(frozen_raw), requirements=R.identity(locked),
                      pip_report=R.identity(raw), torchvision_metadata=R.identity(metadata_raw),
                      wheel_count=len(wheels), final_preparation_bytes=R.tree_bytes(monitored))
        if report["final_preparation_bytes"] > R.DISK_CAP - 512 * 1024 or R.read(__file__) != source_raw:
            raise RuntimeError("Final disk or source identity")
        if (R.read(recovery_dir / "receipt.json") != recovery_raw or R.read(original / "receipt.json") != failure_raw
                or R.read(recovery_dir / "worker_receipt.json") != worker_raw):
            raise ValueError("Original/recovery receipts changed")
        report["complete"] = True
    except BaseException:
        report["error"] = traceback.format_exc()
    return R.finish(folder, report, START, DEADLINE)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--wheel-receipt-sha256", required=True)
    raise SystemExit(main(parser.parse_args()))
