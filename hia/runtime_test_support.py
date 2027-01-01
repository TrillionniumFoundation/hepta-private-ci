"""Build and bind the real executables and fault fixtures used by owner tests."""
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import tomllib


PACKAGE = "codex-hepta-runtime"
SOURCE = "qualification/cell-split-combined-20261209/directory_fsync_fault.c"
SOURCE_SHA256 = "82c6e009585de1cb1a05434c3b3703068d3633117a50da0ca4d22c0398b85065"
CLI_PACKAGE = "codex-cli"
CLI_ENVIRONMENT = "HEPTA_COGNITIVE_TEST_CODEX_EXE"
CLI_MANIFEST = "codex-rs/cli/Cargo.toml"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def codex_cli_command(native):
    command = ["cargo", "build", "--locked", "-p", CLI_PACKAGE, "--bin", "codex",
               "--message-format=json"]
    if native:
        command.extend(["--features", CLI_PACKAGE + "/hia-native"])
    return command


def bind_codex_cli(repo, log, target, native, snapshot):
    """Accept the actual Cargo bin artifact, then preserve it across feature builds."""
    manifest = (repo / CLI_MANIFEST).resolve(strict=True)
    declared = tomllib.loads(manifest.read_text())
    require(declared.get("package", {}).get("name") == CLI_PACKAGE
            and any(row.get("name") == "codex" for row in declared.get("bin", []))
            and "hia-native" in declared.get("features", {}),
            "Codex CLI fixture package or feature changed")
    messages = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
    require([row.get("success") for row in messages if row.get("reason") == "build-finished"] == [True],
            "Codex CLI Cargo build did not finish successfully")
    artifacts = [row for row in messages if row.get("reason") == "compiler-artifact"
                 and row.get("target", {}).get("name") == "codex"
                 and row.get("target", {}).get("kind") == ["bin"]]
    require(len(artifacts) == 1, "Codex CLI build requires exactly one executable artifact")
    artifact = artifacts[0]
    features = artifact.get("features")
    require(artifact.get("manifest_path") == str(manifest)
            and artifact.get("profile", {}).get("test") is False,
            "Codex CLI artifact is not the current production binary")
    require(isinstance(features, list) and all(isinstance(name, str) for name in features)
            and len(set(features)) == len(features)
            and ("hia-native" in features) is native,
            "Codex CLI artifact feature mode differs")
    server_manifest = (repo / "codex-rs/app-server/Cargo.toml").resolve(strict=True)
    server_artifacts = [row for row in messages if row.get("reason") == "compiler-artifact"
                        and row.get("manifest_path") == str(server_manifest)
                        and row.get("target", {}).get("name") == "codex_app_server"
                        and row.get("target", {}).get("kind") == ["lib"]]
    require(len(server_artifacts) == 1,
            "Codex CLI build requires exactly one current AppServer library artifact")
    server = server_artifacts[0]
    server_features = server.get("features")
    require(server.get("profile", {}).get("test") is False
            and isinstance(server_features, list)
            and all(isinstance(name, str) for name in server_features)
            and len(set(server_features)) == len(server_features)
            and ("hia-native" in server_features) is native,
            "Codex CLI AppServer artifact feature mode differs")
    path = Path(artifact.get("executable") or "")
    require(target.is_absolute() and path.is_absolute() and path.is_file() and not path.is_symlink()
            and path.resolve().is_relative_to(target.resolve(strict=True))
            and str(path) in artifact.get("filenames", []) and os.access(path, os.X_OK),
            "Codex CLI artifact must be an executable in this run's Cargo target")
    expected = digest(path)
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    with path.open("rb") as source, snapshot.open("xb") as destination:
        shutil.copyfileobj(source, destination)
    snapshot.chmod(0o755)
    require(digest(snapshot) == expected == digest(path),
            "Codex CLI executable changed while preserving its artifact")
    bindings = {str(file): digest(file) for file in
                (manifest, server_manifest, repo / "codex-rs/Cargo.lock", log, snapshot)}
    return {"schema": "codex.hia.agentd-cli-fixture.v1", "package": CLI_PACKAGE,
            "mode": "native" if native else "default", "features": features,
            "app_server_features": server_features,
            "cargo_executable": str(path), "executable": str(snapshot),
            "sha256": expected, "cargo_fresh": artifact.get("fresh"),
            "input_hashes": bindings}


def admit_codex_cli(receipt, native):
    require(receipt.get("schema") == "codex.hia.agentd-cli-fixture.v1"
            and receipt.get("package") == CLI_PACKAGE
            and receipt.get("mode") == ("native" if native else "default")
            and ("hia-native" in receipt.get("features", [])) is native,
            "unbound Codex CLI fixture")
    executable = Path(receipt["executable"])
    require(executable.is_absolute() and executable.is_file() and not executable.is_symlink()
            and os.access(executable, os.X_OK)
            and receipt.get("input_hashes", {}).get(str(executable)) == receipt.get("sha256"),
            "Codex CLI fixture executable identity differs")
    require(all(digest(Path(path)) == expected for path, expected in receipt["input_hashes"].items()),
            "Codex CLI fixture inputs changed during Agentd qualification")
    return {"executable": str(executable), "sha256": receipt["sha256"], "unchanged": True}


def cli_file_binding(path):
    path = Path(path)
    require(path.is_absolute() and path.is_file() and not path.is_symlink(),
            "native CLI policy input must be an actual regular file")
    path = path.resolve(strict=True)
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": digest(path)}


def native_cli_rustc(item):
    lines = Path(item["stdout"]).read_text().splitlines()
    require(len(lines) == 1 and lines[0] and len(lines[0]) <= 4096,
            "native CLI rustc sysroot response differs")
    sysroot = Path(lines[0])
    require(sysroot.is_absolute() and sysroot.is_dir(), "native CLI sysroot must be absolute")
    rustc = (sysroot / "bin/rustc").resolve(strict=True)
    require(os.access(rustc, os.X_OK), "native CLI compiler is not executable")
    return {"sysroot": str(sysroot.resolve(strict=True)), "compiler": cli_file_binding(rustc)}


def native_cli_configuration(report, repo, compiler, config, receipts):
    value = json.loads(report.read_text())
    expected_env = {"RUSTC_WRAPPER": str(repo / "hia/similar_policy.py"),
                    "CODEX_HIA_SIMILAR_POLICY_CONFIG": str(config)}
    require(value.get("schema") == "codex.hia.unified-policy-configuration.v1"
            and value.get("passed") is True
            and value.get("actual_compiler_artifacts_qualified") is False
            and value.get("environment") == expected_env
            and value.get("compiler") == compiler == cli_file_binding(compiler["path"])
            and value.get("config") == cli_file_binding(config)
            and value.get("receipt_root") == str(receipts)
            and value.get("supported_modes") == [0, 1]
            and all(type(mode) is int for mode in value["supported_modes"])
            and value.get("mixed_policy_qualified") is False
            and value.get("lto_qualified") is False,
            "native CLI policy configuration identity differs")
    sources = value.get("source_inputs")
    require(isinstance(sources, list) and sources
            and len({row["path"] for row in sources}) == len(sources)
            and all(cli_file_binding(row["path"]) == row for row in sources)
            and str(repo / "hia/runtime_test_support.py") in {row["path"] for row in sources},
            "native CLI policy source footprint differs")
    return {**value, "report": cli_file_binding(report)}


def retain_cli_policy_artifact(row, directory):
    source = Path(row["path"])
    require(cli_file_binding(source) == row, "native CLI policy artifact changed before retention")
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / (row["sha256"] + "-" + source.name)
    if not destination.exists():
        with source.open("rb") as original, destination.open("xb") as retained:
            shutil.copyfileobj(original, retained)
            retained.flush()
            os.fsync(retained.fileno())
        for folder in (directory, directory.parent):
            descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
    copy = cli_file_binding(destination)
    require(copy["bytes"] == row["bytes"] and copy["sha256"] == row["sha256"]
            and cli_file_binding(source) == row,
            "native CLI policy artifact retention differs")
    return {"original": row, "preserved": copy}


def bind_native_cli_policy(item, built, configured, snapshot):
    """Accept the original wrapper's actual Cargo admission, then retain its evidence."""
    report = json.loads(Path(item["stdout"]).read_text())
    require(report.get("schema") == "codex.hia.similar-policy-cache-admission.v1"
            and report.get("passed") is True
            and report.get("cargo_log") == cli_file_binding(Path(built["stdout"])),
            "native CLI policy admission selected another Cargo invocation")
    artifacts = report.get("consumer_artifacts")
    require(isinstance(artifacts, list) and artifacts
            and all(type(row.get("policy_mode")) is int and row["policy_mode"] in (0, 1)
                    for row in artifacts),
            "native CLI policy admission did not verify same-policy compiler artifacts")
    retained = [retain_cli_policy_artifact(row[key], snapshot.parent / "policy-artifacts")
                for row in artifacts for key in ("actual_cargo_artifact", "selected_extern")]
    configuration = configured["result"]
    rows = [configuration["report"], configuration["config"], configuration["compiler"],
            cli_file_binding(Path(item["stdout"])), *configuration["source_inputs"],
            *(row["preserved"] for row in retained)]
    require(all(cli_file_binding(row["path"]) == row for row in rows),
            "native CLI policy evidence changed during admission")
    result = {**built["result"], "input_hashes": dict(built["result"]["input_hashes"])}
    result["input_hashes"].update({row["path"]: row["sha256"] for row in rows})
    result["native_policy"] = {"schema": report["schema"], "passed": True,
                               "configuration": configuration["report"],
                               "admission": cli_file_binding(Path(item["stdout"])),
                               "actual_cargo_log": report["cargo_log"],
                               "retained_compiler_artifacts": retained,
                               "receipt_root": configuration["receipt_root"]}
    return result


def prepare_codex_cli(run, repo, native, environment, dependencies, *, consumer="agentd"):
    require(consumer in ("agentd", "worker"), "unknown Codex CLI fixture consumer")
    mode = "native" if native else "default"
    env = dict(environment)
    env.pop(CLI_ENVIRONMENT, None)
    snapshot = run.output / (consumer + "-codex") / mode / "codex"
    prefix = mode + "-" + consumer + "-codex"
    configured = None
    if native:
        # Use the original policy configurator and compiler wrapper. Arithmetic
        # policy remains determined by actual compiler receipts and probes.
        for name in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "CODEX_HIA_SIMILAR_POLICY_CONFIG"):
            env.pop(name, None)
        compiler = run.stage(prefix + "-rustc-sysroot",
            [env.get("RUSTC", "rustc"), "--print", "sysroot"],
            cwd=repo / "codex-rs", env=env, depends=dependencies, check=native_cli_rustc)
        output = (run.output / "native-codex-policy").resolve()
        config, receipts = output / "config.json", output / "compiler-receipts"
        report = snapshot.parent / "policy-configuration.json"
        command = None
        if compiler["status"] == "passed":
            actual = compiler["result"]["compiler"]
            env["RUSTC"] = actual["path"]
            command = [sys.executable, repo / "hia/prepare_unified_diff_policy.py",
                       "--repo", repo, "--rustc", actual["path"], "--config", config,
                       "--receipt-root", receipts, "--bind-input", repo / "hia/runtime_test_support.py",
                       "--report", report]
        configured = run.stage(prefix + "-policy-configuration", command,
            cwd=repo, env=env, depends=(*dependencies, compiler),
            check=lambda _: native_cli_configuration(report, repo,
                compiler["result"]["compiler"], config, receipts))
        if configured["status"] == "passed":
            env.update(configured["result"]["environment"])
        dependencies = (*dependencies, configured)
        # This configuration has its own receipt root. A cached similar from a
        # previous owner cannot supply this root's defining-compiler evidence.
        # Rebuild only the original defining crate in the selected native target;
        # its wrapper must publish a fresh receipt before compiling the CLI.
        refreshed = run.stage(prefix + "-policy-defining-crate-refresh",
            ["cargo", "clean", "--locked", "-p", "similar", "--target-dir",
             env["CARGO_TARGET_DIR"]], cwd=repo / "codex-rs", env=env,
            depends=dependencies)
        dependencies = (*dependencies, refreshed)
    built = run.stage(prefix + "-build", codex_cli_command(native),
                      cwd=repo / "codex-rs", env=env, depends=dependencies,
                      check=lambda item: bind_codex_cli(repo, Path(item["stdout"]),
                          Path(env["CARGO_TARGET_DIR"]), native, snapshot))
    admitted = built
    if native:
        command = ([sys.executable, repo / "hia/similar_policy.py", "--verify-cargo-log", built["stdout"]]
                   if built["status"] == "passed" else None)
        admitted = run.stage(prefix + "-policy-admission", command,
            cwd=repo, env=env, depends=(configured, built),
            check=lambda item: bind_native_cli_policy(item, built, configured, snapshot))
    if admitted["status"] == "passed":
        env[CLI_ENVIRONMENT] = admitted["result"]["executable"]
        run.summary.setdefault("external_artifact_hashes", {}).update(admitted["result"]["input_hashes"])
    return env, admitted


def prepare_runtime_support(run, repo, owners, environment):
    if not any(owner["package"] == PACKAGE for owner in owners):
        return None
    output = run.output / "runtime-fsync"
    output.mkdir()
    source = repo / SOURCE
    library = output / "directory_fsync_fault.so"
    env = dict(environment)
    env.pop("LD_PRELOAD", None)

    def source_binding(_):
        if platform.system() != "Linux" or digest(source) != SOURCE_SHA256:
            raise ValueError("runtime fsync fixture requires Linux and the exact retained source")
        return {"path": SOURCE, "sha256": SOURCE_SHA256}

    selected = run.stage("runtime-fsync-source", check=source_binding)
    compiled = run.stage("runtime-fsync-build",
                         ["cc", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror",
                          "-o", library, source, "-ldl"], cwd=repo, env=env, depends=(selected,),
                         check=lambda _: {"library": str(library), "sha256": digest(library)})
    report = output / "probe.json"

    def probe_result(_):
        import json
        value = json.loads(report.read_text())
        if (value.get("status") != "passed" or value.get("skipped") != 0 or
                len(value.get("checks", [])) != 9 or
                not all(item.get("passed") is True for item in value["checks"])):
            raise ValueError("runtime fsync probe did not execute all nine checks")
        return {"report": str(report), "sha256": digest(report), "checks": 9}

    probed = run.stage("runtime-fsync-probe",
                       [sys.executable, repo / "hia/runtime_fsync_probe.py", "--report", report],
                       cwd=repo, env={**env, "LD_PRELOAD": str(library)}, depends=(compiled,),
                       check=probe_result)
    return {"library": str(library), "stage": probed}


def owner_environment(environment, package, support):
    """Never propagate an inherited interposer or leak the runtime fixture to another owner."""
    env = dict(environment)
    env.pop("LD_PRELOAD", None)
    if package == PACKAGE and support is not None and support["stage"]["status"] == "passed":
        library = Path(support["library"])
        if not library.is_absolute() or not library.is_file():
            raise ValueError("runtime test fixture must be an existing absolute path")
        env["LD_PRELOAD"] = str(library)
    return env


def owner_dependencies(dependencies, package, support):
    if package != PACKAGE:
        return dependencies
    stage = support["stage"] if support is not None else {
        "name": "runtime-fsync-probe", "status": "blocked"}
    return (*dependencies, stage)
