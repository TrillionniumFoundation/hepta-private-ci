"""Build and bind the real Linux Core helpers before its complete test inventory.

The original tests, ignored-test policy, configuration and deadlines are retained.
Each helper comes from this Cargo build and is copied before later test linking.
"""

import hashlib
import json
import os
from pathlib import Path
import socket
import shutil
import stat
import subprocess
import tempfile
import tomllib
from urllib.parse import unquote

PACKAGE = "codex-core"
SUPPORT = {
    "bwrap": ("codex-bwrap", "bwrap", "src/main.rs"),
    "codex": ("codex-cli", "cli", "src/main.rs"),
    "codex-exec": ("codex-exec", "exec", "src/main.rs"),
    "codex-code-mode-host": ("codex-code-mode-host", "code-mode-host", "src/main.rs"),
    "codex-linux-sandbox": ("codex-linux-sandbox", "linux-sandbox", "src/main.rs"),
    "codex-execve-wrapper": (
        "codex-shell-escalation",
        "shell-escalation",
        "src/bin/main_execve_wrapper.rs",
    ),
    "test_stdio_server": (
        "codex-rmcp-client",
        "rmcp-client",
        "src/bin/test_stdio_server.rs",
    ),
    "test_streamable_http_server": (
        "codex-rmcp-client",
        "rmcp-client",
        "src/bin/test_streamable_http_server.rs",
    ),
}
DEPENDENCIES = {PACKAGE: "core"}
PACKAGE_PATHS = {
    package: directory for package, directory, _ in SUPPORT.values()
} | DEPENDENCIES
SOURCE_HASHES = {
    "codex-rs/core/BUILD.bazel": "fb4615f97228006887d83ae841f0a48a800db8c4b3df98407825dfaf348cb71c",
    "codex-rs/utils/cargo-bin/src/lib.rs": "a3005a8ae234eef239764512569f39f40dba1508d248ac6c4c449b0ba4751395",
    # Reviewed merged Memory scheduling; see nextest_source_review.json.
    "codex-rs/.config/nextest.toml": "b6632c6995603c7f8d7459ffaaea33b2a9a9a53f8b8a57c134a4758e91ad152e",
    "codex-rs/core/tests/common/lib.rs": "615064ef0b1edc58f39f8d876ed8a916bf762c0af7ea6fa2732e6357cddb566d",
    "codex-rs/core/tests/common/test_codex.rs": "fb116c4303b3a0a41a1ebefadc02774a0b20a4874897ece2cd320108955c5f2f",
    "codex-rs/core/tests/common/zsh_fork.rs": "c8ec104fe613f1b0695e9c0cc35120540a223a57f3cd5b0ac1c56699b631531f",
    "codex-rs/bwrap/build.rs": "3ca3f0c90e075d38215e74ff19049df1ff6fdd80a04711ee05f3acd39dfd7b70",
    "codex-rs/app-server/tests/suite/zsh": "6f94e90693a7c6dcdc57bd8044786a7cdd0ccaa32f1815d5a1e47c3ce8a49d81",
}
ZSH_SHA256 = "52fc20199c35aac8a9ce1aad7de127a3cac47886a9ff0bf2f80bac3ebac2283f"
STAGE_SUFFIXES = (
    "-support-environment",
    "-zsh-fixture",
    "-support-build",
    "-support-admission",
    "-support-posthash",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_record(path):
    path = Path(path)
    before = path.lstat()
    require(
        stat.S_ISREG(before.st_mode), "Core input is not a regular file: " + str(path)
    )
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode")
    require(
        all(getattr(before, key) == getattr(after, key) for key in fields),
        "Core input changed while hashing: " + str(path),
    )
    return {
        "path": str(path),
        "bytes": after.st_size,
        "sha256": digest.hexdigest(),
        "mode": stat.S_IMODE(after.st_mode),
    }


def source_record(repo, config):
    paths = set(SOURCE_HASHES)
    paths.update(
        "codex-rs/" + directory + "/Cargo.toml" for directory in PACKAGE_PATHS.values()
    )
    paths.update(
        "codex-rs/" + directory + "/" + source
        for _, directory, source in SUPPORT.values()
    )
    paths.update(
        "codex-rs/" + directory + "/src/lib.rs" for directory in DEPENDENCIES.values()
    )
    paths.update(("codex-rs/Cargo.toml", "codex-rs/Cargo.lock"))
    sources = {name: file_record(repo / name) for name in sorted(paths)}
    for name, expected in SOURCE_HASHES.items():
        require(
            sources[name]["sha256"] == expected,
            "Core fixture source needs renewed review: " + name,
        )
    workspace = tomllib.loads((repo / "codex-rs/Cargo.toml").read_text())
    for name, (package, directory, source) in SUPPORT.items():
        cargo = tomllib.loads(
            (repo / "codex-rs" / directory / "Cargo.toml").read_text()
        )
        package_config = cargo.get("package", {})
        declared = [row for row in cargo.get("bin", []) if row.get("name") == name]
        edition = package_config.get("edition", "2015")
        if edition == {"workspace": True}:
            edition = workspace.get("workspace", {}).get("package", {}).get("edition")
        # Cargo also discovers src/bin/<name>.rs. Bind that exact source and
        # respect autobins, including the different 2015-edition default.
        automatic = package_config.get(
            "autobins",
            edition in ("2018", "2021", "2024")
            or edition == "2015"
            and not any(
                key in cargo for key in ("lib", "bin", "example", "test", "bench")
            ),
        )
        implicit = (
            not declared and automatic is True and source == "src/bin/" + name + ".rs"
        )
        require(
            package_config.get("name") == package
            and (len(declared) == 1 and declared[0].get("path") == source or implicit),
            "Core helper manifest target differs: " + name,
        )
    core = tomllib.loads((repo / "codex-rs/core/Cargo.toml").read_text())
    cli = tomllib.loads((repo / "codex-rs/cli/Cargo.toml").read_text())
    require(
        core.get("package", {}).get("name") == PACKAGE
        and isinstance(core.get("features", {}).get("hia-native"), list)
        and "codex-core/hia-native" in cli.get("features", {}).get("hia-native", []),
        "Core helper native feature must follow its actual owner",
    )
    original = tomllib.loads((repo / "codex-rs/.config/nextest.toml").read_text())
    configured = tomllib.loads(config.read_text())
    store = configured.pop("store", None)
    require(
        configured == original
        and isinstance(store, dict)
        and Path(store.get("dir", "")).is_absolute(),
        "Core owner must keep the original nextest configuration and 60-second deadline",
    )
    return {"sources": sources, "configuration": file_record(config)}


def env_keys(name):
    return sorted({"CARGO_BIN_EXE_" + name, "CARGO_BIN_EXE_" + name.replace("-", "_")})


def support_command(native, target):
    command = [
        "cargo",
        "build",
        "--locked",
        "--target-dir",
        str(target),
        "--message-format=json-render-diagnostics",
    ]
    for package in sorted({row[0] for row in SUPPORT.values()}):
        command.extend(["-p", package])
    for name in sorted(SUPPORT):
        command.extend(["--bin", name])
    if native:
        # The actual CLI manifest forwards this feature to codex-core/hia-native.
        # codex-exec has no separate native feature; its Core dependency is unified.
        command.extend(["--features", "codex-cli/hia-native"])
    return command


def admit_artifacts(repo, target, native, path):
    messages = [
        json.loads(line) for line in path.read_text().splitlines() if line.strip()
    ]
    require(
        messages and all(isinstance(item, dict) for item in messages),
        "missing Core Cargo messages",
    )
    finished = [item for item in messages if item.get("reason") == "build-finished"]
    require(
        len(finished) == 1
        and messages[-1] is finished[0]
        and finished[0].get("success") is True,
        "Core support Cargo build did not finish successfully",
    )
    root, target = (repo / "codex-rs").resolve(strict=True), target.resolve(strict=True)
    units = {package: [] for package in PACKAGE_PATHS}
    binaries, bwrap_builds = {}, []
    for item in messages:
        if item.get("reason") not in ("compiler-artifact", "build-script-executed"):
            continue
        package_id = item.get("package_id", "")
        if not isinstance(package_id, str) or "#" not in package_id:
            continue
        identity, version = package_id.rsplit("#", 1)
        package = version.split("@", 1)[0]
        if package not in units:
            continue
        directory = root / PACKAGE_PATHS[package]
        require(
            identity.startswith("path+file://")
            and Path(unquote(identity[len("path+file://") :])).resolve() == directory,
            "Core helper artifact comes from another checkout",
        )
        if "manifest_path" in item:
            require(
                Path(item["manifest_path"]).resolve() == directory / "Cargo.toml",
                "Core helper artifact manifest differs",
            )
        if item.get("reason") == "build-script-executed":
            if package == "codex-bwrap":
                require(
                    "bwrap_available" in item.get("cfgs", [])
                    and Path(item.get("out_dir", "")).is_absolute()
                    and Path(item["out_dir"]).resolve().is_relative_to(target),
                    "Core bubblewrap build did not compile the actual vendored backend",
                )
                bwrap_builds.append(item)
            continue
        artifact, features, profile = (
            item.get("target", {}),
            item.get("features"),
            item.get("profile", {}),
        )
        source = Path(artifact.get("src_path", ""))
        require(
            source.is_absolute() and source.resolve().is_relative_to(directory),
            "Core helper artifact source is outside its bound package",
        )
        require(
            isinstance(features, list)
            and all(isinstance(value, str) for value in features)
            and len(set(features)) == len(features)
            and not any(value.startswith("qualification") for value in features)
            and profile.get("test") is False,
            "Core helper used a test/qualification profile or malformed features",
        )
        expected = (
            {"hia-native"} if native and package in (PACKAGE, "codex-cli") else set()
        )
        require(
            set(features) == expected, "Core helper feature route differs: " + package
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
        name = artifact.get("name")
        if name not in SUPPORT:
            continue
        expected_package, _, relative = SUPPORT[name]
        require(
            package == expected_package
            and artifact.get("kind") == ["bin"]
            and artifact.get("crate_types") == ["bin"]
            and source.resolve() == directory / relative
            and name not in binaries,
            "unexpected or duplicate Core support binary",
        )
        executable = Path(item.get("executable") or "")
        require(
            executable.is_absolute()
            and executable.resolve().is_relative_to(target)
            and str(executable) in item.get("filenames", []),
            "Core support ELF is not this Cargo artifact",
        )
        record = file_record(executable)
        require(
            record["bytes"] > 0 and record["mode"] & 0o111,
            "Core support ELF is not executable",
        )
        with executable.open("rb") as stream:
            header = stream.read(64)
        require(
            len(header) == 64
            and header[:7] == b"\x7fELF\x02\x01\x01"
            and int.from_bytes(header[16:18], "little") in (2, 3)
            and int.from_bytes(header[18:20], "little") == 62
            and int.from_bytes(header[20:24], "little") == 1
            and int.from_bytes(header[52:54], "little") == 64,
            "Core support Cargo artifact is not a Linux x86-64 ELF",
        )
        binaries[name] = {
            **record,
            "package_id": package_id,
            "target": artifact,
            "features": features,
            "profile": profile,
        }
    require(
        set(binaries) == set(SUPPORT),
        "all eight current Core support binaries are required",
    )
    require(
        any(unit["target"].get("kind") == ["lib"] for unit in units[PACKAGE]),
        "Core helper dependency library artifact is missing",
    )
    require(
        len(bwrap_builds) == 1,
        "Core bubblewrap build script receipt is missing or ambiguous",
    )
    return {
        "binaries": binaries,
        "units": units,
        "native": native,
        "bwrap_build": bwrap_builds[0],
        "cargo_messages": file_record(path),
    }


def freeze_artifacts(admitted, directory):
    """Keep admitted production helpers independent of later Cargo test builds."""
    directory.mkdir(mode=0o700)
    frozen = {}
    for name, original in admitted["binaries"].items():
        source = Path(original["path"])
        before = file_record(source)
        require(
            all(
                before[key] == original[key]
                for key in ("path", "bytes", "sha256", "mode")
            ),
            "Core Cargo artifact changed before freezing: " + name,
        )
        destination = directory / name
        with source.open("rb") as reader, destination.open("xb") as writer:
            shutil.copyfileobj(reader, writer, 1024 * 1024)
        destination.chmod(0o500)
        copied = file_record(destination)
        after = file_record(source)
        require(
            copied["bytes"] == original["bytes"]
            and copied["sha256"] == original["sha256"]
            and all(
                after[key] == original[key]
                for key in ("path", "bytes", "sha256", "mode")
            ),
            "Core Cargo artifact changed while freezing: " + name,
        )
        frozen[name] = {**original, **copied}
    return {**admitted, "cargo_binaries": admitted["binaries"], "binaries": frozen}


def runtime_identity(path):
    info = Path(path).lstat()
    require(
        stat.S_ISREG(info.st_mode) and info.st_mode & 0o111,
        "Core runtime input is not a regular executable",
    )
    return [
        getattr(info, key)
        for key in (
            "st_dev",
            "st_ino",
            "st_size",
            "st_mode",
            "st_mtime_ns",
            "st_ctime_ns",
        )
    ]


_RUNTIME_BODY = r"""
import fcntl,hashlib,json,os,sys
from pathlib import Path
def require(condition, message):
    if not condition: raise RuntimeError(message)
raw=Path(METADATA).read_bytes()
require(hashlib.sha256(raw).hexdigest()==METADATA_SHA,"Core runtime metadata changed")
data=json.loads(raw)
require(type(data.get("creation_mask")) is int and data["creation_mask"]==0o077,
        "Core runtime private creation mask differs")
os.umask(data["creation_mask"])
creation_mask=os.umask(data["creation_mask"])
require(creation_mask==0o077,"Core runtime private creation mask was not applied")
require(len(sys.argv)>1,"Core runner needs its compiled test executable")
binary=str(Path(sys.argv[1]).resolve(strict=True))
require(binary in data["tests"],"Core runner received an unadmitted test executable")
for path, expected in data["identities"].items():
    info=Path(path).lstat()
    actual=[getattr(info,key) for key in ("st_dev","st_ino","st_size","st_mode","st_mtime_ns","st_ctime_ns")]
    require(actual==expected,"Core runtime executable identity changed")
arguments=sys.argv[2:]
suite=data["tests"][binary]
if "--exact" in arguments:
    cases=[argument for argument in arguments if not argument.startswith("-")]
    flags=[argument for argument in arguments if argument.startswith("-")]
    require(len(cases)==1 and [suite,cases[0]] in data["selected_ids"],
            "Core runner received an unadmitted exact test")
    require(flags.count("--exact")==1 and len(flags)==len(set(flags))
            and all(flag in {"--exact","--nocapture","--ignored","--include-ignored",
                             "--show-output","--quiet","-q"} for flag in flags),
            "Core runner received an unreviewed exact invocation")
    row={"binary":suite,"case":cases[0],"pid":os.getpid(),"metadata_sha256":METADATA_SHA,
         "creation_mask":creation_mask}
    fd=os.open(AUDIT,os.O_WRONLY|os.O_APPEND|os.O_CREAT|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX)
        payload=(json.dumps(row,sort_keys=True)+"\n").encode()
        require(os.write(fd,payload)==len(payload),"Core runtime audit write was incomplete")
    finally: os.close(fd)
else:
    normalized=[]
    index=0
    while index<len(arguments):
        flag=arguments[index]
        if flag=="--format":
            require(index+1<len(arguments) and arguments[index+1]=="terse",
                    "Core runner received an unreviewed list format")
            normalized.append("--format=terse")
            index+=2
        else:
            normalized.append(flag)
            index+=1
    require(normalized and normalized.count("--list")==1
            and len(normalized)==len(set(normalized))
            and all(flag in {"--list","--format=terse","--ignored","--include-ignored"}
                    for flag in normalized),"Core runner received an unreviewed invocation")
environment=os.environ.copy()
environment.update(data["bindings"])
os.execve(binary,[binary,*arguments],environment)
"""


def bind_runtime(repo, environment, state, selection, output, label):
    """Bind helpers after nextest installs its own CARGO_BIN_EXE variables."""
    inventory = Path(selection["inventory"])
    require(
        file_record(inventory)["sha256"] == selection["inventory_sha256"],
        "Core compiled test inventory changed",
    )
    suites = json.loads(inventory.read_text())["rust-suites"]
    tests, test_records = {}, {}
    for binary, suite in suites.items():
        executable = Path(suite["binary-path"]).resolve(strict=True)
        record = file_record(executable)
        require(
            record["bytes"] > 0
            and record["mode"] & 0o111
            and str(executable) not in tests,
            "Core compiled test executable is invalid",
        )
        tests[str(executable)] = binary
        test_records[binary] = record
    selected = selection["selected_test_ids"]
    require(
        selected and all(binary in suites for binary, _ in selected),
        "Core runtime selection lacks a compiled binary",
    )
    bindings = {
        key: record["path"]
        for name, record in state["support"]["binaries"].items()
        for key in env_keys(name)
    }
    paths = set(tests) | set(bindings.values())
    identities = {path: runtime_identity(path) for path in sorted(paths)}
    version = subprocess.check_output(
        ["rustc", "-vV"], cwd=repo / "codex-rs", env=environment, text=True
    )
    hosts = [
        line.removeprefix("host: ")
        for line in version.splitlines()
        if line.startswith("host: ")
    ]
    require(
        len(hosts) == 1
        and hosts[0]
        and all(c.isalnum() or c in "_-" for c in hosts[0]),
        "Core runtime host triple is invalid",
    )
    require(
        not environment.get("CARGO_BUILD_TARGET"),
        "Core runtime target must be the compiled host",
    )
    runner_key = "CARGO_TARGET_" + hosts[0].upper().replace("-", "_") + "_RUNNER"
    require(
        not any(
            value
            for key, value in environment.items()
            if key.startswith("CARGO_TARGET_") and key.endswith("_RUNNER")
        ),
        "Core runtime refuses an inherited target runner",
    )
    prefix = label
    reports = output / "reports"
    reports.mkdir(exist_ok=True)
    metadata = reports / (prefix + "-runtime.json")
    wrapper = reports / (prefix + "-runtime.py")
    audit = reports / (prefix + "-runtime.jsonl")
    require(
        all(not p.exists() for p in (metadata, wrapper, audit)),
        "preserve the earlier Core runtime binding attempt",
    )
    payload = {
        "schema": "codex.hia.core-support-runtime.v2",
        "tests": tests,
        "selected_ids": selected,
        "bindings": bindings,
        "identities": identities,
        "inventory_sha256": selection["inventory_sha256"],
        "creation_mask": 0o077,
    }
    with metadata.open("x") as stream:
        json.dump(payload, stream, sort_keys=True)
        stream.write("\n")
    metadata.chmod(0o400)
    metadata_record = file_record(metadata)
    source = (
        "#!/usr/bin/python3\nMETADATA="
        + repr(str(metadata))
        + "\nMETADATA_SHA="
        + repr(metadata_record["sha256"])
        + "\nAUDIT="
        + repr(str(audit))
        + "\n"
        + _RUNTIME_BODY
    )
    with wrapper.open("x") as stream:
        stream.write(source)
    wrapper.chmod(0o500)
    environment[runner_key] = str(wrapper)
    state["runtime"] = {
        "metadata": metadata_record,
        "wrapper": file_record(wrapper),
        "audit": str(audit),
        "runner_key": runner_key,
        "tests": test_records,
        "selected_ids": selected,
    }


def complete_selection(retained):
    require(
        retained is not None and retained.get("status") == "passed",
        "Core runtime requires its complete current compiled custody",
    )
    result = retained["result"]
    inventory = result["inventory"]
    ids = result["compiled_test_ids"]
    require(
        file_record(inventory["path"])["sha256"] == inventory["sha256"]
        and ids
        and len(ids) == len(set(map(tuple, ids))),
        "Core complete inventory identity changed or contains duplicates",
    )
    data = json.loads(Path(inventory["path"]).read_text())
    suites = data.get("rust-suites", {})
    actual = sorted(
        [binary, name]
        for binary, suite in suites.items()
        for name in suite.get("testcases", {})
    )
    require(
        actual == sorted(ids),
        "Core runtime must select every compiled test exactly once",
    )
    return {
        "inventory": inventory["path"],
        "inventory_sha256": inventory["sha256"],
        "selected_test_ids": sorted(ids),
        "compiled_test_ids": sorted(ids),
    }


def admit_runtime(repo, config, environment, state, retained, output, label, run=None):
    recheck(repo, config, environment, state)
    selection = complete_selection(retained)
    bind_runtime(repo, environment, state, selection, output, label)
    return recheck(repo, config, environment, state, run=run)


def recheck_runtime(environment, runtime, completed):
    for key in ("metadata", "wrapper"):
        require(
            file_record(runtime[key]["path"]) == runtime[key],
            "Core runtime binding input changed",
        )
    require(
        environment.get(runtime["runner_key"]) == runtime["wrapper"]["path"],
        "Core runtime runner changed",
    )
    for row in runtime["tests"].values():
        require(file_record(row["path"]) == row, "Core compiled test binary changed")
    result = {
        "metadata": runtime["metadata"],
        "wrapper": runtime["wrapper"],
        "test_binary_count": len(runtime["tests"]),
        "tests": runtime["tests"],
        "completion_checked": completed,
    }
    if completed:
        path = Path(runtime["audit"])
        record = file_record(path)
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        require(
            file_record(path) == record,
            "Core runtime audit changed during verification",
        )
        require(
            rows
            and all(
                set(row)
                == {"binary", "case", "pid", "metadata_sha256", "creation_mask"}
                and type(row["pid"]) is int
                and row["pid"] > 0
                and row["metadata_sha256"] == runtime["metadata"]["sha256"]
                and type(row["creation_mask"]) is int
                and row["creation_mask"] == 0o077
                for row in rows
            ),
            "Core runtime audit is not bound to the selected metadata",
        )
        observed = [[row["binary"], row["case"]] for row in rows]
        require(
            sorted(observed) == runtime["selected_ids"]
            and len({tuple(row) for row in observed}) == len(observed),
            "Core runtime executions differ from the complete compiled selection",
        )
        result.update(audit=record, actual_bound_tests=len(observed))
    return result


def prepare_environment(environment, output, name):
    prepared = dict(environment)
    temp = Path(prepared["TMPDIR"]).resolve(strict=True)
    info = temp.lstat()
    require(
        stat.S_ISDIR(info.st_mode)
        and info.st_uid == os.geteuid()
        and stat.S_IMODE(info.st_mode) == 0o700
        and len(os.fsencode(temp)) <= 64,
        "Core fixture temporary directory must be private and short",
    )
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
    return prepared, {
        "socket_probe": str(pathname),
        "socket_bind": "passed",
        "temporary_device": temp.stat().st_dev,
        "dotslash_cache": str(cache),
        "inherited_binary_keys_cleared": sorted(cleared),
    }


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
        require(
            result.returncode == expected,
            "original zsh EXEC_WRAPPER precondition differs",
        )
        records.append(
            {
                "command": command,
                "returncode": result.returncode,
                "stdout": file_record(prefix.with_suffix(".stdout")),
                "stderr": file_record(prefix.with_suffix(".stderr")),
            }
        )
    return records


def retain_inputs(run, state, completed=False):
    """Include immutable helper evidence in the original final custody recheck."""
    paths = [row["path"] for row in state["support"]["binaries"].values()]
    paths += [state["support"]["cargo_messages"]["path"], state["zsh"]["path"]]
    runtime = state.get("runtime")
    if runtime is not None:
        paths += [runtime[key]["path"] for key in ("metadata", "wrapper")]
        if completed:
            paths.append(runtime["audit"])
    preserved = run.summary.setdefault("formal_input_identities", {})
    for path in paths:
        record = file_record(path)
        require(
            path not in preserved or preserved[path] == record,
            "Core retained helper evidence changed before final registration",
        )
        preserved[path] = record


def prepare_support(run, repo, native, config, environment, dependencies, label=None):
    name = label or ("native-" if native else "default-") + PACKAGE
    environment, state = dict(environment), {}

    def prepare(_):
        require(
            "CODEX_SKIP_BWRAP_BUILD" not in environment,
            "Core bubblewrap must use its real build, not the disabled stub",
        )
        configured_bwrap = environment.get("CODEX_BWRAP_SOURCE_DIR")
        require(
            configured_bwrap is None
            or Path(configured_bwrap).resolve(strict=True)
            == (repo / "codex-rs/vendor/bubblewrap").resolve(strict=True),
            "Core bubblewrap source override is outside the bound repository",
        )
        state["inputs"] = source_record(repo, config)
        prepared, record = prepare_environment(environment, run.output, name)
        environment.clear()
        environment.update(prepared)
        return {"inputs": state["inputs"], "temporary_environment": record}

    ready = run.stage(
        name + "-support-environment", depends=dependencies, check=prepare
    )

    def admit_zsh(item):
        path = Path(Path(item["stdout"]).read_text().strip())
        require(
            path.is_absolute()
            and path.resolve().is_relative_to(Path(environment["DOTSLASH_CACHE"])),
            "zsh fixture did not resolve inside this Core attempt",
        )
        state["zsh"] = file_record(path)
        require(
            state["zsh"]["sha256"] == ZSH_SHA256 and state["zsh"]["mode"] & 0o111,
            "zsh fixture differs from the original qualified Linux executable",
        )
        return {
            "binary": state["zsh"],
            "controls": zsh_controls(run, name, path, environment),
        }

    zsh = run.stage(
        name + "-zsh-fixture",
        ["dotslash", "--", "fetch", repo / "codex-rs/app-server/tests/suite/zsh"],
        cwd=repo,
        env=environment,
        depends=(ready,),
        check=admit_zsh,
    )

    def admit(item):
        admitted = admit_artifacts(
            repo, Path(environment["CARGO_TARGET_DIR"]), native, Path(item["stdout"])
        )
        state["support"] = freeze_artifacts(
            admitted, run.output / (name + "-support-binaries")
        )
        for binary, record in state["support"]["binaries"].items():
            for key in env_keys(binary):
                environment[key] = record["path"]
        retain_inputs(run, state)
        return state["support"]

    built = run.stage(
        name + "-support-build",
        support_command(native, Path(environment["CARGO_TARGET_DIR"])),
        cwd=repo / "codex-rs",
        env=environment,
        depends=(ready, zsh),
        check=admit,
    )
    return environment, dependencies + (ready, zsh, built), state


def recheck(repo, config, environment, state, completed=False, run=None):
    require(
        state.get("inputs") == source_record(repo, config),
        "Core source, lock, or configuration changed",
    )
    records = {}
    for name, expected in state["support"]["binaries"].items():
        actual = file_record(expected["path"])
        require(
            all(actual[key] == expected[key] for key in actual)
            and all(environment.get(key) == expected["path"] for key in env_keys(name)),
            "Core support binary bytes or runtime binding changed: " + name,
        )
        records[name] = actual
    require(
        file_record(state["zsh"]["path"]) == state["zsh"], "Core zsh fixture changed"
    )
    result = {"inputs_unchanged": True, "binaries": records, "zsh": state["zsh"]}
    if "runtime" in state:
        result["runtime"] = recheck_runtime(environment, state["runtime"], completed)
    else:
        require(not completed, "Core runtime binding was not prepared")
    if run is not None:
        retain_inputs(run, state, completed)
    return result


def replay_runtime(root, prefix, selection, built, post):
    """Recheck compact binding evidence after its execution host is unavailable."""
    require(
        prefix
        in {
            mode + "-" + PACKAGE + suffix
            for mode in ("default", "native")
            for suffix in ("", "-complete-support")
        }
        and type(built.get("native")) is bool
        and built["native"] == prefix.startswith("native-"),
        "Core transported owner mode differs",
    )
    cargo_log = root / "logs" / (prefix + "-support-build.stdout")
    cargo_record = file_record(cargo_log)
    require(
        all(
            cargo_record[key] == built["cargo_messages"][key]
            for key in ("bytes", "sha256")
        ),
        "Core transported Cargo message bytes changed",
    )
    messages = [
        json.loads(line) for line in cargo_log.read_text().splitlines() if line.strip()
    ]
    finished = [row for row in messages if row.get("reason") == "build-finished"]
    require(
        len(finished) == 1
        and messages[-1] is finished[0]
        and finished[0].get("success") is True,
        "Core transported helper build did not complete",
    )
    bwrap = [
        row
        for row in messages
        if row.get("reason") == "build-script-executed"
        and row.get("package_id", "").rsplit("#", 1)[-1].split("@", 1)[0]
        == "codex-bwrap"
    ]
    require(
        bwrap == [built["bwrap_build"]]
        and "bwrap_available" in bwrap[0].get("cfgs", []),
        "Core transported bubblewrap build receipt differs",
    )
    for name, original in built["cargo_binaries"].items():
        rows = [
            row
            for row in messages
            if row.get("reason") == "compiler-artifact"
            and row.get("target", {}).get("kind") == ["bin"]
            and row.get("target", {}).get("name") == name
        ]
        require(
            len(rows) == 1
            and rows[0].get("executable") == original["path"]
            and original["path"] in rows[0].get("filenames", [])
            and all(
                rows[0].get(key) == original[key]
                for key in ("package_id", "target", "features", "profile")
            ),
            "Core transported helper is not its actual Cargo artifact",
        )
    runtime = post.get("runtime", {})
    require(
        runtime.get("completion_checked") is True, "Core runtime completion is missing"
    )
    saved = {}
    for key, suffix in (("metadata", ".json"), ("wrapper", ".py"), ("audit", ".jsonl")):
        record = runtime[key]
        expected_name = prefix + "-runtime" + suffix
        require(
            Path(record["path"]).name == expected_name,
            "Core runtime evidence name differs",
        )
        path = root / "reports" / expected_name
        current = file_record(path)
        require(
            all(current[name] == record[name] for name in ("bytes", "sha256")),
            "Core transported runtime bytes changed: " + key,
        )
        saved[key] = path
    data = json.loads(saved["metadata"].read_text())
    require(
        data["schema"] == "codex.hia.core-support-runtime.v2"
        and type(data.get("creation_mask")) is int
        and data["creation_mask"] == 0o077
        and data["inventory_sha256"] == selection["inventory_sha256"]
        and data["selected_ids"] == selection["selected_test_ids"],
        "Core transported runtime selection differs",
    )
    require(
        set(built["binaries"]) == set(built["cargo_binaries"]) == set(SUPPORT),
        "Core frozen helper inventory is incomplete",
    )
    bindings = {}
    for name, copy in built["binaries"].items():
        original = built["cargo_binaries"][name]
        require(
            copy["path"] != original["path"]
            and copy["mode"] == 0o500
            and all(
                copy[key] == original[key]
                for key in (
                    "bytes",
                    "sha256",
                    "package_id",
                    "target",
                    "features",
                    "profile",
                )
            ),
            "Core frozen helper differs from its original Cargo artifact",
        )
        require(
            all(
                post["binaries"][name][key] == copy[key]
                for key in ("path", "bytes", "sha256", "mode")
            ),
            "Core frozen helper posthash differs",
        )
        for key in env_keys(name):
            bindings[key] = copy["path"]
    require(data["bindings"] == bindings, "Core transported helper bindings differ")
    inventory_name = Path(selection["inventory"]).name
    require(
        inventory_name
        in {
            prefix + "-compiled-custody.stdout",
            prefix + "-runtime-compiled-custody.stdout",
        },
        "Core transported inventory is not its admitted current stage",
    )
    inventory = root / "logs" / inventory_name
    require(
        file_record(inventory)["sha256"] == data["inventory_sha256"],
        "Core transported compiled inventory differs",
    )
    suites = json.loads(inventory.read_text())["rust-suites"]
    require(
        data["tests"] == {suite["binary-path"]: name for name, suite in suites.items()}
        and set(runtime["tests"]) == set(suites)
        and runtime["test_binary_count"] == len(suites),
        "Core transported compiled executable inventory differs",
    )
    for name, record in runtime["tests"].items():
        require(
            record["path"] == suites[name]["binary-path"]
            and record["bytes"] > 0
            and isinstance(record["sha256"], str)
            and len(record["sha256"]) == 64,
            "Core compiled executable identity receipt differs",
        )
    rows = [json.loads(line) for line in saved["audit"].read_text().splitlines()]
    require(
        rows
        and all(
            set(row) == {"binary", "case", "pid", "metadata_sha256", "creation_mask"}
            and type(row["pid"]) is int
            and row["pid"] > 0
            and row["metadata_sha256"] == runtime["metadata"]["sha256"]
            and type(row["creation_mask"]) is int
            and row["creation_mask"] == 0o077
            for row in rows
        ),
        "Core transported runtime audit binding differs",
    )
    observed = [[row["binary"], row["case"]] for row in rows]
    require(
        sorted(observed) == selection["selected_test_ids"]
        and len({tuple(row) for row in observed}) == len(observed)
        and runtime["actual_bound_tests"] == len(observed),
        "Core transported runtime executions differ from the complete compiled selection",
    )
    return {
        "actual_bound_tests": len(observed),
        "frozen_helpers": len(built["binaries"]),
    }
