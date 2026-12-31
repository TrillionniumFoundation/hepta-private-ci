"""Compile exact original Intuition selection with original numeric and ordered-ID types."""
import hashlib
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/intuition_selection/manifest.json"
BLOCKS = ("calibrated_types", "error_type", "select", "decide_routing", "decide_v2",
          "digest_type", "digest_from_array", "digest_debug", "digest_display", "candidate_limit")

EVALUATE = r"""

pub fn evaluate(source: &[u8]) -> [u64; 2] {
    assert!(source.len() >= 64);
    assert_eq!(source.len() % 8, 0);
    let words = source.chunks_exact(8)
        .map(|raw| u64::from_le_bytes(raw.try_into().unwrap())).collect::<Vec<_>>();
    let count = usize::try_from(words[2]).expect("bounded candidate count");
    assert_eq!(words[0], 1);
    assert!((1..=MAX_CANDIDATES).contains(&count));
    assert_eq!(words.len(), 8 + count * 4);
    assert!(words[1] <= 1);
    assert_eq!(&words[5..8], &[0; 3]);
    assert!(words[3] <= ProbabilityQ32::ONE.raw());
    if words[1] == 0 { assert_eq!(words[3], 0); }
    let digest = Digest32::from_array([1; 32]);
    let mut flags = Vec::with_capacity(count);
    let mut candidates = Vec::with_capacity(count);
    for (index, row) in words[8..].chunks_exact(4).enumerate() {
        assert!(row[3] <= 1);
        flags.push(row[3] == 1);
        candidates.push(CalibratedActionCandidateV1 {
            candidate_id: StableId::new(format!("candidate.{index:03}")).unwrap(),
            legal: row[3] == 1, hard_veto: false,
            utility: FixedQ32::from_raw(row[0] as i64),
            calibrated_confidence: ProbabilityQ32::from_raw(row[1]).unwrap(),
            ood_score: ProbabilityQ32::ZERO,
            assignment_probability: ProbabilityQ32::from_raw(row[2]).unwrap(),
            support_digest: digest,
        });
    }
    assert_eq!(words[4] as usize, flags.iter().filter(|flag| **flag).count());
    assert!(candidates.windows(2).all(|pair| pair[0].candidate_id < pair[1].candidate_id));
    let assignment = if words[1] == 0 { AssignmentModeV1::Deterministic } else {
        AssignmentModeV1::CounterBased {
            random_stream_digest: digest,
            draw: ProbabilityQ32::from_raw(words[3]).unwrap(),
            abstain_probability: ProbabilityQ32::ZERO,
        }
    };

    // Original select never reads these remaining request fields.
    // Public validation and complete receipts use a separate real typed oracle.
    let request = CalibratedDecisionRequestV1 {
        decision_id: StableId::new("oracle.decision").unwrap(),
        objective_digest: digest, objective_class_digest: digest,
        state_digest: digest, policy_digest: digest, policy_generation: 1, sequence: 1,
        minimum_confidence: ProbabilityQ32::ZERO,
        maximum_ece_ppm: 0, maximum_ood_false_acceptance_ppm: 0,
        risk_class: RiskClass::Low,
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: digest, generator_digest: digest, grammar_digest: digest,
            hard_filter_digest: digest, truncation_digest: digest,
            candidate_set_digest: digest, canonical_order_digest: digest,
            candidate_count: count as u32, omitted_count_bound: 0,
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: digest, policy_digest: digest, objective_class_digest: digest,
            generation: 1, valid_from_sequence: 0, expires_after_sequence: 1,
            measured_ece_ppm: 0, subgroup_audit_digest: digest,
        },
        ood: OodArtifactV1 {
            artifact_digest: digest, policy_digest: digest, detector_digest: digest,
            support_digest: digest, generation: 1,
            valid_from_sequence: 0, expires_after_sequence: 1,
            maximum_in_domain_score: ProbabilityQ32::ONE,
            measured_false_acceptance_ppm: 0,
        },
        assignment, candidates,
    };
    let eligible = request.candidates.iter().zip(flags)
        .filter_map(|(candidate, admitted)| admitted.then_some(candidate)).collect::<Vec<_>>();
    match select(&request, &eligible) {
        Ok(CalibratedDispositionV1::Selected(id)) => [
            0, request.candidates.iter().position(|candidate| candidate.candidate_id == id).unwrap() as u64
        ],
        Ok(CalibratedDispositionV1::Abstained(AbstentionReasonV1::RandomizedAbstain)) => [1, u64::MAX],
        Err(CalibratedError::Arithmetic) => [2, u64::MAX],
        value => panic!("unexpected original selection: {value:?}"),
    }
}
"""


def derive(originals, blocks):
    assert set(blocks) == set(BLOCKS)
    modules = "".join("#[allow(dead_code)]\nmod " + name + " {\n"
                      + originals[name].decode("utf-8") + "\n}\n"
                      for name in ("bounded", "fixed", "identity"))
    digest = (blocks["digest_type"] + "\nimpl Digest32 {\n"
              + blocks["digest_from_array"] + "}\n"
              + blocks["digest_debug"] + blocks["digest_display"])
    return (modules + "\npub use bounded::{BoundedText, BoundedValueError};\n"
            + "#[allow(dead_code)]\nmod original {\n"
            + "use std::fmt;\nuse super::fixed::{FixedQ32, ProbabilityQ32};\n"
            + "use super::identity::StableId;\n" + digest
            + "\n".join(blocks[key] for key in
                        ("candidate_limit", "calibrated_types", "error_type", "select"))
            + EVALUATE + "\n}\n")

def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.intuition-selection-original.v1"
    assert manifest["revision"] == "b28db7b3f34155bb0a78eccde992d699ff9600e9"
    assert manifest["tree"] == "330099206b531c0cff2a25eb76e122fe4fbdeeab"
    originals = {}
    for name, row in manifest["files"].items():
        path = ROOT / row["path"]
        assert all(identity(path)[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        originals[name] = path.read_bytes()
    blocks = {}
    for name, row in manifest["blocks"].items():
        raw = originals[row["file"]][row["byte_start"]:row["byte_end"]]
        assert len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
        assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == row["git_blob"]
        blocks[name] = raw.decode("utf-8")
    for row in manifest["typed_fixtures"]:
        path = ROOT / row["path"]
        raw = path.read_bytes()
        expected = originals[row["file"]][row["byte_start"]:row["byte_end"]]
        assert raw == expected, "typed fixture is not the original source slice"
        assert all(identity(path)[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
    original = derive(originals, blocks)
    for key in ("derived_original", "oracle_main"):
        row = manifest[key]
        assert all(identity(ROOT / row["path"])[name] == row[name] for name in ("bytes", "sha256", "git_blob"))
    assert (ROOT / manifest["derived_original"]["path"]).read_text() == original
    main = (ROOT / manifest["oracle_main"]["path"]).read_text()
    return original + main, manifest


def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file(), "explicit Rust compiler required"
    generated, manifest = source()
    source_path = work / "original_oracle.rs"
    source_path.write_text(generated, encoding="utf-8")
    report["original_source"] = identity(source_path)
    report["inputs"][str(source_path)] = report["original_source"]["sha256"]
    report["original_source_authority"] = manifest
    report["original_scaffolding"] = manifest["scaffolding"]
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    sysroot_path = command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report)
    sysroot = Path(sysroot_path.read_text().strip()).resolve(strict=True)
    paths = {rustc.resolve(strict=True), (sysroot / "bin/rustc").resolve(strict=True)}
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*rustc_driver*"))
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(path) for path in paths)
    report["original_tool_inputs"] = {str(path): identity(path) for path in sorted(paths)}
    report["inputs"].update({str(path): identity(path)["sha256"] for path in paths})
    binaries = {}
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        binary = work / f"original-{name}"
        command([rustc, "--edition=2024", "--crate-name", "intuition_selection_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 source_path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries
