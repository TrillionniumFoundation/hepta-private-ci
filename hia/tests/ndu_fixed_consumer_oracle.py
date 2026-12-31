"""Compare complete retained and native NDU preference trajectories and errors."""

import os
import re
from pathlib import Path
import subprocess

from consumer_cargo_artifacts import select_libraries

from ndu_pareto_original import ROOT, frozen_sources, require, sha

DRIVER = r'''
mod error;
mod fixed;
mod model;
mod preference {
    include!("preference.rs");
    pub fn with_revision(mut state: PreferenceState, revision: u64) -> PreferenceState {
        state.revision = Revision::new(revision).unwrap();
        state.state_digest = digest_state(
            &state.subject_id, state.subject_class, state.revision,
            state.predecessor_digest, &state.values,
        );
        state
    }
}
pub use error::NduError;
pub use fixed::mul_q32_ties_even;
pub use model::*;
use codex_hepta_types::{Digest32, FixedQ32, StableId};
use preference::{PreferenceState, solve_preference_target};
fn id(s: &str) -> StableId { StableId::new(s).unwrap() }
fn values(raw: &[i64]) -> Vec<AxisValue> {
    raw.iter().enumerate().map(|(i, v)| AxisValue {
        axis: id(&format!("axis-{i:03}")), value: FixedQ32::from_raw(*v),
    }).collect()
}
fn state(raw: &[i64], class: SubjectClass) -> Result<PreferenceState, NduError> {
    PreferenceState::genesis(id("preference-native-consumer"), class, values(raw))
}
fn emit(label: &str, initial: Result<PreferenceState, NduError>, target: Vec<AxisValue>, eta: i64) {
    let result = initial.and_then(|s| solve_preference_target(s, target, FixedQ32::from_raw(eta)));
    println!("{label}\t{result:?}");
}
fn main() {
    let one = 1_i64 << 32;
    let low = 1_i64 << 28;
    let high = 1_i64 << 30;
    let eta_values = [low - 1, low, low + 1, (low + high) / 2, high - 1, high, high + 1];
    let edge = [-one, -one + 1, -one / 2, -4097, -4096, -3, -1, 0, 1, 3, 4096, 4097, one / 2, one - 1, one];
    for width in [1_usize, 2, 8, 64] {
        for scenario in 0..12_usize {
            let current: Vec<_> = (0..width).map(|i| edge[(i + scenario) % edge.len()]).collect();
            let target_raw: Vec<_> = (0..width).map(|i| edge[(i * 3 + scenario * 2) % edge.len()]).collect();
            let mut target = values(&target_raw);
            if scenario % 2 == 1 { target.reverse(); }
            let class = match scenario % 4 {
                0 => SubjectClass::System, 1 => SubjectClass::Domain,
                2 => SubjectClass::Agent, _ => SubjectClass::Episode,
            };
            for eta in eta_values {
                emit(&format!("shape-{width}-{scenario}-{eta}"), state(&current, class), target.clone(), eta);
            }
        }
    }
    for delta in [0, 1, 4095, 4096, 4097, 8191, one] {
        for eta in [low, high] {
            emit(&format!("tolerance-{delta}-{eta}"), state(&[0], SubjectClass::Agent), values(&[delta]), eta);
        }
    }
    emit("empty-initial", state(&[], SubjectClass::Agent), vec![], high);
    emit("overwide-initial", state(&vec![0; 65], SubjectClass::Agent), values(&[0]), high);
    emit("empty-target", state(&[0], SubjectClass::Agent), vec![], high);
    emit("overwide-target", state(&[0], SubjectClass::Agent), values(&vec![0; 65]), high);
    emit("initial-range", state(&[one + 1], SubjectClass::Agent), values(&[0]), high);
    emit("target-range", state(&[0], SubjectClass::Agent), values(&[one + 1]), high);
    emit("dimension", state(&[0], SubjectClass::Agent), values(&[0, 1]), high);
    let mut duplicate = values(&[0, one]);
    duplicate[1].axis = duplicate[0].axis.clone();
    emit("duplicate-target", state(&[0], SubjectClass::Agent), duplicate.clone(), high);
    duplicate[0].value = FixedQ32::from_raw(one + 1);
    emit("range-before-duplicate", state(&[0], SubjectClass::Agent), duplicate.clone(), high);
    emit("eta-before-target", state(&[0], SubjectClass::Agent), duplicate, high + 1);
    let mut corrupt = state(&[0], SubjectClass::Agent).unwrap();
    corrupt.state_digest = Digest32::ZERO;
    emit("digest", Ok(corrupt.clone()), values(&[0]), high);
    emit("target-before-digest", Ok(corrupt), values(&[one + 1]), high);
    for revision in [u64::MAX - 1, u64::MAX] {
        for target in [0, 4096, 4097, one] {
            let initial = preference::with_revision(state(&[0], SubjectClass::Agent).unwrap(), revision);
            emit(&format!("revision-{revision}-{target}"), Ok(initial), values(&[target]), high);
        }
    }
}
'''


# The current context-free solver adds a provenance field to each legacy
# iteration receipt. Require that field to be absent; all eight original
# fields and every surrounding state, termination and error byte stay exact.
LEGACY_RECEIPT = re.compile(
    r'NduSolverIterationReceipt \{ '
    r'subject_id: StableId\(BoundedText\("preference-native-consumer"\)\), '
    r'subject_class: (?:System|Domain|Agent|Episode), '
    r'iteration: [0-9]+, '
    r'predecessor_revision: Revision\([0-9]+\), '
    r'next_revision: Revision\([0-9]+\), '
    r'residual_raw: [0-9]+, '
    r'projection_count: [0-9]+, '
    r'state_digest: Digest32\("[0-9a-f]{64}"\) \}'
)


def require_preference_trace(original, current, index):
    expected, count = LEGACY_RECEIPT.subn(
        lambda match: match.group(0)[:-2] + ", source: None }", original)
    require(count == original.count("NduSolverIterationReceipt {"),
            f"unrecognized original preference receipt in case {index}")
    require(current == expected,
            f"complete preference state/receipt/error case {index} differs")
    return count


def compare_preference_consumers(work, directory, report, dependencies, bridge):
    manifest, sources, inputs = frozen_sources()
    authority = next(r for r in manifest["files"] if r["fixture"] == "preference.rs.txt")
    require(authority["git_blob"] == "e26a97ba4b9063bc85e5daa491a917b7fcc608b2",
            "retained complete preference solver differs")
    work.mkdir(parents=True, exist_ok=False)
    original_build = report["consumer_oracle"]["commands"][0]
    manifest_index = original_build["argv"].index("--manifest-path") + 1
    original = Path(original_build["argv"][manifest_index]).parent
    libraries = list(select_libraries(
        original_build, original, dependencies, ("codex_hepta_types",), inputs,
        "ambiguous real frozen primitive types").values())
    require(len(libraries) == 1, "ambiguous real frozen primitive types")
    paths = [Path(__file__).resolve(), libraries[0], bridge,
             directory / "libcodex_hia_types_fixed.a", directory / "libcodex_hia_ndu_pareto.a",
             directory / "libcodex_hia_ndu_scalarization.a",
             directory / "libcodex_hia_ndu_aggregation.a",
             directory / "libcodex_hia_ndu_candidate_admission.a",
             directory / "libcodex_hia_ndu_preference.a"]
    inputs.update({str(p): sha(p) for p in paths})
    outputs, binaries, commands = [], [], []
    report["preference_consumer"] = {
        "authority": authority, "commands": commands, "binaries": binaries,
        "inputs": inputs, "passed": False,
    }
    rustc = os.environ.get("RUSTC", "rustc")
    for label in ("original", "current"):
        folder = work / label
        folder.mkdir()
        for name in ("error", "fixed", "model", "preference"):
            if label == "original":
                content = sources[name + ".rs.txt"]
            else:
                path = ROOT / "codex-rs/hepta-ndu/src" / (name + ".rs")
                inputs[str(path)] = sha(path)
                content = path.read_text()
            (folder / (name + ".rs")).write_text(content)
        if label == "current":
            for name in ("fixed_native.rs", "preference_native.rs", "preference_receipts.rs"):
                path = ROOT / "codex-rs/hepta-ndu/src" / name
                inputs[str(path)] = sha(path)
                (folder / path.name).write_bytes(path.read_bytes())
        driver = folder / "main.rs"
        driver.write_text(DRIVER)
        binary = folder / "consumer"
        command = [rustc, "--edition=2024", "-C", "overflow-checks=yes",
                   str(driver), "-L", "dependency=" + str(dependencies),
                   "--extern", "codex_hepta_types=" + str(libraries[0]), "-o", str(binary)]
        if label == "current":
            command.extend(["--cfg", 'feature="hia-native"', "-L", "native=" + str(directory),
                            "-l", "static=codex_hia_types_fixed", "-l", "static=codex_hia_ndu_pareto",
                            "-l", "static=codex_hia_ndu_scalarization",
                            "-l", "static=codex_hia_ndu_aggregation",
                            "-l", "static=codex_hia_ndu_candidate_admission",
                            "-l", "static=codex_hia_ndu_preference",
                            "--extern", "codex_utils_hia_native=" + str(bridge)])
        result = subprocess.run(command, capture_output=True, timeout=120)
        (folder / "compile.stdout").write_bytes(result.stdout)
        (folder / "compile.stderr").write_bytes(result.stderr)
        commands.append({"label": label, "command": command, "exit_code": result.returncode,
                         "stdout": str(folder / "compile.stdout"),
                         "stderr": str(folder / "compile.stderr"),
                         "stdout_sha256": sha(folder / "compile.stdout"),
                         "stderr_sha256": sha(folder / "compile.stderr"),
                         "stdout_bytes": len(result.stdout), "stderr_bytes": len(result.stderr)})
        require(result.returncode == 0, label + " complete preference consumer compilation failed"
                + "\n" + result.stderr.decode("utf-8", errors="replace"))
        for path in folder.iterdir():
            if path.is_file():
                inputs[str(path)] = sha(path)
        run = subprocess.run([str(binary)], capture_output=True, timeout=120)
        (folder / "run.stdout").write_bytes(run.stdout)
        (folder / "run.stderr").write_bytes(run.stderr)
        require(run.returncode == 0, label + " complete preference consumer execution failed")
        outputs.append(run.stdout.decode().splitlines())
        binaries.append({"label": label, "path": str(binary), "sha256": sha(binary),
                         "output_sha256": sha(folder / "run.stdout")})
    require(len(outputs[0]) == len(outputs[1]) and len(outputs[0]) >= 360,
            "preference case inventory differs")
    source_absent_receipts = 0
    for index, (expected, actual) in enumerate(zip(*outputs, strict=True)):
        source_absent_receipts += require_preference_trace(expected, actual, index)
    errors = {line.split("\t", 1)[1].removeprefix("Err(").split("(", 1)[0].split(" ", 1)[0].removesuffix(")")
              for line in outputs[0] if "\tErr(" in line}
    required = {"InvalidEta", "PreferenceDimensionLimitExceeded", "PreferenceValueOutOfRange",
                "DuplicateAxis", "DimensionMismatch", "StateDigestMismatch", "Arithmetic", "IterationExhausted"}
    require(required <= errors, "preference typed error inventory incomplete: " + repr(required - errors))
    require(any("iterations: 0" in line and "\tOk(" in line for line in outputs[0]),
            "converged no-op trajectory was not exercised")
    require(any("iteration: 2," in line and "\tOk(" in line for line in outputs[0]),
            "multiple retained revisions and receipts were not exercised")
    require(all(sha(path) == digest for path, digest in inputs.items()),
            "preference source, harness, dependency, native library or actual executable changed")
    report["preference_consumer"] = {
        "cases": len(outputs[0]), "authority": authority, "commands": commands, "binaries": binaries,
        "errors": sorted(errors), "inputs": dict(inputs), "passed": True,
        "receipt_comparison": {"original_fields": 8, "current_source_required": None,
                               "source_absent_receipts": source_absent_receipts,
                               "original_case_outputs_unchanged": True},
        "scope": "Complete original/current solver, preference state, per-step revisions and digests, local termination, projection counts and typed failures with the actual native preference and multiplication adapters. No durable owner or product activation.",
    }
    return inputs
