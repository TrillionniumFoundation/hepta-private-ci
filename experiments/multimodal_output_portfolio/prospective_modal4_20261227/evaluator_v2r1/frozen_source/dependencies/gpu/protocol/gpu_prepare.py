"""Explicit 2 GiB asset-input profile; no model import, fallback or retry."""
import hashlib
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import platform
import resource
import stat
import sys
import time
import traceback
from urllib.error import HTTPError
from urllib.parse import urlsplit, urljoin
from urllib.request import Request, HTTPSHandler, HTTPRedirectHandler, ProxyHandler, build_opener


def canonical(v): return (json.dumps(v, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
def need(v, text):
    if not v: raise ValueError(text)
def save(p, raw):
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        view = memoryview(raw)
        while view:
            n = f.write(view); need(n > 0, "Progressing retained bytes"); view = view[n:]
        f.flush(); os.fsync(f.fileno())
    need(Path(p).read_bytes() == raw, "Readback complete original")
def whole(p, expected, check):
    need(all(not q.is_symlink() for q in (p, *p.parents)), "Nonsymlink asset")
    h = hashlib.sha256(); size = 0
    with p.open("rb") as f:
        a = os.fstat(f.fileno()); need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1, "Single link file")
        while True:
            check(); raw = f.read(1 << 20)
            if not raw: break
            size += len(raw); h.update(raw)
        b = os.fstat(f.fileno())
    need((a.st_size, a.st_mtime_ns, a.st_ctime_ns) == (b.st_size, b.st_mtime_ns, b.st_ctime_ns)
         and size == expected["bytes"] and h.hexdigest() == expected["sha256"], "Whole original asset SHA")
    return {"bytes": size, "sha256": h.hexdigest()}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs): return None


class Preparation:
    def __init__(self, cfg):
        self.cfg = cfg; self.start = time.monotonic(); self.sequence = self.requests = self.returned_bytes = 0
        self.root = Path(cfg["environment_root"])
        self.root.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.model = self.root / "model"; self.model.mkdir(mode=0o700)
        self.logs = self.root / "preparation_records"; self.logs.mkdir(mode=0o700)
        self.inventory = []
        self.python_identity = None
        self.opener = build_opener(ProxyHandler({}), HTTPSHandler(), NoRedirect())

    def check(self):
        need(time.monotonic() - self.start < 870, "Fixed preparation work boundary")

    def record(self, tag, value):
        self.sequence += 1
        save(self.logs / ("%04d_%s.json" % (self.sequence, tag)), canonical(value))

    def environment(self):
        cfg = self.cfg; recipe = cfg["recipe"]
        binding = json.loads(Path(cfg["binding_path"]).read_bytes())
        need(recipe["maximum_asset_bytes"] == 2 << 30 and len(recipe["files"]) == 15
             and sum(r["bytes"] for r in recipe["files"]) == 1525810627, "Declared exact asset capacity")
        need(binding["model_assets"] == recipe["files"], "Fixed original fifteen-asset recipe")
        env = binding["environment"]
        need(env["approval"] == "root-frozen-before-model-load" and env["observed_only"] is False,
             "Actual GPU environment lock before any asset GET")
        resolved = Path(sys.executable).resolve(strict=True)
        self.python_identity = {"executable": sys.executable, "path": str(resolved),
                                "version": platform.python_version()}
        # Keep the observed invocation alias and resolved binary distinct. Both
        # are bound before any asset request; never rewrite the alias in a return.
        need(self.python_identity == {k: cfg["python_identity"][k]
             for k in ("executable", "path", "version")}, "Actual invocation and resolved Python")
        binary = whole(resolved, env["python"], self.check)
        self.python_identity.update(binary)
        self.record("python_identity_before_assets", self.python_identity)
        need(self.python_identity == env["python"] == cfg["python_identity"],
             "Raw executable, resolved binary bytes and actual environment lock agree")
        packages = {}
        for dist in metadata.distributions():
            name = dist.metadata["Name"].lower().replace("_", "-").replace(".", "-")
            need(name not in packages, "Distinct normalized distribution")
            packages[name] = dist.version
        need(packages == env["all_distributions"], "All distributions unchanged")
        for name, version in env["versions"].items():
            need(metadata.version(name) == version, "Fixed new GPU packages")
        tf = Path(metadata.distribution("transformers").locate_file("transformers"))
        required_sources={'__init__.py','audio_utils.py','models/auto/feature_extraction_auto.py',
            'models/embedding_gemma2/modeling_embedding_gemma2.py',
            'models/embedding_gemma2/processing_embedding_gemma2.py',
            'models/embedding_gemma2/video_processing_embedding_gemma2.py',
            'models/gemma4/feature_extraction_gemma4.py','processing_utils.py',
            'video_processing_utils.py','video_utils.py'}
        need(set(env['transformers_sources'])==required_sources,'Exactly ten actual source pins before asset GET')
        sources = {}
        for name, row in env["transformers_sources"].items():
            whole(tf / name, row, self.check); sources[name] = (tf / name).read_text()
        self.record("environment_before_assets", {"python": sys.version, "packages": packages,
                    "source_originals": sources, "model_imports": 0})
        statv = os.statvfs(self.root)
        need(statv.f_bavail * statv.f_frsize >= 8 << 30, "Eight GiB actual free storage")

    def asset(self, index, item):
        self.check()
        need(0 < item["bytes"] <= 2 << 30 and not item["name"].startswith("/")
             and all(p not in ("", ".", "..") for p in item["name"].split("/")), "One canonical monolithic model asset")
        url = item["url"]; response = None
        for hop in range(6):
            self.check(); u = urlsplit(url)
            need(u.scheme == "https" and not u.username and not u.password and u.port in (None, 443)
                 and u.hostname and (u.hostname == "huggingface.co" or u.hostname.endswith(".huggingface.co")
                      or u.hostname.endswith(".hf.co") or u.hostname.endswith(".amazonaws.com")),
                 "Official asset HTTPS redirect domain")
            self.requests += 1
            need(self.requests <= 90, "Fifteen assets, at most five redirects each")
            self.record("http_intent", {"asset": index, "hop": hop, "url": url, "method": "GET"})
            try: response = self.opener.open(Request(url, headers={"Accept-Encoding": "identity",
                "User-Agent": "hepta-owned-gpu-assets/1"}), timeout=60)
            except HTTPError as exc: response = exc
            headers = {k: response.headers.get_all(k, []) for k in response.headers.keys()}
            self.record("http_headers_return", {"asset": index, "hop": hop, "status": response.status,
                        "url": response.geturl(), "headers": headers})
            if response.status in (301, 302, 303, 307, 308):
                locations = response.headers.get_all("Location", [])
                response.close(); response = None
                need(len(locations) == 1 and hop < 5, "Finite explicit redirect")
                url = urljoin(url, locations[0]); continue
            break
        need(response is not None, "Final asset response")
        partial = self.model / (item["name"] + ".partial")
        partial.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        need(all(not q.is_symlink() for q in (partial, *partial.parents)), "Canonical owned asset prefix")
        h = hashlib.sha256(); written = 0; error = None
        try:
            need(response.status == 200 and response.headers.get_all("Content-Encoding", []) in ([], ["identity"])
                 and not response.headers.get_all("Content-Range", []), "Whole identity response")
            need(response.headers.get_all("Content-Length", []) in ([], [str(item["bytes"])]), "Original size")
            fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as f:
                try:
                    while True:
                        self.check(); raw = response.read(min(1 << 20, item["bytes"] + 1 - written))
                        if not raw: break
                        # Retain each returned chunk before the subsequent size gate.
                        view = memoryview(raw)
                        while view:
                            n = f.write(view); need(n > 0, "Progressing asset prefix")
                            h.update(view[:n]); written += n; self.returned_bytes += n; view = view[n:]
                        f.flush()
                        need(written <= item["bytes"] and self.returned_bytes <= 1525810642, "Observed bytes bound")
                except BaseException as exc:
                    partial_return = getattr(exc, "partial", None)
                    if type(partial_return) is bytes and partial_return:
                        view = memoryview(partial_return)
                        while view:
                            n = f.write(view); need(n > 0, "Progressing exception partial")
                            h.update(view[:n]); written += n; self.returned_bytes += n; view = view[n:]
                        self.record("exception_partial", {"asset": index, "bytes": len(partial_return),
                            "sha256": hashlib.sha256(partial_return).hexdigest(), "included_in_saved_prefix": True})
                    raise
                finally: f.flush(); os.fsync(f.fileno())
        except BaseException as exc: error = exc
        finally:
            response.close()
            self.record("asset_terminal", {"asset": index, "written_bytes": written, "sha256": h.hexdigest(),
                        "error": None if error is None else {"type": type(error).__name__, "message": str(error)}})
        if error is not None: raise error
        actual = whole(partial, item, self.check)
        target = self.model / item["name"]
        need(not target.exists(), "No replacement of a model asset")
        partial.rename(target)
        self.inventory.append({"name": item["name"], **actual})


def main():
    cfg = json.loads(Path(sys.argv[1]).read_bytes())
    work = Path(cfg["work"]); prep = Preparation(cfg); failure = None
    try:
        prep.environment()
        for index, item in enumerate(cfg["recipe"]["files"]): prep.asset(index, item)
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        records = []
        for file in sorted(prep.logs.iterdir()):
            raw = file.read_bytes()
            records.append({"name": file.name, "original_text": raw.decode(), "bytes": len(raw),
                            "sha256": hashlib.sha256(raw).hexdigest()})
        details = {"python_executable": sys.executable, "python_identity": prep.python_identity,
            "environment_root": str(prep.root),
            "model_root": str(prep.model), "assets": prep.inventory, "http_requests": prep.requests,
            "returned_body_bytes": prep.returned_bytes, "records": records,
            "model_loads": 0, "foundation_forwards": 0}
        report = {"schema": "hepta.owned-gpu-preparation.v1", "identity": cfg["identity"],
            "recipe_sha256": cfg["recipe_sha256"], "success": failure is None, "error": failure,
            "wall_seconds": time.monotonic() - prep.start, "details": details}
        save(work / "GPU_PREPARATION.json", canonical(report))
        save(work / "GPU_ASSET_INVENTORY.json", canonical({"assets": prep.inventory, "complete": failure is None}))
    if failure is not None: raise RuntimeError("Owned GPU asset preparation failed")


if __name__ == "__main__": main()
