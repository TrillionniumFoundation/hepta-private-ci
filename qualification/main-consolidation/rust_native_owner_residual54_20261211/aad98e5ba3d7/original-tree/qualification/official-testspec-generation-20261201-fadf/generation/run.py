"""Install the fixed real dependencies and invoke the original generator once."""
import ast
import ensurepip
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import sysconfig
import tarfile
import time
import traceback
import urllib.error
import urllib.request
import zipfile

from frozen_inputs import CONFIG, PINS

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
BASE = "ac59a0e467bd3c66084eed2ef7cbb753068074da"
WORK = Path(sys.argv[1]).resolve()
WORK.mkdir(parents=True, exist_ok=False)
OUT = WORK / "evidence"
OUT.mkdir()
(WORK / "wheels").mkdir()
(WORK / "tmp").mkdir()
started = time.monotonic_ns()
started_cpu = time.process_time_ns()
deadline = time.monotonic() + CONFIG["budget"]["wall_seconds"]
commands = []
downloads = []
wheel_states = {name: "NOT_REQUESTED" for name in PINS["packages"]}
charged = 0
child_environment = {key: os.environ[key] for key in ["PATH", "LANG", "LC_ALL"] if key in os.environ}
child_environment.update(PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1", TMPDIR=str(WORK / "tmp"),
                         PIP_CONFIG_FILE=os.devnull, PIP_DISABLE_PIP_VERSION_CHECK="1")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(name, raw):
    target = OUT / name
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as handle:
        handle.write(raw)


def save_json(name, value):
    save(name, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())


def command(name, argv, cwd=WORK):
    require(time.monotonic() < deadline, "whole-run time budget")
    record = {"name": name, "argv": [str(item) for item in argv], "cwd": str(cwd),
              "started_unix_ns": time.time_ns(), "state": "COMMAND_INTENT"}
    save_json("commands/" + name + ".intent.json", record)
    began = time.monotonic_ns()
    process = None
    try:
        with (OUT / "commands" / (name + ".log")).open("xb") as log:
            process = subprocess.Popen(argv, cwd=cwd, stdout=log, stderr=subprocess.STDOUT,
                                       env=child_environment, start_new_session=True)
            while True:
                pid, wait_status, usage = os.wait4(process.pid, os.WNOHANG)
                if pid:
                    break
                if time.monotonic() >= deadline:
                    os.killpg(process.pid, signal.SIGKILL)
                    pid, wait_status, usage = os.wait4(process.pid, 0)
                    record["timed_out"] = True
                    break
                time.sleep(0.05)
            process.returncode = os.waitstatus_to_exitcode(wait_status)
        record.update(state="COMPLETED", returncode=process.returncode,
                      child_user_cpu_ns=round(usage.ru_utime * 1e9),
                      child_system_cpu_ns=round(usage.ru_stime * 1e9),
                      child_maxrss_kib=usage.ru_maxrss,
                      log=identity((OUT / "commands" / (name + ".log")).read_bytes()))
        require(process.returncode == 0, "command failed: " + name)
        return (OUT / "commands" / (name + ".log")).read_bytes()
    except Exception as error:
        record.update(error_type=type(error).__name__, error=str(error))
        if process is not None and process.returncode is None:
            cleanup = {"owned_process_group": process.pid, "state": "UNKNOWN"}
            try:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                    cleanup["signal_sent"] = True
                except ProcessLookupError:
                    cleanup["signal_sent"] = False
                _, wait_status, usage = os.wait4(process.pid, 0)
                process.returncode = os.waitstatus_to_exitcode(wait_status)
                cleanup.update(state="REAPED", returncode=process.returncode,
                               child_user_cpu_ns=round(usage.ru_utime * 1e9),
                               child_system_cpu_ns=round(usage.ru_stime * 1e9),
                               child_maxrss_kib=usage.ru_maxrss)
                record.update({key: value for key, value in cleanup.items()
                               if key in {"returncode", "child_user_cpu_ns", "child_system_cpu_ns", "child_maxrss_kib"}})
            except Exception as cleanup_error:
                cleanup.update(error_type=type(cleanup_error).__name__, error=str(cleanup_error))
            record["exception_cleanup"] = cleanup
        raise
    finally:
        record["wall_ns"] = time.monotonic_ns() - began
        commands.append(record)
        save_json("commands/" + name + ".result.json", record)


def snapshot(label):
    head = command(label + "-head", ["git", "rev-parse", "HEAD"], REPO).decode().strip()
    tree = command(label + "-tree", ["git", "rev-parse", "HEAD^{tree}"], REPO).decode().strip()
    status = command(label + "-status", ["git", "status", "--porcelain"], REPO).decode()
    names = command(label + "-files", ["git", "ls-files", "-z",
        "qualification/official-testspec-generation-20261201-fadf",
        ".github/workflows/hepta-official-testspec-generation.yml",
        "scripts/format.py", "scripts/just-shell.py", "scripts/check_blob_size.py",
        ".github/blob-size-allowlist.txt", "justfile"], REPO).decode().split("\0")
    files = {name: identity((REPO / name).read_bytes()) for name in names if name}
    if label == "SOURCE_BEFORE":
        for name in files:
            save("SOURCE/" + name, (REPO / name).read_bytes())
    result = {"head": head, "tree": tree, "status": status, "selected_files": files}
    save_json(label + ".json", result)
    require(status == "", "source worktree is dirty")
    return result


def network_deadline(signum, frame):
    raise TimeoutError("whole-run network deadline")


signal.signal(signal.SIGALRM, network_deadline)


def wheel_download(name, pin):
    global charged
    maximum = pin["bytes"] + 1
    record = {"name": name, "url": pin["url"], "attempt": 1, "network_started": False,
              "started_unix_ns": time.time_ns(), "reserved_body_bytes": maximum}
    downloads.append(record)
    began = time.monotonic_ns()
    try:
        require(time.monotonic() < deadline, "whole-run time budget")
        require(charged + maximum <= CONFIG["budget"]["wheel_response_bytes"], "global wheel byte budget")
        record.update(expected_bytes=pin["bytes"], expected_sha256=pin["sha256"], retries=0,
                      budget_charged_before=charged, reserved_total_after=charged + maximum)
        save_json("downloads/" + name + ".intent.json", record)
        charged += maximum
        record["network_started"] = True
        wheel_states[name] = "REQUEST_STARTED"
        signal.setitimer(signal.ITIMER_REAL, max(0.001, deadline - time.monotonic()))
        with urllib.request.urlopen(pin["url"], timeout=min(30, max(1, deadline-time.monotonic()))) as response:
            raw = response.read(maximum)
            record.update(status=response.status, final_url=response.url, **identity(raw))
        charged -= maximum - len(raw)
        with (WORK / "wheels" / pin["filename"]).open("xb") as handle:
            handle.write(raw)
        require(record["status"] == 200 and identity(raw) == {key: pin[key] for key in ["bytes", "sha256"]},
                "fixed original wheel bytes: " + name)
        wheel_states[name] = "VERIFIED_BYTES"
    except Exception as error:
        wheel_states[name] = "FAILED"
        record.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        record.update(wall_ns=time.monotonic_ns() - began, global_budget_charged_after=charged)
        save_json("downloads/" + name + ".json", record)


def retain_runtime(path, destination):
    raw = path.read_bytes()
    save(destination, raw)
    return {"path": str(path), **identity(raw), "retained_as": destination}


def module_custody():
    modules = json.loads((WORK / "generation/LOADED_MODULES.json").read_bytes())
    payloads = json.loads((WORK / "dependency-verification/INSTALLED_PAYLOADS.json").read_bytes())
    report = {}
    for name, item in modules.items():
        path = Path(item["path"])
        raw = path.read_bytes()
        require(identity(raw) == {key: item[key] for key in ["bytes", "sha256"]}, "loaded module changed")
        if str(path) in payloads:
            require(identity(raw) == {key: payloads[str(path)][key] for key in ["bytes", "sha256"]},
                    "loaded installed module not bound to its wheel")
            retained = "original fixed wheel payload"
        elif path.is_relative_to(WORK / "official-source"):
            relative = str(path.relative_to(WORK / "official-source"))
            pin = PINS["official"]["files"][relative]
            require(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == pin["git_blob"],
                    "loaded official source differs")
            retained = "original official source archive"
        elif path.is_relative_to(HERE):
            require(identity(raw) == before["selected_files"][str(path.relative_to(REPO))], "loaded owning source differs")
            retained = "qualified source snapshot"
        else:
            retained = "runtime-modules/" + item["sha256"] + ".bytes"
            if not (OUT / retained).exists():
                save(retained, raw)
        report[name] = {**item, "retained_as": retained}
    save_json("LOADED_MODULE_CUSTODY.json", report)


status = "FAILED"
try:
    require(sys.version_info[:3] == (3, 12, 8), "fixed Python interpreter")
    require(shutil.disk_usage(WORK).free >= 3 * 1024**3, "qualification free disk")
    before = snapshot("SOURCE_BEFORE")
    require(before["head"] == os.environ["SOURCE_SHA"], "exact qualifier source")
    command("source-ancestor", ["git", "merge-base", "--is-ancestor", BASE, "HEAD"], REPO)
    changed = command("source-change-scope", ["git", "diff", "--name-only", BASE, "HEAD"], REPO).decode().splitlines()
    expected_changes = {"qualification/official-testspec-generation-20261201-fadf/generation/" + name
                        for name in ["frozen_inputs.py", "locked_http.py", "generate_official.py",
                                     "verify_dependencies.py", "wheel_payload.py", "wheel_payload_controls.py",
                                     "GENERATION_PROTOCOL.json", "run.py"]}
    expected_changes.add(".github/workflows/hepta-official-testspec-generation.yml")
    require(set(changed) == expected_changes, "unexpected source or formatter ownership scope")
    for path, expected in {"scripts/format.py": "4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb",
                           "justfile": "a215a76cf407ace9715bca39c20497014e7dd4dc",
                           "scripts/just-shell.py": "bb2db6ebc4312a301ee39d2793fde16289d046d8"}.items():
        raw = (REPO / path).read_bytes()
        require(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == expected,
                "original repository formatter source")
    save_json("FORMAT_SCOPE.json", {"changed_paths": changed, "repository_formatter_groups_expected": [],
              "prettier_source": "Original pinned preparation response prettier.tgz, checked before execution",
              "extra_uv_ruff_pnpm_npm_calls_expected": 0,
              "python_qualification_style_formatter_claimed": False})
    for path in HERE.glob("*.py"):
        ast.parse(path.read_bytes())
    archive_raw = (HERE.parent / "evidence-epoch2/ORIGINAL.zip").read_bytes()
    require(identity(archive_raw) == PINS["prepared_artifact"], "original preparation archive")
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
        manifest = json.loads(archive.read("MANIFEST.json"))
        require(set(archive.namelist()) == set(manifest) | {"MANIFEST.json"}, "original full manifest")
        for name, pin in manifest.items():
            require(identity(archive.read(name)) == pin, "original manifest member")
        panel = archive.read("REGENERATED_FIXED_PANEL.json")
        require(identity(panel) == PINS["fixed_panel"], "frozen actual panel")
        (WORK / "REGENERATED_FIXED_PANEL.json").write_bytes(panel)
        (WORK / "requirements.lock").write_bytes(archive.read("requirements.lock"))
        official_raw = archive.read("responses/official-source.zip")
        prettier_raw = archive.read("responses/prettier.tgz")
    with tarfile.open(fileobj=io.BytesIO(prettier_raw), mode="r:gz") as archive:
        archive.extractall(WORK / "prettier", filter="data")
    command("prettier-check", ["node", str(WORK / "prettier/package/bin/prettier.cjs"), "--check",
        str(HERE / "GENERATION_PROTOCOL.json"), str(REPO / ".github/workflows/hepta-official-testspec-generation.yml")])
    controls = json.loads(command("wheel-payload-controls", [sys.executable, "-B",
        str(HERE / "wheel_payload_controls.py")]))
    require(controls["status"] == "WHEEL_PAYLOAD_CONTROLS_PASS" and controls["controls_passed"] == 12
            and controls["fixture_script_executions"] == 0, "fixed installed-script control denominator")
    with zipfile.ZipFile(io.BytesIO(official_raw)) as archive:
        prefix = "SWE-Bench-Fork-" + PINS["official"]["commit"] + "/"
        for name, pin in PINS["official"]["files"].items():
            raw = archive.read(prefix + name)
            require(len(raw) == pin["bytes"] and
                    hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == pin["git_blob"],
                    "actual original official source")
            target = WORK / "official-source" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as handle:
                handle.write(raw)
    save_json("RUNTIME.json", {"python": sys.version, "executable": retain_runtime(
        Path(sys.executable).resolve(), "runtime/python.bytes"),
        "libpython": retain_runtime(Path(sysconfig.get_config_var("LIBDIR")) /
            sysconfig.get_config_var("LDLIBRARY"), "runtime/libpython.bytes"),
        "child_environment": child_environment})
    for name, pin in sorted(PINS["packages"].items()):
        wheel_download(name, pin)
    pip_pin = PINS["packages"]["pip"]
    bundled = Path(ensurepip.__file__).parent / "_bundled" / pip_pin["filename"]
    require(identity(bundled.read_bytes()) == {key: pip_pin[key] for key in ["bytes", "sha256"]},
            "actual Python ensurepip bootstrap wheel must equal the fixed pip wheel")
    save_json("BOOTSTRAP_PIP.json", {"path": str(bundled), **identity(bundled.read_bytes()),
                                   "ensurepip_module": identity(Path(ensurepip.__file__).read_bytes())})
    command("create-venv", [sys.executable, "-B", "-m", "venv", str(WORK / "venv")])
    python = str(WORK / "venv/bin/python")
    command("install-fixed-wheels", [python, "-B", "-m", "pip", "--isolated", "install",
        "--no-index", "--no-cache-dir", "--no-compile", "--only-binary=:all:", "--require-hashes",
        "--force-reinstall", "--find-links", str(WORK / "wheels"), "-r", str(WORK / "requirements.lock")])
    command("verify-installed-payloads", [python, "-B", str(HERE / "verify_dependencies.py"), str(WORK)])
    command("pip-check", [python, "-B", "-m", "pip", "--isolated", "check"])
    command("official-generator", [python, "-B", str(HERE / "generate_official.py"), str(WORK)])
    generated = json.loads((WORK / "generation/RESULT.json").read_bytes())
    require(generated["status"] == "OFFICIAL_GENERATION_VERIFIED_NO_TASK_EXECUTION"
            and generated["official_function_calls_started"] == 11, "all frozen real function calls")
    module_custody()
    format_output = command("final-format", ["just", "fmt", "--base", BASE], REPO / "codex-rs")
    require(format_output.decode().strip() ==
            "No changed files need formatting. Use --all for a full repository check.",
            "unexpected additional repository formatter scope")
    command("blob-policy", ["python", "scripts/check_blob_size.py", "--base", BASE, "--head", "HEAD",
                            "--allowlist", ".github/blob-size-allowlist.txt"], REPO)
    require(snapshot("SOURCE_AFTER") == before, "source changed")
    require(time.monotonic() < deadline, "whole-run qualification time budget")
    status = "OFFICIAL_GENERATION_QUALIFIED_NO_TASK_EXECUTION"
except Exception:
    save("FAILURE.txt", traceback.format_exc().encode())
    print(traceback.format_exc())
finally:
    for name in ["generation", "dependency-verification"]:
        if (WORK / name).exists():
            shutil.copytree(WORK / name, OUT / name)
    save_json("RESULT.json", {"status": status, "commands": commands, "wheel_states": wheel_states,
        "wheel_downloads": downloads, "wheel_budget_charged_bytes": charged,
        "driver_wall_ns": time.monotonic_ns() - started, "driver_self_cpu_ns": time.process_time_ns() - started_cpu,
        "cost_scope": CONFIG["cost_scope"], "task_executions": 0, "model_executions": 0,
        "docker_executions": 0, "execution_permitted": False, "training_permitted": False,
        "adoption_permitted": False, "payment_permitted": False})
    manifest = {str(path.relative_to(OUT)): identity(path.read_bytes())
                for path in sorted(OUT.rglob("*")) if path.is_file()}
    save_json("MANIFEST.json", manifest)
    print(json.dumps({"status": status, "evidence_members_before_manifest": len(manifest)}))
sys.exit(0 if status == "OFFICIAL_GENERATION_QUALIFIED_NO_TASK_EXECUTION" else 1)
