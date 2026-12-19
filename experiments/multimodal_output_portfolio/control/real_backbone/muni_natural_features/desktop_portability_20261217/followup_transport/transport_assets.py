"""Fixed twelve public assets, bounded streaming, create-only files and retained partials."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import stat
import sys
import time
import traceback
import types
from urllib.parse import urljoin, urlsplit
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener

START = time.monotonic()
DEADLINE = START + 18000
COMMON_SHA = "b8584781a91e088e9f882a6a57f2368afb590d3dfcae205d79699b8fcd80bc5c"
MANIFEST_SHA = "f7ca905a8426dfb62a4c67bd3c53350f7204048815bade98263ffa2d0075b00d"
MIB = 1024 ** 2
TOTAL_CAP = 2282180074
IMAGE_CAP = 32 * MIB


def public_https(url):
    p = urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.username or p.password or p.port not in (None, 443):
        raise ValueError("Only ordinary public HTTPS redirects without userinfo")
    return p


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def open_public(row, result):
    opener = build_opener(ProxyHandler({}), NoRedirect(), HTTPSHandler())
    url = row["url"]
    for hop in range(6):
        public_https(url)
        remaining = DEADLINE - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Asset deadline before HTTP request")
        request = Request(url, headers={"Accept-Encoding": "identity", "User-Agent": "Hepta-natural36-assets/1"})
        result["http_requests_attempted"] = hop + 1
        try:
            return opener.open(request, timeout=min(30.0, remaining))
        except HTTPError as exc:
            if exc.code not in (301, 302, 303, 307, 308) or hop == 5:
                exc.close()
                raise
            location = exc.headers.get("Location")
            exc.close()
            if not location:
                raise ValueError("Redirect location missing")
            url = urljoin(url, location)
            public_https(url)
            result["redirects"] = hop + 1
    raise RuntimeError("Redirect bound")


def file_identity(path, cap):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > cap:
        raise ValueError("Existing asset must be a bounded ordinary file")
    digest, count = hashlib.sha256(), 0
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(MIB), b""):
            if time.monotonic() >= DEADLINE:
                raise TimeoutError("Asset identity deadline")
            count += len(block)
            if count > cap:
                raise ValueError("Asset byte cap")
            digest.update(block)
    if count != info.st_size:
        raise ValueError("Asset changed while hashing")
    return {"bytes": count, "sha256": digest.hexdigest()}


def transfer(row, path, cap, result):
    partial = path.with_name(path.name + ".partial")
    if partial.exists() or partial.is_symlink():
        raise FileExistsError("Preserve the original partial; no automatic resume/retry")
    public_https(row["url"])
    digest, count = hashlib.sha256(), 0
    result.update(logical_initial_requests_attempted=1, redirects=0, received_bytes=0,
                  verified_written_prefix_bytes=0, partial_sha256_verified=False)
    try:
        with open_public(row, result) as response:
            if response.status != 200 or response.headers.get("Content-Encoding", "identity") not in ("", "identity"):
                raise RuntimeError("Full unencoded HTTP200 required")
            length = response.headers.get("Content-Length")
            if length is not None and (not length.isdigit() or int(length) > cap):
                raise ValueError("Declared HTTP body size exceeds fixed cap")
            if row["bytes"] is not None and length is not None and int(length) != row["bytes"]:
                raise ValueError("Declared fixed asset length mismatch")
            result["http_status"] = response.status
            with partial.open("xb", buffering=0) as output:
                while True:
                    if time.monotonic() >= DEADLINE:
                        raise TimeoutError("Asset whole deadline")
                    block = response.read(min(MIB, cap - count + 1))
                    if not block:
                        break
                    result["received_bytes"] += len(block)
                    if count + len(block) > cap:
                        raise ValueError("Actual HTTP body exceeds fixed cap")
                    written = output.write(block)
                    if written:
                        digest.update(block[:written])
                        count += written
                    result["verified_written_prefix_bytes"] = count
                    if written != len(block):
                        raise OSError("Short asset file write")
                os.fsync(output.fileno())
        observed = {"bytes": count, "sha256": digest.hexdigest()}
        if observed["sha256"] != row["sha256"] or (row["bytes"] is not None and count != row["bytes"]):
            raise ValueError("Complete fixed asset identity mismatch")
        if time.monotonic() > DEADLINE or partial.stat().st_size != count:
            raise RuntimeError("Final asset identity/deadline")
        os.link(partial, path)
        partial.unlink()
        if file_identity(path, cap) != observed:
            raise ValueError("Saved asset differs from streamed bytes")
        result.update(complete=True, bytes=count, sha256=digest.hexdigest(), reused_existing=False)
    finally:
        if partial.exists():
            actual = partial.lstat()
            result["partial_path"] = str(partial)
            result["partial_bytes"] = actual.st_size
            result["verified_written_prefix_sha256"] = digest.hexdigest()
            result["written_prefix_hash_matches_observed_size"] = stat.S_ISREG(actual.st_mode) and actual.st_size == count


def retained_bytes(rows, root):
    total = images = 0
    for row in rows:
        path = root / row["path"]
        for candidate in (path, path.with_name(path.name + ".partial")):
            if candidate.exists() or candidate.is_symlink():
                info = candidate.lstat()
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError("Only ordinary named asset files")
                total += info.st_size
                if row["bytes"] is None:
                    images += info.st_size
    return total, images


def main(a):
    common = (Path(__file__).resolve().parent / "preparation_runtime.py").read_bytes()
    if len(common) > 32768 or hashlib.sha256(common).hexdigest() != COMMON_SHA:
        raise ValueError("Exact preparation runtime")
    R = types.ModuleType("preparation_runtime")
    exec(compile(common, "preparation_runtime.py", "exec"), R.__dict__)
    own = R.read(__file__)
    R.directory(R.ROOT.parent)
    R.directory(R.ROOT, create=True)
    folder = R.ROOT / "asset_transport_v1"
    folder.mkdir(mode=0o700)
    report = {"schema": "muni-desktop-fixed-public-assets-v1", "complete": False,
              "source": R.identity(own), "runtime": R.identity(common), "assets": [], "errors": [],
              "model_forwards": 0, "automatic_retries": 0, "automatic_resumptions": 0,
              "declared_wall_seconds": 18000, "total_named_asset_byte_cap": TOTAL_CAP,
              "no_credential_files_or_provider_accounts_used": True}
    try:
        if not sys.flags.isolated or sys.flags.optimize or sys.platform != "linux":
            raise RuntimeError("Linux -I with optimize0")
        report["host"] = R.host(512 * MIB)
        limit, _ = resource.getrlimit(resource.RLIMIT_FSIZE)
        if limit != resource.RLIM_INFINITY and limit < 1315848919:
            raise RuntimeError("Normal file-write limit cannot admit the intact MUNI asset; no limit is raised")
        raw = R.read(a.manifest, MANIFEST_SHA, cap=MIB)
        manifest = json.loads(raw)
        rows = manifest["assets"]
        if len(rows) != 12 or len({row["path"] for row in rows}) != 12:
            raise ValueError("Exact twelve-asset manifest")
        for row in rows:
            parts = PurePosixPath(row["path"]).parts
            if (not parts or parts[0] != "assets" or str(PurePosixPath(row["path"])) != row["path"]
                    or any(x in ("", ".", "..") for x in parts) or "\\" in row["path"]):
                raise ValueError("Pinned asset path")
            public_https(row["url"])
        free = os.statvfs(R.ROOT)
        available = free.f_bavail * free.f_frsize
        current, image_bytes = retained_bytes(rows, R.ROOT)
        if current > TOTAL_CAP or image_bytes > IMAGE_CAP or available < TOTAL_CAP - current + 2 * MIB:
            raise RuntimeError("Actual named-file budget or free space")
        report["free_bytes_before"] = available
        report["manifest"] = R.identity(raw)
        for row in rows:
            if time.monotonic() >= DEADLINE:
                raise TimeoutError("Asset phase deadline before next file")
            result = {"path": row["path"], "original_public_url": row["url"],
                      "expected_sha256": row["sha256"], "expected_bytes": row["bytes"],
                      "complete": False}
            report["assets"].append(result)
            path = R.ROOT / row["path"]
            parent = R.ROOT
            for part in PurePosixPath(row["path"]).parts[:-1]:
                parent = R.directory(parent / part, create=True)
            try:
                partial = path.with_name(path.name + ".partial")
                if partial.exists() or partial.is_symlink():
                    raise FileExistsError("Prior partial requires explicit reconciliation; not replayed")
                _, image_bytes = retained_bytes(rows, R.ROOT)
                if path.exists() or path.is_symlink():
                    observed = file_identity(path, row["bytes"] if row["bytes"] is not None else 8 * MIB)
                    if observed["sha256"] != row["sha256"] or (row["bytes"] is not None and observed["bytes"] != row["bytes"]):
                        raise ValueError("Existing named file is not the fixed asset; retained unchanged")
                    result.update(complete=True, reused_existing=True, **observed)
                else:
                    cap = row["bytes"] if row["bytes"] is not None else min(8 * MIB, IMAGE_CAP - image_bytes)
                    if cap <= 0:
                        raise ValueError("Image aggregate budget exhausted")
                    transfer(row, path, cap, result)
            except BaseException:
                result["error"] = traceback.format_exc()
            total, images = retained_bytes(rows, R.ROOT)
            report.update(named_asset_bytes=total, named_image_bytes=images)
            print(json.dumps({"asset": row["path"], "complete": result["complete"],
                              "bytes": result.get("bytes"), "partial_bytes": result.get("partial_bytes")}), flush=True)
            if total > TOTAL_CAP or images > IMAGE_CAP:
                raise RuntimeError("Actual retained file budget exceeded")
        if R.read(a.manifest, MANIFEST_SHA, cap=MIB) != raw or R.read(__file__) != own:
            raise ValueError("Transport source or manifest changed")
        report["complete"] = len(report["assets"]) == 12 and all(row["complete"] for row in report["assets"])
    except BaseException:
        report["errors"].append(traceback.format_exc())
    report["process_cpu_seconds"] = time.process_time()
    report["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    report["elapsed_before_receipt_seconds"] = time.monotonic() - START
    report["complete"] = report["complete"] and time.monotonic() <= DEADLINE
    output = folder / "receipt.json"
    data = R.json_bytes(report)
    R.new_bytes(output, data, cap=512 * 1024)
    print(json.dumps({"complete": report["complete"], "receipt": str(output),
                      "identity": R.identity(data)}), flush=True)
    if time.monotonic() > DEADLINE:
        report.update(complete=False, late_publication=True)
        data = R.json_bytes(report)
        if len(data) > 512 * 1024:
            raise RuntimeError("Failure receipt cap")
        output.write_bytes(data)
    return 0 if report["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    raise SystemExit(main(parser.parse_args()))
