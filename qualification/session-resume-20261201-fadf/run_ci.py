"""Qualify the original exec-server package after its bounded resume-test repair."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import time
import traceback


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def run(output):
    root = Path(__file__).resolve().parents[2]
    output = output.resolve()
    if output.is_relative_to(root):
        raise ValueError("qualification output must be outside the source checkout")
    output.mkdir(parents=True, exist_ok=False)
    records = []
    started = time.perf_counter()
    outcome = "incomplete"
    error = None

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root)

    def snapshot(name):
        files = {}
        for path in filter(None, git("ls-files", "-z").decode().split("\0")):
            full = root / path
            raw = os.fsencode(os.readlink(full)) if full.is_symlink() else full.read_bytes()
            files[path] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        save(output / (name + ".json"), files)
        (output / (name + ".status")).write_bytes(git("status", "--porcelain"))
        return files

    def command(name, argv, *, cwd=root):
        tick = time.perf_counter()
        with (output / (name + ".log")).open("xb") as stream:
            result = subprocess.run(argv, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT)
        record = dict(name=name, argv=argv, cwd=str(cwd), exit_code=result.returncode,
                      wall_seconds=time.perf_counter() - tick)
        records.append(record)
        save(output / (name + ".json"), record)
        print(json.dumps(record), flush=True)
        text = (output / (name + ".log")).read_text(errors="replace")
        print(text[-12000:], flush=True)
        if result.returncode:
            raise RuntimeError("original repository command failed: " + name)
        return text

    try:
        head = git("rev-parse", "HEAD").decode().strip()
        if head != os.environ["EXPECTED_SOURCE"] or git("status", "--porcelain"):
            raise ValueError("source must be the exact clean requested head")
        git("cat-file", "-e", "074ded102e56e8ffcf392756a1620528fc26c8d8^{commit}")
        save(output / "SOURCE.json", dict(
            commit=head, tree=git("rev-parse", "HEAD^{tree}").decode().strip(),
            platform=platform.platform(),
            original_failure=dict(run=46585717109, job=142431161188,
                                  code=-32010, source="f1348d0e70a5647668349adb8eacade114fd7c59"),
            total_resume_deadline_seconds=5, protocol_retry_code=-32010,
            qualification_retries=0,
        ))
        before = snapshot("SOURCE_BEFORE")
        retained = [
            "AGENTS.md", "justfile", "scripts/run-nextest.py", "scripts/format.py",
            "scripts/just-shell.py", "codex-rs/.cargo/config.toml",
            "codex-rs/Cargo.toml", "codex-rs/Cargo.lock", "codex-rs/rust-toolchain.toml",
            "codex-rs/.config/nextest.toml", "codex-rs/exec-server/Cargo.toml",
            "codex-rs/exec-server/tests/process.rs",
            "codex-rs/exec-server/tests/common/exec_server.rs",
            "codex-rs/exec-server/tests/file_system/shared.rs",
            "codex-rs/exec-server/src/rpc.rs", "codex-rs/exec-server/src/client_recovery.rs",
            "codex-rs/exec-server/src/server/handler.rs",
            "codex-rs/exec-server/src/server/session_registry.rs",
            "codex-rs/exec-server/BUILD.bazel",
            "codex-rs/bwrap/Cargo.toml", "codex-rs/bwrap/build.rs",
            "codex-rs/linux-sandbox/src/bundled_bwrap.rs",
            "codex-rs/linux-sandbox/src/launcher.rs",
            "codex-rs/windows-sandbox-rs/Cargo.toml",
            "codex-rs/windows-sandbox-rs/src/helper_materialization.rs",
            "codex-rs/windows-sandbox-rs/src/setup.rs",
            ".github/workflows/rust-ci-full-nextest-platform.yml",
            "qualification/session-resume-20261201-fadf/run_ci.py",
            ".github/workflows/hepta-session-resume-qualification.yml",
        ]
        for path in retained:
            target = output / "SOURCE_FILES" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((root / path).read_bytes())
        command("rust-version", ["rustc", "--version", "--verbose"])
        command("just-version", ["just", "--version"])
        command("nextest-version", ["cargo", "nextest", "--version"])
        # Cargo's scoped package tests do not stage the sibling resources that
        # the original Bazel test_data/package layout supplies to child helpers.
        if platform.system() == "Linux":
            packages = ["codex-bwrap", "codex-linux-sandbox"]
            names = ["bwrap", "codex-linux-sandbox"]
        elif platform.system() == "Windows":
            packages = ["codex-windows-sandbox", "codex-exec-server"]
            names = ["codex-windows-sandbox-setup", "codex-command-runner", "codex-fs-helper"]
        else:
            raise RuntimeError("this qualification declares only Linux and Windows")
        argv = ["cargo", "build", "--locked", "--message-format=json-render-diagnostics"]
        for package in packages:
            argv.extend(["-p", package])
        for name in names:
            argv.extend(["--bin", name])
        # Match just test's working directory so the original workspace-local
        # Cargo configuration (including Windows CRT/stack flags) is applied.
        build = command("original-runtime-helpers", argv, cwd=root / "codex-rs")
        executables = {}
        for line in build.splitlines():
            if not line.startswith("{"):
                continue
            item = json.loads(line)
            if item.get("reason") == "compiler-artifact" and item.get("executable"):
                name = item["target"]["name"]
                if name in names:
                    if name in executables:
                        raise RuntimeError("duplicate helper build artifact: " + name)
                    executables[name] = Path(item["executable"]).resolve(strict=True)
        if set(executables) != set(names):
            raise RuntimeError("Cargo did not report every required helper executable")
        helpers = []
        for name, executable in sorted(executables.items()):
            raw = executable.read_bytes()
            # Test executables live in deps; setup/runner/fs-helper must be
            # siblings in the resources directory, not merely present on PATH.
            resource = executable.parent / "deps" / "codex-resources" / executable.name
            resource.parent.mkdir(parents=True, exist_ok=True)
            with resource.open("xb") as stream:
                stream.write(raw)
            resource.chmod(executable.stat().st_mode)
            if resource.read_bytes() != raw:
                raise RuntimeError("staged helper differs from its Cargo output")
            helpers.append(dict(name=name, built=str(executable), staged=str(resource),
                                bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
        if "bwrap" in executables:
            # One original test copies the helper executable into an isolated
            # temporary directory. It still needs a real bwrap discoverable on
            # PATH; its allowed read and forbidden sibling assertions stay intact.
            runtime_bin = output / "RUNTIME_BIN"
            runtime_bin.mkdir()
            binary = runtime_bin / "bwrap"
            shutil.copy2(executables["bwrap"], binary)
            if binary.read_bytes() != executables["bwrap"].read_bytes():
                raise RuntimeError("PATH bwrap differs from its source-built executable")
            os.environ["PATH"] = str(runtime_bin) + os.pathsep + os.environ["PATH"]
            if Path(shutil.which("bwrap") or "").resolve() != binary:
                raise RuntimeError("source-built PATH bwrap was not selected")
            helpers.append(dict(name="copied-helper-path-bwrap", staged=str(binary),
                                bytes=binary.stat().st_size,
                                sha256=hashlib.sha256(binary.read_bytes()).hexdigest()))
            command("original-bwrap-version", ["bwrap", "--version"])
        save(output / "RUNTIME_HELPERS.json", dict(source=head, helpers=helpers,
                                                  production_policy_changed=False))
        tests = command("original-full-package", [
            "just", "test", "-p", "codex-exec-server", "--retries", "0",
            "--test-threads", "2", "--status-level", "pass",
        ])
        if not re.search(r"\bPASS\b[^\n]*\bexec_server_resumes_detached_session_without_killing_processes\b", tests):
            raise RuntimeError("original physical resume test did not report PASS")
        if snapshot("SOURCE_AFTER_TESTS") != before:
            raise RuntimeError("tests changed source bytes")
        command("fix", ["just", "fix", "-p", "codex-exec-server"])
        command("fmt", ["just", "fmt", "--base", "074ded102e56e8ffcf392756a1620528fc26c8d8"])
        # Source inspections only follow the required final fix/format phase.
        after = snapshot("SOURCE_AFTER_FIX_FMT")
        command("diff-check", ["git", "diff", "--check"])
        if after != before or git("status", "--porcelain"):
            raise RuntimeError("fix/fmt changed source; preserve it for a new source epoch")
        outcome = "passed"
    except BaseException:
        error = traceback.format_exc()
        raise
    finally:
        (output / "FINAL_SOURCE_DIFF.patch").write_bytes(git("diff", "--binary", "HEAD"))
        (output / "FINAL_SOURCE_STATUS.txt").write_bytes(git("status", "--porcelain"))
        save(output / "RESULT.json", dict(
            outcome=outcome, error=error, commands=records,
            wrapper_wall_seconds=time.perf_counter() - started,
            cpu_seconds=None, cpu_scope="Not measured by this cross-platform runner.",
            wall_scope="Waited commands and wrapper; excludes checkout/tool installation.",
            tests_after_fix_fmt=False, model_calls=0, learning_or_reward_claim=False,
        ))
        save(output / "MANIFEST.json", {
            path.relative_to(output).as_posix(): dict(bytes=path.stat().st_size,
                                               sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            for path in sorted(output.rglob("*")) if path.is_file()
        })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)
