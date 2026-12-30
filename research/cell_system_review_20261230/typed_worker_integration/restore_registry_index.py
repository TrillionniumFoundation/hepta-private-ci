"""Restore official index bytes in this task's private Cargo sparse cache.

Locked versions/checksums are verified; real Cargo still resolves and compiles.
No workspace, source selection, package source, or existing cache is changed.
"""

import concurrent.futures
import hashlib
import json
import os
import time
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

TASK = Path("/home/qian-qi/hepta-cell-main-0a2c-20261230")
LOCK = TASK / "source/codex-rs/Cargo.lock"
INDEX = TASK / "cargo-home/registry/index/index.crates.io-1949cf8c6b5b557f"
EVIDENCE = TASK / "registry-index-restoration"
FORMAT_REFERENCE = (
    "https://doc.rust-lang.org/beta/nightly-rustc/"
    "cargo/sources/registry/index/cache/struct.SummariesCache.html"
)


def index_path(name):
    if len(name) < 3:
        return f"{len(name)}/{name}"
    if len(name) == 3:
        return f"3/{name[0]}/{name}"
    return f"{name[:2]}/{name[2:4]}/{name}"


def read_cache(path):
    raw = path.read_bytes()
    if raw[:5] != b"\x03\x02\x00\x00\x00":
        raise ValueError(f"unsupported Cargo cache header: {path}")
    fields = raw[5:].split(b"\x00")
    if not fields or fields[-1] != b"" or len(fields) % 2:
        raise ValueError(f"invalid cache framing: {path}")
    versions = {}
    for offset in range(1, len(fields) - 1, 2):
        version = fields[offset].decode("utf-8")
        entry = json.loads(fields[offset + 1])
        if entry["vers"] != version:
            raise ValueError(f"mismatched cache version: {path}")
        versions[version] = entry
    return versions


def check_locked(name, expected, versions):
    for version, checksum in expected.items():
        entry = versions.get(version)
        if entry is None:
            raise ValueError(f"locked version missing: {name}@{version}")
        if entry["name"].lower() != name or entry["cksum"] != checksum:
            raise ValueError(f"locked name/checksum mismatch: {name}@{version}")


def restore_one(name, expected):
    relative = index_path(name)
    destination = INDEX / ".cache" / relative
    if destination.exists():
        check_locked(name, expected, read_cache(destination))
        return {"name": name, "status": "existing-verified"}
    url = f"https://index.crates.io/{relative}"
    failures = []
    for attempt in range(1, 4):
        started = time.monotonic()
        try:
            with urllib.request.urlopen(url, timeout=20) as response:
                raw = response.read(16 * 1024 * 1024 + 1)
                if response.status != 200 or len(raw) > 16 * 1024 * 1024:
                    raise ValueError("invalid or oversized official response")
                etag = response.headers.get("ETag")
                modified = response.headers.get("Last-Modified")
            break
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            failures.append({"attempt": attempt, "error": str(error)})
            if attempt == 3:
                return {"name": name, "url": url, "status": "failed", "failures": failures}
            time.sleep(attempt)
    entries = []
    versions = {}
    for line in raw.splitlines():
        if not line:
            continue
        if b"\x00" in line:
            raise ValueError(f"NUL in official index JSON: {name}")
        entry = json.loads(line)
        if entry["name"].lower() != name:
            raise ValueError(f"unexpected package in official response: {name}")
        version = entry["vers"]
        if version in versions:
            raise ValueError(f"duplicate official version: {name}@{version}")
        versions[version] = entry
        entries.append((version.encode("utf-8"), line))
    check_locked(name, expected, versions)
    index_version = f"etag: {etag}" if etag else f"last-modified: {modified}" if modified else ""
    encoded = b"\x03\x02\x00\x00\x00" + index_version.encode("utf-8") + b"\x00"
    encoded += b"".join(version + b"\x00" + line + b"\x00" for version, line in entries)
    raw_path = EVIDENCE / "raw" / relative
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_bytes(raw)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".cell-0a2c.tmp")
    with temporary.open("xb") as output:
        output.write(encoded)
        output.flush()
        os.fsync(output.fileno())
    check_locked(name, expected, read_cache(temporary))
    if destination.exists():
        temporary.unlink()
        raise RuntimeError(f"private cache changed concurrently: {name}")
    temporary.rename(destination)
    return {
        "name": name, "url": url, "status": "restored-verified", "bytes": len(raw),
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "cache_sha256": hashlib.sha256(encoded).hexdigest(),
        "etag": etag, "last_modified": modified, "locked_versions": expected,
        "official_versions": len(entries), "seconds": time.monotonic() - started,
        "failures": failures,
    }


def main():
    lock_bytes = LOCK.read_bytes()
    locked = tomllib.loads(lock_bytes.decode("utf-8"))
    packages = {}
    for package in locked["package"]:
        source = package.get("source", "")
        if not source.startswith("registry+"):
            continue
        if source != "registry+https://github.com/rust-lang/crates.io-index":
            raise ValueError(f"unhandled registry source for {package['name']}")
        packages.setdefault(package["name"].lower(), {})[package["version"]] = package["checksum"]
    sample = next((INDEX / ".cache").rglob("serde"))
    read_cache(sample)
    EVIDENCE.mkdir(exist_ok=True)
    record = {
        "cargo_lock_sha256": hashlib.sha256(lock_bytes).hexdigest(),
        "format_reference": FORMAT_REFERENCE,
        "existing_cargo_cache_sample": str(sample),
        "existing_cargo_cache_sample_sha256": hashlib.sha256(sample.read_bytes()).hexdigest(),
        "workers": 4, "packages": len(packages), "results": [],
    }
    result_path = EVIDENCE / "RESULT.json"
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = {executor.submit(restore_one, name, versions): name for name, versions in packages.items()}
        for future in concurrent.futures.as_completed(futures):
            name = futures[future]
            try:
                result = future.result()
            except Exception as error:
                result = {"name": name, "status": "failed", "error": str(error)}
            record["results"].append(result)
            if len(record["results"]) % 25 == 0 or result["status"] == "failed":
                result_path.write_text(json.dumps(record, indent=2) + "\n")
                counts = {}
                for item in record["results"]:
                    counts[item["status"]] = counts.get(item["status"], 0) + 1
                print(json.dumps({"completed": len(record["results"]), "counts": counts}), flush=True)
    assert LOCK.read_bytes() == lock_bytes, "Cargo.lock changed during restoration"
    record["cargo_lock_unchanged"] = True
    record["failed"] = sum(item["status"] == "failed" for item in record["results"])
    record["complete"] = True
    result_path.write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps({"complete": True, "failed": record["failed"], "record": str(result_path)}), flush=True)
    if record["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
