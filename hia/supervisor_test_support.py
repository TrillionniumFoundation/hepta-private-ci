"""Bind the Supervisor CI helper and temporary socket geometry to this source."""

import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import stat
import subprocess
import tempfile
import tomllib
from urllib.parse import unquote
import uuid

import supervisor_fixture_policy as fixture


BINARY_NAME = "hepta-supervisord"
BIN_ENV_KEYS = ("CARGO_BIN_EXE_hepta-supervisord", "CARGO_BIN_EXE_hepta_supervisord")
SOURCE_HASHES = {
    fixture.SOURCE: fixture.SOURCE_SHA256,
    "codex-rs/hepta-paths/src/fleet.rs": "b2e9e821ec1bfc76a959b1fbd2cc971b7c45c47539eb2db80b6a1b86f731b9b1",
    "codex-rs/utils/cargo-bin/src/lib.rs": "a3005a8ae234eef239764512569f39f40dba1508d248ac6c4c449b0ba4751395",
    "codex-rs/hepta-supervisor/Cargo.toml": "e1fd8e4ce89f562155225da7e16d8a4c21fe0d818b2674cc9524299f0df326f1",
    "codex-rs/hepta-supervisor/src/main.rs": "eb58e671f275fda7e81af2bf2244e2b016f32760ef3e080171f946c8ca09de21",
    # Reviewed scheduling changes serialize existing durable/fixture workloads.
    # Owner deadlines and retries remain unchanged; the explicit real-model
    # campaign has its own profile and is never selected by this owner lane.
    "codex-rs/.config/nextest.toml": "063999d1d5cc58e55c24eae47636ea0463a16b87e08bf00c63373426f3000d4a",
    # Bind the extracted child, its original compatibility handler and tests.
    "codex-rs/hepta-supervisor/build.rs": "ce05d4cb7ea6e04d9c7333dca8735416625c9d74962f8c49e05ed756588b1387",
    "codex-rs/hepta-supervisor/src/bin/hepta-supervisor-paired-fixture.rs": "7f42ea3ed37a28190116806cc6838f0befc67b2d8304e98a861d152250080221",
    "codex-rs/hepta-supervisor/src/bin/paired_fixture_support/mod.rs": "79a00f42d1b8b22f57ff87013b619794943d8da0f559cb054c80a7cae34d4d0d",
    "codex-rs/hepta-supervisor/src/bin/paired_fixture_support/agent_fixture.rs": "133ef7a8230bdf02b73ec2e8d2857e1ce0b7d973e899e44791b30f8639070649",
    "codex-rs/hepta-supervisor/src/bin/paired_fixture_support/agent_fixture_tests.rs": "96779cf2cf7f1f734ae948680070e2f4d35075b75433a3cfda69491e20d7c315",
    "codex-rs/hepta-supervisor/tests/support/paired_fixture.rs": "19c1f61230d6b4ccd9d52731e5c884ba3002a953aaf7bfe726e3d771f5029eee",
}
IDS = (
    "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12",
    "019153a4-3088-7e03-a56a-9b1964f75dd3",
    "019153a4-3088-7e03-a56a-9b1964f75dd4",
    "019153a4-3088-7e03-a56a-9b1964f75dd5",
    "019153a4-3088-7e03-a56a-9b1964f75dd6",
)
NATIVE_BRIDGE_FEATURES = {
    "hia-native",
    "supervisor-restart",
    "supervisor-lifecycle",
    "cognitive-revision",
    "operations-claim-transition",
    "operations-lease-snapshot",
    "fd-transfer",
    "fd-sync",
}
PACKAGE_PATHS = {
    fixture.PACKAGE: "hepta-supervisor",
    "codex-hepta-memory": "hepta-memory",
    "codex-hepta-operations": "hepta-operations",
    "codex-utils-hia-native": "utils/hia-native",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_record(path):
    path = Path(path)
    before = path.lstat()
    require(
        stat.S_ISREG(before.st_mode) and not path.is_symlink(),
        "Supervisor input must be a regular file",
    )
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode")
    require(
        all(getattr(before, key) == getattr(after, key) for key in fields),
        "Supervisor input changed while hashing",
    )
    return {
        "path": str(path),
        "bytes": after.st_size,
        "sha256": digest.hexdigest(),
        "mode": stat.S_IMODE(after.st_mode),
    }


def source_record(repo, config):
    sources = {}
    for name, expected in SOURCE_HASHES.items():
        record = file_record(repo / name)
        require(
            record["sha256"] == expected,
            "Supervisor support source needs renewed review: " + name,
        )
        sources[name] = record
    original = tomllib.loads((repo / "codex-rs/.config/nextest.toml").read_text())
    configured = tomllib.loads(config.read_text())
    store = configured.pop("store", None)
    require(
        configured == original
        and isinstance(store, dict)
        and Path(store.get("dir", "")).is_absolute(),
        "Supervisor owner must preserve the original nextest configuration and deadlines",
    )
    return {
        "sources": sources,
        "cargo_lock": file_record(repo / "codex-rs/Cargo.lock"),
        "configuration": file_record(config),
    }


def support_command(native, target):
    command = [
        "cargo",
        "build",
        "--locked",
        "-p",
        fixture.PACKAGE,
        "--bin",
        BINARY_NAME,
        "--target-dir",
        str(target),
        "--message-format=json-render-diagnostics",
    ]
    if native:
        command.extend(["--features", ",".join(fixture.native_features())])
    return command


def admit_artifacts(repo, target, native, path):
    messages = [
        json.loads(line) for line in path.read_text().splitlines() if line.strip()
    ]
    require(
        messages and all(isinstance(item, dict) for item in messages),
        "missing Cargo artifact messages",
    )
    finished = [item for item in messages if item.get("reason") == "build-finished"]
    require(
        len(finished) == 1
        and messages[-1] is finished[0]
        and finished[0].get("success") is True,
        "Supervisor support Cargo build did not finish successfully",
    )
    root = (repo / "codex-rs").resolve(strict=True)
    target = target.resolve(strict=True)
    units = {package: [] for package in PACKAGE_PATHS}
    binary = []
    for item in messages:
        if item.get("reason") != "compiler-artifact":
            continue
        package_id = item.get("package_id", "")
        if not isinstance(package_id, str) or "#" not in package_id:
            continue
        identity, package_version = package_id.rsplit("#", 1)
        package = package_version.split("@", 1)[0]
        if package not in units:
            continue
        expected_dir = root / PACKAGE_PATHS[package]
        require(
            identity.startswith("path+file://")
            and Path(unquote(identity[len("path+file://") :])).resolve()
            == expected_dir,
            "Supervisor support artifact comes from another source checkout",
        )
        if "manifest_path" in item:
            require(
                Path(item["manifest_path"]).resolve() == expected_dir / "Cargo.toml",
                "Supervisor support manifest differs",
            )
        artifact = item.get("target", {})
        source = Path(artifact.get("src_path", ""))
        require(
            source.is_absolute() and source.resolve().is_relative_to(expected_dir),
            "Supervisor support artifact source is outside its package",
        )
        features = item.get("features")
        require(
            isinstance(features, list)
            and all(isinstance(value, str) for value in features)
            and len(set(features)) == len(features),
            "invalid Supervisor support feature list",
        )
        profile = item.get("profile", {})
        require(
            profile.get("test") is False,
            "Supervisor support artifact used a test profile",
        )
        if package == fixture.PACKAGE:
            require(
                set(features) == ({"default", "hia-native"} if native else {"default"}),
                "Supervisor support features differ from the ordinary owner lane",
            )
        elif package in ("codex-hepta-memory", "codex-hepta-operations"):
            require(
                ("hia-native" in features) == native
                and not any(value.startswith("qualification") for value in features),
                "Supervisor dependent memory/operations feature route differs",
            )
        else:
            require(
                native and NATIVE_BRIDGE_FEATURES <= set(features),
                "Supervisor native bridge is missing its actual dependency closure",
            )
        units[package].append(
            {
                "package_id": package_id,
                "target": artifact,
                "features": features,
                "profile": profile,
                "fresh": item.get("fresh"),
            }
        )
        if package == fixture.PACKAGE and artifact.get("name") == BINARY_NAME:
            require(
                artifact.get("kind") == ["bin"]
                and artifact.get("crate_types") == ["bin"]
                and source.resolve() == expected_dir / "src/main.rs"
                and artifact.get("test") is False,
                "unexpected Supervisor support target",
            )
            executable = Path(item.get("executable") or "")
            require(
                executable.is_absolute()
                and executable.resolve().is_relative_to(target)
                and str(executable) in item.get("filenames", []),
                "Supervisor support executable is not a current Cargo artifact",
            )
            record = file_record(executable)
            require(
                record["bytes"] > 0 and record["mode"] & 0o111,
                "Supervisor support executable is empty or not executable",
            )
            binary.append(
                {
                    **record,
                    "package_id": package_id,
                    "target": artifact,
                    "features": features,
                    "profile": profile,
                }
            )
    require(len(binary) == 1, "expected exactly one current hepta-supervisord artifact")
    require(
        all(
            any(unit["target"].get("kind") == ["lib"] for unit in units[name])
            for name in (
                fixture.PACKAGE,
                "codex-hepta-memory",
                "codex-hepta-operations",
            )
        ),
        "missing actual Supervisor dependency library artifacts",
    )
    require(
        bool(units["codex-utils-hia-native"]) == native,
        "Supervisor bridge artifacts differ from the owner mode",
    )
    return {
        "binary": binary[0],
        "units": units,
        "native": native,
        "cargo_messages": file_record(path),
        "qualification_feature_requested": False,
    }


def prepare_environment(repo, environment, output):
    # Use the already admitted private temporary filesystem, but a shorter
    # sibling root. Explicit HEPTA_TEST_SOCKET_TMPDIR prevents fixture fallback.
    temp = Path(environment["TMPDIR"]).resolve(strict=True)
    base = temp.parent
    info = base.lstat()
    require(
        stat.S_ISDIR(info.st_mode)
        and info.st_uid == os.geteuid()
        and stat.S_IMODE(info.st_mode) == 0o700,
        "Supervisor socket base is not private to this user",
    )
    directory = Path(tempfile.mkdtemp(prefix="sp-", dir=base)).resolve(strict=True)
    require(
        directory.stat().st_dev == temp.stat().st_dev,
        "Supervisor sockets moved to another temporary filesystem",
    )
    probe = Path(tempfile.mkdtemp(prefix="hsup-pairs-", dir=directory))
    run = probe / "fleet/run"
    run.mkdir(parents=True)
    socket_paths = []
    try:
        for agent in IDS:
            key = base64.b32encode(uuid.UUID(agent).bytes).decode().lower().rstrip("=")
            for suffix in ("ctl", "mx"):
                pathname = run / ("a" + key + "." + suffix)
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
                    server.bind(str(pathname))
                pathname.unlink()
                socket_paths.append(str(pathname))
        executable = probe / "execute-check"
        executable.write_bytes(b"#!/bin/sh\nprintf '%s\\n' HIA_SUPERVISOR_FS_OK\n")
        executable.chmod(0o700)
        process = subprocess.run(
            [str(executable)],
            env=environment,
            capture_output=True,
            timeout=10,
            check=True,
        )
        require(
            process.stdout == b"HIA_SUPERVISOR_FS_OK\n" and not process.stderr,
            "Supervisor temporary filesystem execution probe differed",
        )
        executable.unlink()
    finally:
        # Only empty directories made by this probe; retain failures for diagnosis.
        for path in (run, probe / "fleet", probe):
            try:
                path.rmdir()
            except OSError:
                pass
    prepared = dict(environment)
    cleared = {
        key: key in prepared for key in (*BIN_ENV_KEYS, "HEPTA_TEST_SOCKET_TMPDIR")
    }
    for key in BIN_ENV_KEYS:
        prepared.pop(key, None)
    prepared["HEPTA_TEST_SOCKET_TMPDIR"] = str(directory)
    record = {
        "path": str(directory),
        "filesystem_device": directory.stat().st_dev,
        "free_bytes": shutil.disk_usage(directory).free,
        "probe_paths": socket_paths,
        "socket_binds": len(socket_paths),
        "execution_probe": "passed",
        "source_hashes": SOURCE_HASHES,
        "probe_random_suffix_characters": 8,
        "fixture_random_suffix": "unmodified tempfile default",
        "inherited_keys_replaced_or_cleared": cleared,
        "output": str(output),
        "cleanup": "retain until this validation attempt's processes finish",
    }
    with (directory / "validation-owner.json").open("x") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    return prepared, record


def prepare_support(run, repo, native, config, environment, dependencies):
    name = ("native-" if native else "default-") + fixture.PACKAGE
    environment = dict(environment)
    state = {}

    def prepare(_):
        state["inputs"] = source_record(repo, config)
        prepared, record = prepare_environment(repo, environment, run.output)
        environment.clear()
        environment.update(prepared)
        return {"inputs": state["inputs"], "temporary_environment": record}

    readiness = run.stage(
        name + "-support-environment", depends=dependencies, check=prepare
    )

    def admit(item):
        record = admit_artifacts(
            repo, Path(environment["CARGO_TARGET_DIR"]), native, Path(item["stdout"])
        )
        # Cargo's later test/selection builds may replace its bin path. Preserve
        # this admitted artifact before those builds run, as the CLI fixture does.
        binary = record["binary"]
        original = Path(binary["path"])
        frozen = run.output / "supervisor-support" / name / BINARY_NAME
        frozen.parent.mkdir(parents=True, exist_ok=False)
        with original.open("rb") as source, frozen.open("xb") as destination:
            shutil.copyfileobj(source, destination)
            os.fchmod(destination.fileno(), binary["mode"])
            destination.flush()
            os.fsync(destination.fileno())
        preserved = file_record(frozen)
        require(
            all(preserved[key] == binary[key] for key in ("bytes", "sha256", "mode"))
            and file_record(original) == {key: binary[key] for key in preserved}
            and not os.path.samefile(original, frozen),
            "Supervisor support changed while preserving its admitted executable",
        )
        record["cargo_binary"] = binary
        record["binary"] = {**binary, **preserved}
        state["support"] = record
        for key in BIN_ENV_KEYS:
            environment[key] = record["binary"]["path"]
        return record

    built = run.stage(
        name + "-support-build",
        support_command(native, Path(environment["CARGO_TARGET_DIR"])),
        cwd=repo / "codex-rs",
        env=environment,
        depends=(readiness,),
        check=admit,
    )
    return environment, dependencies + (readiness, built), state


def recheck(repo, config, environment, state):
    require(
        state.get("inputs") == source_record(repo, config),
        "Supervisor support source, lock, or nextest configuration changed",
    )
    binary = state["support"]["binary"]
    actual = file_record(binary["path"])
    require(
        all(actual[key] == binary[key] for key in actual),
        "Supervisor support executable changed",
    )
    require(
        all(environment.get(key) == binary["path"] for key in BIN_ENV_KEYS),
        "Supervisor support executable environment changed",
    )
    return {"binary": actual, "inputs_unchanged": True}
