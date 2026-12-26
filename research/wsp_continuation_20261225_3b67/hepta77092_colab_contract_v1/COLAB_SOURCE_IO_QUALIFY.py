"""Prepared transport qualification only: unpack fixed source bytes, never import them."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import sys
import time
import zipfile

ARCHIVE = (255253, "45202112b3f0f8ea84370bfd1da657b712542672914c79acf5c93035d0006bbf")
MANIFEST = (6699, "a07a651028f28fe5c961a8ad7df73ff7acce34aa2332bb7ddf3bed1011732c2e")
PROFILE = "private-cpu-process-600-as16g-v1"


def need(condition, code):
    if not condition:
        raise RuntimeError(code)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def read_regular(path, limit):
    path = Path(path)
    need(path.is_absolute() and not path.is_symlink(), "ABSOLUTE_REGULAR_INPUT")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        first = os.fstat(fd)
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1
             and 0 <= first.st_size <= limit, "REGULAR_SINGLE_LINK_BOUNDED")
        parts = []
        while True:
            chunk = os.read(fd, min(65536, limit + 1 - sum(map(len, parts))))
            if not chunk:
                break
            parts.append(chunk)
            need(sum(map(len, parts)) <= limit, "FILE_GREW")
        last = os.fstat(fd)
    finally:
        os.close(fd)
    identity = lambda value: (value.st_dev, value.st_ino, value.st_size,
                              value.st_mtime_ns, value.st_ctime_ns, value.st_mode,
                              value.st_nlink)
    need(identity(first) == identity(last) == identity(path.lstat()), "FILE_CHANGED")
    return b"".join(parts)


def main():
    start, cpu = time.monotonic(), time.process_time()
    os.umask(0o077)
    # Task-specific reductions within the fixed provider profile, never raises.
    for kind, soft, hard in ((resource.RLIMIT_CPU, 15, 20),
                             (resource.RLIMIT_AS, 512 << 20, 512 << 20)):
        old_soft, old_hard = resource.getrlimit(kind)
        cap = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
        new_hard = cap(old_hard, hard)
        resource.setrlimit(kind, (min(cap(old_soft, soft), new_hard), new_hard))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("IO_QUALIFICATION_ALARM")))
    signal.alarm(45)
    result = {"schema": "hepta.colab.fixed-source-transport-qualification.v1", "passed": False,
              "scope": "Original fixed 44-member source bundle transport and byte materialization only",
              "new_repository_fetches": 0, "generator_executions": 0,
              "HIA_imports": 0, "Core_calls": 0, "native_calls": 0,
              "oracle_calls": 0, "model_calls": 0,
              "is_full_Hepta77092_checkout_qualification": False}
    original, source_path, fixture = None, None, None
    try:
        need(sys.version_info >= (3, 11), "PYTHON_AT_LEAST_311")
        need(not {"numpy", "torch", "hepta"}.intersection(sys.modules), "NO_UNRELATED_SOURCE_IMPORT")
        work = Path.cwd().resolve(strict=True)
        inputs = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
        need(inputs.is_absolute() and not inputs.is_symlink(), "BOUND_PRIVATE_INPUT_ROOT")
        need({p.name for p in inputs.iterdir()} == {"SOURCE_PAYLOAD.zip"}, "EXACT_INPUT_NAMESPACE")
        source_path = inputs / "SOURCE_PAYLOAD.zip"
        original = read_regular(source_path, ARCHIVE[0])
        need((len(original), hashlib.sha256(original).hexdigest()) == ARCHIVE, "ORIGINAL_ARCHIVE_PIN")
        resource_path = work / "hepta-process-resources.json"
        resource_raw = read_regular(resource_path, 65536)
        resource_record = json.loads(resource_raw)
        own_source_path = Path(__file__).absolute()
        own_source_raw = read_regular(own_source_path, 262144)
        need(hashlib.sha256(own_source_raw).hexdigest() == resource_record["code_sha256"],
             "ACTUAL_SOURCE_ROUTER_IDENTITY")
        need(resource_record["profile"]["name"] == PROFILE
             and resource_record["cgroup_enforced"] is False,
             "CLOSED_PRIVATE_CPU600_PROFILE")
        environment = {"schema": "hepta.colab.source-io.environment.v1",
                       "python": sys.version, "implementation": sys.implementation.name,
                       "executable": sys.executable, "resource_attestation": pin(resource_raw),
                       "resource_record": resource_record,
                       "affinity": sorted(os.sched_getaffinity(0)),
                       "rlimits": {name: list(resource.getrlimit(kind)) for name, kind in
                                   (("CPU", resource.RLIMIT_CPU), ("AS", resource.RLIMIT_AS),
                                    ("FSIZE", resource.RLIMIT_FSIZE))},
                       "stdlib_modules": {}}
        executable = Path(sys.executable).resolve(strict=True)
        environment["resolved_executable"] = str(executable)
        environment["executable_identity"] = pin(read_regular(executable, 128 << 20))
        for module in (hashlib, json, os, resource, stat, time, zipfile):
            location = getattr(module, "__file__", None)
            environment["stdlib_modules"][module.__name__] = (
                {"path": location, **pin(read_regular(Path(location).resolve(strict=True), 4 << 20))}
                if location is not None else {"builtin": True})
        fixture = work / "source_fixture"
        fixture.mkdir(mode=0o700, exist_ok=False)
        with zipfile.ZipFile(source_path) as z:
            names = z.namelist()
            need(len(names) == len(set(names)) == 44, "FIXED_MEMBER_COUNT")
            manifest_raw = z.read("SOURCE_BUNDLE_MANIFEST.json")
            need((len(manifest_raw), hashlib.sha256(manifest_raw).hexdigest()) == MANIFEST,
                 "ORIGINAL_MANIFEST_PIN")
            manifest = json.loads(manifest_raw)
            need(set(names) == set(manifest["files"]) | {"SOURCE_BUNDLE_MANIFEST.json"},
                 "COMPLETE_DECLARED_MEMBER_SET")
            observed = {}
            for name in sorted(names):
                path = PurePosixPath(name)
                info = z.getinfo(name)
                need(str(path) == name and not path.is_absolute() and ".." not in path.parts
                     and not info.is_dir() and not info.flag_bits & 1
                     and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG)
                     and info.file_size <= 4 << 20, "SAFE_SOURCE_MEMBER")
                raw = z.read(name)
                if name != "SOURCE_BUNDLE_MANIFEST.json":
                    expected = manifest["files"][name]
                    need(pin(raw) == {k: expected[k] for k in ("bytes", "sha256")}, "SOURCE_MEMBER_PIN")
                target = fixture / name
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(raw)
                observed[name] = pin(raw)
            need(z.testzip() is None, "ARCHIVE_CRC")
        need(sum(row["bytes"] for row in observed.values()) == 876069, "FIXED_EXPANDED_BYTES")
        for name, expected in observed.items():
            need(pin(read_regular(fixture / name, 4 << 20)) == expected, "MATERIALIZED_SOURCE_PIN")
        actual_files = set()
        for path in fixture.rglob("*"):
            state = path.lstat()
            need(not stat.S_ISLNK(state.st_mode), "FIXTURE_SYMLINK")
            if stat.S_ISREG(state.st_mode):
                actual_files.add(path.relative_to(fixture).as_posix())
            else:
                need(stat.S_ISDIR(state.st_mode), "FIXTURE_SPECIAL_FILE")
        need(actual_files == set(observed), "COMPLETE_MATERIALIZED_NAMESPACE")
        need(read_regular(source_path, ARCHIVE[0]) == original, "ORIGINAL_INPUT_AFTER")
        need(resource_raw == read_regular(resource_path, 65536), "RESOURCE_RECORD_UNCHANGED")
        need(own_source_raw == read_regular(own_source_path, 262144), "ACTUAL_SOURCE_AFTER")
        need(not {"numpy", "torch", "hepta"}.intersection(sys.modules), "NO_UNRELATED_SOURCE_IMPORT_AFTER")
        for name, body in (("FILE_MANIFEST.json", encode(observed)), ("ENVIRONMENT.json", encode(environment))):
            with (work / name).open("xb") as stream:
                stream.write(body)
        result.update(passed=True, archive=pin(original), manifest=pin(manifest_raw),
                      actual_executed_source=pin(own_source_raw),
                      materialized_files=44, materialized_bytes=876069,
                      source_input_after_equal=True, all_members_crc_sha_verified=True,
                      file_manifest=pin(encode(observed)), environment=pin(encode(environment)))
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error))
        if original is not None:
            try:
                result["source_input_after_equal"] = read_regular(source_path, ARCHIVE[0]) == original
            except BaseException as after_error:
                result["source_input_after_error"] = type(after_error).__name__
    finally:
        result.update(cpu_seconds=time.process_time() - cpu, wall_seconds=time.monotonic() - start,
                      maxrss_KiB_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        with Path("RESULT.json").open("xb") as stream:
            stream.write(encode(result))
    print(json.dumps({"passed": result["passed"], "scope": result["scope"]}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
