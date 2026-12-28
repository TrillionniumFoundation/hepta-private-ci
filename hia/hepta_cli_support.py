"""Bind and exercise the actual Hepta entrypoint without substituting the Codex binary."""
import json
import os
from pathlib import Path
import shutil
import sys
import tomllib

import runtime_test_support as runtime
import hepta_cli_probe as probe

PACKAGE = "codex-cli"
BINARY = "hepta"
SCHEMA = "codex.hia.hepta-entrypoint.v1"
LIBRARIES = (
    ("codex-rs/app-server", "codex_app_server"),
    ("codex-rs/hepta-native-gateway", "codex_hepta_native_gateway"),
    ("codex-rs/hepta-runtime", "codex_hepta_runtime"),
    ("codex-rs/hepta-types", "codex_hepta_types"),
    ("codex-rs/hepta-wire", "codex_hepta_wire"),
)
require = runtime.require


def command(native):
    arguments = ["cargo", "build", "--locked", "-p", PACKAGE, "--bin", BINARY,
                 "--message-format=json"]
    if native:
        arguments.extend(["--features", PACKAGE + "/hia-native"])
    return arguments


def source_inputs():
    return (runtime.CLI_MANIFEST, "codex-rs/cli/src/hepta.rs", "codex-rs/cli/src/main_impl.rs",
            "codex-rs/Cargo.lock", "hia/hepta_cli_support.py", "hia/hepta_cli_probe.py",
            *(root + "/Cargo.toml" for root, _ in LIBRARIES))


def catalog(repo, log, source_root, native):
    """Check Cargo's production metadata both locally and after evidence transport."""
    manifest = source_root / runtime.CLI_MANIFEST
    declaration = tomllib.loads((repo / runtime.CLI_MANIFEST).read_text())
    declared = [row for row in declaration.get("bin", []) if row.get("name") == BINARY]
    require(declaration["package"]["name"] == PACKAGE and len(declared) == 1
            and declared[0].get("path") == "src/hepta.rs", "Hepta entrypoint declaration differs")
    messages = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
    require([row.get("success") for row in messages if row.get("reason") == "build-finished"] == [True],
            "Hepta Cargo build did not complete successfully")
    artifacts = [row for row in messages if row.get("reason") == "compiler-artifact"]
    bins = [row for row in artifacts if row.get("target", {}).get("name") == BINARY
            and row.get("target", {}).get("kind") == ["bin"]]
    require(len(bins) == 1, "Hepta requires exactly one actual executable artifact")
    binary = bins[0]
    require(binary.get("manifest_path") == str(manifest)
            and binary.get("target", {}).get("src_path") == str(manifest.parent / "src/hepta.rs")
            and binary.get("profile", {}).get("test") is False,
            "Hepta artifact is not the current production entrypoint")
    bound_libraries = {}
    for root, name in LIBRARIES:
        expected = str(source_root / root / "Cargo.toml")
        selected = [row for row in artifacts if row.get("manifest_path") == expected
                    and row.get("target", {}).get("name") == name
                    and row.get("target", {}).get("kind") == ["lib"]]
        require(len(selected) == 1 and selected[0].get("profile", {}).get("test") is False
                and selected[0].get("target", {}).get("src_path") == str(source_root / root / "src/lib.rs"),
                "Hepta requires exactly one current production library: " + name)
        bound_libraries[name] = selected[0]
    for name, row in [(BINARY, binary), *bound_libraries.items()]:
        features = row.get("features")
        require(isinstance(features, list) and all(isinstance(value, str) for value in features)
                and len(features) == len(set(features)) and ("hia-native" in features) is native,
                "Hepta production feature mode differs: " + name)
    return binary, bound_libraries


def bind(repo, log, target, native, snapshot):
    """Admit one production Hepta binary and each actual feature-bearing library."""
    repo = repo.resolve(strict=True)
    binary, bound_libraries = catalog(repo, log, repo, native)
    executable = Path(binary.get("executable") or "")
    require(target.is_absolute() and executable.is_absolute() and executable.is_file()
            and not executable.is_symlink() and os.access(executable, os.X_OK)
            and executable.resolve().is_relative_to(target.resolve(strict=True))
            and str(executable) in binary.get("filenames", []),
            "Hepta executable is outside its actual Cargo target")
    expected = runtime.digest(executable)
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    with executable.open("rb") as source, snapshot.open("xb") as destination:
        shutil.copyfileobj(source, destination)
        destination.flush()
        os.fsync(destination.fileno())
    snapshot.chmod(0o755)
    require(runtime.digest(snapshot) == expected == runtime.digest(executable),
            "Hepta executable changed during retention")
    descriptor = os.open(snapshot.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    sources = (*(repo / name for name in source_inputs()), log, snapshot)
    return {"schema": SCHEMA, "package": PACKAGE, "binary": BINARY,
            "mode": "native" if native else "default", "features": binary["features"],
            "library_features": {name: row["features"] for name, row in bound_libraries.items()},
            "cargo_executable": str(executable), "executable": str(snapshot),
            "sha256": expected, "cargo_fresh": binary.get("fresh"),
            "input_hashes": {str(path): runtime.digest(path) for path in sources}}


def admit(receipt, native):
    require(receipt.get("schema") == SCHEMA and receipt.get("package") == PACKAGE
            and receipt.get("binary") == BINARY
            and receipt.get("mode") == ("native" if native else "default"),
            "unbound Hepta production entrypoint")
    features = receipt.get("features", [])
    libraries = receipt.get("library_features", {})
    require(set(libraries) == {name for _, name in LIBRARIES}
            and all(isinstance(values, list) and len(values) == len(set(values))
                    and all(isinstance(value, str) for value in values)
                    and ("hia-native" in values) is native
                    for values in [features, *libraries.values()]),
            "Hepta production feature receipt differs")
    executable = Path(receipt["executable"])
    hashes = receipt.get("input_hashes", {})
    require(executable.is_absolute() and executable.is_file() and not executable.is_symlink()
            and executable.name == BINARY and os.access(executable, os.X_OK)
            and hashes.get(str(executable)) == receipt.get("sha256")
            and all(runtime.digest(Path(path)) == expected for path, expected in hashes.items()),
            "Hepta production entrypoint inputs changed")
    if native:
        require(receipt.get("native_policy", {}).get("passed") is True,
                "Hepta native compiler policy has not been admitted")
    return {"executable": str(executable), "sha256": receipt["sha256"], "unchanged": True}


def runtime_report(value, receipt):
    require(value.get("schema") == "codex.hia.hepta-entrypoint-runtime.v1"
            and value.get("passed") is True and type(value.get("skipped")) is int and value["skipped"] == 0
            and value.get("executable") == receipt["executable"]
            and value.get("executable_sha256") == receipt["sha256"]
            and value.get("completed_checks") == len(probe.CHECKS)
            and value.get("checks") == [{"name": name, "passed": True} for name in probe.CHECKS]
            and value.get("fixture_revision") == probe.FIXTURE_REVISION
            and value.get("state_unchanged") is True and value.get("restart_qualified") is True
            and value.get("whole_product_rewritten") is False,
            "Hepta production runtime probe did not complete every bound check")
    return len(probe.CHECKS)


def replay(repo, root, summary, entries, native):
    """Recheck the production artifact, policy and runtime report after transport."""
    mode = "native" if native else "default"
    prefix = mode + "-hepta-cli"
    stages = {row["name"]: row for row in summary["stages"]}
    original = Path(summary["output_root"])
    source_root = Path(summary["source_root"])
    built = stages[prefix + "-build"]
    admitted = stages[prefix + "-policy-admission"] if native else built
    receipt = admitted["result"]
    require(receipt.get("schema") == SCHEMA and receipt.get("package") == PACKAGE
            and receipt.get("binary") == BINARY and receipt.get("mode") == mode,
            "transported Hepta entrypoint identity differs")
    executable = original / "hepta-cli" / mode / BINARY
    require(receipt.get("executable") == str(executable), "transported Hepta selected another executable")
    hashes = receipt.get("input_hashes", {})

    def retained(path, expected):
        path = Path(path)
        require(path.is_absolute() and path.is_relative_to(original) and ".." not in path.parts,
                "Hepta evidence is outside its original run")
        row = entries.get(path.relative_to(original).as_posix(), {})
        require(row.get("path") == str(path) and row.get("sha256") == expected,
                "Hepta evidence is absent from the verified transport")
        return row

    saved = retained(executable, receipt.get("sha256"))
    require(saved.get("mode") == 0o755 and saved.get("bytes", 0) > 0,
            "transported Hepta executable is not the retained production binary")
    log = root / "logs" / (prefix + "-build.stdout")
    expected_log = str(original / "logs" / log.name)
    require(built.get("stdout") == expected_log and hashes.get(expected_log) == runtime.digest(log),
            "Hepta Cargo artifact log changed")
    binary, libraries = catalog(repo, log, source_root, native)
    require(receipt.get("features") == binary["features"]
            and receipt.get("library_features") == {name: row["features"] for name, row in libraries.items()}
            and receipt.get("cargo_fresh") == binary.get("fresh")
            and receipt.get("cargo_executable") == binary.get("executable")
            and Path(binary["executable"]).is_relative_to(Path(summary["cargo_targets"][mode]))
            and binary["executable"] in binary.get("filenames", []),
            "Hepta receipt differs from its actual Cargo artifact")
    for name in source_inputs():
        require(hashes.get(str(source_root / name)) == runtime.digest(repo / name),
                "Hepta entrypoint source differs from the executed source")
    if native:
        configured = stages[prefix + "-policy-configuration"]["result"]
        configuration_report = root / "reports" / (prefix + "-policy-configuration.json")
        require(configured.get("schema") == "codex.hia.unified-policy-configuration.v1"
                and configured.get("passed") is True
                and configured.get("actual_compiler_artifacts_qualified") is False
                and configured.get("supported_modes") == [0, 1]
                and all(type(mode) is int for mode in configured["supported_modes"])
                and configured.get("mixed_policy_qualified") is False and configured.get("lto_qualified") is False
                and configured.get("environment") == {
                    "RUSTC_WRAPPER": str(source_root / "hia/similar_policy.py"),
                    "CODEX_HIA_SIMILAR_POLICY_CONFIG": str(original / "native-hepta-policy/config.json")}
                and configured.get("receipt_root") == str(original / "native-hepta-policy/compiler-receipts")
                and runtime.digest(configuration_report) == configured["report"]["sha256"]
                and json.loads(configuration_report.read_text()) == {
                    key: value for key, value in configured.items() if key != "report"},
                "transported Hepta policy configuration differs")
        policy = receipt.get("native_policy", {})
        policy_log = root / "logs" / (prefix + "-policy-admission.stdout")
        policy_report = json.loads(policy_log.read_text())
        require(policy.get("schema") == "codex.hia.similar-policy-cache-admission.v1"
                and policy.get("passed") is True and policy.get("configuration") == configured["report"]
                and policy.get("receipt_root") == configured["receipt_root"]
                and policy.get("admission", {}).get("path") == admitted["stdout"]
                and policy["admission"].get("sha256") == runtime.digest(policy_log)
                and policy_report.get("schema") == policy["schema"] and policy_report.get("passed") is True
                and policy_report.get("cargo_log") == policy.get("actual_cargo_log")
                and policy["actual_cargo_log"].get("path") == expected_log
                and policy["actual_cargo_log"].get("sha256") == runtime.digest(log),
                "transported Hepta native policy differs from the actual Cargo invocation")
        artifacts = policy_report.get("consumer_artifacts")
        require(isinstance(artifacts, list) and artifacts
                and all(type(row.get("policy_mode")) is int and row["policy_mode"] in (0, 1)
                        for row in artifacts), "Hepta native policy has no actual compiler artifacts")
        originals = [row[key] for row in artifacts for key in ("actual_cargo_artifact", "selected_extern")]
        preserved = policy.get("retained_compiler_artifacts", [])
        require([row["original"] for row in preserved] == originals,
                "Hepta policy compiler artifact census differs")
        for row in preserved:
            saved_policy = retained(row["preserved"]["path"], row["preserved"]["sha256"])
            require(all(row["original"][key] == row["preserved"][key] == saved_policy[key]
                        for key in ("bytes", "sha256")), "Hepta compiler artifact bytes differ")
        require(all(configured["compiler"][key] == stages["rustc"]["result"][key]
                    for key in ("path", "sha256")),
                "Hepta policy compiler differs from the qualified compiler")
        policy_sources = configured.get("source_inputs", [])
        require(len({row["path"] for row in policy_sources}) == len(policy_sources)
                and {str(source_root / "hia/runtime_test_support.py"), str(source_root / "hia/hepta_cli_support.py")}
                    <= {row["path"] for row in policy_sources}, "Hepta policy source footprint differs")
        for row in [configured["report"], configured["config"], configured["compiler"], policy["admission"],
                    *policy_sources, *(row["preserved"] for row in preserved)]:
            require(hashes.get(row["path"]) == row["sha256"], "Hepta policy input was not retained")
        for key, value in built["result"].items():
            if key == "input_hashes":
                require(all(hashes.get(path) == digest for path, digest in value.items()),
                        "Hepta policy dropped original production inputs")
            else:
                require(receipt.get(key) == value, "Hepta policy replaced the production artifact")
    for path, expected in hashes.items():
        absolute = Path(path)
        if absolute.is_relative_to(original):
            retained(path, expected)
        elif absolute.is_relative_to(source_root):
            require(runtime.digest(repo / absolute.relative_to(source_root)) == expected,
                    "transported Hepta source binding differs")
        else:
            require(native and path == configured["compiler"]["path"]
                    and expected == configured["compiler"]["sha256"],
                    "unbound external Hepta policy input")
    result = stages[prefix + "-runtime"]["result"]
    report = root / "reports" / Path(result["report"]).name
    require(runtime.digest(report) == result["sha256"], "Hepta runtime report changed")
    value = json.loads(report.read_text())
    count = runtime_report(value, receipt)
    retained(value["server_log"]["path"], value["server_log"]["sha256"])
    require(result.get("checks") == count and result.get("entrypoint_sha256") == receipt["sha256"],
            "Hepta runtime stage differs from its executed report")


def prepare(run, repo, native, environment, dependencies):
    mode = "native" if native else "default"
    prefix = mode + "-hepta-cli"
    env = dict(runtime.owner_environment(environment, PACKAGE, None),
               CARGO_TARGET_DIR=run.summary["cargo_targets"][mode])
    env.pop(runtime.CLI_ENVIRONMENT, None)
    if not native:
        env.pop("CODEX_HIA_NATIVE_LIB_DIR", None)
    snapshot = run.output / "hepta-cli" / mode / BINARY
    configured = None
    if native:
        for name in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "CODEX_HIA_SIMILAR_POLICY_CONFIG"):
            env.pop(name, None)
        compiler = run.stage(prefix + "-rustc-sysroot", [env.get("RUSTC", "rustc"), "--print", "sysroot"],
            cwd=repo / "codex-rs", env=env, depends=dependencies, check=runtime.native_cli_rustc)
        policy = run.output / "native-hepta-policy"
        config, receipts = policy / "config.json", policy / "compiler-receipts"
        report = run.output / "reports" / (prefix + "-policy-configuration.json")
        configured_command = None
        if compiler["status"] == "passed":
            actual = compiler["result"]["compiler"]
            env["RUSTC"] = actual["path"]
            configured_command = [sys.executable, repo / "hia/prepare_unified_diff_policy.py",
                "--repo", repo, "--rustc", actual["path"], "--config", config,
                "--receipt-root", receipts, "--bind-input", repo / "hia/runtime_test_support.py",
                "--bind-input", repo / "hia/hepta_cli_support.py", "--report", report]
        def configuration(_):
            value = runtime.native_cli_configuration(report, repo, compiler["result"]["compiler"], config, receipts)
            require(str(repo / "hia/hepta_cli_support.py") in {row["path"] for row in value["source_inputs"]},
                    "Hepta policy configuration omits the production build driver")
            return value
        configured = run.stage(prefix + "-policy-configuration", configured_command, cwd=repo, env=env,
            depends=(*dependencies, compiler), check=configuration)
        if configured["status"] == "passed":
            env.update(configured["result"]["environment"])
        refreshed = run.stage(prefix + "-policy-defining-crate-refresh",
            ["cargo", "clean", "--locked", "-p", "similar", "--target-dir", env["CARGO_TARGET_DIR"]],
            cwd=repo / "codex-rs", env=env, depends=(*dependencies, configured))
        dependencies = (*dependencies, configured, refreshed)
    built = run.stage(prefix + "-build", command(native), cwd=repo / "codex-rs", env=env,
        depends=dependencies, check=lambda item: bind(repo, Path(item["stdout"]),
            Path(env["CARGO_TARGET_DIR"]), native, snapshot))
    admitted = built
    if native:
        verify = ([sys.executable, repo / "hia/similar_policy.py", "--verify-cargo-log", built["stdout"]]
                  if built["status"] == "passed" else None)
        admitted = run.stage(prefix + "-policy-admission", verify, cwd=repo, env=env,
            depends=(configured, built),
            check=lambda item: runtime.bind_native_cli_policy(item, built, configured, snapshot))
    if admitted["status"] == "passed":
        admit(admitted["result"], native)
        run.summary.setdefault("external_artifact_hashes", {}).update(admitted["result"]["input_hashes"])
    report = run.output / "reports" / (prefix + "-runtime.json")
    def probe_result(_):
        binding = admit(admitted["result"], native)
        value = json.loads(report.read_text())
        count = runtime_report(value, binding)
        server_log = value["server_log"]
        require(server_log == runtime.cli_file_binding(server_log["path"]), "Hepta server log changed")
        run.summary.setdefault("external_artifact_hashes", {}).update({
            str(report): runtime.digest(report), server_log["path"]: server_log["sha256"]})
        return {"report": str(report), "sha256": runtime.digest(report), "checks": count,
                "entrypoint_sha256": binding["sha256"], "default_authority_unchanged": True}
    run.stage(prefix + "-runtime", [sys.executable, repo / "hia/hepta_cli_probe.py",
        "--binary", snapshot, "--sha256", admitted.get("result", {}).get("sha256", "missing"),
        "--report", report], cwd=repo, env=env, depends=(admitted,), check=probe_result)
    return admitted
