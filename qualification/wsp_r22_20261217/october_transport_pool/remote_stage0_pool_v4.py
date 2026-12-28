"""One transport-only stage0 pilot, preserving the published v3 data contract.

New code changes HTTP connection lifetime only. It never decodes quotes, opens
NPZ/model files, starts services, or reads selection/final data. Original v3
source and its helpers are imported from a verified byte snapshot, not edited.
"""
import argparse
import datetime as dt
import fcntl
import hashlib
import http.client
import json
import os
from pathlib import Path
import ssl
import time
import types
import urllib.error
import urllib.parse
import urllib.request

BASE_SHA = "18d0bf5e84716aa80e08a5deae24d468411b6eafc6d9afb7eefb60d778fb84bb"
MANIFEST_SHA = "1c7a226f9767255bb128ebae5b8cb0faef2866eec4bd2b1b08abd116f32bc1ae"
DECODER_SHA = "085282f586baa04e1ef458543904984af3e2726591f012102c81e144ee8cd115"
PREVIOUS_RECEIPT_SHA = "e4cfdc9eb6761c9deb4d03687f5441a6f56cf1f5177e8854cb56d7e146300ef3"
PREVIOUS_RECEIPT = "recovery_e4cfdc9eb6761c9d.json"
PRIOR_SOURCE_ATTEMPTS = 16
PRIOR_VERIFIED = 40
FIRST_MISSING = "2026/09/08/12h_ticks.bi5"
PILOT_ID = "wsp-r22-stage0-pool-pilot-ef7f2d66edc9-01"
HOSTS = ("www.dukascopy.com", "datafeed.dukascopy.com")
REDIRECTS = (301, 302, 303, 307, 308)
TIMEOUT = 25
MAX_REDIRECT_DRAIN = 65536
MAX_PASS_SECONDS = 1500


def require(condition, text):
    if not condition:
        raise ValueError(text)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def load_base(path):
    # Avoid importlib re-opening a different snapshot after the identity check.
    path = Path(path)
    before = path.lstat()
    require(path.is_file() and before.st_nlink == 1 and not path.is_symlink(),
            "original helper is not a private regular file")
    data = path.read_bytes()
    after = path.lstat()
    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(key(before) == key(after) and digest(data) == BASE_SHA,
            "original v3 source identity")
    module = types.ModuleType("pinned_stage0_v3")
    module.__file__ = str(path)
    exec(compile(data, str(path), "exec"), module.__dict__)
    require(module.MANIFEST_SHA256 == MANIFEST_SHA and module.TIMEOUT_SECONDS == TIMEOUT,
            "original constants differ")
    return module


class CanonicalPool:
    """At most one HTTPSConnection per canonical host; never retry a request."""

    def __init__(self, connection_factory=None, proxy_reader=None, clock=None):
        self.clock = time.monotonic if clock is None else clock
        self.events = []
        self.connections = {}
        self.connection_ids = {}
        self.connect_attempts = 0
        self.completed_tls_connects = 0
        self.requests = 0
        self.reused_socket_requests = 0
        self.closed = False
        self.started_clock = self.clock()
        proxies = (urllib.request.getproxies if proxy_reader is None else proxy_reader)()
        # Direct http.client does not implement urllib's proxy policy. Refuse,
        # rather than silently bypassing any explicitly configured proxy.
        require(not any(v for k, v in proxies.items() if k.lower() not in ("no", "no_proxy")),
                "configured proxy unsupported: zero requests")
        self.context = ssl.create_default_context()
        require(self.context.check_hostname and self.context.verify_mode == ssl.CERT_REQUIRED,
                "default TLS verification required")
        self.factory = http.client.HTTPSConnection if connection_factory is None else connection_factory

    def close(self):
        for conn in self.connections.values():
            conn.close()
        self.closed = True

    def target(self, value, row, upgrade=False):
        p = urllib.parse.urlsplit(value)
        require(p.scheme in (("http", "https") if upgrade else ("https",))
                and p.netloc in HOSTS and not p.fragment,
                "noncanonical HTTPS publisher redirect")
        require(p.path == "/datafeed/EURUSD/" + row["path"],
                "redirect escaped the exact current stage0 hour")
        return urllib.parse.urlunsplit(("https", p.netloc, p.path, p.query, ""))

    def request(self, url, row):
        require(not self.closed and self.clock() - self.started_clock < MAX_PASS_SECONDS,
                "transport closed or pass time budget exhausted")
        p = urllib.parse.urlsplit(self.target(url, row))
        host = p.netloc
        if host not in self.connections:
            require(len(self.connections) < 2, "two canonical connections only")
            self.connections[host] = self.factory(host, timeout=TIMEOUT, context=self.context)
        conn = self.connections[host]
        reused = conn.sock is not None
        event = {"ordinal": self.requests, "hour": row["path"], "url": url, "host": host,
                 "started": now(), "socket_present_before": reused,
                 "connect_attempted": False, "tls_connect_completed": False,
                 "request_sent": False}
        self.events.append(event)
        t0 = self.clock()
        try:
            if not reused:
                self.connect_attempts += 1
                event["connect_attempted"] = True
                self.connection_ids[host] = self.connect_attempts
                conn.connect()
                require(conn.sock is not None, "connect returned no socket")
                self.completed_tls_connects += 1
                event["tls_connect_completed"] = True
            event["connection_id"] = self.connection_ids[host]
            target = urllib.parse.urlunsplit(("", "", p.path, p.query, ""))
            self.requests += 1
            if reused:
                self.reused_socket_requests += 1
            conn.request("GET", target, headers={
                "User-Agent": "HeptaResearch/1.0 fixed published stage0 recovery",
                "Accept-Encoding": "identity"})
            event["request_sent"] = True
            response = conn.getresponse()
            event.update(status=response.status, http_version=response.version,
                         connection_header=response.getheader("Connection"),
                         will_close=response.will_close,
                         retry_after=response.getheader("Retry-After"))
            return conn, response, event, t0
        except Exception as exc:
            event.update(failure_type=type(exc).__name__, failure_message=str(exc)[:500],
                         seconds=self.clock() - t0)
            conn.close()
            raise

    def fetch(self, row):
        """Return only a fully verified published body and its exact final URL."""
        url = "https://www.dukascopy.com/datafeed/EURUSD/" + row["path"]
        redirects = []
        for redirect_count in range(11):
            conn, response, event, t0 = self.request(url, row)
            try:
                if response.status in REDIRECTS:
                    location = response.getheader("Location")
                    require(type(location) is str and location, "redirect without Location")
                    supplied = urllib.parse.urljoin(url, location)
                    event.update(location=location, provided_url=supplied, followed=False)
                    require(redirect_count < 10, "too many canonical redirects")
                    target = self.target(supplied, row, upgrade=True)
                    body = response.read(MAX_REDIRECT_DRAIN + 1)
                    drained = len(body) <= MAX_REDIRECT_DRAIN and response.isclosed()
                    event.update(redirect_body_bytes_read=len(body), fully_drained=drained)
                    if not drained or response.will_close:
                        conn.close()
                    event.update(to=target, https_upgrade=target != supplied, followed=True)
                    redirects.append({k: event[k] for k in
                                      ("url", "location", "provided_url", "status",
                                       "to", "https_upgrade", "followed")})
                    url = target
                    continue
                if response.status != 200:
                    raise urllib.error.HTTPError(url, response.status, "publisher status",
                                                 response.headers, None)
                body = response.read(row["bytes"] + 1)
                event.update(body_bytes_read=len(body), fully_drained=response.isclosed())
                require(len(body) == row["bytes"] and digest(body) == row["sha256"],
                        "downloaded bytes differ from the published hour")
                if not response.isclosed() or response.will_close:
                    conn.close()
                event["body_verified"] = True
                return body, url, redirects
            except Exception as exc:
                event.update(failure_type=type(exc).__name__, failure_message=str(exc)[:500])
                conn.close()
                raise
            finally:
                event["seconds"] = self.clock() - t0
                response.close()
        raise AssertionError("bounded redirect loop exhausted")

    def summary(self):
        return {"connections_max": 2, "connect_attempts": self.connect_attempts,
                "completed_tls_connects": self.completed_tls_connects,
                "GET_attempts": self.requests, "reused_socket_GET_attempts": self.reused_socket_requests,
                "automatic_request_retries": 0, "elapsed_seconds": self.clock() - self.started_clock}


def recover(root, base):
    root = Path(root).resolve(strict=True)
    rows = base.manifest(root)
    prior_raw = base.stable_bytes(root / PREVIOUS_RECEIPT)
    require(digest(prior_raw) == PREVIOUS_RECEIPT_SHA, "previous complete source receipt identity")
    prior = json.loads(prior_raw)
    require(prior["source_sha256"] == BASE_SHA and prior["manifest_sha256"] == MANIFEST_SHA
            and prior["verified_hours"] == PRIOR_VERIFIED and not prior["complete"]
            and prior["failure"]["path"] == FIRST_MISSING
            and prior["failure"]["status"] is None, "frozen non503 continuation state")
    source_sha = digest(base.stable_bytes(Path(__file__)))
    started = now()
    verified, missing, observations = [], [], []
    current = None
    failure = None
    pool = None
    try:
        # The entire existing allowlist must match before any network operation.
        for row in rows:
            current = row["path"]
            if (root / current).exists():
                base.checked_hour(root, row)
                verified.append(row)
                observations.append({"path": current, "source": "verified_cache", "observed": now()})
            else:
                missing.append(row)
        expected = [{k: row[k] for k in ("path", "bytes", "sha256")} for row in verified]
        require(expected == prior["hours"] and len(verified) == PRIOR_VERIFIED
                and missing[0]["path"] == FIRST_MISSING,
                "cache changed since the admitted terminal source receipt")
        current = missing[0]["path"]
        claim = {"schema": "hepta.wsp.r22.stage0-pool-pilot-claim.v1", "pilot_id": PILOT_ID,
                 "source_sha256": source_sha, "base_source_sha256": BASE_SHA,
                 "previous_receipt_sha256": PREVIOUS_RECEIPT_SHA, "created": now()}
        base.publish_new(root / ("." + PILOT_ID + ".claim.json"),
                         (json.dumps(claim, sort_keys=True, indent=2) + "\n").encode())
        pool = CanonicalPool()
        for row in missing:
            current = row["path"]
            body, final_url, redirects = pool.fetch(row)
            destination = root / current
            require(destination.parent.resolve().is_relative_to(root), "destination escapes recovery root")
            base.publish_new(destination, body)
            base.checked_hour(root, row)
            verified.append(row)
            observations.append({"path": current, "source": "www", "status": 200,
                                 "observed": now(), "requested_url": base.ORIGIN + current,
                                 "final_url": final_url, "redirects": redirects})
            print(json.dumps({"hour": current, "verified": True}), flush=True)
    except Exception as exc:
        failure = {"path": current, "type": type(exc).__name__, "message": str(exc)[:500],
                   "status": getattr(exc, "code", None),
                   "retry_after": exc.headers.get("Retry-After")
                   if isinstance(exc, urllib.error.HTTPError) else None,
                   "observed": now()}
    finally:
        if pool is not None:
            pool.close()
    verified.sort(key=lambda row: row["path"])
    receipt = {"schema": "hepta.wsp.r22.remote-stage0-connection-pool.v1", "stage": 0,
               "pilot_id": PILOT_ID, "manifest_sha256": MANIFEST_SHA, "source_sha256": source_sha,
               "base_source_sha256": BASE_SHA, "decoder_sha256": DECODER_SHA,
               "origin": base.ORIGIN, "origin_fallback": False, "started": started, "finished": now(),
               "prior_source_attempts": PRIOR_SOURCE_ATTEMPTS, "this_source_pass": 17,
               "prior_receipt_sha256": PREVIOUS_RECEIPT_SHA,
               "prior_same_hour_503_streak": 0, "minimum_503_cooldown_seconds": 120,
               "consecutive_503_same_hour_stop": 3, "automatic_source_passes": 1,
               "complete": failure is None and len(verified) == 88,
               "expected_hours": 88, "verified_hours": len(verified), "failure": failure,
               "redirect_policy": "server-directed canonical HTTPS hosts, same current hour; HTTP Location upgraded",
               "transport": pool.summary() if pool else {"created": False, "GET_attempts": 0},
               "http_events": pool.events if pool else [], "observations": observations,
               "hours": [{k: row[k] for k in ("path", "bytes", "sha256")} for row in verified],
               "selection_or_final_accessed": False, "decoded_quotes": False,
               "model_or_DP_or_fitting": False}
    result = base.bundle(root, verified, receipt)
    result.update(complete=receipt["complete"], verified_hours=len(verified), failure=failure,
                  transport=receipt["transport"])
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if receipt["complete"] else 2


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path)
    args = ap.parse_args()
    os.umask(0o077)
    root = args.root.resolve(strict=True)
    base = load_base(root / "remote_stage0_v3.py")
    fd = os.open(root / ".stage0_recovery.lock",
                 os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        raise SystemExit(recover(root, base))
    finally:
        os.close(fd)


if __name__ == "__main__":
    main()
