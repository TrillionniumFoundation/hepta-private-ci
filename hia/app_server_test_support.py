"""Bind the nine real App helpers, original zsh fixture, and per-run inputs."""

import hashlib
import json
import os
from pathlib import Path
import socket
import stat
import subprocess
import tempfile
import tomllib
from urllib.parse import unquote

import app_server_fixture_policy as fixture


# Exact targets from the two complete f46 consumer runs, including the stdio
# helper whose previous absence caused real App failures. No sibling fallback.
SUPPORT = {
    "codex": ("codex-cli", "cli", "src/main.rs"),
    "codex-app-server": (fixture.PACKAGE, "app-server", "src/main.rs"),
    "codex-app-server-test-notify-capture":
        (fixture.PACKAGE, "app-server", "src/bin/notify_capture.rs"),
    "exec-server": (fixture.PACKAGE, "app-server", "src/bin/exec_server.rs"),
    "codex-code-mode-host": ("codex-code-mode-host", "code-mode-host", "src/main.rs"),
    "codex-hepta-agentd": ("codex-hepta-agentd", "hepta-agentd", "src/main.rs"),
    "hepta-supervisord": ("codex-hepta-supervisor", "hepta-supervisor", "src/main.rs"),
    "codex-mcp-server": ("codex-mcp-server", "mcp-server", "src/main.rs"),
    "test_stdio_server": ("codex-rmcp-client", "rmcp-client", "src/bin/test_stdio_server.rs"),
}
DEPENDENCIES = {
    fixture.PACKAGE: "app-server", "codex-hepta-memory": "hepta-memory",
    "codex-hepta-operations": "hepta-operations", "codex-utils-hia-native": "utils/hia-native",
}
PACKAGE_PATHS = {package: directory for package, directory, _ in SUPPORT.values()} | DEPENDENCIES
SOURCE_HASHES = {
    fixture.SOURCE: fixture.SOURCE_SHA256,
    "codex-rs/utils/cargo-bin/src/lib.rs":
        "a3005a8ae234eef239764512569f39f40dba1508d248ac6c4c449b0ba4751395",
    "codex-rs/.config/nextest.toml":
        "e3877c879be3d52d2913bffab31aa9b2e11d51061d01e9b01355ae9906e6e8d1",
    "codex-rs/app-server/tests/suite/v2/turn_start_zsh_fork.rs":
        "148c89c2a4531f3a374bc0cc439090f794187b2856ad86c6f9b3b03d61242408",
    "codex-rs/core/tests/common/lib.rs":
        "1f38d34357b3c5542f8178a69ec316c11c2c758afaa0aeef76fb24908fe4d1b5",
    "codex-rs/app-server/tests/suite/zsh":
        "6f94e90693a7c6dcdc57bd8044786a7cdd0ccaa32f1815d5a1e47c3ce8a49d81",
}
NATIVE_BRIDGE_FEATURES = {
    "hia-native", "app-thread-status", "cognitive-revision", "cognitive-retrieval-rank",
    "operations-claim-transition", "operations-lease-snapshot",
}
ZSH_SHA256 = "52fc20199c35aac8a9ce1aad7de127a3cac47886a9ff0bf2f80bac3ebac2283f"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_record(path):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode), "App input is not a regular file: " + str(path))
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode")
    require(all(getattr(before, key) == getattr(after, key) for key in fields),
            "App input changed while hashing: " + str(path))
    return {"path": str(path), "bytes": after.st_size, "sha256": digest.hexdigest(),
            "mode": stat.S_IMODE(after.st_mode)}


def source_record(repo, config):
    paths = set(SOURCE_HASHES)
    paths.update("codex-rs/" + directory + "/Cargo.toml" for directory in PACKAGE_PATHS.values())
    paths.update("codex-rs/" + directory + "/" + source for _, directory, source in SUPPORT.values())
    paths.update("codex-rs/" + directory + "/src/lib.rs" for directory in DEPENDENCIES.values())
    paths.update(("codex-rs/Cargo.toml", "codex-rs/Cargo.lock"))
    sources = {name: file_record(repo / name) for name in sorted(paths)}
    for name, expected in SOURCE_HASHES.items():
        require(sources[name]["sha256"] == expected, "App fixture source needs renewed review: " + name)
    workspace = tomllib.loads((repo / "codex-rs/Cargo.toml").read_text())
    for name, (package, directory, source) in SUPPORT.items():
        cargo = tomllib.loads((repo / "codex-rs" / directory / "Cargo.toml").read_text())
        package_config = cargo.get("package", {})
        declared = [row for row in cargo.get("bin", []) if row.get("name") == name]
        edition = package_config.get("edition", "2015")
        if edition == {"workspace": True}:
            edition = workspace.get("workspace", {}).get("package", {}).get("edition")
        # Cargo also discovers src/bin/<name>.rs. Bind that exact source and
        # respect autobins, including the different 2015-edition default.
        automatic = package_config.get("autobins", edition in ("2018", "2021", "2024")
                                       or edition == "2015" and not any(
                                           key in cargo for key in ("lib", "bin", "example", "test", "bench")))
        implicit = (not declared and automatic is True
                    and source == "src/bin/" + name + ".rs")
        require(package_config.get("name") == package
                and (len(declared) == 1 and declared[0].get("path") == source or implicit),
                "App helper manifest target differs: " + name)
    original = tomllib.loads((repo / "codex-rs/.config/nextest.toml").read_text())
    configured = tomllib.loads(config.read_text())
    store = configured.pop("store", None)
    require(configured == original and isinstance(store, dict)
            and Path(store.get("dir", "")).is_absolute(),
            "App owner must keep the original nextest configuration and 60-second deadline")
    return {"sources": sources, "configuration": file_record(config)}


def env_keys(name):
    return sorted({"CARGO_BIN_EXE_" + name, "CARGO_BIN_EXE_" + name.replace("-", "_")})


def support_command(native, target):
    command = ["cargo", "build", "--locked", "--target-dir", str(target),
               "--message-format=json-render-diagnostics"]
    for package in sorted({row[0] for row in SUPPORT.values()}):
        command.extend(["-p", package])
    for name in sorted(SUPPORT):
        command.extend(["--bin", name])
    if native:
        command.extend(["--features", ",".join(fixture.native_features())])
    return command


def admit_artifacts(repo, target, native, path):
    messages = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    require(messages and all(isinstance(item, dict) for item in messages), "missing App Cargo messages")
    finished = [item for item in messages if item.get("reason") == "build-finished"]
    require(len(finished) == 1 and messages[-1] is finished[0] and finished[0].get("success") is True,
            "App support Cargo build did not finish successfully")
    root, target = (repo / "codex-rs").resolve(strict=True), target.resolve(strict=True)
    units = {package: [] for package in PACKAGE_PATHS}
    binaries = {}
    for item in messages:
        if item.get("reason") != "compiler-artifact":
            continue
        package_id = item.get("package_id", "")
        if not isinstance(package_id, str) or "#" not in package_id:
            continue
        identity, version = package_id.rsplit("#", 1)
        package = version.split("@", 1)[0]
        if package not in units:
            continue
        directory = root / PACKAGE_PATHS[package]
        require(identity.startswith("path+file://")
                and Path(unquote(identity[len("path+file://"):])).resolve() == directory,
                "App helper artifact comes from another checkout")
        if "manifest_path" in item:
            require(Path(item["manifest_path"]).resolve() == directory / "Cargo.toml",
                    "App helper artifact manifest differs")
        artifact, features, profile = item.get("target", {}), item.get("features"), item.get("profile", {})
        source = Path(artifact.get("src_path", ""))
        require(source.is_absolute() and source.resolve().is_relative_to(directory),
                "App helper artifact source is outside its bound package")
        require(isinstance(features, list) and all(isinstance(value, str) for value in features)
                and len(set(features)) == len(features)
                and not any(value.startswith("qualification") for value in features)
                and profile.get("test") is False,
                "App helper used a test/qualification profile or malformed features")
        if package == fixture.PACKAGE:
            require(set(features) == ({"default", "hia-native"} if native else {"default"}),
                    "App support reducer feature differs from the owner lane")
        elif package in ("codex-hepta-memory", "codex-hepta-operations"):
            require(("hia-native" in features) == native, "App memory/operations feature route differs")
        elif package == "codex-utils-hia-native":
            require(native and NATIVE_BRIDGE_FEATURES <= set(features), "App native bridge closure is missing")
        else:
            expected = ({"default", "production-cognitive-write"} if package == "codex-hepta-agentd"
                        else {"default"} if package == "codex-hepta-supervisor" else set())
            require(set(features) == expected, "App helper feature set differs: " + package)
        units[package].append({"package_id": package_id, "target": artifact, "features": features,
                               "profile": profile, "fresh": item.get("fresh")})
        name = artifact.get("name")
        if name not in SUPPORT:
            continue
        expected_package, _, relative = SUPPORT[name]
        require(package == expected_package and artifact.get("kind") == ["bin"]
                and artifact.get("crate_types") == ["bin"]
                and source.resolve() == directory / relative and name not in binaries,
                "unexpected or duplicate App support binary")
        executable = Path(item.get("executable") or "")
        require(executable.is_absolute() and executable.resolve().is_relative_to(target)
                and str(executable) in item.get("filenames", []), "App support ELF is not this Cargo artifact")
        record = file_record(executable)
        require(record["bytes"] > 0 and record["mode"] & 0o111, "App support ELF is not executable")
        binaries[name] = {**record, "package_id": package_id, "target": artifact,
                          "features": features, "profile": profile}
    require(set(binaries) == set(SUPPORT), "all nine current App support binaries are required")
    require(all(any(unit["target"].get("kind") == ["lib"] for unit in units[name])
                for name in (fixture.PACKAGE, "codex-hepta-memory", "codex-hepta-operations")),
            "App dependency library artifact is missing")
    require(bool(units["codex-utils-hia-native"]) == native, "App bridge artifacts differ from the mode")
    return {"binaries": binaries, "units": units, "native": native, "cargo_messages": file_record(path)}


def prepare_environment(environment, output, name):
    prepared = dict(environment)
    temp = Path(prepared["TMPDIR"]).resolve(strict=True)
    info = temp.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
            and stat.S_IMODE(info.st_mode) == 0o700 and len(os.fsencode(temp)) <= 64,
            "App fixture temporary directory must be private and short")
    probe = Path(tempfile.mkdtemp(prefix=".tmp", dir=temp))
    directory = probe / "codex"
    directory.mkdir()
    pathname = directory / "rpc.sock"
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
            server.bind(str(pathname))
        pathname.unlink()
    finally:
        for path in (directory, probe):
            try:
                path.rmdir()
            except OSError:
                pass
    cleared = []
    for binary in SUPPORT:
        for key in env_keys(binary):
            if key in prepared:
                cleared.append(key)
            prepared.pop(key, None)
    cache = output / (name + "-dotslash-cache")
    cache.mkdir(mode=0o700)
    prepared["DOTSLASH_CACHE"] = str(cache)
    return prepared, {"socket_probe": str(pathname), "socket_bind": "passed",
                      "temporary_device": temp.stat().st_dev, "dotslash_cache": str(cache),
                      "inherited_binary_keys_cleared": sorted(cleared)}


def zsh_controls(run, name, binary, environment):
    records = []
    for label, expected in (("control", 0), ("wrapper", 1)):
        command = [str(binary), "-fc", "/usr/bin/true"]
        env = dict(environment)
        env.pop("EXEC_WRAPPER", None)
        if label == "wrapper":
            env["EXEC_WRAPPER"] = "/usr/bin/false"
        prefix = run.output / "logs" / (name + "-zsh-" + label)
        try:
            result = subprocess.run(command, env=env, capture_output=True, timeout=10)
        except subprocess.TimeoutExpired as error:
            prefix.with_suffix(".stdout").write_bytes(error.stdout or b"")
            prefix.with_suffix(".stderr").write_bytes(error.stderr or b"")
            raise
        prefix.with_suffix(".stdout").write_bytes(result.stdout)
        prefix.with_suffix(".stderr").write_bytes(result.stderr)
        require(result.returncode == expected, "original zsh EXEC_WRAPPER precondition differs")
        records.append({"command": command, "returncode": result.returncode,
                        "stdout": file_record(prefix.with_suffix(".stdout")),
                        "stderr": file_record(prefix.with_suffix(".stderr"))})
    return records


def prepare_support(run, repo, native, config, environment, dependencies):
    name = ("native-" if native else "default-") + fixture.PACKAGE
    environment, state = dict(environment), {}
    def prepare(_):
        state["inputs"] = source_record(repo, config)
        prepared, record = prepare_environment(environment, run.output, name)
        environment.clear()
        environment.update(prepared)
        return {"inputs": state["inputs"], "temporary_environment": record}
    ready = run.stage(name + "-support-environment", depends=dependencies, check=prepare)
    def admit_zsh(item):
        path = Path(Path(item["stdout"]).read_text().strip())
        require(path.is_absolute() and path.resolve().is_relative_to(Path(environment["DOTSLASH_CACHE"])),
                "zsh fixture did not resolve inside this App attempt")
        state["zsh"] = file_record(path)
        require(state["zsh"]["sha256"] == ZSH_SHA256 and state["zsh"]["mode"] & 0o111,
                "zsh fixture differs from the original qualified Linux executable")
        return {"binary": state["zsh"], "controls": zsh_controls(run, name, path, environment)}
    zsh = run.stage(name + "-zsh-fixture", ["dotslash", "--", "fetch",
                    repo / "codex-rs/app-server/tests/suite/zsh"],
                    cwd=repo, env=environment, depends=(ready,), check=admit_zsh)
    def admit(item):
        state["support"] = admit_artifacts(repo, Path(environment["CARGO_TARGET_DIR"]), native,
                                            Path(item["stdout"]))
        for binary, record in state["support"]["binaries"].items():
            for key in env_keys(binary):
                environment[key] = record["path"]
        return state["support"]
    built = run.stage(name + "-support-build", support_command(native, Path(environment["CARGO_TARGET_DIR"])),
                      cwd=repo / "codex-rs", env=environment, depends=(ready, zsh), check=admit)
    return environment, dependencies + (ready, zsh, built), state


def recheck(repo, config, environment, state):
    require(state.get("inputs") == source_record(repo, config), "App source, lock, or configuration changed")
    records = {}
    for name, expected in state["support"]["binaries"].items():
        actual = file_record(expected["path"])
        require(all(actual[key] == expected[key] for key in actual)
                and all(environment.get(key) == expected["path"] for key in env_keys(name)),
                "App support binary bytes or runtime binding changed: " + name)
        records[name] = actual
    require(file_record(state["zsh"]["path"]) == state["zsh"], "App zsh fixture changed")
    return {"inputs_unchanged": True, "binaries": records, "zsh": state["zsh"]}
