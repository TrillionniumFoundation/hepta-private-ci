"""Execute frozen/current complete V1 functions with real frozen primitive types."""

import json
import os
from pathlib import Path
import shutil
import subprocess

from context_v1_selection_original import FIXTURES, ROOT, frozen_sources, require, sha

PREFIX = """use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::fmt;
use codex_hepta_types::{AuthorityPosture, Digest32, StableId};
mod requirements;
mod candidate_bound;
pub use requirements::{CompilationRequirementsV1, MandatoryContextGroup, compile_with_requirements};
pub use candidate_bound::{CandidateBoundContextCompilationReceipt, compile_candidate_bound,
                         compile_candidate_bound_with_requirements};
"""


def bind(inputs, *paths):
    inputs.update({str(path): sha(path) for path in paths})


def subject(work, lib, requirements, candidate, adapter=None):
    work.mkdir(parents=True, exist_ok=False)
    (work / "subject").mkdir()
    source = PREFIX
    if adapter is not None:
        source += "#[cfg(feature = \"hia-native\")]\n#[path = " + json.dumps(str(adapter)) + "]\n"
        source += "mod context_v1_selection_native;\n"
    source += lib[lib.index("const MAX_ITEMS:"):]
    (work / "subject.rs").write_text(source)
    for name, raw in (("requirements", requirements), ("candidate_bound", candidate)):
        # Only import roots change to place the original crate functions in a
        # harness module. All validation, selection and receipt bodies are exact.
        raw = raw.replace("use crate::", "use super::")
        (work / "subject" / (name + ".rs")).write_text(raw)
    shutil.copy2(FIXTURES / "consumer_main.rs", work / "main.rs")


def command(argv, work, stem):
    result = subprocess.run(argv, capture_output=True, timeout=240)
    (work / (stem + ".stdout")).write_bytes(result.stdout)
    (work / (stem + ".stderr")).write_bytes(result.stderr)
    require(result.returncode == 0, "V1 consumer compilation failed: " + stem)
    return {"argv": argv, "exit_code": result.returncode,
            "stdout": str(work / (stem + ".stdout")),
            "stderr": str(work / (stem + ".stderr"))}


def build_consumers(work, directory, report):
    manifest, sources, inputs = frozen_sources()
    bind(inputs, Path(__file__).resolve(), FIXTURES / "consumer_main.rs",
         FIXTURES / "oracle.Cargo.toml", FIXTURES / "oracle-types.Cargo.toml",
         FIXTURES / "oracle.Cargo.lock")
    original = work / "original-consumer"
    original.mkdir(parents=True, exist_ok=False)
    subject(original / "src", sources["context_lib.rs.txt"], sources["requirements.rs.txt"],
            sources["candidate_bound.rs.txt"])
    shutil.copy2(FIXTURES / "oracle.Cargo.toml", original / "Cargo.toml")
    shutil.copy2(FIXTURES / "oracle.Cargo.lock", original / "Cargo.lock")
    types = original / "frozen-types"
    (types / "src").mkdir(parents=True)
    shutil.copy2(FIXTURES / "oracle-types.Cargo.toml", types / "Cargo.toml")
    (types / "src/lib.rs").write_text(
        "mod bounded;\nmod digest;\nmod identity;\n"
        "pub use bounded::{BoundedText, BoundedValueError};\n"
        "pub use digest::Digest32;\npub use identity::{StableId, AuthorityPosture};\n")
    for name in ("bounded", "digest", "identity"):
        (types / "src" / (name + ".rs")).write_text(sources["types_" + name + ".rs.txt"])
    target = original / "target"
    commands = [command([os.environ.get("CARGO", "cargo"), "build", "--locked",
                         "--manifest-path", str(original / "Cargo.toml"),
                         "--target-dir", str(target)], work, "original-build")]
    old_binary = target / "debug/hia-context-v1-original"
    dependencies = target / "debug/deps"
    rustc = os.environ.get("RUSTC", "rustc")
    current = work / "current-consumer"
    current.mkdir()
    crate = ROOT / "codex-rs/hepta-context-compiler/src"
    adapter = crate / "context_v1_selection_native.rs"
    current_inputs = [crate / "lib.rs", crate / "requirements.rs", crate / "candidate_bound.rs",
                      adapter, ROOT / "codex-rs/utils/hia-native/src/lib.rs",
                      ROOT / "codex-rs/utils/hia-native/src/borrowed.rs",
                      ROOT / "codex-rs/utils/hia-native/src/context_v1_selection.rs",
                      directory / "libcodex_hia_context_v1_selection.a"]
    bind(inputs, *current_inputs)
    subject(current / "src", (crate / "lib.rs").read_text(),
            (crate / "requirements.rs").read_text(), (crate / "candidate_bound.rs").read_text(),
            adapter)
    bridge = current / "libcodex_utils_hia_native.rlib"
    commands.append(command(
        [rustc, "--edition=2024", "--crate-name", "codex_utils_hia_native", "--crate-type", "rlib",
         "--cfg", 'feature="context-v1-selection"', "--cfg", 'feature="hia-native"',
         str(ROOT / "codex-rs/utils/hia-native/src/lib.rs"), "-o", str(bridge)], work, "bridge-build"))
    libraries = {}
    for name in ("codex_hepta_types", "serde_json"):
        candidates = list(dependencies.glob("lib" + name + "-*.rlib"))
        require(len(candidates) == 1, "ambiguous V1 consumer dependency: " + name)
        libraries[name] = candidates[0]
        bind(inputs, candidates[0])
    binary = current / "consumer"
    argv = [rustc, "--edition=2024", "-C", "overflow-checks=yes",
            "--cfg", 'feature="hia-native"', str(current / "src/main.rs"),
            "-L", "dependency=" + str(dependencies), "-L", "native=" + str(directory),
            "-l", "static=codex_hia_context_v1_selection",
            "--extern", "codex_utils_hia_native=" + str(bridge), "-o", str(binary)]
    for name, path in libraries.items():
        argv.extend(["--extern", name + "=" + str(path)])
    commands.append(command(argv, work, "current-build"))
    bind(inputs, old_binary, binary, bridge)
    for folder in (original / "src", types / "src", current / "src"):
        bind(inputs, *(path for path in folder.rglob("*") if path.is_file()))
    report["consumer_oracle"] = {
        "source_authority": manifest, "commands": commands, "inputs": dict(inputs),
        "original_binary_sha256": sha(old_binary), "current_binary_sha256": sha(binary),
        "whole_crate_qualified": False,
        "scope": "Complete frozen/current V1 functions, unchanged requirements and candidate-bound consumers, actual safe FFI and actual native adapter. Frozen real Digest32/StableId/AuthorityPosture execute with pinned sha2; only module import paths and test harness construction are adapted. Full crate and Agentd owner profiles remain separate gates.",
    }
    return old_binary, binary, inputs


def compare_consumers(work, directory, report):
    from context_v1_consumer_cases import consumer_cases
    case_path = Path(__file__).resolve().with_name("context_v1_consumer_cases.py")
    case_sha = sha(case_path)
    work.mkdir(parents=True, exist_ok=False)
    old, current, inputs = build_consumers(work, directory, report)
    inputs[str(case_path)] = case_sha
    cases = consumer_cases()
    payload = json.dumps(cases, ensure_ascii=False).encode()
    (work / "cases.json").write_bytes(payload)
    outputs = []
    for label, binary in (("original", old), ("current", current)):
        run = subprocess.run([str(binary)], input=payload, capture_output=True, timeout=120)
        (work / (label + ".stdout")).write_bytes(run.stdout)
        (work / (label + ".stderr")).write_bytes(run.stderr)
        require(run.returncode == 0, "V1 consumer execution failed: " + label)
        outputs.append(json.loads(run.stdout))
    require(len(outputs[0]) == len(cases) == len(outputs[1]), "V1 consumer case inventory differs")
    for index, (case, expected, actual) in enumerate(zip(cases, *outputs, strict=True)):
        require(expected == actual, f"V1 consumer case {index} ({case['name']}) differs: "
                f"{expected!r} != {actual!r}")
    errors = sorted({value["error"].split(" ", 1)[0].split("(", 1)[0]
                     for value in outputs[0] if "error" in value})
    expected_errors = {"ItemLimitExceeded", "InvalidTokenBudget", "EmptyDigest", "DuplicateItem",
                       "ZeroTokenItem", "SecretRejected", "InsufficientContext",
                       "RequirementLimitExceeded", "RequirementSnapshotMismatch",
                       "RequirementObjectiveMismatch", "EmptyRequirementGroup",
                       "DuplicateRequirementGroup", "DuplicateRequirementItem",
                       "UnknownRequiredItem", "RequiredItemMismatch"}
    require(set(errors) == expected_errors, "V1 original error inventory is incomplete")
    report["consumer_cases"] = len(cases)
    report["consumer_error_variants"] = errors
    report["consumer_original_output_sha256"] = sha(work / "original.stdout")
    report["consumer_current_output_sha256"] = sha(work / "current.stdout")
    report["consumer_oracle"]["inputs"] = dict(inputs)
    require(all(sha(path) == digest for path, digest in inputs.items()),
            "V1 consumer source, generated harness, dependency or executable changed")
    return inputs
