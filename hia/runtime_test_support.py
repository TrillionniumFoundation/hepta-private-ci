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


def prepare_codex_cli(run, repo, native, environment, dependencies):
    mode = "native" if native else "default"
    env = dict(environment)
    env.pop(CLI_ENVIRONMENT, None)
    snapshot = run.output / "agentd-codex" / mode / "codex"
    built = run.stage(mode + "-agentd-codex-build", codex_cli_command(native),
                      cwd=repo / "codex-rs", env=env, depends=dependencies,
                      check=lambda item: bind_codex_cli(repo, Path(item["stdout"]),
                          Path(env["CARGO_TARGET_DIR"]), native, snapshot))
    if built["status"] == "passed":
        env[CLI_ENVIRONMENT] = built["result"]["executable"]
        run.summary.setdefault("external_artifact_hashes", {}).update(built["result"]["input_hashes"])
    return env, built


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
