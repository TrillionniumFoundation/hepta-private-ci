#!/usr/bin/env python3
"""Compile each public bridge feature independently with the selected Rust compiler."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import tomllib
import traceback


def require(value, message):
    if not value:
        raise ValueError(message)


def record(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def sources(repo, bridge):
    paths = [repo / "Cargo.toml", repo / "Cargo.lock", bridge / "Cargo.toml",
             bridge / "build.rs", Path(__file__).resolve(),
             repo.parent / "hia/cargo_build.rs", repo.parent / "hia/cargo_fd_build.rs",
             repo.parent / "hia/cargo_sqlite_durable_session_v6.rs",
             repo.parent / "hia/sqlite_durable_session_v6_producer.py",
             repo.parent / "hia/sqlite_durable_session_v6_package.py",
             repo.parent / "hia/sqlite_durable_session_v6.package_contract.json",
             repo.parent / "hia/sqlite_durable_session_v6_ci.py",
             repo.parent / "hia/sqlite_durable_session_v6_toolchain.Dockerfile",
             repo.parent / "hia/cargo_sqlite_owned_resource_v7.rs",
             repo.parent / "hia/sqlite_owned_resource_v7_producer.py",
             repo.parent / "hia/sqlite_owned_resource_v7_package.py",
             repo.parent / "hia/sqlite_owned_resource_v7.package_contract.json"]
    paths += sorted(path for path in (repo.parent / "hia/sqlite_durable_session_v6").rglob("*")
                    if path.is_file() or path.is_symlink())
    paths += sorted(path for path in (repo.parent / "hia/sqlite_owned_resource_v7").rglob("*")
                    if path.is_file() or path.is_symlink())
    paths += [path for path in (repo / "rust-toolchain.toml", repo / ".cargo/config.toml",
                               repo.parent / ".cargo/config.toml") if path.exists()]
    paths += sorted((bridge / "src").rglob("*.rs"))
    require(all(path.is_file() and not path.is_symlink() for path in paths),
            "bridge source must contain regular files")
    return {str(path.relative_to(repo.parent)): record(path) for path in paths}


def closure(features, selected, dependencies=None):
    pending, enabled, external = list(selected), set(), set()
    dependencies = {} if dependencies is None else dependencies
    while pending:
        name = pending.pop()
        if name.startswith("dep:"):
            alias = name[4:]
            declaration = dependencies.get(alias)
            require(re.fullmatch(r"[A-Za-z0-9_-]+", alias) and
                    isinstance(declaration, dict) and declaration.get("optional") is True,
                    "bridge dependency must be explicitly declared optional: " + name)
            external.add(alias)
            continue
        require(name in features and re.fullmatch(r"[A-Za-z0-9_-]+", name),
                "unsupported bridge feature dependency: " + name)
        if name not in enabled:
            enabled.add(name)
            require(isinstance(features[name], list) and
                    all(isinstance(value, str) for value in features[name]),
                    "invalid bridge feature declaration")
            pending.extend(features[name])
    return sorted(enabled), sorted(external)


def cargo_command(cargo, bridge, selected, target):
    require(selected and all(re.fullmatch(r"[A-Za-z0-9_-]+", name) for name in selected),
            "Cargo selection must contain exact feature names")
    return [str(cargo), "check", "--locked", "--offline", "-p", "codex-utils-hia-native", "--lib", "--no-default-features",
            "--manifest-path", str(bridge / "Cargo.toml"), "--features", ",".join(selected),
            "--target-dir", str(target), "--message-format=json-render-diagnostics", "--jobs", "2"]


def cargo_metadata(events, bridge, target, enabled):
    finished = [event for event in events if event.get("reason") == "build-finished"]
    require(len(finished) == 1 and finished[0].get("success") is True and
            events[-1] is finished[0], "Cargo did not finish successfully exactly once")
    libraries = [event for event in events if event.get("reason") == "compiler-artifact" and
                 event.get("target", {}).get("name") == "codex_utils_hia_native" and
                 event.get("target", {}).get("kind") == ["lib"]]
    require(len(libraries) == 1, "Cargo omitted or duplicated the bridge library")
    library = libraries[0]
    require(Path(library["manifest_path"]).resolve(strict=True) == (bridge / "Cargo.toml").resolve(strict=True)
            and Path(library["target"]["src_path"]).resolve(strict=True) == (bridge / "src/lib.rs").resolve(strict=True),
            "Cargo compiled a different bridge source")
    require(library.get("fresh") is False and sorted(library["features"]) == enabled,
            "Cargo reused a bridge artifact or changed the isolated feature closure")
    metadata = [Path(name) for name in library["filenames"] if Path(name).suffix == ".rmeta"]
    require(len(metadata) == 1, "Cargo omitted or duplicated bridge metadata")
    path = metadata[0]
    require(path.is_file() and not path.is_symlink() and path.stat().st_size > 0 and
            path.resolve(strict=True).is_relative_to(target.resolve(strict=True)),
            "Cargo metadata is missing, linked, empty or outside its private target")
    return path, library


def cargo_process(argv, *, cwd, stdout, stderr, environment, owner, timeout_seconds=60):
    """Keep timeout cleanup attached to the live Cargo tree before reaping it."""
    windows = sys.platform == "win32"
    options = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if windows
               else {"start_new_session": True})
    process = subprocess.Popen(argv, cwd=cwd, env=environment, stdout=stdout, stderr=stderr, **options)
    owner.update(pid=process.pid, tree="windows-tree" if windows else "posix-process-group",
                 timeout_seconds=timeout_seconds, timed_out=False, direct_process_reaped=False)

    def group_exists():
        try:
            os.killpg(process.pid, 0)
            return True
        except ProcessLookupError:
            return False

    def cleanup():
        # The original command budget remains 60 seconds. These three seconds
        # only terminate/reap an already failed invocation; they never admit it.
        limit = time.monotonic() + 3
        owner["cleanup"] = {"wall_limit_seconds": 3, "complete": False}
        try:
            if windows:
                # Match the repository's Windows tree-termination route, but
                # refuse its direct-parent-only fallback as a cleanup receipt.
                killed = subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)],
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        timeout=max(0.001, limit - time.monotonic()), check=False)
                owner["cleanup"]["taskkill_returncode"] = killed.returncode
                require(killed.returncode == 0, "Cargo process-tree termination was not confirmed")
            else:
                for number, grace in ((signal.SIGTERM, 1), (signal.SIGKILL, 2)):
                    try:
                        os.killpg(process.pid, number)
                    except ProcessLookupError:
                        break
                    try:
                        process.wait(timeout=min(grace, max(0.001, limit - time.monotonic())))
                    except subprocess.TimeoutExpired:
                        pass
                    if not group_exists():
                        break
            process.wait(timeout=max(0.001, limit - time.monotonic()))
            owner["direct_process_reaped"] = True
            if not windows:
                while group_exists() and time.monotonic() < limit:
                    time.sleep(0.01)
                require(not group_exists(), "Cargo process group cleanup remains unconfirmed")
            owner["cleanup"]["complete"] = True
        except BaseException as error:
            owner["cleanup"]["error"] = type(error).__name__ + ": " + str(error)
            # Best-effort direct reap does not certify tree cleanup. The raised
            # error stops the gate, so no later feature starts after this case.
            try:
                process.kill()
                process.wait(timeout=max(0.001, limit - time.monotonic()))
                owner["direct_process_reaped"] = True
            except (OSError, subprocess.TimeoutExpired):
                pass
            raise RuntimeError("Cargo process-tree cleanup failed; stop subsequent features") from error

    try:
        returncode = process.wait(timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        owner["timed_out"] = True
        cleanup()
        return subprocess.CompletedProcess(argv, process.returncode)
    except BaseException:
        cleanup()
        raise
    owner["direct_process_reaped"] = True
    if not windows and group_exists():
        cleanup()
        raise RuntimeError("Cargo exited while its subprocess group remained active")
    return subprocess.CompletedProcess(argv, returncode)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    repo = root / "codex-rs"
    bridge = repo / "utils/hia-native"
    report = args.report.absolute()
    output = report.parent / (report.stem + ".artifacts")
    require(not report.exists() and not output.exists(), "preserve the prior gate attempt")
    require(not output.resolve().is_relative_to(root), "gate outputs must be outside source")
    report.parent.mkdir(parents=True, exist_ok=True)
    output.mkdir(mode=0o700)
    result = {"schema": "codex.hia.bridge-feature-routes.v2", "status": "failed",
              "passed": False, "checks": [], "skipped": 0, "automatic_retries": 0,
              "native_execution": False, "cargo_build_script_executed": False,
              "scope": "Rust metadata for pure closures; locked Cargo type checking for declared optional dependencies"}
    def save():
        report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    save()
    try:
        before = sources(repo, bridge)
        compiler = args.rustc.resolve(strict=True)
        compiler_before = record(compiler)
        version = subprocess.check_output([str(compiler), "-Vv"], text=True, timeout=30)
        result["compiler"] = {"path": str(compiler), **compiler_before, "version": version}
        result["inputs"] = before
        manifest = tomllib.loads((bridge / "Cargo.toml").read_text())
        workspace = tomllib.loads((repo / "Cargo.toml").read_text())
        require(manifest["package"]["name"] == "codex-utils-hia-native", "bridge package name changed")
        features = manifest["features"]
        dependencies = manifest.get("dependencies", {})
        cargo = compiler.with_name("cargo.exe" if compiler.name.endswith(".exe") else "cargo")
        cargo_before = None
        edition = manifest["package"]["edition"]
        if isinstance(edition, dict):
            require(edition == {"workspace": True}, "unsupported workspace edition")
            edition = workspace["workspace"]["package"]["edition"]
        require(str(edition) in ("2018", "2021", "2024"), "unsupported Rust edition")
        require(manifest["lib"]["path"] == "src/lib.rs", "bridge library entry changed")
        selections = [("no-features", [])] + [(name, [name]) for name in sorted(features)]
        result["feature_count"] = len(features)
        result["expected_checks"] = len(selections)
        cargo_script_observations = []
        for index, (label, selected) in enumerate(selections):
            enabled, external = closure(features, selected, dependencies)
            stem = f"{index:03d}-{label}"
            metadata = output / (stem + ".rmeta")
            stdout, stderr = output / (stem + ".stdout"), output / (stem + ".stderr")
            argv = [str(compiler), "--crate-name", "codex_utils_hia_native",
                    "--edition", str(edition), "--crate-type", "lib", "--emit", "metadata",
                    str(bridge / "src/lib.rs"), "-o", str(metadata)]
            for feature in enabled:
                argv += ["--cfg", f'feature="{feature}"']
            invocation = {}
            if external:
                require(cargo.is_file() and not cargo.is_symlink(), "selected Rust toolchain has no regular Cargo executable")
                if cargo_before is None:
                    cargo_before = record(cargo)
                    result["cargo"] = {"path": str(cargo), **cargo_before}
                target = output / (stem + ".cargo-target")
                require(not target.exists(), "preserve the prior Cargo feature attempt")
                argv = cargo_command(cargo, bridge, selected, target)
                cargo_env = dict(os.environ)
                # Match the direct compiler selection. Never synthesize a native
                # bridge pin or another build-script input to make a check pass.
                for key in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "CARGO_BUILD_RUSTC",
                            "CARGO_BUILD_RUSTC_WRAPPER", "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER",
                            "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "CARGO_BUILD_TARGET"):
                    cargo_env.pop(key, None)
                cargo_env["RUSTC"] = str(compiler)
                invocation["env"] = cargo_env
                cargo_script_observations.append(None)
                result["cargo_build_script_executed"] = (True if True in cargo_script_observations else None)
            row = {"feature": label, "enabled_features": enabled, "optional_dependencies": external,
                   "compilation": "locked-cargo" if external else "direct-rustc", "argv": argv,
                   "cwd": str(repo), "timeout_seconds": 60, "status": "running"}
            result["checks"].append(row)
            save()
            started = time.monotonic()
            try:
                with stdout.open("xb") as out, stderr.open("xb") as err:
                    if external:
                        row["process_owner"] = {}
                        command = cargo_process(argv, cwd=repo, stdout=out, stderr=err,
                                                environment=invocation["env"], owner=row["process_owner"])
                    else:
                        command = subprocess.run(argv, cwd=repo, stdout=out, stderr=err, timeout=60, **invocation)
                row["returncode"] = command.returncode
                row["timed_out"] = bool(external and row["process_owner"]["timed_out"])
                row["status"] = "passed" if command.returncode == 0 and not row["timed_out"] else "failed"
            except subprocess.TimeoutExpired:
                row.update(status="failed", timed_out=True, returncode=None)
            except Exception as error:
                row.update(status="failed", error=type(error).__name__ + ": " + str(error),
                           seconds=time.monotonic() - started)
                row["stdout"] = {"path": str(stdout), **record(stdout)}
                row["stderr"] = {"path": str(stderr), **record(stderr)}
                raise
            row["seconds"] = time.monotonic() - started
            row["stdout"] = {"path": str(stdout), **record(stdout)}
            row["stderr"] = {"path": str(stderr), **record(stderr)}
            if external:
                events = [json.loads(line) for line in stdout.read_text().splitlines() if line.strip()]
                row["build_script_packages"] = [event["package_id"] for event in events
                                                if event.get("reason") == "build-script-executed"]
                if row["build_script_packages"]:
                    cargo_script_observations[-1] = True
                elif row["status"] == "passed":
                    cargo_script_observations[-1] = False
                result["cargo_build_script_executed"] = (
                    True if True in cargo_script_observations else
                    None if None in cargo_script_observations else False)
                if row["status"] == "passed":
                    metadata, library = cargo_metadata(events, bridge, target, enabled)
                    row["cargo_library"] = library
                    row["metadata_path"] = str(metadata)
            if row["status"] == "passed":
                require(metadata.is_file() and metadata.stat().st_size > 0,
                        "successful compilation omitted metadata")
                row["metadata"] = {"path": str(metadata), **record(metadata)}
            save()
        require(sources(repo, bridge) == before and record(compiler) == compiler_before and
                (cargo_before is None or record(cargo) == cargo_before),
                "source or selected compiler changed during feature checks")
        result["inputs_unchanged"] = True
        require(len(result["checks"]) == result["expected_checks"] and
                all(row["status"] == "passed" for row in result["checks"]),
                "one or more isolated bridge features failed")
        result.update(status="passed", passed=True)
    except Exception as error:
        result["error"] = type(error).__name__ + ": " + str(error)
        (output / "failure.traceback").write_text(traceback.format_exc())
    save()
    print(json.dumps({"status": result["status"], "checks": len(result["checks"]),
                      "report": str(report), **record(report)}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
