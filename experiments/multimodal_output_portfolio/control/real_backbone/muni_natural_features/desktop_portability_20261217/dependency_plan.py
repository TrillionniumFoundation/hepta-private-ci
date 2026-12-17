"""Create one isolated venv, resolve real wheels, and freeze a complete install plan."""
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
DEADLINE = START + 360
COMMON_SHA = "aeedecbb23b143131e7af7bdbfdbc6b15b39fac105f2a78efba5f2640adfc6c8"
LOCK_SHA = "3de3095b88055a3f36418d27e007c579f18bb4f04548ec84f0232b8cfb69184c"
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
    folder = R.ROOT / "dependencies_plan"
    folder.mkdir(mode=0o700)
    report = {"schema": "muni-desktop-dependency-plan-v1", "complete": False, "commands": [],
              "source": R.identity(source_raw), "runtime": R.identity(common_raw),
              "science_launches": 0, "scientific_dependencies_installed": False,
              "venv_bootstrap_may_install_bundled_pip": True,
              "declared_wall_seconds": 360, "cleanup_seconds": 2, "automatic_retry": False}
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
        lock_raw = R.read(args.cpu_lock, LOCK_SHA, cap=65536)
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
            lines.append(name + " @ " + url + "#sha256=" + digest)
        if len(old) != 11 or old["torch"]["version"] != "2.14.1+cpu":
            raise ValueError("Original eleven exact wheel identities")
        lines += ["torchvision", "Pillow", "einops"]
        R.new_bytes(folder / "resolve.in", ("\n".join(lines) + "\n").encode())
        for name in ("tmp", "pip_cache"):
            (folder / name).mkdir(mode=0o700)
        env = R.public_environment(folder / "tmp", folder / "pip_cache")
        venv = R.ROOT / "venv"
        if venv.exists() or venv.is_symlink():
            raise FileExistsError("Never replace or reuse an unknown dependency venv")
        R.command([sys.executable, "-I", "-B", "-m", "venv", str(venv)], "create_venv",
                  folder, env, DEADLINE, [folder, venv], report["commands"])
        python = str(venv / "bin/python")
        pip = [python, "-I", "-B", "-m", "pip", "--isolated", "--disable-pip-version-check",
               "--no-input", "--keyring-provider", "disabled", "--retries", "0", "--timeout", "20",
               "--cache-dir", str(folder / "pip_cache")]
        R.command(pip + ["install", "--dry-run", "--ignore-installed", "--only-binary=:all:",
                         "--index-url", "https://pypi.org/simple",
                         "--extra-index-url", "https://download.pytorch.org/whl/cpu",
                         "--report", str(folder / "pip_report.json"), "-r", str(folder / "resolve.in")],
                  "resolve", folder, env, DEADLINE, [folder, venv], report["commands"])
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
            wheels[name] = {"url": wheel_url(info["url"]), "sha256": digest,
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
                  "metadata", folder, env, DEADLINE, [folder, venv], report["commands"])
        metadata_raw = R.read(folder / "torchvision_metadata.json")
        if json.loads(metadata_raw)["complete"] is not True:
            raise ValueError("Actual compatibility result")
        frozen = {"schema": "muni-desktop-frozen-wheels-v1", "complete": True,
                  "original_lock": R.identity(lock_raw), "pip_report": R.identity(raw),
                  "torchvision_metadata": R.identity(metadata_raw),
                  "environment": resolved["environment"], "pip_version": resolved["pip_version"],
                  "wheels": [{"name": name, **wheels[name]} for name in sorted(wheels)],
                  "quality_output_observed": False, "torch_fixed": "2.14.1+cpu"}
        frozen_raw = R.json_bytes(frozen)
        R.new_bytes(folder / "frozen_wheels.json", frozen_raw)
        locked = "".join(name + " @ " + wheels[name]["url"] + " --hash=sha256:"
                         + wheels[name]["sha256"] + "\n" for name in sorted(wheels)).encode()
        R.new_bytes(folder / "requirements_desktop.lock", locked)
        report.update(frozen_wheels=R.identity(frozen_raw), requirements=R.identity(locked),
                      pip_report=R.identity(raw), torchvision_metadata=R.identity(metadata_raw),
                      wheel_count=len(wheels), final_preparation_bytes=R.tree_bytes([folder, venv]))
        if report["final_preparation_bytes"] > R.DISK_CAP or R.read(__file__) != source_raw:
            raise RuntimeError("Final disk or source identity")
        report["complete"] = True
    except BaseException:
        report["error"] = traceback.format_exc()
    return R.finish(folder, report, START, DEADLINE)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cpu-lock", required=True)
    raise SystemExit(main(parser.parse_args()))
