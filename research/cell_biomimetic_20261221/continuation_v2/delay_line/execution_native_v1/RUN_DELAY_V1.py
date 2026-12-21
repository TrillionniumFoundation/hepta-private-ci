"""One-shot frozen delay qualification. Never retries or changes test sources."""

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import subprocess
import sys
import tarfile
import time
import traceback

ROOT = Path("/home/qian-qi/hepta-cell-8250-delay-v1")
BUNDLE = Path("/home/qian-qi/hepta-cell-8250-delay-v1.SOURCES.tar.xz")
MEM_INPUT = Path("/home/qian-qi/hepta-cell-8250-mem-v2/build/BUILD_INPUT.json")
FREEZE_SHA = "a2fb307df4e0164ac185d6486c09197b0d294e64027aad39ef08cd04ce012416"
MEM_INPUT_SHA = "e0dd495d5b83a46b748887e9e93fc9b1e72a2b6b3b84340ee9a9c756cd43c166"
COMPILER = Path("/home/qian-qi/hepta-seven-cell-4f93-ordinary26/compiler_source")
BOOTSTRAP = Path("/home/qian-qi/hepta-seven-cell-4f93-ordinary26/compiler_bootstrap_round3/B3.image.bin")
PART_SIZE = 480 * 1024


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write_raw(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def write_json(path, value):
    write_raw(path, (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())


def relative(name):
    path = PurePosixPath(name)
    require(not path.is_absolute() and path.parts and all(item not in ("", ".", "..") for item in path.parts)
            and str(path) == name and "\\" not in name, "canonical relative member")
    return path


def verify_source(source, frozen):
    require(sha((source / "SOURCE_FREEZE.json").read_bytes()) == FREEZE_SHA, "fixed source freeze bytes")
    require({p.name for p in source.iterdir()} == set(frozen["files"]) | {"SOURCE_FREEZE.json"}, "exact 13 source files")
    for name, pin in frozen["files"].items():
        raw = (source / name).read_bytes()
        require(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "frozen source: " + name)


def run(label, argv, report):
    stdout, stderr = ROOT / (label + ".stdout"), ROOT / (label + ".stderr")
    started = time.perf_counter_ns()
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    with stdout.open("xb") as out, stderr.open("xb") as err:
        child = subprocess.Popen(argv, cwd=ROOT / "source", env=environment,
                                 stdin=subprocess.DEVNULL, stdout=out, stderr=err)
        code = child.wait()
    report["commands"].append(dict(label=label, argv=argv, pid=child.pid, returncode=code,
                                   wall_ns=time.perf_counter_ns() - started,
                                   stdout=stdout.name, stderr=stderr.name))
    require(code == 0, label + " failed with exit " + str(code))


def archive_all():
    files = {}
    for path in sorted(ROOT.rglob("*")):
        require(not path.is_symlink(), "evidence symlink")
        if path.is_file():
            raw = path.read_bytes()
            files[str(path.relative_to(ROOT))] = dict(bytes=len(raw), sha256=sha(raw))
    manifest = dict(schema="hepta.ring-delay-q24.artifact-manifest.v1", files=files)
    write_json(ROOT / "ARTIFACT_MANIFEST.json", manifest)
    archive = ROOT / "EVIDENCE.tar.xz"
    with tarfile.open(archive, "x:xz") as tar:
        for name in sorted(list(files) + ["ARTIFACT_MANIFEST.json"]):
            tar.add(ROOT / name, arcname=name, recursive=False)
    observed = set()
    with tarfile.open(archive, "r:xz") as tar:
        for member in tar:
            relative(member.name)
            require(member.isfile() and member.name not in observed, "regular unique evidence member")
            observed.add(member.name)
            raw = tar.extractfile(member).read()
            if member.name == "ARTIFACT_MANIFEST.json":
                require(raw == (ROOT / member.name).read_bytes(), "archive manifest bytes")
            else:
                pin = files[member.name]
                require(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "archive payload: " + member.name)
    require(observed == set(files) | {"ARTIFACT_MANIFEST.json"}, "complete archive members")
    raw = archive.read_bytes()
    parts = []
    if len(raw) < 500 * 1024:
        parts.append(dict(path=str(archive), bytes=len(raw), sha256=sha(raw), offset=0))
    else:
        for index, offset in enumerate(range(0, len(raw), PART_SIZE)):
            block = raw[offset:offset + PART_SIZE]
            path = ROOT / f"EVIDENCE.tar.xz.part{index:03d}"
            write_raw(path, block)
            parts.append(dict(path=str(path), bytes=len(block), sha256=sha(block), offset=offset))
    result = dict(schema="hepta.ring-delay-q24.archive-catalog.v1", status="PASS_ARCHIVE_VALIDATION",
                  archive_path=str(archive), archive_bytes=len(raw), archive_sha256=sha(raw),
                  manifest_sha256=sha((ROOT / "ARTIFACT_MANIFEST.json").read_bytes()),
                  members=len(observed), verified_payload_files=len(files), parts=parts)
    write_json(ROOT / "ARCHIVE_CATALOG.json", result)
    return result


def main():
    require(len(sys.argv) == 2 and len(sys.argv[1]) == 64, "transport SHA argument")
    ROOT.mkdir(exist_ok=False)
    started = time.perf_counter_ns()
    report = dict(schema="hepta.ring-delay-q24.execution.v1", status="FAIL", commands=[],
                  execution_location="rog", execution_kind="CPU fallback after parent-recorded cloud unavailability",
                  frozen_source_sha256=FREEZE_SHA, python=sys.version, platform=platform.platform(),
                  cpu_count=os.cpu_count(), parent_pid=os.getpid(), native_tests_repeated=False)
    try:
        write_raw(ROOT / "RUN_DELAY_V1.py", Path(__file__).read_bytes())
        bundle = BUNDLE.read_bytes()
        require(sha(bundle) == sys.argv[1], "transport archive SHA")
        write_raw(ROOT / "SOURCES.tar.xz", bundle)
        received = {}
        with tarfile.open(BUNDLE, "r:xz") as tar:
            for member in tar:
                path = relative(member.name)
                require(len(path.parts) == 1 and member.isfile() and member.name not in received, "flat source members")
                received[member.name] = tar.extractfile(member).read()
        require(sha(received["SOURCE_FREEZE.json"]) == FREEZE_SHA, "original source freeze")
        frozen = json.loads(received["SOURCE_FREEZE.json"])
        require(set(received) == set(frozen["files"]) | {"SOURCE_FREEZE.json"} and len(received) == 13, "complete source transport")
        for name, pin in frozen["files"].items():
            require(len(received[name]) == pin["bytes"] and sha(received[name]) == pin["sha256"], "received source: " + name)
        source = ROOT / "source"
        source.mkdir()
        for name, raw in received.items():
            write_raw(source / name, raw)
        verify_source(source, frozen)
        write_json(ROOT / "SOURCE_TRANSPORT.json", dict(status="PASS", files=13,
                   archive_sha256=sha(bundle), archive_bytes=len(bundle), source_freeze_sha256=FREEZE_SHA))
        previous_raw = MEM_INPUT.read_bytes()
        require(sha(previous_raw) == MEM_INPUT_SHA, "observed completed MEM BUILD_INPUT identity")
        previous = json.loads(previous_raw)
        argv = previous["argv"]
        def argument(flag):
            require(argv.count(flag) == 1, "unique predecessor flag " + flag)
            return Path(argv[argv.index(flag) + 1])
        require(argument("--compiler-root") == COMPILER and argument("--bootstrap") == BOOTSTRAP, "fixed compiler paths")
        recovery_path = argument("--recovery-receipt")
        recovery_raw = recovery_path.read_bytes()
        require(sha(recovery_raw) == previous["recovery_receipt_sha256"], "actual recovered receipt identity")
        recovery = json.loads(recovery_raw)
        require(recovery["status"] == "PASS" and recovery["source_manifest"] == previous["compiler_source_export_manifest"], "same recovered compiler export")
        write_raw(ROOT / "provenance/PREDECESSOR_BUILD_INPUT.json", previous_raw)
        write_raw(ROOT / "provenance/RECOVERY_BUILD_RESULT.json", recovery_raw)
        bootstrap = BOOTSTRAP.read_bytes()
        require(sha(bootstrap) == previous["compiler_sha256"] and len(bootstrap) == 679927, "original B3 bytes")
        write_raw(ROOT / "provenance/B3.image.bin", bootstrap)
        for name, pin in recovery["source_manifest"].items():
            rel = relative(name)
            path = COMPILER.joinpath(*rel.parts)
            require(path.is_file() and not path.is_symlink(), "compiler regular source")
            raw = path.read_bytes()
            require(sha(raw) == pin, "compiler source " + name)
            write_raw(ROOT / "provenance/compiler_source" / Path(*rel.parts), raw)
        write_json(ROOT / "PROVENANCE.json", dict(predecessor_build_input=str(MEM_INPUT),
                   predecessor_build_input_sha256=MEM_INPUT_SHA, recovery_receipt=str(recovery_path),
                   recovery_receipt_sha256=sha(recovery_raw), compiler_source=str(COMPILER),
                   compiler_revision=recovery["compiler_revision"], bootstrap=str(BOOTSTRAP),
                   bootstrap_sha256=sha(bootstrap), compiler_source_files=len(recovery["source_manifest"])))
        run("build", [sys.executable, "-B", str(source / "build.py"),
            "--compiler-root", str(COMPILER), "--bootstrap", str(BOOTSTRAP),
            "--recovery-receipt", str(recovery_path), "--output", str(ROOT / "build")], report)
        built = json.loads((ROOT / "build/BUILD_RESULT.json").read_bytes())
        require(built["status"] == "PASS", "actual build PASS")
        run("qualification", [sys.executable, "-B", str(source / "verify_native.py"),
            "--build", str(ROOT / "build"), "--output", str(ROOT / "qualification")], report)
        qualified = json.loads((ROOT / "qualification/QUALIFICATION.json").read_bytes())
        require(qualified["status"] == "PASS" and qualified["native_calls"] == 2185
                and qualified["zero_write_rejections"] == 98 and qualified["boundary_cases"] == 97, "fixed native qualification counts")
        verify_source(source, frozen)
        report.update(status="PASS", source_files=13, native_calls=qualified["native_calls"],
                      zero_write_rejections=qualified["zero_write_rejections"], boundary_cases=qualified["boundary_cases"],
                      library_sha256=built["library_sha256"], library_bytes=built["library_bytes"],
                      object_sha256=built["object_sha256"], native_trace_sha256=qualified["native_trace_sha256"])
    except BaseException:
        report["error"] = traceback.format_exc()
    finally:
        report["wall_ns"] = time.perf_counter_ns() - started
        write_json(ROOT / "EXECUTION.json", report)
        archive = archive_all()
        print(json.dumps(dict(status=report["status"], archive=archive,
                              native_calls=report.get("native_calls"), error=report.get("error")), sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
