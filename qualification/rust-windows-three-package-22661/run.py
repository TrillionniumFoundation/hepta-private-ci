"""Temporary exact-source qualification of the original Windows package suites."""
import datetime
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import time
import traceback
import xml.etree.ElementTree as ET

SOURCE = "3b70b9583d1ec0684521d555806b9a6adb821816"
TREE = "1ae79f454676898567d0ed407c886ac6e23cd4dc"
FORMAT_BASE = "e203df528cbf040f00e0bbb6f01a8f4227354823"
PACKAGES = ["codex-utils-pty", "codex-windows-sandbox", "codex-hepta-infer-core"]
SELECT = [item for package in PACKAGES for item in ("-p", package)]
WRAPPER_FILES = {
    ".github/workflows/windows-three-package-qualification-22661.yml",
    "qualification/rust-windows-three-package-22661/run.py",
    "qualification/rust-windows-three-package-22661/roster.py",
}
ROSTER_SHA = "904f342ec0e29c6e4e353bee94ed24351ebfb7e6e0a40fcb5cc458da48183471"
HELPERS = ["codex-windows-sandbox-setup.exe", "codex-command-runner.exe", "codex-fs-helper.exe"]
MUST = [
    ("codex-utils-pty", "tests::driver_terminal_tests::driver_sender_drop_keeps_unknown_exit_and_drains_output"),
    ("codex-utils-pty", "tests::output_collector_waits_for_exit_after_output_closes"),
    ("codex-windows-sandbox", "unified_exec::tests::acl_setup_tests::protected_fixture_reports_acl_setup_failure_without_launching_a_process"),
    ("codex-windows-sandbox", "unified_exec::tests::elevated_capture_cancellation_terminates_descendants_without_timeout"),
]
SUPPORT = [
    ("codex-windows-sandbox", "setup_mutex_tests::setup_mutex_child"),
    ("codex-windows-sandbox", "setup_mutex_split_token_tests::setup_mutex_default_dacl_cross_identity_handoff"),
    ("codex-windows-sandbox", "setup_mutex_split_token_tests::split_token_mutex_child"),
    ("codex-hepta-infer-core", "durable_control::history_tests::bounded_single_writer_history_emits_append_update_recovery_memory_and_disk_curve"),
    ("codex-hepta-infer-core", "durable_control::native::v2_tests::post_compaction_multi_generation_curve"),
]
ABSENT = [
    "HEPTA_SETUP_MUTEX_TEST_NAME", "HEPTA_SETUP_MUTEX_SPLIT_TOKEN_CHILD",
    "CODEX_PTY_TEST_PID_FILE", "PRESERVED_FD", "PYTHONSTARTUP", "PYTHONPATH", "PYTHONHOME",
    "NEXTEST_FILTER_EXPR", "NEXTEST_RUN_IGNORED", "NEXTEST_RETRIES", "NEXTEST_TEST_THREADS",
    "NEXTEST_USER_CONFIG_FILE", "NEXTEST_CONFIG_FILE", "NEXTEST_RUN_ID",
    "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER", "CARGO_BUILD_RUSTC_WRAPPER",
]
ROOT = Path(os.environ.get("GITHUB_WORKSPACE", ".")).resolve()
Q = Path(__file__).resolve().parent
CARGO = ROOT / "codex-rs"
PHASE = sys.argv[1] if len(sys.argv) == 2 else "invalid"
EVIDENCE = Q / "evidence" / PHASE
TARGET = os.environ.get("QUALIFICATION_TARGET", "")
RESULT = {"phase": PHASE, "source": SOURCE, "tree": TREE, "packages": PACKAGES,
          "target": TARGET, "complete": False, "commands": [], "nativeAttempts": 0}

def require(condition, context):
    if not condition:
        raise AssertionError(context)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def pin(path):
    path = Path(path)
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(part)
    return {"bytes": path.stat().st_size, "sha256": digest.hexdigest()}

def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def git(*args, data=None):
    result = subprocess.run(["git", "-C", str(ROOT), *args], input=data, capture_output=True,
                            env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})
    require(result.returncode == 0, {"git": args, "stderr": result.stderr.decode(errors="replace")})
    return result.stdout

def command(label, argv, cwd=CARGO, env=None, check=True):
    require(not any(row["label"] == label for row in RESULT["commands"]), "command replay: " + label)
    out = EVIDENCE / (label + ".stdout")
    err = EVIDENCE / (label + ".stderr")
    row = {"label": label, "argv": list(map(str, argv)), "cwd": str(cwd), "startedEpoch": time.time()}
    RESULT["activeCommand"] = row
    write(EVIDENCE / "RESULT.json", RESULT)
    print(json.dumps({"stage": label, "argv": row["argv"]}), flush=True)
    with out.open("wb") as stdout, err.open("wb") as stderr:
        child = subprocess.run(row["argv"], cwd=cwd, env=env, stdout=stdout, stderr=stderr)
    row.update(exitCode=child.returncode, endedEpoch=time.time())
    row["elapsedSeconds"] = row["endedEpoch"] - row["startedEpoch"]
    row["stdout"] = {"file": out.name, **pin(out)}
    row["stderr"] = {"file": err.name, **pin(err)}
    RESULT["commands"].append(row)
    RESULT.pop("activeCommand", None)
    write(EVIDENCE / "RESULT.json", RESULT)
    print(json.dumps({"stage": label, "exitCode": row["exitCode"], "elapsedSeconds": row["elapsedSeconds"]}), flush=True)
    if check:
        require(row["exitCode"] == 0, {"failedCommand": row})
    return row

def source_guard(label):
    require(git("rev-parse", "HEAD").decode().strip() == SOURCE, "wrong source HEAD")
    require(git("rev-parse", "HEAD^{tree}").decode().strip() == TREE, "wrong source tree")
    tree = {}
    for raw in git("ls-tree", "-r", "-z", "HEAD").split(b"\0"):
        if not raw:
            continue
        fields, path = raw.split(b"\t", 1)
        mode, kind, oid = fields.decode().split()
        require(kind == "blob", (path, kind))
        tree[path.decode("utf-8")] = (mode, oid)
    index = {}
    for raw in git("ls-files", "--stage", "-z").split(b"\0"):
        if raw:
            fields, path = raw.split(b"\t", 1)
            mode, oid, stage = fields.decode().split()
            require(stage == "0", "unmerged index")
            index[path.decode("utf-8")] = (mode, oid)
    require(index == tree, "index does not equal complete HEAD tuples")
    require(all(row[:1] == b"H" for row in git("ls-files", "-v", "-z").split(b"\0") if row),
            "hidden, assume-unchanged, or sparse index entry")
    paths = sorted(tree)
    stdin = "".join(json.dumps(path, ensure_ascii=False) + "\n" for path in paths).encode()
    # Git applies the checkout's own attributes and CRLF conversion.
    actual = git("hash-object", "--stdin-paths", data=stdin).decode().splitlines()
    require(len(actual) == len(paths), "incomplete actual file hash stream")
    rows = []
    for path, oid in zip(paths, actual):
        mode, expected = tree[path]
        file = ROOT / path
        require(file.is_file() or file.is_symlink(), ("missing tracked source", path))
        raw = os.fsencode(os.readlink(file)) if file.is_symlink() else file.read_bytes()
        raw_oid = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()
        # A committed mixed-EOL blob may itself differ from Git's clean-filter output.
        # Accept only an exact HEAD object match, either raw or through Git's own filters.
        require(raw_oid == expected or oid == expected,
                ("actual file differs from HEAD", path, expected,
                 {"rawGitBlob": raw_oid, "cleanGitBlob": oid}))
        rows.append({"path": path, "mode": mode, "gitBlob": expected,
                     "rawGitBlob": raw_oid, "cleanGitBlob": oid,
                     "bytes": len(raw), "sha256": sha(raw)})
    require(not git("status", "--porcelain=v1", "--untracked-files=all"), "source has modifications/untracked files")
    write(EVIDENCE / (label + ".json"), rows)
    return rows

def checkout():
    require(os.environ.get("QUALIFICATION_SOURCE") == SOURCE, "workflow source mismatch")
    wrapper = git("rev-parse", "HEAD").decode().strip()
    parents = git("rev-list", "--parents", "-n", "1", "HEAD").decode().split()
    require(parents == [wrapper, SOURCE], ("wrapper must have one exact source parent", parents))
    require(git("cat-file", "-t", SOURCE).strip() == b"commit", "base commit absent")
    require(git("rev-parse", SOURCE + "^{tree}").decode().strip() == TREE, "base tree absent/different")
    changes = git("diff", "--name-status", SOURCE, wrapper, "--").decode().splitlines()
    require({line[2:] for line in changes if line.startswith("A\t")} == WRAPPER_FILES
            and len(changes) == len(WRAPPER_FILES), changes)
    copied = {}
    for name in ("run.py", "roster.py"):
        source_path = "qualification/rust-windows-three-package-22661/" + name
        raw = git("show", wrapper + ":" + source_path)
        require((Q / name).read_bytes() == raw, "copied wrapper bytes changed")
        copied[name] = {"bytes": len(raw), "sha256": sha(raw)}
    require(copied["roster.py"]["sha256"] == ROSTER_SHA, "original roster collector drift")
    require(not git("status", "--porcelain=v1", "--untracked-files=all"), "dirty wrapper checkout")
    git("checkout", "--detach", SOURCE)
    binding = {"wrapper": wrapper, "source": SOURCE, "tree": TREE, "copied": copied,
               "runId": os.environ["GITHUB_RUN_ID"], "runAttempt": os.environ["GITHUB_RUN_ATTEMPT"],
               "target": TARGET, "wrapperPaths": sorted(WRAPPER_FILES)}
    write(Q / "CHECKOUT.json", binding)
    RESULT["binding"] = binding
    RESULT["sourceFiles"] = len(source_guard("SOURCE_CHECKOUT"))

def prerequisites():
    require(os.name == "nt", "qualification must execute on Windows")
    require(TARGET in {"x86_64-pc-windows-msvc", "aarch64-pc-windows-msvc"}, TARGET)
    binding = read(Q / "CHECKOUT.json")
    require(binding["source"] == SOURCE and binding["tree"] == TREE and binding["target"] == TARGET, binding)
    for name in ("run.py", "roster.py"):
        require(pin(Q / name) == binding["copied"][name], "wrapper executable changed")
    require(pin(Q / "roster.py")["sha256"] == ROSTER_SHA, "roster code changed")
    for key in ABSENT:
        require(key not in os.environ, ("unexpected parent environment", key))
    versions = [("rustc", ["rustc", "-vV"]), ("cargo", ["cargo", "--version"]),
                ("nextest", ["cargo", "nextest", "--version"]), ("just", ["just", "--version"])]
    for label, argv in versions:
        row = command("version-" + label, argv)
        text = (EVIDENCE / row["stdout"]["file"]).read_text(encoding="utf-8")
        if label == "rustc":
            require("release: 1.96.0" in text and "host: " + TARGET in text, text)
        elif label == "cargo":
            require(text.startswith("cargo 1.96.0 "), text)
        elif label == "nextest":
            require("cargo-nextest 0.9.111" in text, text)
        else:
            require(text.strip() == "just 1.51.0", text)
    # The original PTY tests otherwise return early if Python cannot be found.
    python = next((name for name in ("python3", "python") if shutil.which(name)
                   and subprocess.run([name, "--version"], capture_output=True).returncode == 0), None)
    require(python is not None, "original Python prerequisite is unavailable")
    command("python-fixture-prerequisite", [python, "-I", "-S", "-c", "import os,sys,time,subprocess,threading; print(sys.version)"])
    for key in ("SystemRoot", "WINDIR", "ProgramFiles", "TEMP", "TMP"):
        require(os.environ.get(key) and Path(os.environ[key]).is_dir(), "missing Windows loader/temp prerequisite: " + key)
    pwsh = Path(os.environ["ProgramFiles"]) / "PowerShell" / "7" / "pwsh.exe"
    require(pwsh.is_file(), "original PowerShell 7 tests must not early-return")
    command("powershell-fixture-prerequisite", [str(pwsh), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", "$PSVersionTable.PSVersion.ToString()"])
    command("cmd-fixture-prerequisite", [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/c", "ver"])
    RESULT["host"] = {"target": TARGET, "python": python, "powershell": str(pwsh),
                      "absentParentKeys": ABSENT, "platform": sys.platform,
                      "diskFree": {str(path): shutil.disk_usage(path).free for path in (ROOT, Q, Path(os.environ["TEMP"]))}}
    RESULT["binding"] = binding
    return binding

def pe_machine(path):
    with Path(path).open("rb") as stream:
        require(stream.read(2) == b"MZ", ("not a Windows executable", str(path)))
        stream.seek(0x3C)
        offset = struct.unpack("<I", stream.read(4))[0]
        stream.seek(offset)
        require(stream.read(4) == b"PE\0\0", "missing PE signature")
        machine = struct.unpack("<H", stream.read(2))[0]
    require(machine == (0x8664 if TARGET.startswith("x86_64") else 0xAA64), (str(path), machine, TARGET))
    return machine

def load_roster():
    spec = importlib.util.spec_from_file_location("original_roster", Q / "roster.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def policy():
    return {"declarationNotRoster": True, "packages": PACKAGES,
            "wholePackages": PACKAGES, "wholeDefaultPackages": PACKAGES,
            "requiredCases": [{"package": package, "name": name, "kind": "lib", "ignored": False}
                              for package, name in MUST],
            "supportCases": [{"package": package, "name": name, "kind": "lib", "ignored": True}
                             for package, name in SUPPORT]}

def build():
    prerequisites()
    before = source_guard("SOURCE_BEFORE")
    RESULT["sourceBefore"] = pin(EVIDENCE / "SOURCE_BEFORE.json")
    require(git("cat-file", "-t", FORMAT_BASE).strip() == b"commit", "exact format base absent")
    git("cat-file", "-e", FORMAT_BASE + "^{tree}")
    command("original-format", ["just", "fmt", "--base", FORMAT_BASE, "--check"], ROOT)
    command("original-normal", ["just", "fix", *SELECT, "--locked", "--target", TARGET], ROOT)
    require(source_guard("SOURCE_AFTER_NORMAL") == before, "normal gate changed source; review before continuing")
    command("original-strict", ["just", "clippy", *SELECT, "--locked", "--target", TARGET, "--", "-D", "warnings"], ROOT)
    build_dir = Q / "build"
    build_dir.mkdir(exist_ok=False)
    metadata = command("cargo-metadata", ["cargo", "metadata", "--locked", "--format-version", "1"])
    shutil.copyfile(EVIDENCE / metadata["stdout"]["file"], build_dir / "cargo-metadata.json")
    command("complete-default-archive", ["cargo", "nextest", "archive", "--locked", "--target", TARGET,
            "--cargo-profile", "ci-test", *SELECT, "--timings", "--zstd-level", "0",
            "--archive-file", str(build_dir / "tests.tar.zst")])
    binaries = command("complete-default-binaries", ["cargo", "nextest", "list", "--locked", "--target", TARGET,
                       "--cargo-profile", "ci-test", *SELECT, "--list-type", "binaries-only", "--message-format", "json"])
    shutil.copyfile(EVIDENCE / binaries["stdout"]["file"], build_dir / "binaries-metadata.json")
    declared = read(build_dir / "binaries-metadata.json")
    binary_pins = {}
    for bid, row in declared["rust-binaries"].items():
        path = Path(row["binary-path"])
        binary_pins[bid] = {"binary": row, "file": pin(path), "peMachine": pe_machine(path)}
    require(binary_pins, "archive has no test binaries")
    write(build_dir / "BINARY_PINS.json", binary_pins)
    command("original-runtime-helpers", ["cargo", "build", "--locked", "--target", TARGET, "--profile", "ci-test",
            "-p", "codex-windows-sandbox", "-p", "codex-exec-server", "--bin", "codex-windows-sandbox-setup",
            "--bin", "codex-command-runner", "--bin", "codex-fs-helper"])
    helper_dir = build_dir / "helpers"
    helper_dir.mkdir()
    helper_pins = {}
    for name in HELPERS:
        source = Path(os.environ["CARGO_TARGET_DIR"]) / TARGET / "ci-test" / name
        pe_machine(source)
        shutil.copyfile(source, helper_dir / name)
        require(pin(source) == pin(helper_dir / name), "helper copy changed bytes")
        helper_pins[name] = pin(source)
    write(build_dir / "HELPER_PINS.json", helper_pins)
    for item in binary_pins.values():
        require(pin(item["binary"]["binary-path"]) == item["file"], "post-archive binary changed")
    require(source_guard("SOURCE_AFTER") == before, "build changed source")
    RESULT.update(sourceFiles=len(before), sourceUnchanged=True,
                  sourceAfter=pin(EVIDENCE / "SOURCE_AFTER.json"), binaryCount=len(binary_pins),
                  originalRuntimeHelpers=helper_pins, archive=pin(build_dir / "tests.tar.zst"),
                  strictActualArgv=next(row["argv"] for row in RESULT["commands"] if row["label"] == "original-strict"))

def validate_payload(binding):
    build_dir = Q / "build"
    manifest = read(build_dir / "MANIFEST.json")
    require(manifest["binding"] == binding, "build/native workflow, run, source, target or collector mismatch")
    declared_paths = set(manifest["files"])
    actual_paths = {path.relative_to(build_dir).as_posix() for path in build_dir.rglob("*") if path.is_file()}
    require(actual_paths == declared_paths | {"MANIFEST.json"}, "incomplete or unexpected build payload")
    for name, expected in manifest["files"].items():
        require(not Path(name).is_absolute() and ".." not in Path(name).parts, "unsafe artifact path")
        require(pin(build_dir / name) == expected, ("build payload bytes changed", name))
    build_result = read(build_dir / "BUILD_RESULT.json")
    require(build_result["complete"] is True and build_result["sourceUnchanged"] is True, "build qualification incomplete")
    require(build_result["binding"] == binding and build_result["target"] == TARGET, "wrong build result identity")
    require(all(row["exitCode"] == 0 for row in build_result["commands"]), "build command failed")
    strict = [row for row in build_result["commands"] if row["label"] == "original-strict"]
    require(len(strict) == 1 and strict[0]["argv"] == ["just", "clippy", *SELECT, "--locked", "--target", TARGET, "--", "-D", "warnings"], "strict compiler evidence missing")
    RESULT["boundBuildManifest"] = pin(build_dir / "MANIFEST.json")
    RESULT["boundBuildResult"] = pin(build_dir / "BUILD_RESULT.json")
    return build_dir

def junit_result(path, row, binding):
    require(path.is_file(), "fresh JUnit absent")
    require(row["startedEpoch"] <= path.stat().st_mtime <= row["endedEpoch"] + 2, "stale JUnit")
    root = ET.parse(path).getroot()
    require(root.tag == "testsuites", "JUnit root")
    log = (EVIDENCE / row["stderr"]["file"]).read_text(encoding="utf-8", errors="replace")
    log = re.sub(r"\x1b\[[0-9;]*m", "", log)
    uuids = re.findall(r"Nextest run ID ([0-9a-f-]+) with nextest profile: local", log)
    require(len(uuids) == 1 and root.attrib["uuid"] == uuids[0], "run UUID mismatch")
    stamp = datetime.datetime.fromisoformat(root.attrib["timestamp"].replace("Z", "+00:00"))
    require(stamp.tzinfo is not None, "JUnit timestamp has no timezone")
    duration = float(root.attrib["time"])
    require(math.isfinite(duration) and duration >= 0, "invalid JUnit duration")
    require(row["startedEpoch"] - 1 <= stamp.timestamp() <= row["endedEpoch"] + 1 and
            stamp.timestamp() + duration <= row["endedEpoch"] + 2, "JUnit does not belong to this attempt")
    active = {(item["binary_id"], item["name"]) for item in binding["selected"]}
    ignored = {(item["binary_id"], item["name"]) for item in binding["fullIdentities"] if item["ignored"]}
    cases = []
    for suite in root.findall("testsuite"):
        for case in suite.findall("testcase"):
            cases.append({"binary_id": suite.attrib["name"], "name": case.attrib["name"],
                          "attributes": dict(case.attrib), "children": [item.tag for item in case]})
    write(EVIDENCE / "ACTUAL_CASES.json", cases)
    RESULT["runUUID"] = root.attrib["uuid"]
    RESULT["junitAttributes"] = dict(root.attrib)
    RESULT["nativeOutcomeCounts"] = {
        "records": len(cases), "activeExpected": len(active), "declaredIgnored": len(ignored),
        "failures": sum(bool(set(case["children"]) & {"failure", "error"}) for case in cases),
        "skipped": sum("skipped" in case["children"] for case in cases),
    }
    keys = [(case["binary_id"], case["name"]) for case in cases]
    require(len(keys) == len(set(keys)), "duplicate JUnit identities")
    require(active <= set(keys) <= active | ignored, "missing active or undeclared JUnit identity")
    require(int(root.attrib["tests"]) == len(cases), "JUnit count mismatch")
    require(int(root.attrib["failures"]) == int(root.attrib["errors"]) == 0, "actual test failure")
    for case in cases:
        key = (case["binary_id"], case["name"])
        require(case["attributes"].get("classname") == case["binary_id"], "JUnit classname mismatch")
        allowed = {"system-out", "system-err", "properties"}
        if key in ignored:
            require("skipped" in case["children"] and set(case["children"]) <= allowed | {"skipped"}, "ignored case executed")
        else:
            require(set(case["children"]) <= allowed, ("active skipped/retried/failed", key, case["children"]))
        seconds = float(case["attributes"]["time"])
        require(math.isfinite(seconds) and seconds >= 0, "invalid case duration")
    require(row["exitCode"] == 0, "original native process failed")
    RESULT["nativeOutcomeCounts"].update(activePassed=len(active), activeSkipped=0, retries=0)

def native():
    binding = prerequisites()
    build_dir = validate_payload(binding)
    before = source_guard("SOURCE_BEFORE")
    RESULT["sourceBefore"] = pin(EVIDENCE / "SOURCE_BEFORE.json")
    extract = Path(os.environ["CI_BUILD_ROOT"] + "/") / ("three-package-" + os.environ["GITHUB_RUN_ID"] + "-" + os.environ["GITHUB_RUN_ATTEMPT"])
    require(extract.is_absolute(), {"nonAbsoluteArchiveRoot": str(extract)})
    extract.mkdir(exist_ok=False)
    runtime_target = extract / "target"
    archive_reuse = ["--archive-file", str(build_dir / "tests.tar.zst"), "--extract-to", str(extract),
                     "--extract-overwrite", "--workspace-remap", str(CARGO)]
    command("extract-default-archive", ["cargo", "nextest", "list", "--profile", "local",
            "--list-type", "binaries-only", "--message-format", "json", *archive_reuse])
    helpers = runtime_target / TARGET / "ci-test"
    (helpers / "deps").mkdir(parents=True, exist_ok=True)
    helper_pins = read(build_dir / "HELPER_PINS.json")
    helper_copies = []
    for name in HELPERS:
        for destination in (helpers / name, helpers / "deps" / name):
            shutil.copyfile(build_dir / "helpers" / name, destination)
            require(pin(destination) == helper_pins[name], "runtime helper does not match original build")
            pe_machine(destination)
            helper_copies.append(destination)
    env = dict(os.environ)
    env["CARGO_BIN_EXE_codex_windows_sandbox_setup"] = str(helpers / "codex-windows-sandbox-setup.exe")
    env["CARGO_BIN_EXE_codex_command_runner"] = str(helpers / "codex-command-runner.exe")
    reuse = ["--cargo-metadata", str(build_dir / "cargo-metadata.json"),
             "--binaries-metadata", str(build_dir / "binaries-metadata.json"),
             "--target-dir-remap", str(runtime_target), "--workspace-remap", str(CARGO)]
    list_argv = ["cargo", "nextest", "list", "--profile", "local", "--message-format", "json", *reuse]
    full_command = command("full-default-inventory", list_argv, env=env)
    full = read(EVIDENCE / full_command["stdout"]["file"])
    roster = load_roster()
    declared = read(build_dir / "binaries-metadata.json")
    cargo = read(build_dir / "cargo-metadata.json")
    scope = roster.bind(policy(), cargo, declared, full, str(runtime_target))
    write(EVIDENCE / "FULL_INVENTORY.json", full)
    write(EVIDENCE / "ROSTER_BINDING.json", scope)
    RESULT["roster"] = {"active": scope["selectedActiveCount"], "ignored": scope["fullIgnoredCount"],
                        "binaries": len(scope["actualSuites"]), "policy": policy()}
    original_pins = read(build_dir / "BINARY_PINS.json")
    require(set(original_pins) == set(full["rust-suites"]), "archive binary set differs from build")
    actual_pins = {}
    for bid, suite in full["rust-suites"].items():
        path = Path(suite["binary-path"])
        require(path.is_relative_to(runtime_target), "test executable escapes owned archive root")
        require(pin(path) == original_pins[bid]["file"], ("archived binary differs from build", bid))
        pe_machine(path)
        actual_pins[str(path)] = pin(path)
    for path in helper_copies:
        require(pin(path) == helper_pins[path.name], "archive extraction changed helper bytes")
        actual_pins[str(path)] = pin(path)
    write(EVIDENCE / "ARTIFACTS_BEFORE.json", actual_pins)
    pre_command = command("independent-selected-prelist", list_argv, env=env)
    pre = read(EVIDENCE / pre_command["stdout"]["file"])
    RESULT["selectedPrelist"] = roster.verify_selected(full, pre, scope)
    write(EVIDENCE / "SELECTED_PRELIST.json", pre)
    require(source_guard("SOURCE_PRE_NATIVE") == before, "listing changed source")
    junit = CARGO / "target" / "nextest" / "local" / "junit.xml"
    if junit.exists():
        shutil.copyfile(junit, EVIDENCE / "PREVIOUS_JUNIT.xml")
    native_errors = []
    try:
        RESULT["nativeAttempts"] = 1
        test = command("original-whole-default-native", ["just", "test", "--test-threads", "2", "--retries", "0",
                       "--no-tests", "fail", "--success-output=immediate-final", "--failure-output=immediate-final",
                       *reuse], ROOT, env=env, check=False)
        RESULT["nativeCommand"] = test
        if junit.is_file():
            shutil.copyfile(junit, EVIDENCE / "OBSERVED_JUNIT.xml")
            RESULT["junit"] = pin(EVIDENCE / "OBSERVED_JUNIT.xml")
        junit_result(junit, test, scope)
    except BaseException:
        native_errors.append(traceback.format_exc())
    finally:
        try:
            post_command = command("full-default-postlist", list_argv, env=env)
            post = read(EVIDENCE / post_command["stdout"]["file"])
            post_scope = roster.bind(policy(), cargo, declared, post, str(runtime_target))
            write(EVIDENCE / "POST_INVENTORY.json", post)
            require(post_scope["fullIdentities"] == scope["fullIdentities"] and
                    post_scope["actualSuites"] == scope["actualSuites"], "pre/post roster differs")
            RESULT["postInventoryExact"] = True
        except BaseException:
            native_errors.append(traceback.format_exc())
        try:
            after_pins = {path: pin(path) for path in actual_pins}
            write(EVIDENCE / "ARTIFACTS_AFTER.json", after_pins)
            require(after_pins == actual_pins, "binary/helper artifact changed")
            require(source_guard("SOURCE_AFTER") == before, "native changed source")
            RESULT.update(sourceFiles=len(before), sourceUnchanged=True, sourceAfter=pin(EVIDENCE / "SOURCE_AFTER.json"),
                          allBinariesAndHelpersUnchanged=True)
        except BaseException:
            native_errors.append(traceback.format_exc())
    require(not native_errors, native_errors)

def main():
    require(PHASE in {"checkout", "build", "native"}, "unknown phase")
    EVIDENCE.mkdir(parents=True, exist_ok=False)
    try:
        {"checkout": checkout, "build": build, "native": native}[PHASE]()
        RESULT["complete"] = True
    except BaseException:
        RESULT["complete"] = False
        RESULT["error"] = traceback.format_exc()
        print(RESULT["error"], file=sys.stderr, flush=True)
    finally:
        RESULT["finishedEpoch"] = time.time()
        write(EVIDENCE / "RESULT.json", RESULT)
        if PHASE == "build" and RESULT["complete"]:
            build_dir = Q / "build"
            shutil.copyfile(EVIDENCE / "RESULT.json", build_dir / "BUILD_RESULT.json")
            files = {path.relative_to(build_dir).as_posix(): pin(path)
                     for path in build_dir.rglob("*") if path.is_file()}
            write(build_dir / "MANIFEST.json", {"binding": RESULT["binding"], "files": files})
        print(json.dumps({"phase": PHASE, "complete": RESULT["complete"], "nativeAttempts": RESULT["nativeAttempts"],
                          "result": {"path": str(EVIDENCE / "RESULT.json"), **pin(EVIDENCE / "RESULT.json")}}), flush=True)
    return 0 if RESULT["complete"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
