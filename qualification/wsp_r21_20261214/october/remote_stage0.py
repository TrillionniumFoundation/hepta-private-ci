"""Recover only the 88 published fit hours, on one host and one fixed origin.

This standalone standard-library program does not decode quotes or open NPZ,
selection, final, checkpoints, services, or credentials. Any failed request or
cache identity stops the run. Failed runs retain a receipt and a verified-only
partial bundle; they are never silently retried. Only server-directed canonical
redirects between the two Dukascopy datafeed hosts are allowed. An observed HTTP
Location is upgraded to HTTPS without changing its host, path or query; every
returned body must still match the published hour's exact byte length and SHA.
"""

import argparse
import datetime as dt
import fcntl
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import tarfile
import tempfile
import urllib.error
import urllib.parse
import urllib.request

MANIFEST_SHA256 = "1c7a226f9767255bb128ebae5b8cb0faef2866eec4bd2b1b08abd116f32bc1ae"
FIT_DAYS = (5, 6, 7, 8, 9, 12, 13, 14)
ORIGIN = "https://www.dukascopy.com/datafeed/EURUSD/"
TIMEOUT_SECONDS = 25


def sha(body):
    return hashlib.sha256(body).hexdigest()


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def regular(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "not a private regular file")
    return info


def stable_bytes(path):
    before = regular(path)
    body = path.read_bytes()
    after = regular(path)
    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(key(before) == key(after) and len(body) == after.st_size, "file changed while read")
    return body


def publish_new(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".stage0-", delete=False) as f:
            temporary = Path(f.name)
            f.write(body)
            f.flush()
            os.fsync(f.fileno())
        os.link(temporary, path)
        # The extra temporary hard link is removed before later regular() reads.
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def manifest(root):
    body = stable_bytes(root / "stage0_manifest.json")
    require(sha(body) == MANIFEST_SHA256, "published manifest identity differs")
    record = json.loads(body)
    require(record["stage"] == 0 and [row["day"] for row in record["days"]] == list(FIT_DAYS),
            "not the exact eight fit dates")
    rows = [hour for day in record["days"] for hour in day["hours"]]
    names = [f"2026/09/{day:02}/{hour:02}h_ticks.bi5" for day in FIT_DAYS for hour in range(5, 16)]
    require(len(rows) == 88 and [row["path"] for row in rows] == names, "exact 88-hour inventory required")
    for row in rows:
        require(type(row["bytes"]) is int and 0 < row["bytes"] <= 4 << 20,
                "invalid published byte length")
        require(re.fullmatch("[0-9a-f]{64}", row["sha256"]) is not None, "invalid published SHA")
    return rows


def canonical_url(url, *, upgrade=False):
    parts = urllib.parse.urlsplit(url)
    require(parts.scheme in (("http", "https") if upgrade else ("https",))
            and parts.netloc in ("www.dukascopy.com", "datafeed.dukascopy.com")
            and not parts.fragment, "noncanonical datafeed redirect")
    return urllib.parse.urlunsplit(("https", parts.netloc, parts.path, parts.query, ""))


class CanonicalRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self):
        self.events = []

    def redirect_request(self, request, response, code, message, headers, new_url):
        event = {"from": request.full_url, "location": headers.get("Location"),
                 "provided_url": new_url, "status": code, "followed": False}
        self.events.append(event)
        try:
            require(len(self.events) <= 10, "too many canonical redirects")
            target = canonical_url(new_url, upgrade=True)
        except ValueError:
            raise urllib.error.HTTPError(request.full_url, code, "noncanonical datafeed redirect", headers, response)
        redirected = super().redirect_request(request, response, code, message, headers, target)
        event.update(to=target, https_upgrade=target != new_url, followed=redirected is not None)
        return redirected


def checked_hour(root, row):
    path = root / row["path"]
    require(path.parent.resolve().is_relative_to(root), "cache parent escapes recovery root")
    body = stable_bytes(path)
    require(len(body) == row["bytes"] and sha(body) == row["sha256"], "published hourly identity differs")
    return body


def bundle(root, verified, receipt):
    receipt_body = (json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    receipt_sha = sha(receipt_body)
    receipt_path = root / ("recovery_" + receipt_sha[:16] + ".json")
    publish_new(receipt_path, receipt_body)
    archive = root / ("stage0_verified_" + receipt_sha[:16] + ".tar.gz")
    memory = io.BytesIO()
    with gzip.GzipFile(fileobj=memory, mode="wb", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w", format=tarfile.PAX_FORMAT) as tar:
            entries = [(row["path"], checked_hour(root, row)) for row in verified]
            entries.append(("recovery.json", receipt_body))
            for name, body in entries:
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = len(body), 0o600, 0
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                tar.addfile(info, io.BytesIO(body))
    data = memory.getvalue()
    publish_new(archive, data)
    return {"receipt_path": str(receipt_path), "receipt_sha256": receipt_sha,
            "bundle_path": str(archive), "bundle_sha256": sha(data), "bundle_bytes": len(data)}


def recover(root):
    root = Path(root).resolve(strict=True)
    rows = manifest(root)
    started = now()
    observed, verified = [], []
    failure = None
    current = None
    redirects = CanonicalRedirect()
    opener = urllib.request.build_opener(redirects)
    try:
        # Check all existing white-listed bytes before making any network request.
        missing = []
        for row in rows:
            current = row["path"]
            if (root / current).exists():
                checked_hour(root, row)
                verified.append(row)
                observed.append({"path": current, "source": "verified_cache", "observed": now()})
            else:
                missing.append(row)
        for row in missing:
            current = row["path"]
            url = ORIGIN + current
            redirects.events = []
            request = urllib.request.Request(url, headers={
                "User-Agent": "HeptaResearch/1.0 fixed published stage0 recovery",
                "Accept-Encoding": "identity"})
            with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
                final_url = response.geturl()
                require(response.status == 200 and canonical_url(final_url) == final_url,
                        "status or canonical HTTPS publisher URL differs")
                body = response.read(row["bytes"] + 1)
            require(len(body) == row["bytes"] and sha(body) == row["sha256"],
                    "downloaded bytes differ from the published hour")
            destination = root / current
            require(destination.parent.resolve().is_relative_to(root), "destination escapes recovery root")
            publish_new(destination, body)
            checked_hour(root, row)
            verified.append(row)
            observed.append({"path": current, "source": "www", "status": 200, "observed": now(),
                             "requested_url": url, "final_url": final_url,
                             "redirects": list(redirects.events)})
            print(json.dumps({"hour": current, "verified": True}), flush=True)
    except Exception as exc:
        failure = {"path": current, "type": type(exc).__name__, "message": str(exc)[:500],
                   "status": getattr(exc, "code", None),
                   "retry_after": exc.headers.get("Retry-After")
                   if isinstance(exc, urllib.error.HTTPError) else None, "observed": now(),
                   "redirects": list(redirects.events)}
    verified.sort(key=lambda row: row["path"])
    receipt = {"schema": "hepta.wsp.r21.remote-stage0.v1", "stage": 0,
               "manifest_sha256": MANIFEST_SHA256, "source_sha256": sha(Path(__file__).read_bytes()),
               "origin": ORIGIN, "started": started, "finished": now(),
               "origin_fallback": False,
               "redirect_policy": "server-directed Dukascopy canonical hosts only; HTTP Location upgraded to HTTPS with host/path/query preserved; published body SHA required",
               "complete": failure is None and len(verified) == 88,
               "expected_hours": 88, "verified_hours": len(verified),
               "failure": failure, "observations": observed,
               "hours": [{key: row[key] for key in ("path", "bytes", "sha256")} for row in verified],
               "selection_or_final_accessed": False, "decoded_quotes": False}
    result = bundle(root, verified, receipt)
    result.update(complete=receipt["complete"], verified_hours=len(verified), failure=failure)
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if receipt["complete"] else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    root = args.root.resolve(strict=True)
    lock_path = root / ".stage0_recovery.lock"
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(lock_path, flags, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        raise SystemExit(recover(root))
    finally:
        os.close(descriptor)


if __name__ == "__main__":
    main()
