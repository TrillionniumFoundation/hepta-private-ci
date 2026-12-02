"""Create one isolated, hash-bound model cache and dependency overlay.

No model imports, CUDA allocations, credential reads, global installation, or
scientific execution occur here. Failed downloads and pip output are retained.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import urllib.parse
import urllib.request

START, CPU_START = time.monotonic(), time.process_time()
OUT = None
OWNED = False
ATTEMPTS = []
PIP = None


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def pin(path):
    p = Path(path)
    require(p.is_file() and not p.is_symlink(), "regular source")
    h, size = hashlib.sha256(), 0
    with p.open("rb") as f:
        while b := f.read(1 << 20):
            remaining()
            h.update(b)
            size += len(b)
    return {"bytes": size, "sha256": h.hexdigest()}


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with (OUT / name).open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def append(value):
    raw = (json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode()
    with (OUT / "DOWNLOADS.jsonl").open("ab") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def remaining():
    left = 600 - (time.monotonic() - START)
    require(left > 0, "fixed setup budget expired")
    return left


def costs():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {"wall_seconds": time.monotonic() - START,
            "CPU_seconds": time.process_time() - CPU_START,
            "children_CPU_seconds": r.ru_utime + r.ru_stime,
            "RSS_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "download_attempts": len(ATTEMPTS),
            "bytes_received": sum(x["bytes_received"] for x in ATTEMPTS),
            "pip": PIP, "model_calls": 0, "fit_calls": 0,
            "torch_installations_requested": 0, "global_installations_requested": 0}


def main(args):
    global OUT, OWNED, PIP
    raw = Path(args.contract).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == args.contract_sha256, "contract identity")
    contract = json.loads(raw)
    require(contract["schema"] == "hepta.icl.desktop-asset-preparation.v1"
            and contract["execution_authorized"] is True, "setup authorization")
    require(pin(__file__) == contract["source"], "exact preparation source")
    require(sys.flags.isolated == 1 and sys.dont_write_bytecode, "isolated existing Python")
    OUT = Path(contract["output_root"])
    OUT.mkdir()
    OWNED = True
    save("CONTRACT.json", contract)
    with (OUT / "CONTRACT.original.json").open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    with (OUT / "EXECUTED_SOURCE.py").open("xb") as f:
        f.write(Path(__file__).read_bytes())
        f.flush()
        os.fsync(f.fileno())
    require(importlib.util.find_spec("pip") is not None, "existing pip module before any download")
    for name, item in contract["runtime_core"].items():
        require(pin(item["path"]) == item["pin"], "original runtime " + name)
    require(len(contract["downloads"]) == 13, "seven model files and six wheel files")
    require(len(contract["wheel_paths"]) == 6 and all(
        Path(p).name.startswith(("transformers-4.57.1-", "tokenizers-0.22.1-",
            "huggingface_hub-0.36.0-", "safetensors-0.6.2-", "pyarrow-18.1.0-", "regex-2024.11.6-"))
        for p in contract["wheel_paths"]), "only declared dependency wheels")
    require(sum(x["bytes"] for x in contract["downloads"].values()) <= 1100000000,
            "complete fixed download byte budget")
    for relative in sorted(contract["downloads"], key=lambda x: (x.endswith("model.safetensors"), x)):
        remaining()
        item = contract["downloads"][relative]
        parsed = urllib.parse.urlparse(item["url"])
        require(parsed.scheme == "https" and parsed.hostname in {"huggingface.co", "files.pythonhosted.org"},
                "official HTTPS origin")
        require(not Path(relative).is_absolute() and ".." not in Path(relative).parts, "relative fixed asset")
        target = OUT / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".partial")
        require(not target.exists() and not partial.exists(), "never overwrite or replay a download")
        rec = {"relative": relative, "url": item["url"], "expected": item,
               "bytes_received": 0, "status": "requested", "started_elapsed": time.monotonic() - START}
        ATTEMPTS.append(rec)
        append(dict(rec))
        h = hashlib.sha256()
        try:
            with urllib.request.urlopen(urllib.request.Request(item["url"],
                    headers={"User-Agent": "Hepta-WSP-ResourceQualification/1"}),
                    timeout=min(60, remaining())) as response, partial.open("xb") as f:
                rec["http_status"] = response.status
                final = urllib.parse.urlparse(response.geturl())
                rec["resolved_host"] = final.hostname
                require(response.status == 200 and final.scheme == "https", "successful verified HTTPS response")
                while b := response.read(1 << 20):
                    remaining()
                    rec["bytes_received"] += len(b)
                    require(rec["bytes_received"] <= item["bytes"], "download exceeds fixed bytes")
                    h.update(b)
                    f.write(b)
                f.flush()
                os.fsync(f.fileno())
            require({"bytes": rec["bytes_received"], "sha256": h.hexdigest()} ==
                    {"bytes": item["bytes"], "sha256": item["sha256"]}, "download exact hash")
            require(pin(partial) == {"bytes": item["bytes"], "sha256": item["sha256"]}, "download disk readback")
            os.link(partial, target, follow_symlinks=False)
            partial.unlink()
            rec["status"] = "complete"
        except BaseException as exc:
            rec.update(status="failed", error_type=type(exc).__name__, message=str(exc)[:1000])
            raise
        finally:
            rec["ended_elapsed"] = time.monotonic() - START
            append(dict(rec))
    overlay = OUT / "overlay"
    require(not overlay.exists(), "new isolated overlay")
    command = [sys.executable, "-I", "-B", "-m", "pip", "--isolated", "install",
        "--no-deps", "--no-index", "--disable-pip-version-check", "--no-compile",
        "--target", str(overlay), *[str(OUT / p) for p in contract["wheel_paths"]]]
    left = remaining()
    require(left > 5, "reserve bounded pip cleanup time")
    PIP = {"requests": 1, "completed": 0, "argv": command, "started_elapsed": time.monotonic() - START,
           "start_new_session": False}
    save("PIP_REQUEST.json", PIP)
    with (OUT / "PIP_STDOUT.txt").open("xb") as stdout, (OUT / "PIP_STDERR.txt").open("xb") as stderr:
        proc = subprocess.Popen(command, stdout=stdout, stderr=stderr, start_new_session=False)
        PIP["pid"] = proc.pid
        try:
            rc = proc.wait(timeout=min(180, left - 5))
            PIP.update(returncode=rc, completed=int(rc == 0))
        except BaseException:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            try:
                PIP["returncode_after_kill"] = proc.wait(timeout=min(5, max(0, START + 600 - time.monotonic())))
            except subprocess.TimeoutExpired:
                PIP["cleanup_unresolved"] = True
            raise
        finally:
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
            PIP["ended_elapsed"] = time.monotonic() - START
            save("PIP_RECEIPT.json", PIP)
    require(rc == 0, "pinned dependency overlay installation")
    # Inventory package bytes without importing a model or changing the base venv.
    inventory = {}
    for index, p in enumerate(sorted(overlay.rglob("*"))):
        if index % 64 == 0:
            remaining()
        require(not p.is_symlink(), "ordinary overlay files")
        if p.is_file():
            inventory[p.relative_to(overlay).as_posix()] = pin(p)
    save("OVERLAY_INVENTORY.json", inventory)
    for name, item in contract["runtime_core"].items():
        require(pin(item["path"]) == item["pin"], "original runtime unchanged " + name)
    require(pin(__file__) == contract["source"], "source unchanged")
    remaining()
    save("RESULT.json", {"status": "ASSETS_READY", "overlay": str(overlay),
        "all_downloads_disk_verified": True, "all_six_pinned_wheels_installed_without_dependencies": True,
        "pinned_runtime_core_unchanged": True, "target_install_route_verified": True,
        "entire_base_environment_byte_audit_claimed": False,
        "overlay_inventory": pin(OUT / "OVERLAY_INVENTORY.json"), "cost": costs()})
    print(json.dumps({"status": "ASSETS_READY", "cost": costs()}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--contract", required=True)
    parser.add_argument("--contract-sha256", required=True)
    args = parser.parse_args()
    try:
        main(args)
    except BaseException as exc:
        if OWNED:
            save("FAILURE.json", {"status": "SETUP_FAILED", "error_type": type(exc).__name__,
                "message": str(exc)[:2000], "cost": costs(), "automatic_retry": False})
        raise
