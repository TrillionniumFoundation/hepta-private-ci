"""Bounded public-replay support. SOURCE_ONLY until the single cloud request runs."""
import ast
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import resource
import stat
import subprocess
import sys
import time
import traceback
import urllib.parse
import urllib.request
import zipfile

MIB = 1024 * 1024


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False,
                       sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def sha_file(path):
    h = hashlib.sha256()
    count = 0
    with open(path, "rb") as f:
        while True:
            b = f.read(MIB)
            if not b:
                break
            h.update(b)
            count += len(b)
    return {"bytes": count, "sha256": h.hexdigest()}


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


class Limits:
    def __init__(self, created_monotonic):
        self.start = created_monotonic
        self.phase = "initialization"
        self.restoring = False

    def check(self):
        cap = 580 if self.restoring else 530
        require(time.monotonic() - self.start < cap, "cooperative_public_wall_budget")

    def remaining(self, maximum):
        self.check()
        cap = 580 if self.restoring else 530
        return max(0.01, min(maximum, cap - (time.monotonic() - self.start)))


class Files:
    """One durable prefix per file; a write/fsync error poisons subsequent writes."""
    def __init__(self, root, allowed):
        self.root = Path(root)
        self.allowed = set(allowed)
        self.paths = {}
        self.bytes = 0
        self.poison = False
        self.lines = {}
        self.total_cap = 24 * MIB

    def _path(self, name):
        require(not self.poison, "evidence_poisoned")
        require(name in self.allowed and Path(name).name == name, "undeclared_artifact")
        return self.root / name

    def put(self, name, data):
        path = self._path(name)
        require(name not in self.paths and not path.exists(), "artifact_already_exists:" + name)
        require(isinstance(data, bytes) and len(data) <= 4 * MIB, "artifact_size")
        require(self.bytes + len(data) <= self.total_cap, "evidence_total_size")
        try:
            with open(path, "xb") as f:
                os.chmod(path, 0o600)
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
        except BaseException:
            self.poison = True
            raise
        self.paths[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        self.bytes += len(data)
        return self.paths[name]

    def json(self, name, obj):
        return self.put(name, encoded(obj))

    def append(self, name, obj, max_line=65536):
        path = self._path(name)
        b = encoded(obj)
        require(len(b) <= max_line, "jsonl_line_size:" + name)
        previous = self.paths.get(name, {"bytes": 0})["bytes"]
        require(previous + len(b) <= 4 * MIB, "jsonl_file_size:" + name)
        require(self.bytes + len(b) <= self.total_cap, "evidence_total_size")
        try:
            if name not in self.paths:
                with open(path, "xb") as f:
                    os.chmod(path, 0o600)
                    f.write(b)
                    f.flush()
                    os.fsync(f.fileno())
            else:
                with open(path, "ab") as f:
                    f.write(b)
                    f.flush()
                    os.fsync(f.fileno())
        except BaseException:
            self.poison = True
            raise
        self.paths[name] = {"bytes": previous + len(b), "streamed": True}
        self.lines[name] = self.lines.get(name, 0) + 1
        self.bytes += len(b)

    def register_external(self, name):
        p = self._path(name)
        require(name not in self.paths and p.is_file(), "external_artifact_registration")
        pin = sha_file(p)
        require(pin["bytes"] <= 4 * MIB and self.bytes + pin["bytes"] <= self.total_cap,
                "external_artifact_size")
        self.paths[name] = pin
        self.bytes += pin["bytes"]
        return pin

    def append_bytes(self, name, data):
        path = self._path(name)
        old = self.paths.get(name, {"bytes": 0})["bytes"]
        require(isinstance(data, bytes) and old + len(data) <= 4 * MIB, "binary_stream_size")
        require(self.bytes + len(data) <= self.total_cap, "evidence_total_size")
        try:
            with open(path, "ab" if name in self.paths else "xb") as f:
                os.chmod(path, 0o600)
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
        except BaseException:
            self.poison = True
            raise
        self.paths[name] = {"bytes": old + len(data), "streamed": True}
        self.bytes += len(data)
        return old


class Fetcher:
    def __init__(self, files, limits, resource_root):
        self.files = files
        self.limits = limits
        self.root = Path(resource_root)
        self.root.mkdir(mode=0o700)
        self.attempts = 0
        self.completed = 0
        self.bytes = 0

    def one(self, record):
        """Exactly one GET per frozen object. HTTPS redirects are not resubmissions."""
        self.limits.check()
        rel = Path(record["local"])
        require(not rel.is_absolute() and ".." not in rel.parts, "download_path")
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        partial = p.with_name(p.name + ".partial")
        require(not p.exists() and not partial.exists(), "download_destination_exists")
        url = record["url"]
        u = urllib.parse.urlparse(url)
        require(u.scheme == "https" and u.hostname in {
            "raw.githubusercontent.com", "huggingface.co"}, "download_origin")
        expected = record["bytes"]
        require(isinstance(expected, int) and 0 < expected <= 1024 * MIB, "download_size_bound")
        self.attempts += 1
        begun = time.monotonic()
        total = 0
        h = hashlib.sha256()
        git = hashlib.sha1(("blob " + str(expected) + "\0").encode())
        meta = {"ordinal": self.attempts, "url": url, "local": str(rel),
                "expected": record, "attempts": 1, "automatic_retries": 0}
        self.files.append("DOWNLOADS.jsonl", {**meta, "event": "BEGIN"})
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Hepta-public-ICL-replay/1"})
            with urllib.request.urlopen(req, timeout=self.limits.remaining(30)) as response:
                final_url = response.geturl()
                require(urllib.parse.urlparse(final_url).scheme == "https", "non_https_redirect")
                meta["final_host"] = urllib.parse.urlparse(final_url).hostname
                meta["status"] = response.status
                require(response.status == 200, "download_status")
                with open(partial, "xb") as f:
                    os.chmod(partial, 0o600)
                    while True:
                        self.limits.check()
                        require(time.monotonic() - begun <= 180, "single_download_wall")
                        b = response.read(MIB)
                        if not b:
                            break
                        total += len(b)
                        require(total <= expected, "download_exceeds_frozen_length")
                        h.update(b)
                        git.update(b)
                        f.write(b)
                    f.flush()
                    os.fsync(f.fileno())
            require(total == expected, "download_length")
            if "sha256" in record:
                require(h.hexdigest() == record["sha256"], "download_sha256")
            if "git_blob" in record:
                require(git.hexdigest() == record["git_blob"], "download_git_blob")
            os.rename(partial, p)
            self.completed += 1
            self.bytes += total
            self.files.append("DOWNLOADS.jsonl", {**meta, "event": "RETURN", "bytes": total,
                              "sha256": h.hexdigest(), "git_blob": git.hexdigest(),
                              "wall_seconds": time.monotonic() - begun})
            return p
        except BaseException as e:
            self.files.append("DOWNLOADS.jsonl", {**meta, "event": "RAISE", "bytes_received": total,
                              "prefix_sha256": h.hexdigest(), "exception_type": type(e).__name__,
                              "exception": str(e), "wall_seconds": time.monotonic() - begun})
            raise


def install_declared(config, output, work, limits, files):
    """One explicit isolated target install; provider Torch/NumPy are never replaced."""
    from packaging.version import Version
    target = Path(work) / "deps"
    require(not target.exists(), "dependency_target_exists")
    packages = config["dependency_versions"]
    require(set(packages) == {"transformers", "pyarrow", "tokenizers", "huggingface-hub", "safetensors"},
            "dependency_contract")
    report = Path(output) / "PIP_REPORT.json"
    command = [sys.executable, "-m", "pip", "--isolated", "--disable-pip-version-check",
               "install", "--no-input", "--no-deps", "--no-cache-dir", "--only-binary=:all:",
               "--progress-bar", "off",
               "--index-url", "https://pypi.org/simple", "--retries", "0", "--timeout", "30",
               "--target", str(target), "--report", str(report)]
    pip_version = importlib.metadata.version("pip")
    # Automatic resume became the default in pip 25.2; explicitly disable it there.
    if Version(pip_version) >= Version("25.2"):
        command += ["--resume-retries", "0"]
    command += [name + "==" + value for name, value in sorted(packages.items())]
    t0, c0 = time.monotonic(), time.process_time()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    record = {"command": command, "pip_version": pip_version, "install_child_intent": 1,
              "target": str(target), "global_environment_modified": False,
              "dependency_resolution": False, "automatic_retries": 0,
              "provider_torch_numpy_preserved": True}
    child = None
    try:
        with open(Path(output) / "PIP_STDOUT.bin", "xb") as so, open(Path(output) / "PIP_STDERR.bin", "xb") as se:
            child = subprocess.Popen(command, stdout=so, stderr=se, stdin=subprocess.DEVNULL,
                                     start_new_session=False, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
            record["pid"] = child.pid
            try:
                code = child.wait(timeout=limits.remaining(100))
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
                record["timeout"] = True
                raise RuntimeError("declared_dependency_install_timeout")
            so.flush(); se.flush()
            os.fsync(so.fileno()); os.fsync(se.fileno())
            record["returncode"] = code
        require(code == 0, "declared_dependency_install_failed")
        require(report.is_file(), "missing_pip_report")
        parsed = json.loads(report.read_bytes())
        installed = parsed.get("install")
        require(isinstance(installed, list) and len(installed) == 5, "pip_installed_unexpected_packages")
        observed = {}
        for item in installed:
            name = item["metadata"]["name"].lower().replace("_", "-")
            observed[name] = item["metadata"]["version"]
            url = item["download_info"]["url"]
            require(urllib.parse.urlparse(url).hostname == "files.pythonhosted.org", "wheel_source")
            require(url.endswith(".whl"), "wheel_only")
            require("sha256" in item["download_info"]["archive_info"]["hashes"], "wheel_hash_missing")
        require(observed == packages, "installed_package_versions")
        sys.path.insert(0, str(target))
        importlib.invalidate_caches()
        record["versions_from_report"] = observed
        record["passed"] = True
        return target
    except BaseException as e:
        record["passed"] = False
        record["exception_type"] = type(e).__name__
        record["exception"] = str(e)
        raise
    finally:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record.update({"wall_seconds": time.monotonic() - t0,
                       "supervisor_cpu_seconds": time.process_time() - c0,
                       "waited_child_rusage_delta": {"user": after.ru_utime - before.ru_utime,
                                                     "system": after.ru_stime - before.ru_stime}})
        for name in ("PIP_STDOUT.bin", "PIP_STDERR.bin", "PIP_REPORT.json"):
            if (Path(output) / name).exists():
                files.register_external(name)
        files.json("INSTALL.json", record)


def load_author_functions(common_path):
    """Only five exact author functions and the literal template map are compiled."""
    import re
    import unicodedata
    from typing import Optional, Sequence, Tuple
    text = Path(common_path).read_text(encoding="utf-8")
    tree = ast.parse(text, filename=str(common_path))
    wanted = {"normalize", "is_correct", "make_prompt", "max_new_tokens_for", "set_template"}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in wanted]
    require({n.name for n in nodes} == wanted and len(nodes) == 5, "author_function_set")
    assignment = [n for n in tree.body if isinstance(n, ast.Assign) and
                  any(isinstance(t, ast.Name) and t.id == "TEMPLATES" for t in n.targets)]
    require(len(assignment) == 1, "author_templates_assignment")
    templates = ast.literal_eval(assignment[0].value)
    require(list(templates) == ["train", "qa", "arrow", "word_answer"], "author_template_order")
    env = {"re": re, "unicodedata": unicodedata, "Optional": Optional,
           "Sequence": Sequence, "Tuple": Tuple, "TEMPLATES": templates,
           "FIXED_DEMOS": [], "TEMPLATE": templates["train"][0], "DEMO_TEMPLATE": templates["train"][1]}
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(module, str(common_path), "exec"), env)
    pins = {n.name: hashlib.sha256(ast.get_source_segment(text, n).encode()).hexdigest() for n in nodes}
    return env, pins


def module_manifest(limits, prior_paths=()):
    """Actual loaded source/mapping identities; no claim of the author's runtime."""
    paths = set(prior_paths)
    origins = []
    for name, module in sorted(tuple(sys.modules.items())):
        path = getattr(module, "__file__", None)
        if path and os.path.isfile(path):
            real = os.path.realpath(path)
            paths.add(real)
            origins.append({"module": name, "path": real})
    maps = []
    with open("/proc/self/maps", "r", encoding="utf-8") as f:
        for line in f:
            fields = line.rstrip().split(None, 5)
            if len(fields) == 6 and fields[5].startswith("/") and "x" in fields[1]:
                p = fields[5]
                if not p.endswith(" (deleted)") and os.path.isfile(p):
                    p = os.path.realpath(p)
                    paths.add(p)
                    maps.append(p)
    require(len(paths) <= 8192, "runtime_file_count_bound")
    files = []
    amount = 0
    for p in sorted(paths):
        limits.check()
        st = os.stat(p)
        require(stat.S_ISREG(st.st_mode), "runtime_regular_file")
        amount += st.st_size
        require(amount <= 8 * 1024 * MIB, "runtime_hash_byte_bound")
        pin = sha_file(p)
        require(os.stat(p).st_size == st.st_size, "runtime_file_changed_during_hash")
        files.append({"path": p, **pin})
    return {"origins": origins, "executable_mappings": sorted(set(maps)),
            "files": files, "hashed_bytes": amount,
            "scope": "actual loaded Python files and executable mapped regular files"}


def zip_evidence(files, resources, extra):
    """Small public source evidence only: never archive the 1 GB model here."""
    import io
    target = io.BytesIO()
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_STORED) as z:
        for rel, path in sorted(resources.items()):
            if rel.startswith("author/") or rel in {"model/LICENSE", "dataset/README.md"}:
                z.writestr(rel, Path(path).read_bytes())
        for name, raw in sorted(extra.items()):
            z.writestr(name, raw)
    return files.put("SOURCE_EVIDENCE.zip", target.getvalue())
