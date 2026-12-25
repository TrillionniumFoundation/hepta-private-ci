_EMBEDDED_RUN_PLAN_JSON = '{"schema":"hepta.hcsn.reflected-comparison.run-plan.v1","status":"sealed_for_one_execution","attempt_identity":"hcsn-da8d-reflected-comparison-cpu-v1","protocol_sha256":"b51758c59a0676362db6d4043dd1ca2e923437194ee040e8b47d5579d9410d5a","package_manifest_sha256":"9d59e005689cd8babba3ec5006d22edc6cd8dadb081f9fd38122cfaad52bc25f","parent_archive":{"url":"https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/cd981842febc806f6476a5677068ee63e95d2afa/tools/hcsn/reflected_network_20261221/RAW_RESULTS.zip","bytes":1541073,"sha256":"94472892e6683380c82bc417c800b60b46fc2dcfd6655386feb2acaa89803dcd"},"source_bundle":{"url":"https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/1376b010fb46bf22e7dc85a572993dee1224d4c8/tools/hcsn/reflected_comparison_20261221/CLOUD_INPUTS.zip","bytes":1375977,"sha256":"2fd626f0d2b26bed9d0b76137af892b3e4fc9dca91d57f621421591908a857e8"},"resources":{"outer_wall_seconds":600,"cpu_affinity_count":1,"address_space_bytes":2147483648,"address_space_scope":"RLIMIT_AS per process inherited by children, not a cgroup total","resource_limit_interpretation":"Requested maxima reduced to any lower inherited hard limit; actual before/after values retained","artifact_limit_bytes":33554432,"archive_reserve_seconds":45},"route":{"preferred":"hepta-runtime task-owned Colab CPU","owner":"root performs plan,execute,inspect,collect and release","unknown_request_policy":"Preserve original request ID and reconcile; never resubmit unknown science automatically"},"sealed_at_utc":"2026-12-22T03:57:34.026976+00:00"}'
#!/usr/bin/env python3
"""One task-owned, standard-library cloud bootstrap; no compiler/install/login.

CLI: python cloud_bootstrap.py RUN_PLAN.json
Cloud source: prepend _EMBEDDED_RUN_PLAN_JSON = '<sealed JSON string>'.
The separate run plan is frozen after publishing CLOUD_INPUTS.zip, not inside it.
"""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import resource
import sys
import time
import urllib.parse
import urllib.request
import zipfile

PREFIX = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"


def sha(path):
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024*1024), b""):
            value.update(block)
    return value.hexdigest()


def save(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False)+"\n")
    temporary.replace(path)


def relative(name):
    path = PurePosixPath(name)
    if not name or path.is_absolute() or ".." in path.parts or "\\" in name or str(path) != name:
        raise ValueError("noncanonical archive member")
    return Path(*path.parts)


def cap_resources(requested, records):
    """Apply upper bounds without raising an inherited hard limit."""
    for name, maximum in requested.items():
        key = getattr(resource, name)
        before = resource.getrlimit(key)
        cap = maximum if before[1] == resource.RLIM_INFINITY else min(maximum, before[1])
        item = {"requested_maximum": maximum, "before": list(before),
                "applied_cap": cap, "status": "attempted", "after": None}
        records[name] = item
        try:
            if cap <= 0:
                raise ValueError("inherited hard limit prevents execution: " + name)
            resource.setrlimit(key, (cap, cap))
            item.update(status="applied", after=list(resource.getrlimit(key)),
                        full_requested_cap_available=cap == maximum)
        except BaseException as error:
            item.update(status="failed", after=list(resource.getrlimit(key)),
                        error_type=type(error).__name__, error=str(error))
            raise


def fetch(item, target, receipt, receipt_path, deadline):
    url = item["url"]
    parsed = urllib.parse.urlsplit(url)
    suffix = url[len(PREFIX):] if url.startswith(PREFIX) else ""
    if (not suffix or not re.fullmatch(r"[0-9a-f]{40}", suffix.split("/", 1)[0])
            or parsed.query or parsed.fragment or parsed.username or parsed.password
            or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"])
            or type(item["bytes"]) is not int or not 0 < item["bytes"] <= 32*1024*1024):
        raise ValueError("asset requires size/SHA-pinned public full-commit GitHub URL")
    record = {"url": url, "expected_sha256": item["sha256"], "expected_bytes": item["bytes"], "status": "started"}
    receipt["downloads"].append(record)
    save(receipt_path, receipt)
    begin = time.monotonic()
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "hepta-reflected-comparison/1", "Accept-Encoding": "identity"})
        with urllib.request.urlopen(request, timeout=max(.1, min(20, deadline-time.monotonic()-60))) as response, target.open("xb") as handle:
            record["http_status"] = response.status
            if response.status != 200 or response.url != url:
                raise ValueError("unexpected HTTP status or redirect")
            total = 0
            while True:
                block = response.read(min(1024*1024, item["bytes"]-total+1))
                if not block:
                    break
                handle.write(block)
                total += len(block)
                if total > item["bytes"] or time.monotonic() >= deadline-60:
                    raise ValueError("download exceeded size or remaining budget")
        record.update(bytes=target.stat().st_size, sha256=sha(target))
        if record["bytes"] != item["bytes"] or record["sha256"] != item["sha256"]:
            raise ValueError("download identity mismatch")
        record["status"] = "verified"
    except BaseException as error:
        record.update(status="failed", error_type=type(error).__name__, error=str(error))
        record["partial_bytes"] = target.stat().st_size if target.is_file() else 0
        raise
    finally:
        record["wall_seconds"] = time.monotonic()-begin
        save(receipt_path, receipt)


def main(plan):
    start, cpu = time.monotonic(), time.process_time()
    root = Path.cwd()
    receipt_path = root / "BOOTSTRAP_RECEIPT.json"
    if receipt_path.exists() or (root / "RESULTS.zip").exists():
        raise ValueError("new task directory required; never reuse an earlier request")
    receipt = {"schema": "hepta.hcsn.reflected-comparison.bootstrap.v1", "status": "started", "downloads": [],
               "started_monotonic": start,
               "scientific_model_calls_before_exec": 0, "scientific_retries": 0,
               "python": sys.version, "machine": platform.machine(), "libc": platform.libc_ver()}
    save(receipt_path, receipt)
    try:
        if plan.get("schema") != "hepta.hcsn.reflected-comparison.run-plan.v1" or plan.get("status") != "sealed_for_one_execution":
            raise ValueError("RUN_PLAN is not sealed")
        host = plan["resources"]
        if (host["outer_wall_seconds"] != 600 or host["cpu_affinity_count"] != 1
                or host["address_space_bytes"] != 2*1024**3 or host["artifact_limit_bytes"] != 32*1024*1024):
            raise ValueError("resource envelope mismatch")
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise ValueError("sealed binary requires Linux x86_64")
        affinity = sorted(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {affinity[0]})
        receipt.update(affinity_before=affinity, affinity_after=sorted(os.sched_getaffinity(0)),
                       resources=host, resource_limit_adjustments={},
                       pid=os.getpid(), process_group_id=os.getpgrp(),
                       limit_scope="Requested maxima, reduced to any lower inherited hard limit; per-process, not cgroup limits")
        cap_resources({"RLIMIT_AS": 2*1024**3, "RLIMIT_CPU": 600,
                       "RLIMIT_FSIZE": 64*1024*1024, "RLIMIT_NOFILE": 256},
                      receipt["resource_limit_adjustments"])
        deadline = start+600
        stage, inputs = root / "comparison_package", root / "comparison_inputs"
        stage.mkdir(exist_ok=False)
        inputs.mkdir(exist_ok=False)
        parent, package_zip = root / "PARENT_RESULTS.zip", root / "CLOUD_INPUTS.zip"
        fetch(plan["parent_archive"], parent, receipt, receipt_path, deadline)
        fetch(plan["source_bundle"], package_zip, receipt, receipt_path, deadline)
        with zipfile.ZipFile(package_zip) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)) or any(x.is_dir() for x in archive.infolist()):
                raise ValueError("package requires unique file members without directory entries")
            manifest_bytes = archive.read("INPUT_MANIFEST.json")
            if hashlib.sha256(manifest_bytes).hexdigest() != plan["package_manifest_sha256"]:
                raise ValueError("package manifest mismatch")
            manifest = json.loads(manifest_bytes)
            files = manifest["files"]
            expected = [x["path"] for x in files]
            if "INPUT_MANIFEST.json" in expected or len(expected) != len(set(expected)) or set(names) != set(expected) | {"INPUT_MANIFEST.json"}:
                raise ValueError("undeclared or duplicate package members")
            if sum(x["bytes"] for x in files) > 64*1024*1024:
                raise ValueError("expanded package size exceeds bound")
            for item in files:
                info = archive.getinfo(item["path"])
                path = stage / relative(item["path"])
                if ((info.external_attr >> 16) & 0o170000) == 0o120000 or info.file_size != item["bytes"]:
                    raise ValueError("package link or member size mismatch")
                value = archive.read(item["path"])
                if hashlib.sha256(value).hexdigest() != item["sha256"]:
                    raise ValueError("package member identity mismatch")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(value)
            manifest_path = stage / "INPUT_MANIFEST.json"
            manifest_path.write_bytes(manifest_bytes)
        protocol_path = stage / relative(manifest["protocol_path"])
        if sha(protocol_path) != plan["protocol_sha256"]:
            raise ValueError("scientific protocol mismatch")
        protocol = json.loads(protocol_path.read_text())
        expected_parent = protocol["parent"]
        if (plan["parent_archive"]["url"] != expected_parent["url"] or sha(parent) != expected_parent["archive_sha256"]
                or parent.stat().st_size != expected_parent["archive_bytes"]):
            raise ValueError("parent differs from scientific protocol")
        input_records = {}
        with zipfile.ZipFile(parent) as archive:
            if len(archive.namelist()) != len(set(archive.namelist())):
                raise ValueError("duplicate parent members")
            for name, item in expected_parent["allowed_input_members"].items():
                if archive.getinfo(item["member"]).file_size != item["bytes"]:
                    raise ValueError("parent input member length mismatch")
                value = archive.read(item["member"])
                if hashlib.sha256(value).hexdigest() != item["sha256"]:
                    raise ValueError("parent input member identity mismatch")
                target = inputs / relative(item["destination"])
                target.write_bytes(value)
                input_records[name] = item
        binary = stage / relative(manifest["binary_path"])
        owner = stage / relative(manifest["owner_path"])
        binary.chmod(0o755)
        plan_path = root / "RUN_PLAN.json"
        save(plan_path, plan)
        receipt.update(status="verified_before_exec", input_members=input_records, package_manifest_sha256=sha(manifest_path),
                       protocol_sha256=sha(protocol_path), binary_sha256=sha(binary), owner_sha256=sha(owner),
                       wall_seconds_before_exec=time.monotonic()-start, cpu_seconds_before_exec=time.process_time()-cpu,
                       inherited_deadline_monotonic=deadline,
                       handoff="execv replaces only the runner-owned user child; preserves PID/process group and parent runner finalization")
        save(receipt_path, receipt)
        argv = [sys.executable, str(owner), "--package-root", str(stage), "--manifest", str(manifest_path),
                "--binary", str(binary), "--inputs", str(inputs), "--working-dir", str(root / "comparison_execution"),
                "--run-plan", str(plan_path), "--bootstrap-receipt", str(receipt_path),
                "--deadline-monotonic", repr(deadline), "--archive", str(root / "RESULTS.zip")]
        os.execv(sys.executable, argv)
    except BaseException as error:
        receipt.update(status="bootstrap_failed_before_science", error_type=type(error).__name__, error=str(error),
                       wall_seconds=time.monotonic()-start, cpu_seconds=time.process_time()-cpu)
        save(receipt_path, receipt)
        save(root / "RUN_PLAN.json", plan)
        with zipfile.ZipFile(root / "RESULTS.zip", "x", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.write(receipt_path, "BOOTSTRAP_RECEIPT.json")
            archive.write(root / "RUN_PLAN.json", "RUN_PLAN.json")
        save(root / "RESULT_IDENTITY.json", {"sha256": sha(root / "RESULTS.zip"), "bytes": (root / "RESULTS.zip").stat().st_size,
                                             "scientific_status": "not_started", "artifact_complete": False, "scientific_model_calls": 0})
        print(json.dumps({"status": receipt["status"], "error_type": type(error).__name__}))
        return 1


if __name__ == "__main__":
    embedded = globals().get("_EMBEDDED_RUN_PLAN_JSON")
    plan_value = json.loads(embedded) if embedded is not None else json.loads(Path(sys.argv[1]).read_text())
    raise SystemExit(main(plan_value))
