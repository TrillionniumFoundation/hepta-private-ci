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
