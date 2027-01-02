"""Bind each Agentd writer profile to its actual source-built process fixtures."""
import hashlib
import json
import os
import shutil
import stat
import subprocess
from pathlib import Path
import agentd_fixture_inputs as fixture_inputs
PACKAGE="codex-hepta-agentd"
SUPPORT=("codex-hepta-agentd","codex")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_record(path):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode), "Agentd input is not a regular file: " + str(path))
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode")
    require(all(getattr(before, key) == getattr(after, key) for key in fields),
            "Agentd input changed while hashing: " + str(path))
    return {"path": str(path), "bytes": after.st_size, "sha256": digest.hexdigest(),
            "mode": stat.S_IMODE(after.st_mode)}


def env_keys(name):
    return sorted({"CARGO_BIN_EXE_" + name, "CARGO_BIN_EXE_" + name.replace("-", "_")})


def freeze_artifacts(admitted, directory):
    """Keep admitted production helpers independent of later Cargo test builds."""
    directory.mkdir(mode=0o700)
    frozen = {}
    for name, original in admitted["binaries"].items():
        source = Path(original["path"])
        before = file_record(source)
        require(all(before[key] == original[key]
                    for key in ("path", "bytes", "sha256", "mode")),
                "Agentd Cargo artifact changed before freezing: " + name)
        destination = directory / name
        with source.open("rb") as reader, destination.open("xb") as writer:
            shutil.copyfileobj(reader, writer, 1024 * 1024)
        destination.chmod(0o500)
        copied = file_record(destination)
        after = file_record(source)
        require(copied["bytes"] == original["bytes"] and copied["sha256"] == original["sha256"]
                and all(after[key] == original[key]
                        for key in ("path", "bytes", "sha256", "mode")),
                "Agentd Cargo artifact changed while freezing: " + name)
        frozen[name] = {**original, **copied}
    return {**admitted, "cargo_binaries": admitted["binaries"], "binaries": frozen}


def runtime_identity(path):
    info = Path(path).lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_mode & 0o111,
            "Agentd runtime input is not a regular executable")
    return [getattr(info, key) for key in
            ("st_dev", "st_ino", "st_size", "st_mode", "st_mtime_ns", "st_ctime_ns")]


_RUNTIME_BODY = r'''
import fcntl,hashlib,json,os,sys
from pathlib import Path
def require(condition, message):
    if not condition: raise RuntimeError(message)
raw=Path(METADATA).read_bytes()
require(hashlib.sha256(raw).hexdigest()==METADATA_SHA,"Agentd runtime metadata changed")
data=json.loads(raw)
require(type(data.get("creation_mask")) is int and data["creation_mask"]==0o077,
        "Agentd runtime private creation mask differs")
os.umask(data["creation_mask"])
creation_mask=os.umask(data["creation_mask"])
require(creation_mask==0o077,"Agentd runtime private creation mask was not applied")
require(len(sys.argv)>1,"Agentd runner needs its compiled test executable")
binary=str(Path(sys.argv[1]).resolve(strict=True))
require(binary in data["tests"],"Agentd runner received an unadmitted test executable")
for path, expected in data["identities"].items():
    info=Path(path).lstat()
    actual=[getattr(info,key) for key in ("st_dev","st_ino","st_size","st_mode","st_mtime_ns","st_ctime_ns")]
    require(actual==expected,"Agentd runtime executable identity changed")
# FIXTURE_CHECK
arguments=sys.argv[2:]
suite=data["tests"][binary]
if "--exact" in arguments:
    cases=[argument for argument in arguments if not argument.startswith("-")]
    flags=[argument for argument in arguments if argument.startswith("-")]
    require(len(cases)==1 and [suite,cases[0]] in data["selected_ids"],
            "Agentd runner received an unadmitted exact test")
    require(flags.count("--exact")==1 and len(flags)==len(set(flags))
            and all(flag in {"--exact","--nocapture","--ignored","--include-ignored",
                             "--show-output","--quiet","-q"} for flag in flags),
            "Agentd runner received an unreviewed exact invocation")
    row={"binary":suite,"case":cases[0],"pid":os.getpid(),"metadata_sha256":METADATA_SHA,
         "creation_mask":creation_mask}
    fd=os.open(AUDIT,os.O_WRONLY|os.O_APPEND|os.O_CREAT|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX)
        payload=(json.dumps(row,sort_keys=True)+"\n").encode()
        require(os.write(fd,payload)==len(payload),"Agentd runtime audit write was incomplete")
    finally: os.close(fd)
else:
    normalized=[]
    index=0
    while index<len(arguments):
        flag=arguments[index]
        if flag=="--format":
            require(index+1<len(arguments) and arguments[index+1]=="terse",
                    "Agentd runner received an unreviewed list format")
            normalized.append("--format=terse")
            index+=2
        else:
            normalized.append(flag)
            index+=1
    require(normalized and normalized.count("--list")==1
            and len(normalized)==len(set(normalized))
            and all(flag in {"--list","--format=terse","--ignored","--include-ignored"}
                    for flag in normalized),"Agentd runner received an unreviewed invocation")
environment=os.environ.copy()
environment.update(data["bindings"])
os.execve(binary,[binary,*arguments],environment)
'''.replace("# FIXTURE_CHECK", fixture_inputs.RUNTIME_CHECK)


def bind_runtime(repo, environment, state, selection, output):
    """Bind helpers after nextest installs its own CARGO_BIN_EXE variables."""
    fixture_record = state["support"]["fixture_inputs"]
    fixture_inputs.recheck(fixture_record, environment)
    inventory = Path(selection["inventory"])
    require(file_record(inventory)["sha256"] == selection["inventory_sha256"],
            "Agentd compiled test inventory changed")
    suites = json.loads(inventory.read_text())["rust-suites"]
    tests, test_records = {}, {}
    for binary, suite in suites.items():
        executable = Path(suite["binary-path"]).resolve(strict=True)
        record = file_record(executable)
        require(record["bytes"] > 0 and record["mode"] & 0o111
                and str(executable) not in tests, "Agentd compiled test executable is invalid")
        tests[str(executable)] = binary
        test_records[binary] = record
    selected = selection["selected_test_ids"]
    require(selected and all(binary in suites for binary, _ in selected),
            "Agentd runtime selection lacks a compiled binary")
    bindings = {key: record["path"] for name, record in state["support"]["binaries"].items()
                for key in env_keys(name)}
    bindings["HEPTA_COGNITIVE_TEST_CODEX_EXE"] = state["support"]["binaries"]["codex"]["path"]
    # Only test and helper paths are executables. Fixture bindings also contain
    # a JSON input, its SHA256 and a directory; none is an executable artifact.
    paths = set(tests) | {record["path"] for record in state["support"]["binaries"].values()}
    identities = {path: runtime_identity(path) for path in sorted(paths)}
    bindings.update(fixture_record["environment"])
    version = subprocess.check_output(["rustc", "-vV"], cwd=repo / "codex-rs",
                                      env=environment, text=True)
    hosts = [line.removeprefix("host: ") for line in version.splitlines() if line.startswith("host: ")]
    require(len(hosts) == 1 and hosts[0] and all(c.isalnum() or c in "_-" for c in hosts[0]),
            "Agentd runtime host triple is invalid")
    require(not environment.get("CARGO_BUILD_TARGET"), "Agentd runtime target must be the compiled host")
    runner_key = "CARGO_TARGET_" + hosts[0].upper().replace("-", "_") + "_RUNNER"
    require(not any(value for key, value in environment.items()
                    if key.startswith("CARGO_TARGET_") and key.endswith("_RUNNER")),
            "Agentd runtime refuses an inherited target runner")
    prefix = ("native-" if state["support"]["native"] else "default-") + PACKAGE + "-" + selection["profile"]
    reports = output / "reports"
    reports.mkdir(exist_ok=True)
    metadata = reports / (prefix + "-runtime.json")
    wrapper = reports / (prefix + "-runtime.py")
    audit = reports / (prefix + "-runtime.jsonl")
    require(all(not p.exists() for p in (metadata, wrapper, audit)),
            "preserve the earlier Agentd runtime binding attempt")
    payload = {"schema": "codex.hia.agentd-process-runtime.v1", "tests": tests,
               "selected_ids": selected, "bindings": bindings, "identities": identities,
               "inventory_sha256": selection["inventory_sha256"], "creation_mask": 0o077,
               "consumer_profile": selection["profile"], "native": state["support"]["native"],
               "fixture_inputs": fixture_inputs.runtime_snapshot(fixture_record)}
    with metadata.open("x") as stream:
        json.dump(payload, stream, sort_keys=True)
        stream.write("\n")
    metadata.chmod(0o400)
    metadata_record = file_record(metadata)
    source = ("#!/usr/bin/python3\nMETADATA=" + repr(str(metadata)) + "\nMETADATA_SHA="
              + repr(metadata_record["sha256"]) + "\nAUDIT=" + repr(str(audit)) + "\n" + _RUNTIME_BODY)
    with wrapper.open("x") as stream:
        stream.write(source)
    wrapper.chmod(0o500)
    environment[runner_key] = str(wrapper)
    state["runtime"] = {"metadata": metadata_record, "wrapper": file_record(wrapper),
                        "audit": str(audit), "runner_key": runner_key, "tests": test_records,
                        "selected_ids": selected}


def recheck_runtime(environment, runtime, completed):
    for key in ("metadata", "wrapper"):
        require(file_record(runtime[key]["path"]) == runtime[key], "Agentd runtime binding input changed")
    require(environment.get(runtime["runner_key"]) == runtime["wrapper"]["path"],
            "Agentd runtime runner changed")
    for row in runtime["tests"].values():
        require(file_record(row["path"]) == row, "Agentd compiled test binary changed")
    result = {"metadata": runtime["metadata"], "wrapper": runtime["wrapper"],
              "test_binary_count": len(runtime["tests"]), "tests": runtime["tests"],
              "completion_checked": completed}
    if completed:
        path = Path(runtime["audit"])
        record = file_record(path)
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        require(file_record(path) == record, "Agentd runtime audit changed during verification")
        require(rows and all(set(row) == {"binary", "case", "pid", "metadata_sha256", "creation_mask"}
                            and type(row["pid"]) is int and row["pid"] > 0
                            and row["metadata_sha256"] == runtime["metadata"]["sha256"]
                             and type(row["creation_mask"]) is int and row["creation_mask"] == 0o077 for row in rows),
                "Agentd runtime audit is not bound to the selected metadata")
        observed = [[row["binary"], row["case"]] for row in rows]
        require(sorted(observed) == runtime["selected_ids"]
                and len({tuple(row) for row in observed}) == len(observed),
                "Agentd runtime executions differ from the complete compiled selection")
        result.update(audit=record, actual_bound_tests=len(observed))
    return result


def replay_runtime(root, prefix, selection, built, post):
    """Recheck compact binding evidence after its execution host is unavailable."""
    runtime = post.get("runtime", {})
    require(runtime.get("completion_checked") is True, "Agentd runtime completion is missing")
    saved = {}
    for key, suffix in (("metadata", ".json"), ("wrapper", ".py"), ("audit", ".jsonl")):
        record = runtime[key]
        expected_name = prefix + "-runtime" + suffix
        require(Path(record["path"]).name == expected_name, "Agentd runtime evidence name differs")
        path = root / "reports" / expected_name
        current = file_record(path)
        require(all(current[name] == record[name] for name in ("bytes", "sha256")),
                "Agentd transported runtime bytes changed: " + key)
        saved[key] = path
    data = json.loads(saved["metadata"].read_text())
    require(data["schema"] == "codex.hia.agentd-process-runtime.v1"
            and type(data.get("creation_mask")) is int and data["creation_mask"] == 0o077
            and data["consumer_profile"] == selection["profile"] == built["consumer_profile"]
            and data["native"] is built["native"]
            and data["inventory_sha256"] == selection["inventory_sha256"]
            and data["selected_ids"] == selection["selected_test_ids"],
            "Agentd transported runtime selection differs")
    require(set(built["binaries"]) == set(built["cargo_binaries"]) == set(SUPPORT),
            "Agentd frozen helper inventory is incomplete")
    bindings = {}
    for name, copy in built["binaries"].items():
        original = built["cargo_binaries"][name]
        require(copy["path"] != original["path"] and copy["mode"] == 0o500
                and all(copy[key] == original[key] for key in
                        ("bytes", "sha256", "package_id", "target", "features", "profile")),
                "Agentd frozen helper differs from its original Cargo artifact")
        require(all(post["binaries"][name][key] == copy[key]
                    for key in ("path", "bytes", "sha256", "mode")),
                "Agentd frozen helper posthash differs")
        for key in env_keys(name):
            bindings[key] = copy["path"]
    bindings["HEPTA_COGNITIVE_TEST_CODEX_EXE"] = built["binaries"]["codex"]["path"]
    fixture_inputs.replay(root, built["fixture_inputs"], post["fixture_inputs"])
    bindings.update(built["fixture_inputs"]["environment"])
    require(data["fixture_inputs"] == fixture_inputs.runtime_snapshot(built["fixture_inputs"]),
            "Agentd transported fixture runtime binding differs")
    require(data["bindings"] == bindings, "Agentd transported helper bindings differ")
    inventory = root / "logs" / (prefix + "-selection.stdout")
    require(file_record(inventory)["sha256"] == data["inventory_sha256"],
            "Agentd transported compiled inventory differs")
    suites = json.loads(inventory.read_text())["rust-suites"]
    require(data["tests"] == {suite["binary-path"]: name for name, suite in suites.items()}
            and set(runtime["tests"]) == set(suites)
            and runtime["test_binary_count"] == len(suites),
            "Agentd transported compiled executable inventory differs")
    for name, record in runtime["tests"].items():
        require(record["path"] == suites[name]["binary-path"] and record["bytes"] > 0
                and isinstance(record["sha256"], str) and len(record["sha256"]) == 64,
                "Agentd compiled executable identity receipt differs")
    rows = [json.loads(line) for line in saved["audit"].read_text().splitlines()]
    require(rows and all(set(row) == {"binary", "case", "pid", "metadata_sha256", "creation_mask"}
                        and type(row["pid"]) is int and row["pid"] > 0
                        and row["metadata_sha256"] == runtime["metadata"]["sha256"]
                             and type(row["creation_mask"]) is int and row["creation_mask"] == 0o077 for row in rows),
            "Agentd transported runtime audit binding differs")
    observed = [[row["binary"], row["case"]] for row in rows]
    require(sorted(observed) == selection["selected_test_ids"]
            and len({tuple(row) for row in observed}) == len(observed)
            and runtime["actual_bound_tests"] == len(observed),
            "Agentd transported runtime executions differ from the complete compiled selection")
    return {"actual_bound_tests": len(observed), "frozen_helpers": len(built["binaries"])}


UNITS = {
    "codex-hepta-agentd": "hepta-agentd",
    "codex-app-server": "app-server",
    "codex-hepta-neuron": "hepta-neuron",
    "codex-hepta-memory": "hepta-memory",
    "codex-hepta-learning-ledger": "hepta-learning-ledger",
    "codex-hepta-learning-artifacts": "hepta-learning-artifacts",
    "codex-utils-hia-native": "utils/hia-native",
}

def expected_features(profile, native):
    require(profile in ("production", "read-only", "qualification")
            and type(native) is bool, "invalid Agentd profile or mode")
    features = set() if profile == "read-only" else {"default", "production-cognitive-write"}
    if profile == "qualification":
        features.add("qualification-cognitive-write")
    if native:
        features.add("hia-native")
    return features

def build_command(profile, native):
    expected_features(profile, native)
    command = ["cargo", "build", "--locked", "-p", PACKAGE, "--bin", PACKAGE,
               "--message-format=json"]
    if profile == "read-only":
        command.append("--no-default-features")
    if profile == "qualification":
        command.extend(["--features", PACKAGE + "/qualification-cognitive-write"])
    if native:
        command.extend(["--features", PACKAGE + "/hia-native"])
    return command

def artifact_inventory(repo, profile, native, messages):
    finished = [row for row in messages if row.get("reason") == "build-finished"]
    require(len(finished) == 1 and messages[-1] is finished[0]
            and finished[0].get("success") is True, "Agentd support Cargo build failed")
    units = {package: [] for package in UNITS}
    binaries = []
    for row in messages:
        if row.get("reason") != "compiler-artifact":
            continue
        manifest = Path(row.get("manifest_path") or "")
        for package, relative in UNITS.items():
            if manifest != repo / "codex-rs" / relative / "Cargo.toml":
                continue
            features = row.get("features")
            require(isinstance(features, list) and len(features) == len(set(features))
                    and all(isinstance(value, str) for value in features),
                    "invalid Agentd dependency feature receipt")
            require(row.get("profile", {}).get("test") is False,
                    "Agentd process helper was built as a test target")
            if package == PACKAGE:
                require(set(features) == expected_features(profile, native),
                        "Agentd process helper profile differs")
            else:
                require(not any(value.startswith("qualification") for value in features),
                        "Agentd process helper acquired a qualification dependency")
                require(("hia-native" in features) is native,
                        "Agentd process helper native dependency closure differs")
            source = Path(row.get("target", {}).get("src_path") or "")
            require(source.is_absolute() and source.resolve().is_relative_to(manifest.parent.resolve()),
                    "Agentd dependency source is outside its package")
            units[package].append({key: row.get(key) for key in
                                  ("package_id", "manifest_path", "target", "features", "profile")})
            if package == PACKAGE and row["target"].get("kind") == ["bin"]:
                require(row["target"].get("name") == PACKAGE, "unexpected Agentd executable")
                binaries.append(row)
    require(all(units[package] for package in set(UNITS) - {"codex-utils-hia-native"})
            and bool(units["codex-utils-hia-native"]) is native,
            "Agentd support omitted its actual dependency closure")
    require(len(binaries) == 1, "Agentd support needs one actual executable artifact")
    return units, binaries[0]


def admit_binary(repo, target, profile, native, log):
    messages = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
    units, artifact = artifact_inventory(repo, profile, native, messages)
    binary = Path(artifact.get("executable") or "")
    require(target.is_absolute() and binary.is_absolute()
            and binary.resolve().is_relative_to(target.resolve())
            and str(binary) in artifact.get("filenames", []) and os.access(binary, os.X_OK),
            "Agentd support executable is not in the exclusive target")
    record = file_record(binary)
    require(record["bytes"] > 0 and record["mode"] & 0o111, "empty Agentd process fixture")
    inputs = {str(path): file_record(path)["sha256"] for path in
              [repo / "codex-rs/Cargo.lock", log,
               *(repo / "codex-rs" / rel / "Cargo.toml" for rel in UNITS.values())]}
    return {"schema": "codex.hia.agentd-process-build.v1", "consumer_profile": profile,
            "native": native, "source_root": str(repo), "features": sorted(expected_features(profile, native)),
            "binaries": {PACKAGE: {**record, **{key: artifact.get(key) for key in
                                  ("package_id", "target", "features", "profile", "fresh")}}},
            "units": units, "input_hashes": inputs, "cargo_messages": file_record(log)}

def bind_cli(state, cli_receipt, cli_log):
    from runtime_test_support import admit_codex_cli
    admit_codex_cli(cli_receipt, state["support"]["native"])
    messages = [json.loads(line) for line in cli_log.read_text().splitlines() if line.strip()]
    artifacts = [row for row in messages if row.get("reason") == "compiler-artifact"
                 and row.get("target", {}).get("kind") == ["bin"]
                 and row.get("target", {}).get("name") == "codex"]
    require(len(artifacts) == 1, "Agentd CLI receipt lacks its actual Cargo artifact")
    artifact = artifacts[0]
    require(artifact.get("executable") == cli_receipt["cargo_executable"]
            and artifact.get("features") == cli_receipt["features"]
            and artifact.get("profile", {}).get("test") is False,
            "Agentd CLI receipt differs from Cargo")
    original = file_record(cli_receipt["cargo_executable"])
    snapshot = file_record(cli_receipt["executable"])
    require(original["sha256"] == snapshot["sha256"] == cli_receipt["sha256"],
            "Agentd CLI executable or snapshot changed")
    destination = Path(state["support"]["binaries"][PACKAGE]["path"]).parent / "codex"
    with Path(snapshot["path"]).open("rb") as source, destination.open("xb") as target:
        shutil.copyfileobj(source, target, 1024 * 1024)
    destination.chmod(0o500)
    frozen = file_record(destination)
    require(frozen["sha256"] == snapshot["sha256"] and frozen["bytes"] == snapshot["bytes"]
            and file_record(snapshot["path"]) == snapshot
            and file_record(original["path"]) == original,
            "Agentd CLI changed while freezing its per-profile copy")
    details = {key: artifact.get(key) for key in ("package_id", "target", "features", "profile")}
    state["support"]["binaries"]["codex"] = {**frozen, **details}
    state["support"]["cargo_binaries"]["codex"] = {**original, **details}
    state["cli_receipt"] = cli_receipt


def recheck_support(state, environment, completed=False):
    built = state["support"]
    for path, expected in built["input_hashes"].items():
        require(file_record(path)["sha256"] == expected, "Agentd support input changed")
    binaries = {}
    for name, expected in built["binaries"].items():
        actual = file_record(expected["path"])
        require(all(actual[key] == expected[key] for key in actual),
                "Agentd process fixture changed: " + name)
        binaries[name] = actual
    result = {"inputs_unchanged": True, "binaries": binaries,
              "consumer_profile": built["consumer_profile"], "native": built["native"]}
    result["fixture_inputs"] = fixture_inputs.recheck(built["fixture_inputs"], environment)
    if "runtime" in state:
        result["runtime"] = recheck_runtime(environment, state["runtime"], completed)
    return result

def replay_support(root, prefix, selection, built, post, cargo_log):
    """Re-admit transported records without opening old host executable paths."""
    require(built["schema"] == "codex.hia.agentd-process-build.v1"
            and built["consumer_profile"] == selection["profile"]
            and post["consumer_profile"] == built["consumer_profile"]
            and post["native"] is built["native"]
            and built["features"] == sorted(expected_features(selection["profile"], built["native"])),
            "Agentd transported process profile differs")
    current = file_record(cargo_log)
    require(all(current[key] == built["cargo_messages"][key] for key in ("bytes", "sha256")),
            "Agentd transported Cargo artifact messages changed")
    messages = [json.loads(line) for line in Path(cargo_log).read_text().splitlines() if line.strip()]
    units, artifact = artifact_inventory(Path(built["source_root"]), selection["profile"],
                                          built["native"], messages)
    require(units == built["units"], "Agentd transported dependency receipt differs")
    original = built["cargo_binaries"][PACKAGE]
    require(original["path"] == artifact["executable"]
            and all(original[key] == artifact[key] for key in
                    ("package_id", "target", "features", "profile")),
            "Agentd transported executable artifact differs")
    return replay_runtime(root, prefix, selection, built, post)


def native_cli_cargo_log(cli):
    """Bind the native CLI Cargo log to its admitted production policy receipt."""
    expected = cli["result"]["native_policy"]["actual_cargo_log"]
    cargo_log = Path(expected["path"])
    actual = file_record(cargo_log)
    require(cargo_log.is_absolute()
            and all(actual[key] == expected[key] for key in ("path", "bytes", "sha256"))
            and cli["result"]["input_hashes"].get(str(cargo_log)) == expected["sha256"],
            "Agentd native CLI Cargo log differs from its policy receipt")
    return cargo_log


def prepare_profile(run, repo, native, profile, environment, dependencies, cli, selection):
    """Build and bind the actual process fixtures for one selected writer profile."""
    require(selection["profile"] == profile, "Agentd process selection profile differs")
    name = ("native-" if native else "default-") + PACKAGE + "-" + profile
    environment = dict(environment)
    target = Path(environment["CARGO_TARGET_DIR"])
    state = {}
    built = run.stage(name + "-support-build", build_command(profile, native),
        cwd=repo / "codex-rs", env=environment, depends=dependencies,
        check=lambda row: admit_binary(repo, target, profile, native, Path(row["stdout"])))
    def freeze(_):
        directory = run.output / "agentd-process-support"
        directory.mkdir(mode=0o700, exist_ok=True)
        state["support"] = freeze_artifacts(built["result"], directory / name)
        cargo_log = Path(cli["stdout"])
        if native:
            cargo_log = native_cli_cargo_log(cli)
        bind_cli(state, cli["result"], cargo_log)
        state["support"]["fixture_inputs"] = fixture_inputs.prepare(repo, environment, run.output, name)
        return state["support"]
    frozen = run.stage(name + "-support-freeze", depends=(built, cli), check=freeze)
    def bind(_):
        bind_runtime(repo, environment, state, selection, run.output)
        return recheck_support(state, environment)
    admitted = run.stage(name + "-runtime-binding", depends=(frozen,), check=bind)
    state["admitted"] = admitted
    return environment, (*dependencies, admitted), state


def finish_profile(run, name, environment, state, result):
    """Retain physical input failures even when the owner test itself failed."""
    post = run.stage(name + "-support-posthash", depends=(state["admitted"],),
        check=lambda _: recheck_support(state, environment, result["status"] == "passed"))
    if post["status"] != "passed" and result["status"] == "passed":
        result.update(status="failed",
            error="Agentd physical process binding failed its post-execution admission")
        run.save()
    return post
