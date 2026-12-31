"""Source-built V7 CI inputs and the original complete Rust owner obligation.

A V7 package never supplies an old V6 identity. Package generation, fixture
execution and Rust runtime execution remain distinct, source-bound stages.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import ssl
import stat
import tarfile
import tempfile
import time
import tomllib
import urllib.request

import qualification_custody as C

FEATURE = "sqlite-owned-resource-v7"
ENVIRONMENT = "HIA_SQLITE_OWNED_RESOURCE_V7_PACKAGE"
FIXTURE_ENVIRONMENT = "HSO7_BOUNDARY_FIXTURES"
SCHEMA = "codex.hia.sqlite-owned-resource-ci.v7"
ROOT = "sqlite-owned-resource-v7"
ARCHIVE = ROOT + "-evidence.tar.gz"
STAGES = tuple(ROOT + suffix for suffix in ("-source", "-build", "-admission", "-fixtures"))
PACKAGE = "codex-utils-hia-native"
RUNTIME = "native-sqlite-owned-resource-v7-runtime"
RUNTIME_ARCHIVE = RUNTIME + "-pretest.tar.gz"
TARGET = "x86_64-unknown-linux-gnu"
MAX_CRATE_BYTES = 64 * 1024 * 1024


def producer():
    import sqlite_owned_resource_v7_producer
    return sqlite_owned_resource_v7_producer


def required(repository):
    path = repository / "codex-rs/utils/hia-native/Cargo.toml"
    # The manifest API also accepts smaller existing consumer workspaces.
    # Current full-workspace closure is still enforced by its original gates.
    if not path.exists():
        return False
    data = tomllib.loads(path.read_text())
    if FEATURE not in data["features"]:
        return False
    C.require(data["features"][FEATURE] == ["hia-native", "dep:libc"]
              and data["dependencies"]["libc"].get("optional") is True,
              "V7 feature must retain its explicit native and optional-libc closure")
    return True


def same_content(left, right, mode=True):
    return all(left[key] == right[key] for key in (("bytes", "sha256", "mode") if mode else ("bytes", "sha256")))


def contract(repository):
    P = producer()
    path = repository / "hia/sqlite_owned_resource_v7.package_contract.json"
    lock = repository / "codex-rs/Cargo.lock"
    rows = {str(p): P.regular(p) for p in (path, lock)}
    value = P.preparation.decode(P.bound_read(path, rows[str(path)]))
    C.require(value["schema"] == P.CONTRACT_SCHEMA and value["target"] == TARGET,
              "V7 CI target or package contract differs")
    P.admit_sqlite_lock(lock, value["sqlite"])
    packages = tomllib.loads(P.bound_read(lock, rows[str(lock)]).decode())["package"]
    candidates = [row for row in packages if row["name"] == value["sqlite"]["name"]
                  and row["version"] == value["sqlite"]["version"]]
    C.require(len(candidates) == 1 and candidates[0]["source"] == "registry+https://github.com/rust-lang/crates.io-index"
              and candidates[0]["checksum"] == value["sqlite"]["checksum"],
              "V7 SQLite must be the exact locked official crate")
    return value, rows


def download(repository, output):
    P = producer()
    value, inputs = contract(repository)
    row = value["sqlite"]
    name = row["name"] + "-" + row["version"] + ".crate"
    url = "https://static.crates.io/crates/" + row["name"] + "/" + name
    C.require(output.is_absolute() and output.resolve() == output and not output.exists(),
              "official source output must be a fresh canonical directory")
    output.mkdir(mode=0o700, parents=True)
    partial, destination = output / (name + ".partial"), output / name
    request = urllib.request.Request(url, headers={"Accept-Encoding": "identity"})
    started = time.monotonic()
    digest, size = hashlib.sha256(), 0
    with urllib.request.urlopen(request, timeout=30, context=ssl.create_default_context()) as response:
        C.require(response.status == 200 and response.geturl() == url
                  and response.headers.get("Content-Encoding", "identity") == "identity",
                  "official crate HTTP response or final URL differs")
        with partial.open("xb") as stream:
            while block := response.read(1024 * 1024):
                size += len(block)
                C.require(size <= MAX_CRATE_BYTES and time.monotonic() - started <= 60,
                          "official crate transfer exceeded its byte or wall bound")
                digest.update(block)
                stream.write(block)
            stream.flush()
            os.fsync(stream.fileno())
    C.require(size > 0 and digest.hexdigest() == row["checksum"],
              "official SQLite crate differs from Cargo.lock and the package contract")
    C.require(all(P.regular(Path(path)) == identity for path, identity in inputs.items()),
              "locked official source inputs changed during transfer")
    partial.rename(destination)
    C.syncdir(output)
    result = {"url": url, "archive": P.regular(destination), "contract_inputs": inputs,
              "cargo_cache_used": False, "checks": 1}
    P.save(output / "download.json", result)
    return result


def contents(root):
    return producer().inventory(root)


def verify_archive(path, expected, destination=None):
    P = producer()
    C.require(type(expected) is dict and expected, "empty retained V7 evidence")
    if destination is not None:
        C.require(destination.is_dir() and destination.resolve(strict=True) == destination
                  and not any(destination.iterdir()), "archive destination must be fresh and canonical")
    observed = set()
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            P.relative(member.name)
            C.require(member.isfile() and member.name in expected and member.name not in observed,
                      "unexpected, duplicate or non-regular V7 evidence member")
            row = expected[member.name]
            C.require(member.size == row["bytes"] and member.mode == row["mode"],
                      "V7 transported size or mode differs: " + member.name)
            target = None
            if destination is not None:
                target = destination / member.name
                target.parent.mkdir(parents=True, exist_ok=True)
                output = target.open("xb")
            else:
                output = None
            digest, size = hashlib.sha256(), 0
            try:
                with archive.extractfile(member) as source:
                    while block := source.read(1024 * 1024):
                        size += len(block)
                        digest.update(block)
                        if output is not None:
                            output.write(block)
                C.require(size == row["bytes"] and digest.hexdigest() == row["sha256"],
                          "V7 transported bytes differ: " + member.name)
                if output is not None:
                    output.flush()
                    os.fchmod(output.fileno(), row["mode"])
                    os.fsync(output.fileno())
            finally:
                if output is not None:
                    output.close()
            if target is not None:
                C.syncdir(target.parent)
                C.require(same_content(P.regular(target), row), "extracted V7 input differs")
            observed.add(member.name)
    C.require(observed == set(expected), "V7 evidence archive is incomplete")


def seal(root, path):
    P = producer()
    rows = contents(root)
    C.require(not path.is_relative_to(root), "archive cannot be one of its own inputs")
    with path.open("xb") as stream:
        with tarfile.open(fileobj=stream, mode="w:gz", compresslevel=1) as archive:
            for name, row in rows.items():
                source = Path(row["path"])
                C.require(P.regular(source) == row, "V7 input changed before sealing")
                info = tarfile.TarInfo(name)
                info.size, info.mode = row["bytes"], row["mode"]
                info.uid = info.gid = info.mtime = 0
                with source.open("rb") as raw:
                    archive.addfile(info, raw)
                C.require(P.regular(source) == row, "V7 input changed during sealing")
        stream.flush()
        os.fsync(stream.fileno())
    C.syncdir(path.parent)
    verify_archive(path, rows)
    C.require(contents(root) == rows, "V7 evidence inventory changed while sealing")
    return {"archive": P.regular(path), "members": rows, "all_bytes_modes_read_back": True}


def command(repository, output, hepta, python):
    value, _ = contract(repository)
    row = value["sqlite"]
    root = output / ROOT
    return [str(python), str(repository / "hia/sqlite_owned_resource_v7_producer.py"),
            "--source-root", str(repository / "hia/sqlite_owned_resource_v7"),
            "--source-manifest", str(repository / "hia/sqlite_owned_resource_v7/source-manifest.json"),
            "--hepta-root", str(hepta),
            "--preparation", str(output / "reports/native-source-preparation"),
            "--preparation-report", str(output / "reports/native-source-preparation.json"),
            "--sqlite-crate", str(root / "source" / (row["name"] + "-" + row["version"] + ".crate")),
            "--cargo-lock", str(repository / "codex-rs/Cargo.lock"),
            "--output", str(root / "package")]


def write_report(run, name, value, checks=1):
    P = producer()
    result = {**value, "schema": SCHEMA, "stage": name, "status": "passed",
              "checks": checks, "whole_product_writer_qualified": False,
              "old_v6_identity_supplied": False}
    path = run.output / "reports" / (name + ".json")
    identity = P.save(path, result)
    run.summary["external_artifact_hashes"][str(path)] = identity["sha256"]
    return {"report": str(path), "sha256": identity["sha256"], "checks": checks}


def prepare(run, repository, hepta, environment, dependencies, prepared, python):
    import sqlite_owned_resource_v7_package as K
    P = producer()
    root = run.output / ROOT
    actual_python = Path(python).resolve(strict=True)

    def source_check(_):
        C.require(prepared is not None and prepared.get("name") == "native-source-preparation"
                  and prepared.get("status") == "passed",
                  "V7 CI requires this run's original native-source-preparation capture")
        path = run.output / "reports/native-source-preparation.json"
        row = P.regular(path)
        C.require(prepared["result"]["report"] == str(path)
                  and prepared["result"]["sha256"] == row["sha256"],
                  "V7 preparation differs from the admitted original capture")
        root.mkdir(mode=0o700)
        downloaded = download(repository, root / "source")
        return write_report(run, STAGES[0], {"download": downloaded, "native_source_preparation": row,
                            "hepta_root": str(hepta), "python": P.regular(actual_python)})

    source = run.stage(STAGES[0], depends=dependencies, check=source_check)

    def built_check(_):
        path = root / "package/build.json"
        row = P.regular(path)
        value = P.preparation.decode(P.bound_read(path, row))
        C.require(value["status"] == "built" and value["all_inputs_unchanged"] is True
                  and value["old_v6_identity_supplied"] is False, "V7 producer did not complete")
        return write_report(run, STAGES[1], {"build": row, "source_report": P.regular(
            run.output / "reports" / (STAGES[0] + ".json"))})

    build_command = command(repository, run.output, hepta, actual_python) if source["status"] == "passed" else None
    built = run.stage(STAGES[1], build_command, cwd=repository, env=environment,
                      depends=(source,), check=built_check)

    def admission_check(_):
        output = root / "admission"
        output.mkdir(mode=0o700)
        destination, digest = K.admit(root / "package", repository, output, TARGET)
        receipt = P.regular(destination / "cargo-binding.json")
        value = P.preparation.decode(P.bound_read(Path(receipt["path"]), receipt))
        C.require(value["archive"]["sha256"] == digest and value["whole_product_writer_qualified"] is False,
                  "V7 Cargo admission differs from the copied archive")
        return write_report(run, STAGES[2], {"binding": receipt, "archive": value["archive"],
                            "build_report": P.regular(run.output / "reports" / (STAGES[1] + ".json"))})

    admitted = run.stage(STAGES[2], depends=(built,), check=admission_check)

    def fixture_check(_):
        import sqlite_owned_resource_v7_fixtures as F
        result = F.generate(root / "package", repository, root / "fixtures")
        replayed = F.replay(root / "fixtures", root / "package", repository)
        C.require(result == replayed and result["environment"] ==
                  {FIXTURE_ENVIRONMENT: str(root / "fixtures/databases")},
                  "V7 fixture replay or consumer environment differs")
        C.require(result["whole_product_writer_qualified"] is False
                  and result["rust_static_archive_tests_executed"] is False,
                  "C fixture creation cannot stand in for the Rust runtime suite")
        retained = seal(root, run.output / ARCHIVE)
        value = {"package": str(root / "package"),
                 "environment": {ENVIRONMENT: str(root / "package"), **result["environment"]},
                 "fixture": result, **retained,
                 "admission_report": P.regular(run.output / "reports" / (STAGES[2] + ".json"))}
        receipt = write_report(run, STAGES[3], value, len(result["original_control_results"]))
        report_row = P.regular(Path(receipt["report"]))
        run.summary["sqlite_owned_resource_v7"] = {**value, "report": report_row,
            "whole_product_writer_qualified": False, "old_v6_identity_supplied": False}
        run.summary["external_artifact_hashes"][str(run.output / ARCHIVE)] = retained["archive"]["sha256"]
        return receipt

    fixtures = run.stage(STAGES[3], depends=(admitted,), check=fixture_check)
    run.save()
    env = run.summary.get("sqlite_owned_resource_v7", {}).get("environment", {})
    return fixtures, env


def read_stage(output, summary, name):
    P = producer()
    rows = [row for row in summary["stages"] if row["name"] == name]
    C.require(len(rows) == 1 and rows[0]["status"] == "passed", "V7 prerequisite did not pass: " + name)
    row = rows[0]
    path = output / "reports" / (name + ".json")
    current = P.regular(path)
    original = Path(summary["output_root"]) / "reports" / (name + ".json")
    C.require(row["result"]["report"] == str(original) and row["result"]["sha256"] == current["sha256"],
              "transported V7 stage report differs")
    value = P.preparation.decode(P.bound_read(path, current))
    C.require(value["schema"] == SCHEMA and value["stage"] == name and value["status"] == "passed"
              and type(value["checks"]) is int and value["checks"] > 0
              and row["result"]["checks"] == value["checks"]
              and value["whole_product_writer_qualified"] is False
              and value["old_v6_identity_supplied"] is False, "invalid or overclaimed V7 stage")
    return row, value, current


def recorded(output, summary):
    _, value, current = read_stage(output, summary, STAGES[3])
    bound = summary.get("sqlite_owned_resource_v7")
    C.require(isinstance(bound, dict) and same_content(bound["report"], current, mode=False),
              "V7 report differs from the summary binding")
    expected = {key: value[key] for key in ("package", "environment", "fixture", "archive", "members",
                                          "all_bytes_modes_read_back", "admission_report",
                                          "whole_product_writer_qualified", "old_v6_identity_supplied")}
    C.require({key: bound[key] for key in expected} == expected, "V7 summary scope differs from its report")
    original = Path(summary["output_root"]) / ROOT
    C.require(bound["package"] == str(original / "package")
              and bound["environment"] == {ENVIRONMENT: str(original / "package"),
                 FIXTURE_ENVIRONMENT: str(original / "fixtures/databases")}
              and bound["report"]["path"] == str(Path(summary["output_root"]) / "reports" / (STAGES[3] + ".json"))
              and bound["archive"]["path"] == str(Path(summary["output_root"]) / ARCHIVE)
              and bound["all_bytes_modes_read_back"] is True, "V7 package belongs to another run")
    return bound


def recheck(output, summary):
    P = producer()
    bound = recorded(output, summary)
    C.require(P.regular(output / ARCHIVE) == bound["archive"]
              and contents(output / ROOT) == bound["members"], "V7 source provider changed")
    verify_archive(output / ARCHIVE, bound["members"])
    return {"source_provider_unchanged": True, "old_v6_identity_supplied": False}


def replay(repository, output, summary):
    import sqlite_owned_resource_v7_package as K
    import sqlite_owned_resource_v7_fixtures as F
    P = producer()
    values = {name: read_stage(output, summary, name) for name in STAGES}
    bound = recorded(output, summary)
    original = Path(summary["output_root"])
    source, build, admission = (values[name][1] for name in STAGES[:3])
    for identity, name in ((build["source_report"], STAGES[0]), (admission["build_report"], STAGES[1]),
                           (bound["admission_report"], STAGES[2])):
        C.require(identity["path"] == str(original / "reports" / (name + ".json"))
                  and same_content(identity, values[name][2], mode=False), "V7 stage input link differs")
    prep = output / "reports/native-source-preparation.json"
    C.require(source["native_source_preparation"]["path"] == str(original / "reports/native-source-preparation.json")
              and same_content(source["native_source_preparation"], P.regular(prep), mode=False),
              "V7 source producer used a different original native capture")
    actual_command = values[STAGES[1]][0]["command"]
    expected_command = command(repository, original, Path(source["hepta_root"]), Path(source["python"]["path"]))
    expected_command = [arg.replace(str(repository), summary["source_root"], 1)
                        if arg.startswith(str(repository) + "/") else arg for arg in expected_command]
    C.require(actual_command == expected_command and values[STAGES[1]][0]["cwd"] == summary["source_root"],
              "V7 producer command or source role differs")
    crate_contract, _ = contract(repository)
    sqlite = crate_contract["sqlite"]
    downloaded = source["download"]
    name = sqlite["name"] + "-" + sqlite["version"] + ".crate"
    C.require(downloaded["url"] == "https://static.crates.io/crates/" + sqlite["name"] + "/" + name
              and downloaded["cargo_cache_used"] is False
              and downloaded["archive"]["sha256"] == sqlite["checksum"],
              "V7 official locked SQLite source differs")
    current = P.regular(output / ARCHIVE)
    C.require(same_content(current, bound["archive"], mode=False), "V7 downloaded archive differs")
    with tempfile.TemporaryDirectory(prefix="hia-v7-matrix-") as directory:
        root = Path(directory).resolve()
        verify_archive(output / ARCHIVE, bound["members"], root)
        C.require(same_content(P.regular(root / "source" / name), downloaded["archive"])
                  and (root / "package/preparation-original-report.json").read_bytes() == prep.read_bytes()
                  and same_content(P.regular(root / "package/build.json"), build["build"]),
                  "V7 archive differs from its source/build stages")
        original_binding = Path(admission["binding"]["path"])
        C.require(original_binding.is_relative_to(original / ROOT / "admission"), "V7 binding escaped its role")
        binding_path = root / original_binding.relative_to(original / ROOT)
        C.require(same_content(P.regular(binding_path), admission["binding"]), "V7 Cargo receipt differs")
        destination = root / "matrix-admission"
        destination.mkdir(mode=0o700)
        K.admit(root / "package", repository, destination, TARGET)
        fixture = F.replay(root / "fixtures", root / "package", repository)
        C.require(same_content(fixture["receipt"], bound["fixture"]["receipt"])
                  and fixture["original_control_results"] == bound["fixture"]["original_control_results"]
                  and fixture["environment"] == {FIXTURE_ENVIRONMENT: str(root / "fixtures/databases")},
                  "V7 relocated fixture result or environment differs")
    return {"source_built_package_replayed": True, "original_c_fixtures_replayed": True,
            "old_v6_identity_supplied": False, "whole_product_writer_qualified": False}



def runtime_relative(name):
    path = Path(name)
    C.require(isinstance(name, str) and name not in ("", ".") and not path.is_absolute()
              and ".." not in path.parts and path.as_posix() == name and "\0" not in name,
              "runtime artifact path escapes its working directory")
    return path


def working_file(path, with_bytes=False):
    """Observe a test-created regular file without opening a symbolic link."""
    path = Path(path)
    C.require(path.parent.resolve(strict=True) == path.parent, "runtime file parent is not canonical")
    before = path.lstat()
    C.require(stat.S_ISREG(before.st_mode), "runtime input is no longer a regular file")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    raw, digest, count = [], hashlib.sha256(), 0
    try:
        opened = os.fstat(descriptor)
        C.require((opened.st_dev, opened.st_ino) == (before.st_dev, before.st_ino),
                  "runtime file changed while opening")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            while block := stream.read(1024 * 1024):
                count += len(block)
                digest.update(block)
                if with_bytes:
                    raw.append(block)
        after = os.fstat(descriptor)
    finally:
        os.close(descriptor)
    current = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns")
    C.require(all(getattr(before, key) == getattr(after, key) == getattr(current, key) for key in fields)
              and path.parent.resolve(strict=True) == path.parent and count == before.st_size,
              "runtime file changed during capture")
    row = {"path": str(path), "bytes": count, "sha256": digest.hexdigest(),
           "mode": stat.S_IMODE(before.st_mode)}
    return (row, b"".join(raw)) if with_bytes else row


def runtime_files(root):
    """Keep file, directory and link observations distinct; never follow a link."""
    C.require(root.is_dir() and root.resolve(strict=True) == root, "runtime output root is not canonical")
    rows = {}

    def walk(directory):
        C.require(directory.resolve(strict=True) == directory, "runtime directory changed to a link")
        with os.scandir(directory) as stream:
            names = sorted(entry.name for entry in stream)
        for name in names:
            path = directory / name
            relative = path.relative_to(root).as_posix()
            runtime_relative(relative)
            before = path.lstat()
            mode = stat.S_IMODE(before.st_mode)
            if stat.S_ISREG(before.st_mode):
                rows[relative] = {"kind": "file", "identity": working_file(path)}
            elif stat.S_ISDIR(before.st_mode):
                rows[relative] = {"kind": "directory", "path": str(path), "mode": mode}
                walk(path)
            elif stat.S_ISLNK(before.st_mode):
                target = os.readlink(path)
                after = path.lstat()
                fields = ("st_dev", "st_ino", "st_mode", "st_mtime_ns", "st_ctime_ns")
                C.require(all(getattr(before, key) == getattr(after, key) for key in fields),
                          "runtime symbolic link changed while observing")
                raw = os.fsencode(target)
                rows[relative] = {"kind": "symlink", "path": str(path), "mode": mode,
                                  "target": target, "target_bytes": len(raw),
                                  "target_sha256": hashlib.sha256(raw).hexdigest()}
            else:
                raise ValueError("unsupported special runtime artifact: " + relative)

    walk(root)
    C.require(rows, "empty runtime artifact inventory")
    return rows


def verify_runtime_archive(path, value):
    rows = value["members"]
    C.require(value["schema"] == "codex.hia.v7.runtime-files.v1"
              and value["links_followed"] is False and value["all_bytes_modes_read_back"] is True
              and isinstance(rows, dict) and rows, "incomplete runtime artifact preservation")
    root, seen = Path(value["root"]), set()
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            name = member.name.removesuffix("/") if member.isdir() else member.name
            runtime_relative(name)
            C.require(name in rows and name not in seen, "unexpected or duplicate runtime archive member")
            row = rows[name]
            identity = row["identity"] if row["kind"] == "file" else row
            C.require(identity["path"] == str(root / name) and member.mode == identity["mode"],
                      "runtime artifact role or mode differs")
            if row["kind"] == "file":
                C.require(member.isfile() and member.size == identity["bytes"], "runtime file kind or size differs")
                digest, size = hashlib.sha256(), 0
                with archive.extractfile(member) as stream:
                    while block := stream.read(1024 * 1024):
                        size += len(block)
                        digest.update(block)
                C.require(size == identity["bytes"] and digest.hexdigest() == identity["sha256"],
                          "runtime file archive bytes differ")
            elif row["kind"] == "directory":
                C.require(member.isdir() and member.size == 0, "runtime directory kind differs")
            elif row["kind"] == "symlink":
                raw = os.fsencode(member.linkname)
                C.require(member.issym() and member.size == 0 and member.linkname == row["target"]
                          and len(raw) == row["target_bytes"]
                          and hashlib.sha256(raw).hexdigest() == row["target_sha256"],
                          "runtime symbolic link observation differs")
            else:
                raise ValueError("unknown runtime archive member kind")
            seen.add(name)
    C.require(seen == set(rows), "runtime artifact archive is incomplete")


def seal_runtime_files(root, destination):
    rows = runtime_files(root)
    value = {"schema": "codex.hia.v7.runtime-files.v1", "root": str(root), "members": rows,
             "root_mode": stat.S_IMODE(root.lstat().st_mode), "links_followed": False,
             "all_bytes_modes_read_back": True}
    C.require(not destination.is_relative_to(root), "runtime archive overlaps its inputs")
    with destination.open("xb") as raw:
        with tarfile.open(fileobj=raw, mode="w:gz", compresslevel=1) as archive:
            for name, row in rows.items():
                info = tarfile.TarInfo(name)
                info.uid = info.gid = info.mtime = 0
                if row["kind"] == "file":
                    observed, data = working_file(Path(row["identity"]["path"]), True)
                    C.require(observed == row["identity"], "runtime file changed before archival")
                    info.mode, info.size = observed["mode"], observed["bytes"]
                    archive.addfile(info, io.BytesIO(data))
                elif row["kind"] == "directory":
                    info.type, info.mode = tarfile.DIRTYPE, row["mode"]
                    archive.addfile(info)
                else:
                    info.type, info.mode, info.linkname = tarfile.SYMTYPE, row["mode"], row["target"]
                    archive.addfile(info)
        raw.flush()
        os.fsync(raw.fileno())
    C.syncdir(destination.parent)
    value["archive"] = C.identity(destination)
    verify_runtime_archive(destination, value)
    C.require(runtime_files(root) == rows and stat.S_IMODE(root.lstat().st_mode) == value["root_mode"],
              "runtime artifact tree changed while being retained")
    return value

def owner_tests(run, repository, config, environment, dependencies, owner_command, junit_result):
    """Execute the unchanged full-crate command with the explicit V7 feature."""
    import consumer_qualification as Q
    P = producer()
    import sqlite_owned_resource_v7_fixtures as F
    native_target = run.summary["cargo_targets"]["native"]
    seeds = run.output / ROOT / "fixtures/databases"
    working = run.output / (RUNTIME + "-fixtures")
    expected_environment = {ENVIRONMENT: str(run.output / ROOT / "package"),
                            FIXTURE_ENVIRONMENT: str(working),
                            "CODEX_HIA_NATIVE_LIB_DIR": str(run.output / "native"),
                            "CARGO_TARGET_DIR": native_target}
    env = {**environment, **expected_environment}

    def copy_fixtures(_):
        C.require(environment.get(ENVIRONMENT) == str(run.output / ROOT / "package")
                  and environment.get(FIXTURE_ENVIRONMENT) == str(seeds)
                  and environment.get("CODEX_HIA_NATIVE_LIB_DIR") == str(run.output / "native"),
                  "V7 runtime inputs differ from its actual sealed provider")
        recheck(run.output, run.summary)
        inputs = P.inventory(seeds)
        C.require(set(inputs) == {name + ".sqlite" for name in F.CASES},
                  "V7 source fixture database inventory differs")
        C.require(not working.exists() and working.resolve() == working
                  and not working.is_relative_to(run.output / ROOT), "V7 working fixtures overlap sealed inputs")
        working.mkdir(mode=0o700)
        copies = {}
        for name, row in inputs.items():
            P.retain(Path(row["path"]), working / name, row)
            copies[name] = {"source": row, "working": P.regular(working / name)}
        C.require(P.inventory(seeds) == inputs, "V7 source fixtures changed while copying")
        recheck(run.output, run.summary)
        return {"source_root": str(seeds), "working_root": str(working), "inputs": copies,
                "environment": {FIXTURE_ENVIRONMENT: str(working)},
                "independent_input_copies": True, "provider_mutation_allowed": False}

    copied = run.stage(RUNTIME + "-fixture-environment", depends=dependencies, check=copy_fixtures)
    inventory_command = [*Q.full_inventory_command(PACKAGE, False, config), "--features", FEATURE]
    captured = Q.capture_stage(run, repository, PACKAGE, True, config, env, (*dependencies, copied), RUNTIME,
                               command=inventory_command)
    store = Path(tomllib.loads(config.read_text())["store"]["dir"])
    junit = store / "local/junit.xml"
    stored = run.output / "preserved" / RUNTIME
    report = run.output / "reports" / (STAGES[3] + ".json")
    source_rows = {}

    def before(_):
        recheck(run.output, run.summary)
        C.verify_preserved(captured["result"]["preserved"], True)
        for name, path in (("inventory.json", Path(captured["result"]["inventory"]["path"])),
                           ("nextest.toml", config), ("provider.json", report)):
            row = P.regular(path)
            P.retain(path, stored / "inputs" / name, row)
            source_rows[name] = {"original": row,
                                "retained": P.regular(stored / "inputs" / name)}
        fixture_inputs = {}
        for name, row in copied["result"]["inputs"].items():
            C.require(working_file(Path(row["working"]["path"])) == row["working"],
                      "V7 copied source fixture changed before test")
            destination = stored / "fixtures" / name
            P.retain(Path(row["working"]["path"]), destination, row["working"])
            fixture_inputs[name] = {**row, "retained": P.regular(destination)}
        if junit.exists():
            row = P.regular(junit)
            P.retain(junit, stored / "inputs/previous-junit.xml", row)
            source_rows["previous-junit.xml"] = {
                "source_observation": {"location": row["path"],
                    **{key: row[key] for key in ("bytes", "sha256", "mode")}},
                "retained": P.regular(stored / "inputs/previous-junit.xml")}
            junit.unlink()
            C.syncdir(junit.parent)
        retained = seal(stored, run.output / RUNTIME_ARCHIVE)
        return {"retained": retained, "inputs": source_rows, "fixture_inputs": fixture_inputs,
                "environment": expected_environment, "full_compiled_inventory": True, "historical_pass_transferred": False}

    pretest = run.stage(RUNTIME + "-pretest", depends=(*dependencies, copied, captured), check=before)
    saved = run.output / "reports" / (RUNTIME + ".xml")

    def retain_current_junit():
        row = P.regular(junit)
        if saved.exists():
            C.require(same_content(P.regular(saved), row), "current V7 JUnit changed after capture")
        else:
            P.retain(junit, saved, row)
        return P.regular(saved)

    def result(item):
        retain_current_junit()
        exact = Q.verify_execution(captured, saved)
        return {**junit_result(saved, Path(item["stderr"])), "exact_execution": exact,
                "historical_pass_transferred": False}

    invocation = [*owner_command(PACKAGE, False, config), "--features", FEATURE]
    tested = run.stage(RUNTIME, invocation, cwd=repository / "codex-rs", env=env,
                       depends=(*dependencies, copied, captured, pretest), check=result)

    def after(item):
        # A failing test command must still retain its newly produced JUnit.
        # The old store file was copied independently and removed before launch.
        if junit.exists():
            item["execution_junit"] = retain_current_junit()
        files = seal_runtime_files(working, run.output / (RUNTIME + "-files.tar.gz"))
        item["runtime_files"] = files
        for row in pretest["result"]["fixture_inputs"].values():
            C.require(P.regular(Path(row["source"]["path"])) == row["source"]
                      and working_file(Path(row["working"]["path"])) == row["working"]
                      and P.regular(Path(row["retained"]["path"])) == row["retained"],
                      "V7 original or copied source fixture changed during test")
        provider = recheck(run.output, run.summary)
        binaries = C.verify_preserved(captured["result"]["preserved"], True)
        before_report = pretest["result"]
        for name, row in before_report["inputs"].items():
            C.require(P.regular(Path(row["retained"]["path"])) == row["retained"],
                      "V7 retained inventory/configuration/provider input changed")
            if name != "previous-junit.xml":
                C.require(P.regular(Path(row["original"]["path"])) == row["original"],
                          "V7 current inventory/configuration/provider input changed")
        retained = before_report["retained"]
        C.require(P.regular(run.output / RUNTIME_ARCHIVE) == retained["archive"],
                  "V7 execution pretest archive changed")
        verify_archive(run.output / RUNTIME_ARCHIVE, retained["members"])
        return {**provider, **binaries, "pretest_archive_verified": True, "runtime_files": files}

    run.stage(RUNTIME + "-posthash", depends=(*dependencies, copied, captured, pretest), check=after)
    return tested


def replay_runtime(repository, output, summary, owner_command):
    import consumer_qualification as Q
    P = producer()
    stages = {row["name"]: row for row in summary["stages"]}
    names = (RUNTIME + "-fixture-environment", RUNTIME + "-compiled-custody", RUNTIME + "-pretest", RUNTIME, RUNTIME + "-posthash")
    C.require(all(name in stages and stages[name]["status"] == "passed" for name in names),
              "V7 full Rust runtime obligation did not complete")
    copied, capture, before, execution, after = (stages[name] for name in names)
    value = capture["result"]
    config = Path(value["configuration"]["path"])
    C.require(capture["command"] == [*Q.full_inventory_command(PACKAGE, False, config), "--features", FEATURE]
              and execution["command"] == [*owner_command(PACKAGE, False, config), "--features", FEATURE]
              and capture["cwd"] == execution["cwd"] == str(Path(summary["source_root"]) / "codex-rs"),
              "V7 original full-crate inventory or owner invocation differs")
    original = Path(summary["output_root"])
    C.require(before["result"]["environment"] == {
        ENVIRONMENT: str(original / ROOT / "package"),
        FIXTURE_ENVIRONMENT: str(original / (RUNTIME + "-fixtures")),
        "CODEX_HIA_NATIVE_LIB_DIR": str(original / "native"),
        "CARGO_TARGET_DIR": summary["cargo_targets"]["native"],
    } and before["result"]["full_compiled_inventory"] is True
      and before["result"]["historical_pass_transferred"] is False,
      "V7 runtime environment or complete-inventory boundary differs")
    retained = before["result"]["retained"]
    archive = output / RUNTIME_ARCHIVE
    C.require(retained["all_bytes_modes_read_back"] is True
              and retained["archive"]["path"] == str(original / RUNTIME_ARCHIVE)
              and same_content(P.regular(archive), retained["archive"], mode=False),
              "V7 pretest archive differs")
    expected = {}
    saved_root = original / "preserved" / RUNTIME

    def add(row):
        path = Path(row["path"])
        C.require(path.is_relative_to(saved_root), "V7 pretest member escaped its independent custody")
        relative = path.relative_to(saved_root).as_posix()
        C.require(relative not in expected, "V7 duplicate pretest artifact")
        expected[relative] = row

    bundle = value["preserved"]
    for row in [*bundle["executables"], *bundle["non_test_binaries"]]:
        add(row["preserved"])
        C.require(same_content(row["original"], row["preserved"]), "V7 retained ELF differs")
    inputs = before["result"]["inputs"]
    C.require(set(inputs) in ({"inventory.json", "nextest.toml", "provider.json"},
                            {"inventory.json", "nextest.toml", "provider.json", "previous-junit.xml"}),
              "V7 pretest input inventory differs")
    C.require(inputs["inventory.json"]["original"] == value["inventory"]
              and inputs["nextest.toml"]["original"] == value["configuration"]
              and inputs["provider.json"]["original"] == summary["sqlite_owned_resource_v7"]["report"],
              "V7 pretest sources differ from the compiled or provider admission")
    for name, row in inputs.items():
        if name == "previous-junit.xml":
            observation = row["source_observation"]
            C.require(set(observation) == {"location", "bytes", "sha256", "mode"}
                      and Path(observation["location"]).is_absolute()
                      and ".." not in Path(observation["location"]).parts,
                      "V7 previous JUnit provenance differs")
        else:
            observation = row["original"]
        C.require(same_content(observation, row["retained"])
                  and row["retained"]["path"] == str(saved_root / "inputs" / name),
                  "V7 retained control input differs")
        add(row["retained"])
    import sqlite_owned_resource_v7_fixtures as F
    working = original / (RUNTIME + "-fixtures")
    seed_root = original / ROOT / "fixtures/databases"
    fixture_inputs = before["result"]["fixture_inputs"]
    C.require(set(fixture_inputs) == {name + ".sqlite" for name in F.CASES}
              and copied["result"] == {
                  "source_root": str(seed_root), "working_root": str(working),
                  "inputs": {name: {key: row[key] for key in ("source", "working")}
                             for name, row in fixture_inputs.items()},
                  "environment": {FIXTURE_ENVIRONMENT: str(working)},
                  "independent_input_copies": True, "provider_mutation_allowed": False},
              "V7 writable fixture copy provenance differs")
    for name, row in fixture_inputs.items():
        C.require(row["source"]["path"] == str(seed_root / name)
                  and row["working"]["path"] == str(working / name)
                  and row["retained"]["path"] == str(saved_root / "fixtures" / name)
                  and same_content(row["source"], row["working"])
                  and same_content(row["source"], row["retained"]),
                  "V7 original, working and retained fixture bytes or modes differ")
        add(row["retained"])
    C.require(retained["members"] == expected, "V7 pretest archive omits or adds an execution input")

    verify_archive(archive, expected)
    if "previous-junit.xml" in inputs:
        name = Path(inputs["nextest.toml"]["retained"]["path"]).relative_to(saved_root).as_posix()
        with tarfile.open(archive, "r:gz") as pretest_archive, pretest_archive.extractfile(name) as stream:
            configuration = tomllib.loads(stream.read().decode())
        C.require(inputs["previous-junit.xml"]["source_observation"]["location"] ==
                  str(Path(configuration["store"]["dir"]) / "local/junit.xml"),
                  "V7 historical JUnit location differs from its original configuration")
    expected_binaries = {"immutable_copies_verified": True, "current_target_verified": True,
                         "executable_count": len(bundle["executables"]),
                         "non_test_binary_count": len(bundle["non_test_binaries"])}
    files = after["result"]["runtime_files"]
    C.require(after["runtime_files"] == files and files["root"] == str(working)
              and files["archive"]["path"] == str(original / (RUNTIME + "-files.tar.gz"))
              and same_content(P.regular(output / (RUNTIME + "-files.tar.gz")), files["archive"], mode=False),
              "V7 dynamic test artifact preservation differs")
    verify_runtime_archive(output / (RUNTIME + "-files.tar.gz"), files)
    for name, row in fixture_inputs.items():
        C.require(files["members"].get(name) == {"kind": "file", "identity": row["working"]},
                  "V7 copied source fixture changed in the final artifact snapshot")
    C.require(value["actual_ELFs_after_execution"] == expected_binaries
              and after["result"] == {**expected_binaries, "source_provider_unchanged": True,
                                    "old_v6_identity_supplied": False, "pretest_archive_verified": True,
                                    "runtime_files": files},
              "V7 original/current ELF or source postflight was incomplete")

    saved = output / "reports" / (RUNTIME + ".xml")
    exact = C.exact_junit(saved, value["compiled_test_ids"])
    original_exact = execution["result"]["exact_execution"]
    C.require(exact["executed_test_ids"] == original_exact["executed_test_ids"]
              and exact["executed_test_count"] == original_exact["executed_test_count"]
              and original_exact["exact_compiled_multiset"] is True
              and original_exact["retry_count"] == 0
              and same_content(exact["junit"], original_exact["junit"], mode=False),
              "V7 JUnit differs from the actual complete compiled execution")
    return {"full_rust_owner_replayed": True, "executed_test_count": exact["executed_test_count"],
            "historical_pass_transferred": False, "whole_product_writer_qualified": False}
