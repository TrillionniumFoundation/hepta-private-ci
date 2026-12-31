#!/usr/bin/env python3
"""Qualify the versioned write-error reference with whole actual Cargo owners.

The v1 source identity, corpus, observers and entry points remain unchanged.
Both comparisons execute the same complete 1,470-case public application matrix:
published reference versus actual default, then reference versus actual native.
"""
import argparse
import json
import os
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True


def verify(args, report):
    producer = args.producer.resolve(strict=True)
    library = args.library_dir.resolve(strict=True)
    sys.path.insert(0, str(producer / "hia/tests"))
    sys.path.insert(0, str(producer / "hia"))
    import patch_application_dependencies_v2 as dependencies_v2
    import patch_application_reference_v2 as reference
    import unified_policy_ci as policy
    from file_update_oracle import cargo, historical_prerequisite, identity
    from patch_application_oracle import observations
    from patch_effects_oracle import admission

    require = reference.require
    require(sys.flags.optimize == 0, "qualification cannot disable assertions")
    require(Path(__file__).resolve() == producer / "hia/tests/test_native_patch_application_v2_caller.py",
            "v2 gate must execute from the producing checkout")
    require(Path(reference.__file__).resolve() == producer / "hia/tests/patch_application_reference_v2.py",
            "v2 source helper must come from the producing checkout")
    require(Path(dependencies_v2.__file__).resolve() ==
            producer / "hia/tests/patch_application_dependencies_v2.py",
            "v2 dependency helper must come from the producing checkout")
    roots = (producer, library, args.reference_repo.resolve(strict=True))
    work = identity.outside(args.work_dir, roots)
    require(not work.exists(), "qualification output must be a new external directory")
    work.mkdir(parents=True)
    commands_root = work / "commands"
    commands_root.mkdir()
    commands = cargo.Commands(commands_root)
    report.update(work_dir=str(work), commands_file=str(commands_root / "commands.json"))
    bound = {}

    def bind(path, expected=None):
        path = Path(path).resolve(strict=True)
        record = reference.fingerprint(path.read_bytes())
        require(expected is None or record["sha256"] == expected, "bound input differs: " + str(path))
        bound[str(path)] = record
        return path

    source = reference.admit(producer, args.reference_repo, work / "source-admission")
    report["source_admission"] = source
    for path in sorted((work / "source-admission").rglob("*")):
        if path.is_file():
            bind(path)
    snapshot = Path(source["reference_root"])
    native = admission.native_inputs(producer, library)
    report["native_inputs"] = native
    support = producer / "hia/tests/patch_application_oracle"
    for package in (support, producer / "hia/tests/patch_effects_oracle",
                    producer / "hia/tests/file_update_oracle"):
        for path in sorted((*package.glob("*.py"), *package.glob("*.rs"))):
            bind(path)
    for path in (Path(__file__), Path(reference.__file__), Path(dependencies_v2.__file__),
                 Path(policy.__file__),
                 producer / "hia/patch_application_buffer_contract.json",
                 producer / "codex-rs/apply-patch/src/hia_native_patch_application.rs",
                 producer / "codex-rs/apply-patch/src/lib.rs",
                 producer / "codex-rs/apply-patch/src/error_output_tests.rs"):
        bind(path)
    bind(support / "driver.rs", "0306fc9ae81434d1846ad0e1ebd037e7d027b99ea3abd4afdf59bcfc0c3468c8")
    bind(producer / "hia/tests/patch_effects_oracle/observed_fs.rs",
         reference.OBSERVER_SHA256)
    rustc = args.rustc.resolve(strict=True)
    bind(rustc, policy.RUSTC_SHA)
    real_cargo = bind(rustc.parent / "cargo")
    env = os.environ.copy()
    env.update(RUSTC=str(rustc), RUSTUP_TOOLCHAIN="1.96.0", CARGO_INCREMENTAL="0",
               CARGO_PROFILE_DEV_DEBUG="0", CARGO_PROFILE_TEST_DEBUG="0",
               CODEX_HIA_NATIVE_LIB_DIR=str(library), PYTHONDONTWRITEBYTECODE="1", RUST_BACKTRACE="0")
    env.setdefault("CARGO_BUILD_JOBS", "2")
    target = Path(env["CARGO_TARGET_DIR"]).resolve(strict=True)
    identity.outside(target, roots)
    policy_receipt = policy.admit_environment(producer, rustc, env)
    require(policy_receipt is not None, "actual native compilation requires admitted policy receipts")
    version = commands.run("rustc-version", [rustc, "-vV"], cwd=producer, env=env).read_text()
    cargo_version = commands.run("cargo-version", [real_cargo, "--version"], cwd=producer, env=env).read_text()
    require(version.startswith("rustc 1.96.0 ") and "host: x86_64-unknown-linux-gnu" in version,
            "v2 compiler must match the retained current policy compiler")
    require(cargo_version.startswith("cargo 1.96.0 "), "Cargo must come from the same fixed toolchain")
    report["toolchain"] = {"rustc": str(rustc), "rustc_sha256": identity.sha(rustc),
        "rustc_version": version, "cargo_sha256": identity.sha(real_cargo),
        "cargo_version": cargo_version, "policy": policy_receipt,
        "historical_v1_compiler_replaced": False}
    _, packages, owner, dependencies, metadata = cargo.metadata(real_cargo, producer, env, commands)
    report["cargo_metadata"] = metadata
    serde_source = dependencies_v2.admit_source(producer, packages)
    report["v2_serde_source"] = serde_source
    graphs = {}
    for side, enabled in (("default", False), ("native", True)):
        captured = cargo.capture(real_cargo, producer, env, enabled, commands)
        graph = cargo.admit(captured, packages, owner, dependencies, target,
                            work / (side + "-deps"), native=enabled)
        graphs[side] = graph
        path = work / (side + "-dependency-manifest.json")
        path.write_text(json.dumps(graph, indent=2) + "\n")
        bind(path)
    for name in identity.REQUIRED:
        for field in ("package_id", "target", "features", "profile"):
            require(graphs["default"]["direct"][name]["unit"][field] ==
                    graphs["native"]["direct"][name]["unit"][field],
                    "default/native actual direct dependency differs: " + name + "/" + field)
    serde = {side: dependencies_v2.shared_serde(graph, packages) for side, graph in graphs.items()}
    for field in ("package_id", "target", "features", "profile"):
        require(serde["default"]["unit"][field] == serde["native"]["unit"][field],
                "default/native actual serializer differs: " + field)
    report["actual_cargo_graphs"] = {side: {"manifest": str(work / (side + "-dependency-manifest.json")),
        "artifact_jsonl_sha256": graph["artifact_jsonl_sha256"],
        "owner_unit": graph["direct"]["codex_apply_patch"]["unit"],
        "library_units": len(graph["units"])} for side, graph in graphs.items()}
    child = env.copy()
    child.pop("CODEX_HIA_NATIVE_LIB_DIR", None)
    child["CARGO_MANIFEST_DIR"] = str(snapshot / identity.CRATE)
    reference_lib = work / "libcodex_apply_patch_reference_v2.rlib"
    flags = cargo.flags(rustc, graphs["default"], original=True)
    source_path = snapshot / identity.CRATE / "src/lib.rs"
    commands.run("compile-whole-v2-reference", flags + ["--crate-name", "codex_apply_patch_reference_v2",
        "--crate-type", "rlib", source_path, "-o", reference_lib], cwd=producer, env=child)
    bind(reference_lib)
    tests = work / "whole-v2-reference-tests"
    commands.run("compile-whole-v2-reference-tests", flags + ["--crate-name",
        "codex_apply_patch_reference_v2_tests", "--test", source_path, "-o", tests],
        cwd=producer, env=child)
    bind(tests)
    listing = commands.run("list-whole-v2-reference-tests", [tests, "--list"],
                           cwd=producer, env=child).read_text()
    root_names = {line.removesuffix(": test") for line in listing.splitlines()
                  if line.startswith("tests::") and line.endswith(": test")}
    expected = {"tests::" + name for name in admission.ORIGINAL_TESTS}
    regression = "error_output_tests::write_failure_stderr_preserves_the_actual_io_cause"
    require(root_names == expected and regression + ": test" in listing.splitlines(),
            "whole published reference lacks the retained root tests or new actual-I/O regression")
    passed = []
    for index, name in enumerate(sorted(expected | {regression})):
        result = commands.run("reference-test-" + str(index),
            [tests, "--exact", name, "--nocapture", "--test-threads=1"], cwd=producer, env=child).read_text()
        require("test result: ok. 1 passed; 0 failed; 0 ignored;" in result and
                "test " + name + " ... ok" in result, "whole reference test did not execute: " + name)
        passed.append(name)
    report["reference_tests"] = {"passed": passed, "skipped": 0}
    owners = {"reference": reference_lib,
              "default": Path(graphs["default"]["direct"]["codex_apply_patch"]["path"]),
              "native": Path(graphs["native"]["direct"]["codex_apply_patch"]["path"])}
    binaries = {}
    for side, owner_lib in owners.items():
        selected = "native" if side == "native" else "default"
        arguments = cargo.flags(rustc, graphs[selected], original=True)
        arguments += ["--check-cfg", "cfg(native_application)", "--extern",
                      "serde_json=" + serde[selected]["library"]["path"],
                      "--extern", "codex_apply_patch=" + str(owner_lib)]
        if side == "native":
            arguments += ["--cfg", "native_application", "-C",
                          "link-arg=-Wl,--wrap=codex_hia_patch_application", "-L", "native=" + str(library)]
            for module in admission.MODULES:
                arguments += ["-l", "static=codex_hia_" + module]
        binary = work / ("application-" + side)
        commands.run("compile-public-" + side, arguments + ["--crate-name", "application_v2_" + side,
            support / "driver.rs", "-o", binary], cwd=producer, env=child if side != "native" else env)
        symbols = commands.run("symbols-" + side, ["nm", "--defined-only", binary],
                               cwd=producer, env=env).read_text()
        for symbol in ("codex_hia_patch_application", "__wrap_codex_hia_patch_application"):
            count = len(re.findall(r"\b[Tt] " + symbol + r"$", symbols, re.MULTILINE))
            require(count == int(side == "native"), "actual application dispatch differs: " + side)
        if side != "native":
            historical_prerequisite.no_native_symbols(symbols)
        binaries[side] = bind(binary)
        bind(owner_lib)
    contract = json.loads((producer / "hia/patch_application_buffer_contract.json").read_text())
    require(contract["schema"] == "codex.hia.patch-application-buffer-contract.v1" and
            contract["symbol"] == "codex_hia_patch_application" and contract["revision"] == 1,
            "retained public continuation contract differs")
    comparisons = (
        ("published-reference-to-default", "historical_original", "current_original", "default"),
        ("published-reference-to-native", "original", "native", "native"),
    )
    completed = []
    for label, baseline, candidate, side in comparisons:
        output = work / label
        result = observations.run({baseline: binaries["reference"], candidate: binaries[side]},
            producer, env, output, contract, baseline=baseline, candidate=candidate)
        require(result["passed"] and result["compared_pairs"] == 1470 and
                result["actual_processes"] == 2940 and result["skipped"] == result["mismatches"] == 0,
                "complete public matrix failed: " + label)
        bind(output / "report.json")
        report[label] = {key: value for key, value in result.items() if key != "cases"}
        report[label]["report_path"] = str(output / "report.json")
        completed.append(result)
    for graph in graphs.values():
        cargo.verify_graph(graph)
    for receipt in serde.values():
        admission.verify_fingerprints(receipt)
    reference.verify_snapshot(snapshot, source["reference"])
    require(dependencies_v2.admit_source(producer, packages) == serde_source,
            "v2 actual package source or locked identity changed")
    require(identity.clean_identity(producer) == source["producer"], "producing source changed")
    require(admission.native_inputs(producer, library) == native, "native source/artifact binding changed")
    require(policy.admit_environment(producer, rustc, env) == policy_receipt, "policy environment changed")
    for result in completed:
        observations.verify_evidence(result)
    for package in metadata["packages"].values():
        require(identity.sha(package["manifest_path"]) == package["manifest_sha256"],
                "an admitted Cargo package manifest changed")
    command_manifest = commands_root / "commands.json"
    records = json.loads(command_manifest.read_bytes())
    require(records == commands.records, "retained command manifest differs from actual executions")
    for record in records:
        require(record["returncode"] == 0, "a required command did not succeed")
        for stream in ("stdout", "stderr"):
            path = bind(record[stream], record[stream + "_sha256"])
            require(path.is_relative_to(commands_root) and
                    path.stat().st_size == record[stream + "_bytes"],
                    "a retained command stream escaped its workdir or changed size")
    bind(command_manifest)
    for path, record in bound.items():
        require(reference.fingerprint(Path(path).read_bytes()) == record, "bound input changed: " + path)
    report.update(passed=True, complete_public_pairs=sum(row["compared_pairs"] for row in completed),
                  actual_observer_processes=sum(row["actual_processes"] for row in completed),
                  source_and_artifacts_unchanged=True, inputs=bound,
                  commands_file=str(commands_root / "commands.json"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("producer", "reference-repo", "library-dir", "rustc", "work-dir", "report"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    path = args.report.resolve()
    roots = (args.producer.resolve(), args.reference_repo.resolve(), args.library_dir.resolve())
    if path.exists() or any(path.is_relative_to(root) for root in roots):
        raise RuntimeError("report must be new and outside source/artifact directories")
    report = {"schema": "codex.hia.native-patch-application-caller.v2", "passed": False,
        "reference_domain": "published-write-error-a53d660", "v1_contract_replaced": False,
        "scope": "Complete published reference versus actual Cargo default/native public application owners.",
        "historical_dependency_domain_equivalence_claimed": False,
        "complete_standalone_program_qualified": False, "global_migration_qualified": False}
    try:
        verify(args, report)
    except Exception as error:
        report["error"] = type(error).__name__ + ": " + str(error)
        raise
    finally:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    print(json.dumps({"passed": report["passed"], "report": str(path)}))


if __name__ == "__main__":
    main()
