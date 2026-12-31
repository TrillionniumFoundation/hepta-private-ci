"""One hash-locked scratch environment preparation; no scientific execution."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import stat
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import zipfile


def sha(path):
    value = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(65536):
            value.update(block)
    return value.hexdigest()


def save_new(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


class OfficialRedirects(urllib.request.HTTPRedirectHandler):
    hosts = {"files.pythonhosted.org", "download.pytorch.org", "download-r2.pytorch.org"}

    @classmethod
    def check(cls, url):
        p = urllib.parse.urlparse(url)
        if p.scheme != "https" or p.hostname not in cls.hosts or p.username:
            raise ValueError("fixed official HTTPS wheel URL required")

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.check(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--source-sha256", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    result = dict(schema="hepta.quadratic.isolated-environment-preparation.v1",
                  status="IN_PROGRESS", scientific_execution=False, model_imports=False,
                  model_forward_calls=0, fit_calls=0, checkpoint_or_corpus_reads=0,
                  existing_environments_changed=False, commands=[], wheels=[])
    root = None
    try:
        if sha(Path(__file__).resolve()) != args.source_sha256:
            raise ValueError("preparation source digest differs")
        raw = args.manifest.read_bytes()
        if hashlib.sha256(raw).hexdigest() != args.manifest_sha256:
            raise ValueError("package lock digest differs")
        lock = json.loads(raw)
        if lock["schema"] != "hepta.quadratic.isolated-environment-package-lock.v1":
            raise ValueError("package lock schema differs")
        target, parent = Path(lock["root"]), Path(lock["root_parent"])
        if target.parent != parent or parent.resolve() != parent or target.exists() or target.is_symlink():
            raise ValueError("new root beneath exact existing unredirected parent required")
        interp, bootstrap, bounds = lock["interpreter"], lock["bootstrap_pip"], lock["limits"]
        python = Path(interp["path"])
        if (sys.platform != "linux" or platform.machine() != interp["architecture"]
                or platform.python_version() != interp["version"]
                or python.resolve() != Path(sys.executable).resolve()
                or sha(python) != interp["sha256"]):
            raise ValueError("actual preparation interpreter differs")
        if (sha(Path(bootstrap["origin"])) != bootstrap["sha256"]
                or importlib.metadata.version("pip") != bootstrap["distribution_version"]):
            raise ValueError("existing bootstrap pip identity differs")
        if shutil.disk_usage(parent).free < bounds["minimum_free_before_bytes"]:
            raise ValueError("free disk admission failed")
        if lock["total_wheel_bytes"] != sum(x["bytes"] for x in lock["packages"]):
            raise ValueError("wheel total differs")
        if lock["total_wheel_bytes"] > bounds["download_total_bytes"]:
            raise ValueError("download byte budget exceeded")
        from pip._vendor.packaging.markers import default_environment
        from pip._vendor.packaging.requirements import Requirement
        from pip._vendor.packaging.specifiers import SpecifierSet
        marker = default_environment()
        marker["extra"] = ""
        normalize = lambda value: value.lower().replace("_", "-")
        versions = {normalize(x["name"]): x["version"] for x in lock["packages"]}
        for item in lock["packages"]:
            if item["requires_python"] and not SpecifierSet(item["requires_python"]).contains(platform.python_version()):
                raise ValueError("package Python requirement differs")
            for text in item["requires_dist"]:
                dep = Requirement(text)
                if dep.marker and not dep.marker.evaluate(marker):
                    continue
                name = normalize(dep.name)
                if name not in versions or not dep.specifier.contains(versions[name]):
                    raise ValueError("active dependency unresolved: " + text)
        limits = {"AS": (bounds["rlimit_as_bytes"],) * 2,
                  "CPU": (bounds["rlimit_cpu_soft_seconds"], bounds["rlimit_cpu_hard_seconds"]),
                  "FSIZE": (bounds["rlimit_fsize_bytes"],) * 2,
                  "NOFILE": (bounds["rlimit_nofile"],) * 2, "CORE": (0, 0)}
        for name, pair in limits.items():
            kind = getattr(resource, "RLIMIT_" + name)
            old = resource.getrlimit(kind)
            if old[1] != resource.RLIM_INFINITY and old[1] < pair[1]:
                raise ValueError("inherited resource ceiling below preparation contract")
            resource.setrlimit(kind, pair)
        target.mkdir(mode=0o700)
        root = target
        for name in ("wheels", "tmp", "receipts"):
            (root / name).mkdir(mode=0o700)
        (root / "PACKAGE_LOCK.json").write_bytes(raw)
        requirements = "".join(x["name"] + "==" + x["version"] + " --hash=sha256:" + x["sha256"] + "\n"
                               for x in lock["packages"])
        (root / "requirements.lock").write_text(requirements)
        result.update(root=str(root), source_sha256=args.source_sha256,
                      manifest_sha256=args.manifest_sha256, interpreter=interp,
                      free_bytes_before=shutil.disk_usage(parent).free, limits=bounds)

        def remaining():
            value = bounds["preparation_deadline_seconds"] - (time.monotonic() - started)
            if value <= 0:
                raise TimeoutError("preparation stage deadline reached")
            if shutil.disk_usage(root).free < bounds["minimum_free_remaining_bytes"]:
                raise ValueError("disk reserve lost")
            return value

        row = next(x for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::/"))
        cg = Path("/sys/fs/cgroup") / row.split("::", 1)[1].lstrip("/")
        observed = dict(cpu_max=(cg / "cpu.max").read_text().strip(),
                        memory_max=(cg / "memory.max").read_text().strip(),
                        affinity=sorted(os.sched_getaffinity(0)), nice=os.nice(0))
        quota, period = observed["cpu_max"].split()
        if quota == "max" or int(quota) * 100 != bounds["cpu_quota_percent"] * int(period):
            raise ValueError("observed preparation CPUQuota differs")
        if observed["memory_max"] != str(bounds["memory_max_bytes"]) or os.nice(0) < bounds["nice"]:
            raise ValueError("observed preparation memory or nice differs")
        result["observed_resources"] = observed
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), OfficialRedirects())
        expanded, members = 0, 0
        for item in lock["packages"]:
            remaining()
            OfficialRedirects.check(item["url"])
            if Path(item["filename"]).name != item["filename"] or not item["filename"].endswith(".whl"):
                raise ValueError("wheel basename differs")
            partial = root / "wheels" / (item["filename"] + ".part")
            size, hashed = 0, hashlib.sha256()
            cached = lock.get("reuse_verified_wheels", {}).get(item["filename"])
            if cached is not None:
                origin = Path(cached["path"])
                if (origin.resolve() != origin or origin.is_symlink()
                        or cached["bytes"] != item["bytes"] or cached["sha256"] != item["sha256"]):
                    raise ValueError("exact readonly cached wheel binding differs")
                fd = os.open(origin, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
                with os.fdopen(fd, "rb") as source, partial.open("xb") as handle:
                    first = os.fstat(source.fileno())
                    if not stat.S_ISREG(first.st_mode) or first.st_size != item["bytes"]:
                        raise ValueError("regular complete cached wheel required")
                    while block := source.read(65536):
                        remaining()
                        size += len(block)
                        if size > item["bytes"]:
                            raise ValueError("cached wheel size exceeded")
                        handle.write(block)
                        hashed.update(block)
                    last = os.fstat(source.fileno())
                    named = origin.stat(follow_symlinks=False)
                    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
                    if identity(first) != identity(last) or identity(first) != identity(named):
                        raise ValueError("cached wheel changed during readonly copy")
                    handle.flush()
                    os.fsync(handle.fileno())
            else:
                with opener.open(item["url"], timeout=min(20, remaining())) as response, partial.open("xb") as handle:
                    OfficialRedirects.check(response.url)
                    if response.status != 200:
                        raise ValueError("complete wheel response required")
                    while block := response.read(65536):
                        remaining()
                        size += len(block)
                        if size > item["bytes"]:
                            raise ValueError("wheel size exceeded")
                        handle.write(block)
                        hashed.update(block)
                    handle.flush()
                    os.fsync(handle.fileno())
            if size != item["bytes"] or hashed.hexdigest() != item["sha256"]:
                raise ValueError("wheel full digest or size differs")
            wheel = partial.with_suffix("")
            os.rename(partial, wheel)
            with zipfile.ZipFile(wheel) as archive:
                infos = archive.infolist()
                if len({x.filename for x in infos}) != len(infos):
                    raise ValueError("duplicate wheel member")
                for info in infos:
                    name = Path(info.filename)
                    if name.is_absolute() or ".." in name.parts or info.flag_bits & 1 or stat.S_ISLNK(info.external_attr >> 16):
                        raise ValueError("unsafe wheel member")
                expanded += sum(x.file_size for x in infos)
                members += len(infos)
                if expanded > bounds["max_wheel_uncompressed_bytes"] or members > bounds["max_zip_members"]:
                    raise ValueError("wheel expansion budget exceeded")
            result["wheels"].append(dict(file=item["filename"], bytes=size, sha256=hashed.hexdigest(),
                                        acquisition="verified_existing_copy" if cached else "official_https",
                                        readonly_origin=cached["path"] if cached else None))
        save_new(root / "receipts/WHEELS_VERIFIED.json",
                 dict(wheels=result["wheels"], uncompressed_bytes=expanded, zip_members=members))
        child_env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
                     "PIP_CONFIG_FILE": os.devnull, "PYTHONDONTWRITEBYTECODE": "1",
                     "PYTHONUNBUFFERED": "1", "TMPDIR": str(root / "tmp")}

        def run(label, argv):
            record = dict(label=label, argv=argv, cwd=str(root), env=child_env)
            result["commands"].append(record)
            begin = time.monotonic()
            stdout, stderr = [root / "receipts" / (label + "." + stream + ".txt") for stream in ("stdout", "stderr")]
            with stdout.open("xb") as so, stderr.open("xb") as se:
                completed = subprocess.run(argv, cwd=root, env=child_env, stdin=subprocess.DEVNULL,
                                           stdout=so, stderr=se, timeout=remaining(), check=False)
            record.update(exit_code=completed.returncode, elapsed_seconds=time.monotonic() - begin,
                          stdout_sha256=sha(stdout), stderr_sha256=sha(stderr))
            save_new(root / "receipts" / (label + ".json"), record)
            if max(stdout.stat().st_size, stderr.stat().st_size) > bounds["max_subprocess_log_bytes"]:
                raise ValueError("preparation log bound exceeded")
            if completed.returncode:
                raise RuntimeError("preparation subprocess failed: " + label)
            remaining()
            return stdout

        base = [str(python), "-I", "-B"]
        log = run("01_pip_config", base + ["-m", "pip", "--isolated", "config", "list"])
        if log.read_bytes().strip():
            raise ValueError("isolated /dev/null pip configuration was not empty")
        venv = root / "venv"
        run("02_create_venv", base + ["-m", "venv", "--without-pip", "--copies", str(venv)])
        vp = str(venv / "bin/python")
        run("03_install_locked", base + ["-m", "pip", "--isolated", "--python", vp,
            "--disable-pip-version-check", "--no-cache-dir", "install", "--no-index",
            "--find-links", str(root / "wheels"), "--require-hashes", "--only-binary", ":all:",
            "--no-deps", "--no-compile", "--report", str(root / "receipts/INSTALL_REPORT.json"),
            "-r", str(root / "requirements.lock")])
        run("04_pip_check", [vp, "-I", "-B", "-m", "pip", "--isolated", "check"])
        log = run("05_pip_inspect", [vp, "-I", "-B", "-m", "pip", "--isolated", "inspect", "--local"])
        inspected = json.loads(log.read_bytes())
        installed = {normalize(x["metadata"]["name"]): x["metadata"]["version"] for x in inspected["installed"]}
        if installed != versions:
            raise ValueError("installed exact distribution set differs")
        files, size = [], 0
        for path in sorted(venv.rglob("*")):
            remaining()
            if path.is_symlink():
                files.append(dict(path=str(path.relative_to(venv)), symlink=os.readlink(path)))
            elif path.is_file():
                n = path.stat().st_size
                size += n
                files.append(dict(path=str(path.relative_to(venv)), bytes=n, sha256=sha(path)))
            if size > bounds["max_wheel_uncompressed_bytes"]:
                raise ValueError("installed environment byte budget exceeded")
        save_new(root / "receipts/ENVIRONMENT_FILES.json", files)
        total = sum(p.stat().st_size for p in root.rglob("*") if p.is_file() and not p.is_symlink())
        if total > bounds["max_root_regular_bytes"]:
            raise ValueError("complete preparation root byte budget exceeded")
        result.update(status="ENVIRONMENT_INSTALLED_NOT_SCIENTIFIC_ADMISSION", installed=installed,
                      environment_regular_bytes=size, root_regular_bytes=total,
                      free_bytes_after=shutil.disk_usage(root).free,
                      environment_files_sha256=sha(root / "receipts/ENVIRONMENT_FILES.json"))
    except Exception as error:
        result.update(status="ENVIRONMENT_PREPARATION_FAILED_NO_SCIENCE",
                      error_type=type(error).__name__, error=str(error))
    result["elapsed_seconds"] = time.monotonic() - started
    own, child = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    result["observed_cost"] = dict(parent_cpu_user_seconds=own.ru_utime, parent_cpu_system_seconds=own.ru_stime,
        parent_peak_rss_bytes=own.ru_maxrss * 1024, reaped_children_cpu_user_seconds=child.ru_utime,
        reaped_children_cpu_system_seconds=child.ru_stime, reaped_children_peak_rss_bytes=child.ru_maxrss * 1024)
    if root is not None:
        save_new(root / "receipts/PREPARATION_RESULT.json", result)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0 if result["status"] == "ENVIRONMENT_INSTALLED_NOT_SCIENTIFIC_ADMISSION" else 2


if __name__ == "__main__":
    raise SystemExit(main())
