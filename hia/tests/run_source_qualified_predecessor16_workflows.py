#!/usr/bin/env python3
"""Execute the exact published native15/native16 local workflow blocks."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import time

import yaml


PROFILES = {
    "native15": {
        "commit": "ae39735ac801c33c2166f043ea1471c3c445460a",
        "tree": "6d15a6c7cb648af9e85418d3aa03f1260f77548c",
        "workflow_blob": "5dcbf1a2bc1493ca61b11723b82ae2ea9653f1ce",
        "steps": 45, "runs": 41, "validation_runs": 39, "modules": 15,
    },
    "native16": {
        "commit": "b762fa3f20ed78f6567b6fca68a2ca0524733fff",
        "tree": "9c670d2fb44b428f5e8d75a6558b803bcd5a8861",
        "workflow_blob": "b95924408ad02cf13c678d73232cedc55a9f3d05",
        "steps": 47, "runs": 43, "validation_runs": 41, "modules": 16,
    },
}
COMPILER = {
    "commit": "0de5657a80f96b138525ac7ee9ce11712a83a10d",
    "tree": "c5e625c6c4b891b5680bed16bc711d91337d7491",
}
ENVIRONMENT_SHA = "b4dbeedfbece2a6388bdfad467950c1ef8b38e561ef66d65b5a2a2c59cdcae51"
PREFLIGHT_SHA = "eeab2212b5bffdf495622e91f84c187fbc7372857893b23b0e066b522c84f236"
LAUNCHER_SHA = "beae573595cbeccd3627a2de4c4958651fb89c26c9c8e6a90ce36717f2ff28c8"
RUSTC_SHA = "4a84e05991ad6f2a84c1361c29b52b38c390365bd1fc269b1936c88d482a8928"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def read_pinned(path, expected):
    data = path.read_bytes()
    if sha(data) != expected:
        raise ValueError(f"pinned input changed: {path}")
    return data


def source_identity(root, expected):
    environment = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1"}

    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], env=environment, timeout=30)

    if git("rev-parse", "HEAD", "HEAD^{tree}").decode().splitlines() != [expected["commit"], expected["tree"]]:
        raise ValueError(f"wrong published source: {root}")
    if git("status", "--porcelain=v1", "--untracked-files=all"):
        raise ValueError(f"source checkout is not clean: {root}")
    raw_commit = git("cat-file", "commit", expected["commit"])
    if hashlib.sha1(b"commit " + str(len(raw_commit)).encode() + b"\0" + raw_commit).hexdigest() != expected["commit"]:
        raise ValueError("raw published commit identity differs")
    rows = []
    for entry in git("ls-tree", "-rz", "--full-tree", "HEAD").split(b"\0"):
        if not entry:
            continue
        metadata, name = entry.split(b"\t", 1)
        mode, kind, oid = metadata.decode().split()
        path = root / os.fsdecode(name)
        if kind != "blob":
            raise ValueError(f"unmaterialized Git source entry: {path}")
        info = path.lstat()
        if mode == "120000":
            if not stat.S_ISLNK(info.st_mode):
                raise ValueError(f"Git source symlink differs: {path}")
            data = os.fsencode(os.readlink(path))
        else:
            wanted = 0o755 if mode == "100755" else 0o644
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != wanted:
                raise ValueError(f"Git source type/mode/independence differs: {path}")
            data = path.read_bytes()
        if git_blob(data) != oid:
            raise ValueError(f"physical source blob differs: {path}")
        rows.append({"path": os.fsdecode(name), "mode": mode, "git_blob": oid,
                     "bytes": len(data), "sha256": sha(data), "device": info.st_dev,
                     "inode": info.st_ino, "mtime_ns": info.st_mtime_ns, "ctime_ns": info.st_ctime_ns})
    return {"root": str(root), "commit": expected["commit"], "tree": expected["tree"],
            "raw_commit_sha256": sha(raw_commit), "files": rows}


def permitted(step, build_outcome, preceding_ok):
    expression = step.get("if")
    if expression is None:
        return preceding_ok
    if expression == "${{ always() }}":
        return True
    if expression == "${{ always() && steps.build.outcome == 'success' }}":
        return build_outcome == "success"
    raise ValueError(f"unexpected frozen workflow condition: {expression}")


def run(args):
    started = time.monotonic()
    runner_path = Path(__file__).resolve(strict=True)
    runner_bytes = runner_path.read_bytes()
    profile = PROFILES[args.profile]
    source, compiler, output = args.source.resolve(strict=True), args.compiler.resolve(strict=True), args.output.absolute()
    if os.getuid() != 1000 or os.geteuid() != os.getuid():
        raise ValueError("qualification must run as the ordinary ai395 account")
    protected = [source, compiler, Path("/home/qq/codex-hia-work")]
    if any(output.is_relative_to(root) or root.is_relative_to(output) for root in protected):
        raise ValueError("output overlaps source or original historical work")
    environment_data = read_pinned(args.environment, ENVIRONMENT_SHA)
    preflight_data = read_pinned(args.preflight, PREFLIGHT_SHA)
    launcher = read_pinned(args.launcher, LAUNCHER_SHA)
    preflight = json.loads(preflight_data)
    if preflight["passed"] is not True or preflight["host_namespace_and_tmp_unchanged"] is not True:
        raise ValueError("qualified tool/tmp environment is not admitted")
    environment = os.environ.copy()
    environment.update(json.loads(environment_data))
    for name in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "CODEX_HIA_SIMILAR_POLICY_CONFIG", "CODEX_HIA_NATIVE_LIB_DIR"):
        environment.pop(name, None)
    if environment.get("GITHUB_ACTIONS") == "true":
        raise ValueError("a local replay cannot claim GitHub Actions")
    rustc = Path(environment["RUSTC"]).resolve(strict=True)
    read_pinned(rustc, RUSTC_SHA)
    # Both original Python qualifiers resolve their actual Cargo executable via PATH.
    # Use the exact installed toolchain directly, while retaining the pinned test runners.
    environment["PATH"] = str(rustc.parent) + os.pathsep + environment["PATH"]
    for artifact in preflight["verified_artifacts"]:
        data = read_pinned(Path(artifact["path"]), artifact["sha256"])
        if len(data) != artifact["bytes"]:
            raise ValueError("preprovisioned artifact extent changed")
    workflow_path = source / ".github/workflows/codex-hia-native.yml"
    workflow_bytes = workflow_path.read_bytes()
    if git_blob(workflow_bytes) != profile["workflow_blob"]:
        raise ValueError("wrong original workflow bytes")
    workflow = yaml.safe_load(workflow_bytes)
    job = workflow["jobs"]["native-components"]
    steps = job["steps"]
    if job["timeout-minutes"] != 60 or len(steps) != profile["steps"] or sum("run" in x for x in steps) != profile["runs"]:
        raise ValueError("original workflow inventory or budget changed")
    output.mkdir()
    workspace = output / "workspace"
    workspace.mkdir()
    (workspace / "codex").symlink_to(source, target_is_directory=True)
    (workspace / "Hepta").symlink_to(compiler, target_is_directory=True)
    (output / "scripts").mkdir()
    (output / "environment").mkdir()
    before = {"codex": source_identity(source, profile), "Hepta": source_identity(compiler, COMPILER)}
    write_json(output / "SOURCE_BEFORE.json", before)
    original_namespaces = {"mount": os.readlink("/proc/self/ns/mnt"), "user": os.readlink("/proc/self/ns/user"),
                           "tmp_device": Path("/tmp").stat().st_dev, "tmp_inode": Path("/tmp").stat().st_ino}
    environment.update(RUNNER_TEMP=str(output), GITHUB_WORKSPACE=str(workspace), TMPDIR="/tmp")
    for name, value in job["env"].items():
        value = str(value).replace("${{ github.workspace }}", str(workspace))
        if "${{" in value:
            raise ValueError("unexpected frozen environment expression")
        environment[name] = value
    environment.update(RUSTC=str(rustc), RUSTUP_TOOLCHAIN="1.96.1",
                       CODEX_HIA_NATIVE_LIB_DIR=str(output / "hia-native"),
                       CARGO_TARGET_DIR=str(output / "hia-cargo-target"))
    expected_scripts = {i: step["run"].encode() for i, step in enumerate(steps) if "run" in step}
    for index, data in expected_scripts.items():
        if b"${{" in data:
            raise ValueError("unexpected expression inside original shell body")
        (output / "scripts" / f"{index:03d}.sh").write_bytes(data)
    tool_identity = []
    for argv in ([str(rustc), "--version", "--verbose"], [str(rustc.with_name("cargo")), "--version"],
                 ["just", "--version"], ["cargo", "nextest", "--version"], ["python3", "--version"], ["ld", "--version"]):
        completed = subprocess.run(argv, env=environment, capture_output=True, timeout=30, check=True)
        tool_identity.append({"argv": argv, "stdout": completed.stdout.decode(), "stderr": completed.stderr.decode()})
    if tool_identity[2]["stdout"].strip() != "just 1.51.0" or not re.match(r"^cargo-nextest 0\.9\.103(?:\s|$)", tool_identity[3]["stdout"]):
        raise ValueError("original fixed test runners changed")
    (output / "hia-toolchain.log").write_text("".join(x["stdout"] + x["stderr"] for x in tool_identity))
    write_json(output / "PLAN.json", {"profile": args.profile, "source": profile, "compiler": COMPILER,
               "workflow_sha256": sha(workflow_bytes), "budget_seconds": 3600,
               "original_shell_blocks": profile["runs"], "validation_blocks": profile["validation_runs"],
               "preprovisioned_steps_zero_based": [2, 3], "tools": tool_identity,
               "environment_sha256": ENVIRONMENT_SHA, "preflight_sha256": PREFLIGHT_SHA,
               "launcher_sha256": LAUNCHER_SHA,
               "runner": {"path": str(runner_path), "bytes": len(runner_bytes), "sha256": sha(runner_bytes)},
               "environment_mapping": {
                   "RUSTC": environment["RUSTC"], "RUSTUP_TOOLCHAIN": environment["RUSTUP_TOOLCHAIN"],
                   "CODEX_HIA_NATIVE_LIB_DIR": environment["CODEX_HIA_NATIVE_LIB_DIR"],
                   "CARGO_TARGET_DIR": environment["CARGO_TARGET_DIR"], "TMPDIR": environment["TMPDIR"],
                   "actual_cargo_directory_prepended_to_PATH": str(rustc.parent),
                   "provisioned_values_match_original_step_3_exports": True},
               "actual_ci_claimed": False})
    rows, build_outcome, preceding_ok, exhausted = [], None, True, False
    for index, step in enumerate(steps):
        row = {"index": index, "name": step["name"], "condition": step.get("if")}
        if not permitted(step, build_outcome, preceding_ok):
            row.update(kind="original-condition-skip", outcome="skipped")
        elif "uses" in step:
            row.update(kind="preprovisioned-action" if "upload-artifact" not in step["uses"] else "local-evidence-no-ci-upload", outcome="success")
        elif index in (2, 3):
            row.update(kind="preprovisioned-system-or-toolchain", outcome="success", proof_sha256=PREFLIGHT_SHA)
        else:
            remaining = 3590 - (time.monotonic() - started)
            if remaining <= 0:
                row.update(kind="budget-exhausted", outcome="failure", returncode=124)
                rows.append(row)
                exhausted = True
                break
            script = output / "scripts" / f"{index:03d}.sh"
            if script.read_bytes() != expected_scripts[index]:
                raise ValueError("original script changed before execution")
            child_env = environment.copy()
            env_path = output / "environment" / f"{index:03d}.env"
            env_path.touch(exist_ok=False)
            child_env["GITHUB_ENV"] = str(env_path)
            for name, value in step.get("env", {}).items():
                child_env[name] = str(value).replace("${{ runner.temp }}", str(output))
            cwd = workspace / step.get("working-directory", ".")
            audit_path = output / f"step-{index:03d}.namespace.json"
            payload = json.dumps({"uid": os.getuid(), "gid": os.getgid(), "groups": os.getgroups(),
                                 "mount_ns": original_namespaces["mount"], "user_ns": original_namespaces["user"],
                                 "environment": child_env, "argv": ["/bin/bash", str(script)], "audit": str(audit_path)}).encode()
            argv = ["sudo", "-n", "/usr/bin/unshare", "--mount", "--propagation", "private", "/usr/bin/python3", "-I", "-B", "-c", launcher.decode()]
            tick = time.monotonic()
            out_path, err_path = output / f"step-{index:03d}.stdout", output / f"step-{index:03d}.stderr"
            cleanup = None
            with out_path.open("xb") as out, err_path.open("xb") as err:
                process = subprocess.Popen(argv, cwd=cwd, env=child_env, stdin=subprocess.PIPE, stdout=out, stderr=err, start_new_session=True)
                try:
                    process.communicate(input=payload, timeout=remaining)
                    code = process.returncode
                except subprocess.TimeoutExpired:
                    code, exhausted = 124, True
                    cleanup = {"owned_group": process.pid, "leader_reaped": False}
                    try:
                        os.killpg(process.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                    grace = min(time.monotonic() + 2, started + 3594)
                    while time.monotonic() < grace:
                        if os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None:
                            break
                        time.sleep(0.02)
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=max(0.01, min(2, started + 3596 - time.monotonic())))
                    cleanup["leader_reaped"] = True
                    try:
                        os.killpg(process.pid, 0)
                        cleanup["group_still_present"] = True
                    except ProcessLookupError:
                        cleanup["group_still_present"] = False
            same = script.read_bytes() == expected_scripts[index]
            updates = {}
            for line in env_path.read_text().splitlines():
                name, separator, value = line.partition("=")
                if not separator or name not in ("RUSTC", "RUSTUP_TOOLCHAIN", "CODEX_HIA_NATIVE_LIB_DIR", "CARGO_TARGET_DIR"):
                    raise ValueError("unexpected environment update in frozen workflow")
                updates[name] = value
            environment.update(updates)
            row.update(kind="original-shell", returncode=code, outcome="success" if code == 0 and same else "failure",
                       elapsed_seconds=time.monotonic() - tick, original_script_sha256=sha(expected_scripts[index]),
                       script_unchanged=same, timeout_cleanup=cleanup, environment_updates=updates,
                       namespace=json.loads(audit_path.read_text()) if audit_path.exists() else None,
                       logs={"stdout": {"path": str(out_path), "bytes": out_path.stat().st_size, "sha256": sha(out_path.read_bytes())},
                             "stderr": {"path": str(err_path), "bytes": err_path.stat().st_size, "sha256": sha(err_path.read_bytes())}})
        if step.get("id") == "build":
            build_outcome = row["outcome"]
        if row["outcome"] == "failure":
            preceding_ok = False
        rows.append(row)
        write_json(output / "PROGRESS.json", {"profile": args.profile, "steps": rows})
        print(json.dumps(row), flush=True)
        if exhausted:
            break
    after = {"codex": source_identity(source, profile), "Hepta": source_identity(compiler, COMPILER)}
    write_json(output / "SOURCE_AFTER.json", after)
    scripts_same = all((output / "scripts" / f"{i:03d}.sh").read_bytes() == raw for i, raw in expected_scripts.items())
    workflow_same = workflow_path.read_bytes() == workflow_bytes
    runner_same = runner_path.read_bytes() == runner_bytes
    current_namespaces = {"mount": os.readlink("/proc/self/ns/mnt"), "user": os.readlink("/proc/self/ns/user"),
                          "tmp_device": Path("/tmp").stat().st_dev, "tmp_inode": Path("/tmp").stat().st_ino}
    read_pinned(args.environment, ENVIRONMENT_SHA)
    read_pinned(args.preflight, PREFLIGHT_SHA)
    read_pinned(args.launcher, LAUNCHER_SHA)
    read_pinned(rustc, RUSTC_SHA)
    for artifact in preflight["verified_artifacts"]:
        read_pinned(Path(artifact["path"]), artifact["sha256"])
    executed = sum(row["kind"] == "original-shell" for row in rows)
    elapsed = time.monotonic() - started
    passed = (len(rows) == len(steps) and executed == profile["validation_runs"] and all(row["outcome"] == "success" for row in rows)
              and before == after and scripts_same and workflow_same and runner_same
              and current_namespaces == original_namespaces and elapsed <= 3600)
    report = {"schema": "codex.hia.published-owner-original-workflow.v1", "profile": args.profile,
              "passed": passed, "source": profile, "compiler": COMPILER, "elapsed_seconds": elapsed,
              "original_budget_seconds": 3600, "executed_original_validation_blocks": executed,
              "source_bytes_and_identity_unchanged": before == after, "original_scripts_unchanged": scripts_same,
              "runner_unchanged": runner_same, "runner_sha256": sha(runner_bytes),
              "original_workflow_unchanged": workflow_same, "host_namespace_and_tmp_unchanged": current_namespaces == original_namespaces,
              "steps": rows, "actual_ci_claimed": False, "three_baseline_gate_qualified": False,
              "independent_package_qualified": False, "current39_consumer_qualified": False,
              "whole_codex_rewritten": False, "legacy_retirement_qualified": False}
    write_json(output / "RESULT.json", report)
    print(json.dumps({"passed": passed, "profile": args.profile, "original_blocks": executed, "elapsed_seconds": elapsed}), flush=True)
    return 0 if passed else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, required=True)
    for name in ("source", "compiler", "output", "environment", "preflight", "launcher"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        return run(args)
    except Exception as error:
        if args.output.is_dir():
            write_json(args.output / "RUNNER_EXCEPTION.json", {"passed": False, "type": type(error).__name__,
                       "message": str(error), "actual_ci_claimed": False})
        raise


if __name__ == "__main__":
    raise SystemExit(main())
