"""Compare complete retained/current policy-bound NDU receipts and typed errors."""

import os
from pathlib import Path
import shutil
import subprocess

from consumer_cargo_artifacts import select_libraries

from ndu_pareto_original import FIXTURES, ROOT, frozen_sources, require, sha


def bind(inputs, *paths):
    inputs.update({str(path): sha(path) for path in paths})


def command(argv, work, stem, commands=None):
    result = subprocess.run(argv, capture_output=True, timeout=240)
    stdout = work / (stem + ".stdout")
    stderr = work / (stem + ".stderr")
    stdout.write_bytes(result.stdout)
    stderr.write_bytes(result.stderr)
    entry = {"argv": argv, "exit_code": result.returncode,
             "stdout": str(stdout), "stderr": str(stderr),
             "stdout_sha256": sha(stdout), "stderr_sha256": sha(stderr),
             "stdout_bytes": len(result.stdout), "stderr_bytes": len(result.stderr)}
    if commands is not None:
        commands.append(entry)
    require(result.returncode == 0, "NDU consumer compilation failed: " + stem
            + "\n" + result.stderr.decode("utf-8", errors="replace"))
    return entry


def build_consumers(work, directory, report):
    manifest, sources, inputs = frozen_sources()
    bind(inputs, Path(__file__).resolve(), FIXTURES / "consumer_main.rs",
         FIXTURES / "oracle.Cargo.toml", FIXTURES / "oracle-types.Cargo.toml",
         FIXTURES / "oracle.Cargo.lock")
    commands = []
    report["consumer_oracle"] = {
        "source_authority": manifest, "commands": commands, "inputs": inputs,
        "builds_complete": False, "whole_crate_qualified": False,
    }
    original = work / "original-consumer"
    (original / "src").mkdir(parents=True, exist_ok=False)
    shutil.copy2(FIXTURES / "oracle.Cargo.toml", original / "Cargo.toml")
    shutil.copy2(FIXTURES / "oracle.Cargo.lock", original / "Cargo.lock")
    shutil.copy2(FIXTURES / "consumer_main.rs", original / "src/main.rs")
    names = ("model", "error", "evaluator", "scoring", "fixed", "evaluation_digest")
    for name in names:
        (original / "src" / (name + ".rs")).write_text(sources[name + ".rs.txt"])
    types = original / "frozen-types"
    (types / "src").mkdir(parents=True)
    shutil.copy2(FIXTURES / "oracle-types.Cargo.toml", types / "Cargo.toml")
    (types / "src/lib.rs").write_text(
        "mod bounded;\nmod digest;\nmod identity;\nmod fixed;\n"
        "pub use bounded::{BoundedText, BoundedValueError};\n"
        "pub use digest::Digest32;\npub use identity::{StableId, Generation, Revision};\n"
        "pub use fixed::FixedQ32;\n")
    for name in ("bounded", "digest", "identity", "fixed"):
        (types / "src" / (name + ".rs")).write_text(sources["types_" + name + ".rs.txt"])
    target = original / "target"
    command([os.environ.get("CARGO", "cargo"), "build", "--locked",
                         "--message-format=json-render-diagnostics",
             "--manifest-path", str(original / "Cargo.toml"),
             "--target-dir", str(target)], work, "original-build", commands)
    old_binary = target / "debug/hia-ndu-pareto-original"
    dependencies = target / "debug/deps"
    current = work / "current-consumer"
    (current / "src").mkdir(parents=True)
    shutil.copy2(FIXTURES / "consumer_main.rs", current / "src/main.rs")
    crate = ROOT / "codex-rs/hepta-ndu/src"
    for name in (*names, "pareto_native", "fixed_native", "scalarization_native",
                 "aggregation_native", "candidate_admission_native"):
        path = crate / (name + ".rs")
        bind(inputs, path)
        shutil.copy2(path, current / "src" / path.name)
    rustc = os.environ.get("RUSTC", "rustc")
    bridge = current / "libcodex_utils_hia_native.rlib"
    bind(inputs, ROOT / "codex-rs/utils/hia-native/src/lib.rs",
         ROOT / "codex-rs/utils/hia-native/src/borrowed.rs",
         ROOT / "codex-rs/utils/hia-native/src/ndu_pareto.rs",
         ROOT / "codex-rs/utils/hia-native/src/ndu_scalarization.rs",
         ROOT / "codex-rs/utils/hia-native/src/ndu_aggregation.rs",
         ROOT / "codex-rs/utils/hia-native/src/ndu_candidate_admission.rs",
         ROOT / "codex-rs/utils/hia-native/src/ndu_preference.rs",
         ROOT / "codex-rs/utils/hia-native/src/fixed.rs",
         directory / "libcodex_hia_ndu_pareto.a",
         directory / "libcodex_hia_ndu_scalarization.a",
         directory / "libcodex_hia_ndu_aggregation.a",
         directory / "libcodex_hia_ndu_candidate_admission.a",
         directory / "libcodex_hia_ndu_preference.a",
         directory / "libcodex_hia_types_fixed.a")
    command(
        [rustc, "--edition=2024", "--crate-name", "codex_utils_hia_native", "--crate-type", "rlib",
         "--cfg", 'feature="ndu-pareto"', "--cfg", 'feature="ndu-scalarization"',
         "--cfg", 'feature="ndu-aggregation"', "--cfg", 'feature="ndu-preference"',
         "--cfg", 'feature="ndu-candidate-admission"',
         "--cfg", 'feature="types-fixed"',
         "--cfg", 'feature="hia-native"',
         str(ROOT / "codex-rs/utils/hia-native/src/lib.rs"), "-o", str(bridge)],
        work, "bridge-build", commands)
    libraries = list(select_libraries(
        commands[0], original, dependencies, ("codex_hepta_types",), inputs,
        "ambiguous frozen NDU primitive library").values())
    require(len(libraries) == 1, "ambiguous frozen NDU primitive library")
    bind(inputs, libraries[0])
    binary = current / "consumer"
    command(
        [rustc, "--edition=2024", "-C", "overflow-checks=yes", "--cfg", 'feature="hia-native"',
         str(current / "src/main.rs"), "-L", "dependency=" + str(dependencies),
         "-L", "native=" + str(directory), "-l", "static=codex_hia_ndu_pareto",
         "-l", "static=codex_hia_ndu_scalarization",
         "-l", "static=codex_hia_ndu_aggregation",
         "-l", "static=codex_hia_ndu_candidate_admission",
         "-l", "static=codex_hia_ndu_preference",
         "-l", "static=codex_hia_types_fixed",
         "--extern", "codex_utils_hia_native=" + str(bridge),
         "--extern", "codex_hepta_types=" + str(libraries[0]), "-o", str(binary)],
        work, "current-build", commands)
    bind(inputs, old_binary, binary, bridge)
    for folder in (original / "src", types / "src", current / "src", dependencies):
        bind(inputs, *(p for p in folder.rglob("*") if p.is_file()))
    report["consumer_oracle"] = {
        "source_authority": manifest, "commands": commands, "inputs": dict(inputs),
        "original_binary_sha256": sha(old_binary), "current_binary_sha256": sha(binary),
        "builds_complete": True,
        "whole_crate_qualified": False,
        "scope": "Complete unmodified original/current policy evaluator, error types, aggregation, Pareto, scalarization and digest functions with frozen real primitive types. Current safe FFI and native adapter execute. Whole NDU and Agentd crates remain separate gates.",
    }
    return old_binary, binary, inputs


def compare_consumers(work, directory, report):
    work.mkdir(parents=True, exist_ok=False)
    old, current, inputs = build_consumers(work, directory, report)
    outputs = []
    for label, binary in (("original", old), ("current", current)):
        run = subprocess.run([str(binary)], capture_output=True, timeout=120)
        (work / (label + ".stdout")).write_bytes(run.stdout)
        (work / (label + ".stderr")).write_bytes(run.stderr)
        require(run.returncode == 0, "NDU consumer execution failed: " + label)
        outputs.append(run.stdout.decode().splitlines())
    require(len(outputs[0]) == len(outputs[1]) and len(outputs[0]) >= 800,
            "NDU complete consumer case inventory differs")
    for index, (expected, actual) in enumerate(zip(*outputs, strict=True)):
        require(expected == actual, f"NDU complete consumer case {index} differs")
    dispositions = sorted({line.split("\t")[1] for line in outputs[0]
                           if "\tOK:" in line})
    require(set(dispositions) == {
        "OK:InfeasibleExplicitAbstain", "OK:UniqueParetoRecommendation",
        "OK:ParetoSetRequiresSlowPath", "OK:ScalarizedRecommendation",
        "OK:ScalarizationTieRequiresSlowPath"}, "NDU disposition coverage differs")
    errors = sorted({line.split("\t")[1].split(":", 2)[2].split(" ", 1)[0].split("(", 1)[0]
                     for line in outputs[0] if "\tERR:" in line})
    required_errors = {"EmptyContributions", "ContributionLimitExceeded", "CandidateLimitExceeded",
                       "DimensionLimitExceeded", "RequiredOrganLimitExceeded", "EmptyObjectiveDigest",
                       "EmptyProfileDigest", "MixedObjective", "MixedGeneration", "DuplicateAxis",
                       "MissingAggregationRule", "DuplicateAggregationRule", "AggregationAxisMismatch",
                       "NegativeTolerance", "EmptySupportDigest", "DuplicateOrganContribution",
                       "MissingRequiredOrgan", "MissingAxis", "UnknownAxis", "NegativeCeiling",
                       "MissingAbstainCandidate", "AbstainInfeasible", "AggregationConflict",
                       "IncompleteScalarization", "InvalidWeight", "Arithmetic"}
    require(required_errors <= set(errors), "NDU typed error coverage is incomplete: "
            + repr(sorted(required_errors - set(errors))))
    report["consumer_cases"] = len(outputs[0])
    report["consumer_dispositions"] = dispositions
    report["consumer_error_variants"] = errors
    report["consumer_original_output_sha256"] = sha(work / "original.stdout")
    report["consumer_current_output_sha256"] = sha(work / "current.stdout")
    require(all(sha(path) == digest for path, digest in inputs.items()),
            "NDU consumer source, generated harness, dependency or executable changed")
    from ndu_fixed_consumer_oracle import compare_preference_consumers
    inputs.update(compare_preference_consumers(
        work / "preference", directory, report,
        work / "original-consumer/target/debug/deps",
        work / "current-consumer/libcodex_utils_hia_native.rlib"))
    return inputs

