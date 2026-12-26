"""Execute an isolated Win32 contract probe; never grants product admission."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import struct
import subprocess
import sys
import time
import uuid


SOURCE = "b11baf8dc078db8e561787d5477f17f69a9ae412"
SOURCE_TREE = "025f6f5e16e8af407882a8c0719ae3fc0a13e871"
PREFIX = "qualification/windows-job-terminal-contract-22661/"
PATHS = {
    ".github/workflows/windows-job-terminal-contract-22661.yml",
    PREFIX + "job_terminal_contract.cpp",
    PREFIX + "run.py",
    PREFIX + "BOUNDARY.md",
}
CPP_GIT = "d9ab7f486dbd24435e15b864e0cea03cbb1463dc"
HELPERS = {
    ".github/actions/setup-msvc-env/action.yml": "ab987a052bdab0d1d6b516eca6dac146c44292d3",
    ".github/actions/setup-msvc-env/setup-msvc-env.ps1": "e2706d91175bbdd9c9e233bb680f9d82f624625e",
}
CASES = {
    "standalone_job": "accepted",
    "nested_descendant_job": "accepted",
    "expired_deadline": "refused_and_retained",
    "existing_time_limit": "refused_and_retained",
}


def require(value: bool, message: str) -> None:
    if not value:
        raise RuntimeError(message)


def git(*arguments: str) -> bytes:
    return subprocess.check_output(["git", *arguments], stderr=subprocess.PIPE)


def pin(body: bytes) -> dict:
    return {
        "bytes": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
        "git": hashlib.sha1(b"blob " + str(len(body)).encode() + b"\0" + body).hexdigest(),
    }


def write(path: Path, body: bytes) -> None:
    with path.open("xb") as stream:
        stream.write(body)


def body_at(head: str, path: str) -> bytes:
    return git("show", head + ":" + path)


def guard(head: str, canonical: dict[str, bytes]) -> dict:
    require(git("rev-parse", "HEAD").decode().strip() == head, "wrapper HEAD changed")
    rows = {}
    for path, original in canonical.items():
        actual = Path(path)
        info = actual.lstat()
        require(stat.S_ISREG(info.st_mode) and not actual.is_symlink() and info.st_nlink == 1,
                "owned source type/link isolation failed: " + path)
        raw = actual.read_bytes()
        expected = pin(original)["git"]
        clean = git("hash-object", "--path=" + path, "--", path).decode().strip()
        require(pin(raw)["git"] == expected or clean == expected,
                "source bytes are not the pinned Git body: " + path)
        rows[path] = {**pin(raw), "gitClean": clean, "expectedGit": expected}
        row = git("ls-files", "-s", "--", path).decode().rstrip("\n")
        require(row == "100644 " + expected + " 0\t" + path,
                "source index tuple changed: " + path)
    return rows


def command(argv: list[str], directory: Path, evidence: Path, phase: str,
            timeout: int) -> dict:
    started = time.time_ns()
    monotonic = time.monotonic()
    timed_out = False
    with (evidence / (phase + ".stdout")).open("xb") as stdout, \
            (evidence / (phase + ".stderr")).open("xb") as stderr:
        try:
            completed = subprocess.run(argv, cwd=directory, stdout=stdout, stderr=stderr,
                                       timeout=timeout, check=False)
            code = completed.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
            code = None
    return {
        "argv": argv,
        "timeoutSeconds": timeout,
        "startedEpochNs": started,
        "finishedEpochNs": time.time_ns(),
        "elapsedSeconds": time.monotonic() - monotonic,
        "exitCode": code,
        "timedOut": timed_out,
        "stdout": pin((evidence / (phase + ".stdout")).read_bytes()),
        "stderr": pin((evidence / (phase + ".stderr")).read_bytes()),
    }


def pe_machine(path: Path) -> int:
    body = path.read_bytes()
    require(len(body) > 64 and body[:2] == b"MZ", "compiler output is not a PE executable")
    offset = struct.unpack_from("<I", body, 0x3C)[0]
    require(offset + 24 <= len(body) and body[offset:offset + 4] == b"PE\0\0",
            "invalid PE header")
    return struct.unpack_from("<H", body, offset + 4)[0]


def admit() -> tuple[str, dict[str, bytes], dict]:
    head = git("rev-parse", "HEAD").decode().strip()
    parents = git("show", "-s", "--format=%P", head).decode().split()
    require(parents == [SOURCE], "wrapper parent is not the exact reviewed source")
    require(git("rev-parse", SOURCE + "^{tree}").decode().strip() == SOURCE_TREE,
            "product source tree differs")
    changed = git("diff-tree", "--no-commit-id", "--name-status", "-r", SOURCE, head).decode().splitlines()
    require(len(changed) == len(PATHS) and
            {line.split("\t", 1)[1] for line in changed} == PATHS and
            all(line.startswith("A\t") for line in changed),
            "probe wrapper changed product source or extra paths")
    canonical = {path: body_at(head, path) for path in PATHS | HELPERS.keys()}
    for path, expected in HELPERS.items():
        require(pin(canonical[path])["git"] == expected,
                "original MSVC setup helper differs: " + path)
    require(pin(canonical[PREFIX + "job_terminal_contract.cpp"])["git"] == CPP_GIT,
            "contract probe source changed")
    return head, canonical, guard(head, canonical)


def verify_before_setup() -> int:
    head, canonical, before = admit()
    body = (json.dumps({"wrapper": head, "source": SOURCE, "sourceTree": SOURCE_TREE,
                        "rows": before, "canonical": {p: pin(b) for p, b in canonical.items()}},
                       sort_keys=True, indent=2) + "\n").encode()
    target = Path(os.environ["RUNNER_TEMP"]) / "ci22661-job-terminal-contract-admission.json"
    write(target, body)
    print(json.dumps({"sourceAdmission": str(target), "pin": pin(body), "nativeExecuted": False}))
    return 0


def main() -> int:
    require(os.name == "nt", "this is a real Windows-only probe")
    arch = os.environ["PROBE_ARCH"]
    expected_machine = {"x64": 0x8664, "arm64": 0xAA64}[arch]
    root = Path(os.environ["RUNNER_TEMP"]) / "ci22661-job-terminal-contract-v1"
    root.mkdir(exist_ok=False)
    evidence = root / "evidence"
    evidence.mkdir()
    work = root / "work"
    work.mkdir()
    result = {
        "schema": "ci22661-job-terminal-contract-result-v1",
        "uuid": str(uuid.uuid4()),
        "arch": arch,
        "source": SOURCE,
        "sourceTree": SOURCE_TREE,
        "runId": os.environ["GITHUB_RUN_ID"],
        "runAttempt": os.environ["GITHUB_RUN_ATTEMPT"],
        "scope": "isolated Microsoft SDK contract experiment; no Rust product gate or admission",
        "osVersion": platform.platform(),
        "windowsVersion": tuple(sys.getwindowsversion()),
        "nativeMachine": platform.machine(),
        "sdkVersion": os.environ.get("WindowsSDKVersion"),
        "vcToolsInstallDir": os.environ.get("VCToolsInstallDir"),
        "nativeExecuted": False,
        "success": False,
        "productionAdmission": False,
        "mutations": "only this task's temporary compilation/evidence/child fixture paths",
    }
    before = None
    head = None
    canonical = None
    try:
        head, canonical, before = admit()
        result["wrapper"] = head
        admission_path = Path(os.environ["RUNNER_TEMP"]) / "ci22661-job-terminal-contract-admission.json"
        admission_body = admission_path.read_bytes()
        admission = json.loads(admission_body)
        require(admission["wrapper"] == head and admission["source"] == SOURCE and
                admission["sourceTree"] == SOURCE_TREE and admission["rows"] == before and
                admission["canonical"] == {p: pin(b) for p, b in canonical.items()},
                "original source admission changed across SDK setup")
        result["beforeSetupAdmission"] = pin(admission_body)
        result["sourceBefore"] = before
        result["canonical"] = {path: pin(body) for path, body in canonical.items()}
        cpp = work / "job_terminal_contract.cpp"
        write(cpp, canonical[PREFIX + "job_terminal_contract.cpp"])
        compiler = shutil.which("cl.exe")
        require(compiler is not None, "original target MSVC setup did not expose cl.exe")
        result["compiler"] = {"path": compiler, **pin(Path(compiler).read_bytes())}
        program = work / "job_terminal_contract.exe"
        result["compile"] = command(
            [compiler, "/nologo", "/std:c++17", "/W4", "/WX", "/EHsc", "/O2", "/utf-8",
             str(cpp), "/Fe:" + str(program), "/Fo:" + str(work / "probe.obj"),  # codespell:ignore fo
             "/link", "/INCREMENTAL:NO"],
            work, evidence, "compile", 180,
        )
        require(result["compile"]["exitCode"] == 0 and not result["compile"]["timedOut"],
                "actual Microsoft SDK compilation failed")
        require(pe_machine(program) == expected_machine, "compiled PE architecture differs")
        result["binaryBefore"] = pin(program.read_bytes())
        write(evidence / "native-binary.exe", program.read_bytes())
        write(evidence / "compiled-source.cpp", cpp.read_bytes())
        result["nativeExecuted"] = True
        result["native"] = command([str(program)], work, evidence, "native", 120)
        require(result["native"]["exitCode"] == 0 and not result["native"]["timedOut"],
                "native job contract diagnostic did not complete successfully")
        events = [json.loads(line) for line in (evidence / "native.stdout").read_text().splitlines()]
        require(events and events[0]["schema"] == "ci22661-job-terminal-contract-v1" and
                events[0]["production_admission"] is False, "native producer binding absent")
        for case, stage in CASES.items():
            finished = [event for event in events if event.get("case") == case and event.get("stage") == stage]
            require(len(finished) == 1, "missing or duplicate native case result: " + case)
            cleanup = [event for event in events if event.get("case") == case and
                       event.get("stage") == "test_cleanup"]
            require(len(cleanup) == 1 and cleanup[0]["all_tracked_native_terminal"] is True and
                    cleanup[0]["does_not_change_operation_result"] is True,
                    "owned diagnostic process cleanup is unresolved: " + case)
        require(events[-1] == {"complete": True, "cases": 4, "production_admission": False},
                "native completion record differs")
        result["events"] = events
        result["binaryAfter"] = pin(program.read_bytes())
        require(result["binaryAfter"] == result["binaryBefore"], "running binary changed")
        require(cpp.read_bytes() == canonical[PREFIX + "job_terminal_contract.cpp"],
                "compiled source changed")
        result["success"] = True
    except Exception as error:
        result["error"] = type(error).__name__ + ": " + str(error)
    finally:
        if before is not None:
            try:
                result["sourceAfter"] = guard(head, canonical)
                require(result["sourceAfter"] == before, "source raw bytes changed during diagnostic")
            except Exception as error:
                result["success"] = False
                result["sourceGuardError"] = type(error).__name__ + ": " + str(error)
        body = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
        write(evidence / "RESULT.json", body)
        print(json.dumps({"result": str(evidence / "RESULT.json"), "pin": pin(body),
                          "success": result["success"], "nativeExecuted": result["nativeExecuted"],
                          "error": result.get("error"), "productionAdmission": False}))
    return 0 if result["success"] else 1


if __name__ == "__main__":
    require(sys.argv[1:] in ([], ["--verify-source"]), "unexpected collector arguments")
    raise SystemExit(verify_before_setup() if sys.argv[1:] else main())
