"""One fixed HTTPS acquisition, supervised by the unchanged command Owner."""
from hashlib import sha256
from pathlib import Path
import json
import os
import ssl
import sys
import time
import urllib.parse
import urllib.request

ROOT = Path("/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v1")
ALLOW = {
    "metadata": {"pypi.org"},
    "wheel": {"files.pythonhosted.org"},
    "model": {"huggingface.co", "cdn-lfs.huggingface.co", "cas-bridge.xethub.hf.co"},
}

def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)

def checked_url(url, kind):
    p = urllib.parse.urlsplit(url)
    need(p.scheme == "https" and p.hostname in ALLOW[kind] and p.port in (None, 443)
         and p.username is None and p.password is None and not p.fragment,
         "fixed_https_origin")
    return p

def public_url(url):
    p = urllib.parse.urlsplit(url)
    return {"scheme": p.scheme, "host": p.hostname, "path": p.path,
            "query_sha256": sha256(p.query.encode()).hexdigest() if p.query else None}

def main():
    need(len(sys.argv) == 3, "one_job_and_exact_sha")
    path = Path(sys.argv[1])
    need(path.is_absolute() and path.resolve(strict=True) == path
         and path.parent.name == "jobs" and path.parent.parent.parent == ROOT
         and path.parent.parent.name in ("resolve_v1", "deploy_v1"),
         "fixed_job_path")
    st = path.stat()
    need(path.is_file() and st.st_nlink == 1 and st.st_size <= 65536, "job_regular_cap")
    raw = path.read_bytes()
    need(sha256(raw).hexdigest() == sys.argv[2], "job_complete_hash")
    job = json.loads(raw)
    need(set(job) == {"schema", "kind", "index", "url", "output", "bytes", "sha256",
                     "byte_cap", "deadline", "socket_timeout"} and
         job["schema"] == "hepta.minilm.single-acquisition.v1", "fixed_job_schema")
    kind = job["kind"]
    need(kind in ALLOW and type(job["index"]) is int and 0 <= job["index"] < 26,
         "fixed_acquisition_kind_index")
    target = Path(job["output"])
    relative = target.relative_to(ROOT)
    need(relative.parts[0] in ("resolve_v1", "wheelhouse_v1", "model_v1")
         and all(p not in ("", ".", "..") for p in relative.parts)
         and target.parent.resolve(strict=True) == target.parent
         and not target.exists() and not target.is_symlink(), "create_only_download_target")
    need(type(job["byte_cap"]) is int and 0 < job["byte_cap"] <= 32 << 20
         and type(job["socket_timeout"]) is int and 0 < job["socket_timeout"] <= 10
         and type(job["deadline"]) in (int, float), "bounded_network_job")
    if kind == "metadata":
        need(relative.parts[:2] == ("resolve_v1", "metadata")
             and job["bytes"] is None and job["sha256"] is None
             and 0 < job["byte_cap"] <= 2 << 20, "metadata_only_target")
    else:
        need(relative.parts[0] == ("wheelhouse_v1" if kind == "wheel" else "model_v1")
             and type(job["bytes"]) is int and 0 < job["bytes"] <= job["byte_cap"]
             and type(job["sha256"]) is str and len(job["sha256"]) == 64,
             "fixed_payload_length_hash")
    checked_url(job["url"], kind)
    record = {"schema": "hepta.minilm.single-acquisition-result.v1",
              "kind": kind, "index": job["index"], "url": public_url(job["url"]),
              "output": str(target), "started_ns": time.monotonic_ns(),
              "redirects": [], "bytes": 0, "received_bytes": 0, "sha256": None, "complete": False,
              "error": None, "cleanup_errors": [], "https_chain_and_hostname_verified": False}
    digest = sha256()
    response = out = None
    first = None

    class Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, request, fp, code, message, headers, newurl):
            need(len(record["redirects"]) < 4, "redirect_cap")
            checked_url(newurl, kind)
            record["redirects"].append({"code": code, "target": public_url(newurl)})
            return super().redirect_request(request, fp, code, message, headers, newurl)

    try:
        need(time.monotonic() < job["deadline"], "single_acquisition_deadline")
        context = ssl.create_default_context()
        need(context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED,
             "verified_default_https_context")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), Redirect(),
                                             urllib.request.HTTPSHandler(context=context))
        request = urllib.request.Request(job["url"], headers={
            "Accept-Encoding": "identity", "User-Agent": "hepta-fixed-minilm-inputs/1"})
        response = opener.open(request, timeout=min(job["socket_timeout"],
                                                   job["deadline"] - time.monotonic()))
        need(response.status == 200 and response.headers.get("Content-Encoding", "identity")
             == "identity", "complete_identity_http_response")
        checked_url(response.url, kind)
        declared = response.headers.get("Content-Length")
        if declared is not None:
            need(declared.isdecimal() and int(declared) <= job["byte_cap"],
                 "declared_content_length_cap")
            if job["bytes"] is not None:
                need(int(declared) == job["bytes"], "declared_exact_payload_length")
        record["https_chain_and_hostname_verified"] = True
        out = target.open("xb")
        while True:
            need(time.monotonic() < job["deadline"], "single_acquisition_deadline")
            chunk = response.read(min(65536, job["byte_cap"] - record["bytes"] + 1))
            if not chunk:
                break
            record["received_bytes"] += len(chunk)
            need(len(chunk) <= job["byte_cap"] - record["bytes"], "acquisition_byte_cap")
            written = out.write(chunk)
            need(type(written) is int and 0 <= written <= len(chunk), "write_count")
            digest.update(chunk[:written])
            record["bytes"] += written
            need(written == len(chunk), "complete_acquisition_write")
        record["sha256"] = digest.hexdigest()
        need(time.monotonic() < job["deadline"], "single_acquisition_deadline")
        need(declared is None or record["bytes"] == int(declared), "http_length_complete")
        need(job["bytes"] is None or record["bytes"] == job["bytes"], "payload_exact_bytes")
        need(job["sha256"] is None or record["sha256"] == job["sha256"], "payload_exact_sha")
        out.flush()
        os.fsync(out.fileno())
    except BaseException as exc:
        first = exc
        record["error"] = {"type": type(exc).__name__,
                           "rule": str(exc) if type(exc) is RuntimeError else None,
                           "http_status": getattr(exc, "code", None)}
    finally:
        for stream in (out, response):
            if stream is not None:
                try:
                    stream.close()
                except BaseException as exc:
                    record["cleanup_errors"].append({"type": type(exc).__name__})
        if out is not None:
            descriptor = None
            try:
                descriptor = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                os.fsync(descriptor)
            except BaseException as exc:
                record["cleanup_errors"].append({"type": type(exc).__name__})
            finally:
                if descriptor is not None:
                    try:
                        os.close(descriptor)
                    except BaseException as exc:
                        record["cleanup_errors"].append({"type": type(exc).__name__})
        record["sha256"] = digest.hexdigest()
        record["finished_ns"] = time.monotonic_ns()
        record["complete"] = first is None and not record["cleanup_errors"]
        sys.stdout.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
        sys.stdout.flush()
    return 0 if record["complete"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
