"""Build the actual original-lock sha2 closure in a new, offline vendor project."""
from pathlib import Path
import hashlib
import json
import os
import resource
import shutil
import signal
import stat
import subprocess
import tarfile
import time
import tomllib

LIMIT = 134_217_728
REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
ORIGINAL_LOCK_SHA = "03e92070427d642ee8b703e72c51898b97565bd7a328b7d7d2238b2fc63c0bf4"
ORIGINAL_PACKAGES = {
    "sha2": "0.10.9",
    "cfg-if": "1.0.4",
    "cpufeatures": "0.2.17",
    "digest": "0.10.7",
    "crypto-common": "0.1.7",
    "block-buffer": "0.10.4",
    "generic-array": "0.14.7",
    "typenum": "1.20.0",
    "version_check": "0.9.5",
    "libc": "0.2.186",
}


def identity(path):
    path = Path(path)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"expected a regular qualification file: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while data := stream.read(1_048_576):
            digest.update(data)
    return {"path": str(path), "bytes": info.st_size, "sha256": digest.hexdigest()}


def track(report, path, expected=None):
    row = identity(path)
    if expected is not None:
        for field in ("bytes", "sha256"):
            if row[field] != expected[field]:
                raise ValueError(f"bound qualification input differs: {path}")
    key = str(path)
    previous = report["inputs"].get(key)
    if previous is not None and previous != row["sha256"]:
        raise ValueError(f"qualification input changed since first observation: {path}")
    report["inputs"][key] = row["sha256"]
    return row


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def limit_plan(group):
    requested = {resource.RLIMIT_CPU: 60, resource.RLIMIT_FSIZE: LIMIT}
    if group == "native":
        requested.update({resource.RLIMIT_AS: 268_435_456,
                          resource.RLIMIT_STACK: 8_388_608})
    rows = {}
    for kind, value in requested.items():
        inherited = resource.getrlimit(kind)
        effective = min([value, *(item for item in inherited
                                  if item != resource.RLIM_INFINITY)])
        rows[kind] = {"requested": value, "inherited": list(inherited),
                      "effective": effective}
    return rows


def apply_limits(plan):
    for kind, row in plan.items():
        inherited = resource.getrlimit(kind)
        effective = min([row["effective"], *(item for item in inherited
                                            if item != resource.RLIM_INFINITY)])
        resource.setrlimit(kind, (effective, effective))


def stop_owned_group(process, row):
    # Each command creates its own session. Terminate that group before reaping;
    # the five-second reap allowance does not grant further execution time.
    cleanup = {"process_group": process.pid, "signal": "SIGKILL",
               "post_kill_reap_seconds": 5, "signal_sent": False}
    row["group_cleanup"] = cleanup
    try:
        os.killpg(process.pid, signal.SIGKILL)
        cleanup["signal_sent"] = True
    except ProcessLookupError:
        cleanup["group_already_absent"] = True
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        cleanup["reaped"] = False
        raise RuntimeError("owned process group was killed but its leader was not reaped")
    cleanup["reaped"] = True
    cleanup["leader_returncode"] = process.returncode


def command(argv, work, label, report, *, group, stdin=None, environment=None):
    maximum = {"original": 7, "dependency": 2, "native": 2}[group]
    commands = report.setdefault(f"{group}_commands", [])
    if len(commands) >= maximum:
        raise ValueError(f"fixed {group} process budget exhausted")
    stdout, stderr = work / f"{label}.stdout", work / f"{label}.stderr"
    plan = limit_plan(group)
    row = {"label": label, "argv": [str(value) for value in argv], "status": "started",
           "wall_seconds": 60, "cpu_seconds": 60, "maximum_file_bytes": LIMIT,
           "kind": group, "stdin": str(stdin) if stdin else None,
           "new_session_process_group": True, "resource_limits": plan,
           "inherited_stricter_limits_preserved": True, "post_kill_reap_seconds": 5}
    if group == "native":
        row.update(address_space_bytes=268_435_456, stack_bytes=8_388_608)
    commands.append(row)
    write_json(work / f"{label}.started.json", row)
    started = time.monotonic()
    try:
        with stdout.open("xb") as output, stderr.open("xb") as errors:
            source = Path(stdin).open("rb") if stdin else subprocess.DEVNULL
            try:
                inherited = os.environ.copy()
                inherited.update({"LANG": "C", "LC_ALL": "C"})
                if environment is not None:
                    inherited.update(environment)
                process = subprocess.Popen(
                    [str(value) for value in argv], cwd=work, stdin=source,
                    stdout=output, stderr=errors, env=inherited,
                    start_new_session=True, preexec_fn=lambda: apply_limits(plan),
                )
                row["process_group"] = process.pid
                try:
                    returncode = process.wait(timeout=max(0, 60 - (time.monotonic() - started)))
                except subprocess.TimeoutExpired:
                    row["timed_out"] = True
                    raise
                finally:
                    stop_owned_group(process, row)
            finally:
                if stdin:
                    source.close()
        row.update(returncode=returncode, status="completed")
        if returncode != 0:
            raise RuntimeError(f"{label} failed with exit {returncode}; no retry")
    except BaseException as error:
        row.update(status="failed", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        row["elapsed_seconds"] = time.monotonic() - started
        for name, path in (("stdout", stdout), ("stderr", stderr)):
            if path.exists():
                row[name] = track(report, path)
        write_json(work / f"{label}.completed.json", row)
    return stdout


def unpack_original_archive(archive, package, vendor, report):
    checked = track(report, archive)
    if checked["sha256"] != package["checksum"]:
        raise ValueError(f"original registry archive checksum differs: {archive}")
    prefix = f"{package['name']}-{package['version']}"
    source = vendor / prefix
    source.mkdir()
    files = {}
    total = 0
    with tarfile.open(archive, "r:gz") as bundle:
        for member in bundle.getmembers():
            relative = Path(member.name)
            if (relative.is_absolute() or ".." in relative.parts
                    or not relative.parts or relative.parts[0] != prefix):
                raise ValueError("unsafe original archive member")
            target = source.joinpath(*relative.parts[1:])
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if not member.isfile() or len(relative.parts) < 2:
                raise ValueError("unexpected original archive member type")
            name = Path(*relative.parts[1:]).as_posix()
            if name in files or name == ".cargo-checksum.json":
                raise ValueError("duplicate or generated-metadata archive member")
            total += member.size
            if total > 16_777_216 or member.size < 0:
                raise ValueError("bounded original source archive exceeded")
            with bundle.extractfile(member) as stream:
                data = stream.read(member.size + 1)
            if len(data) != member.size:
                raise ValueError("original archive member length differs")
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(data)
            actual = track(report, target)
            digest = hashlib.sha256(data).hexdigest()
            if actual["sha256"] != digest or actual["bytes"] != member.size:
                raise ValueError("extracted original source bytes differ")
            files[name] = digest
    if not files:
        raise ValueError("empty original source package")
    checksum = source / ".cargo-checksum.json"
    write_json(checksum, {"files": files, "package": package["checksum"]})
    track(report, checksum)
    return {"name": package["name"], "version": package["version"],
            "registry_checksum": package["checksum"], "archive": checked,
            "source_directory": str(source), "file_count": len(files),
            "source_bytes": total}


def build_sha2(work, rustc, host, fixture, manifest, report):
    """Two new Cargo commands; no original-oracle or native-library execution."""
    project = work / "sha2-project"
    project.mkdir()
    vendor = project / "vendor"
    vendor.mkdir()
    cargo_home = project / "cargo-home"
    cargo_home.mkdir()
    cargo = rustc.parent / "cargo"
    if not cargo.is_file() or cargo.is_symlink():
        raise ValueError("the actual compiler's Cargo executable is required")
    track(report, cargo)
    lock_path = fixture / "original_Cargo.lock"
    track(report, lock_path, manifest["original_cargo_lock"])
    if manifest["original_cargo_lock"]["sha256"] != ORIGINAL_LOCK_SHA:
        raise ValueError("original Cargo.lock authority differs")
    locked = {(row["name"], row["version"]): row
              for row in tomllib.loads(lock_path.read_text())["package"]}
    packages = manifest["sha2_packages"]
    if (len(packages) != 10
            or {row["name"]: row["version"] for row in packages} != ORIGINAL_PACKAGES):
        raise ValueError("original sha2 source closure count differs")
    cache_root = Path(os.environ.get("CARGO_HOME", Path.home() / ".cargo"))
    packages_report = []
    for package in packages:
        key = package["name"], package["version"]
        if (locked[key].get("checksum") != package["checksum"]
                or locked[key].get("source") != REGISTRY):
            raise ValueError("dependency does not match the full original Cargo.lock")
        filename = f"{package['name']}-{package['version']}.crate"
        archives = sorted((cache_root / "registry/cache").glob(f"*/{filename}"))
        if len(archives) != 1 or archives[0].is_symlink():
            raise ValueError(f"exactly one cached original registry archive is required: {filename}")
        packages_report.append(unpack_original_archive(archives[0], package, vendor, report))
    report["sha2_original_sources"] = packages_report
    (project / ".cargo").mkdir()
    config = project / ".cargo/config.toml"
    config.write_text('[source.crates-io]\nreplace-with = "original-request-sources"\n'
                      '[source.original-request-sources]\ndirectory = '
                      + json.dumps(str(vendor)) + "\n")
    (project / "src").mkdir()
    source = project / "src/lib.rs"
    source.write_text("pub use sha2::{Digest, Sha256};\n")
    cargo_manifest = project / "Cargo.toml"
    cargo_manifest.write_text(
        '[package]\nname = "intuition-request-original-sha2"\nversion = "0.0.0"\n'
        'edition = "2024"\npublish = false\n[workspace]\n[dependencies]\n'
        + "".join(f'{p["name"]} = "={p["version"]}"\n' for p in packages)
        + '[profile.dev]\ndebug = 0\nincremental = false\n'
    )
    for path in (config, source, cargo_manifest):
        track(report, path)
    target = project / "target"
    environment = {"RUSTC": str(rustc), "CARGO_HOME": str(cargo_home),
                   "CARGO_BUILD_JOBS": "1", "CARGO_TARGET_DIR": str(target),
                   "PATH": str(rustc.parent) + os.pathsep + os.environ.get("PATH", "")}
    command([cargo, "generate-lockfile", "--offline", "--manifest-path", cargo_manifest],
            project, "01-offline-lock", report, group="dependency", environment=environment)
    new_lock = project / "Cargo.lock"
    resolved = tomllib.loads(new_lock.read_text())["package"]
    registry = [row for row in resolved if "source" in row]
    expected = {(p["name"], p["version"], p["checksum"], REGISTRY) for p in packages}
    if {(p["name"], p["version"], p["checksum"], p["source"]) for p in registry} != expected:
        raise ValueError("offline Cargo changed the original package closure")
    track(report, new_lock)
    messages = command(
        [cargo, "build", "--frozen", "--offline", "--manifest-path", cargo_manifest,
         "--target", host, "--target-dir", target, "--jobs", "1", "--message-format=json"],
        project, "02-frozen-build", report, group="dependency", environment=environment,
    )
    retained = {}
    for line in messages.read_text().splitlines():
        message = json.loads(line)
        if message.get("reason") != "compiler-artifact":
            continue
        package_manifest = Path(message["manifest_path"])
        if package_manifest == cargo_manifest:
            continue
        if not package_manifest.resolve().is_relative_to(vendor.resolve()):
            raise ValueError("Cargo built a dependency outside the verified original sources")
        for filename in message["filenames"]:
            path = Path(filename)
            if path.suffix not in (".rlib", ".a"):
                continue
            if not path.resolve().is_relative_to(target.resolve()):
                raise ValueError("dependency artifact is outside the isolated target")
            row = track(report, path)
            if path.name in retained and retained[path.name] != row:
                raise ValueError("ambiguous original dependency artifact")
            retained[path.name] = row
    sha2 = [row for name, row in retained.items()
            if name.startswith("libsha2-") and name.endswith(".rlib")]
    if len(sha2) != 1 or not retained:
        raise ValueError("the actual sha2 rlib or complete compiled closure is missing")
    closure = work / "original-dependency-closure"
    closure.mkdir()
    for name, row in sorted(retained.items()):
        shutil.copyfile(row["path"], closure / name)
        track(report, closure / name, row)
    report["sha2_dependency_artifacts"] = list(retained.values())
    report["sha2_dependency_commands"] = 2
    report["sha2_stub_used"] = False
    return closure / Path(sha2[0]["path"]).name, closure
