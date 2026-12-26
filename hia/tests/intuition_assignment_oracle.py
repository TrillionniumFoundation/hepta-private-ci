"""Compile the exact original assignment validator and real numeric/ID types."""
import hashlib
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/intuition_assignment/manifest.json"

EVALUATE = r"""
pub fn evaluate(source: &[u8]) -> [u64; 2] {
    assert!(source.len() >= 112 && source.len() <= 2144);
    assert_eq!(source.len() % 8, 0);
    let words = source[..64].chunks_exact(8)
        .map(|raw| u64::from_le_bytes(raw.try_into().unwrap())).collect::<Vec<_>>();
    assert_eq!(words[0], 1);
    assert!(words[1] <= 1);
    let count = usize::try_from(words[2]).expect("bounded candidate count");
    assert!((1..=MAX_CANDIDATES).contains(&count));
    assert_eq!(source.len(), 96 + 16 * count);
    assert_eq!(&words[6..8], &[0; 2]);
    assert!(words[3] <= ProbabilityQ32::ONE.raw());
    assert!(words[4] <= ProbabilityQ32::ONE.raw());
    let stream = Digest32::from_array(source[64..96].try_into().unwrap());
    if words[1] == 0 {
        assert_eq!(&words[3..5], &[0; 2]);
        assert!(stream.is_zero());
    }
    let digest = Digest32::from_array([1; 32]);
    let mut flags = Vec::with_capacity(count);
    let mut candidates = Vec::with_capacity(count);
    for (index, row) in source[96..].chunks_exact(16).enumerate() {
        let probability = u64::from_le_bytes(row[..8].try_into().unwrap());
        let admitted = u64::from_le_bytes(row[8..].try_into().unwrap());
        assert!(admitted <= 1);
        flags.push(admitted == 1);
        candidates.push(CalibratedActionCandidateV1 {
            candidate_id: StableId::new(format!("candidate.{index:03}")).unwrap(),
            legal: admitted == 1, hard_veto: false,
            utility: FixedQ32::from_raw(0),
            calibrated_confidence: ProbabilityQ32::ONE,
            ood_score: ProbabilityQ32::ZERO,
            assignment_probability: ProbabilityQ32::from_raw(probability).unwrap(),
            support_digest: digest,
        });
    }
    assert_eq!(words[5] as usize, flags.iter().filter(|flag| **flag).count());
    assert!(candidates.windows(2).all(|pair| pair[0].candidate_id < pair[1].candidate_id));
    let assignment = if words[1] == 0 { AssignmentModeV1::Deterministic } else {
        AssignmentModeV1::CounterBased {
            random_stream_digest: stream,
            draw: ProbabilityQ32::from_raw(words[3]).unwrap(),
            abstain_probability: ProbabilityQ32::from_raw(words[4]).unwrap(),
        }
    };
    // Only assignment, candidate IDs/probabilities and eligible references are read here.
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
    match validate_assignment(&request, &eligible) {
        Ok(()) => [0, u64::MAX],
        Err(CalibratedError::EmptyDigest("random stream")) => [1, u64::MAX],
        Err(CalibratedError::RandomDrawOutOfRange) => [2, u64::MAX],
        Err(CalibratedError::ProbabilityForIneligibleCandidate(id)) => [
            3, request.candidates.iter().position(|candidate| candidate.candidate_id.as_str() == id).unwrap() as u64
        ],
        Err(CalibratedError::ProbabilityNotNormalized) => [4, u64::MAX],
        Err(CalibratedError::Arithmetic) => [5, u64::MAX],
        value => panic!("unexpected original assignment result: {value:?}"),
    }
}
"""

def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.intuition-assignment-original.v1"
    assert manifest["revision"] == "cc314288b34383e0f1a16e958c566d3fb789bdff"
    assert manifest["tree"] == "7ff96ece42f9221bf790fe74ae129eb4c3000658"
    originals = {}
    for row in manifest["files"]:
        relative = Path(row["path"])
        assert not relative.is_absolute() and ".." not in relative.parts
        path = (ROOT / relative).resolve(strict=True)
        assert path.is_relative_to(ROOT)
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        assert path.name not in originals
        originals[path.name] = path.read_bytes()
    binding = manifest["original_validator"]
    calibrated = originals["original_calibrated.rs.txt"]
    assert hashlib.sha256(calibrated).hexdigest() == binding["sha256"]
    assert hashlib.sha1(b"blob " + str(len(calibrated)).encode() + b"\0" + calibrated).hexdigest() == binding["git_blob"]
    validator = calibrated[binding["byte_start"]:binding["byte_end"]]
    assert validator == originals["original_validate_assignment.rs.txt"]
    assert len(validator) == binding["bytes"] == 1378
    assert hashlib.sha256(validator).hexdigest() == binding["block_sha256"]
    assert b"let mut total = u128::from(abstain_probability.raw());" in validator
    prefix_row = manifest["unchanged_type_prefix_source"]
    prefix_source = (ROOT / prefix_row["path"]).read_bytes()
    assert hashlib.sha256(prefix_source).hexdigest() == prefix_row["sha256"]
    prefix = prefix_source[:prefix_row["prefix_bytes"]]
    assert prefix_row["prefix_bytes"] == 27654 and b"fn select(" not in prefix
    for name in ("bounded", "fixed", "identity"):
        assert prefix.count(originals["original_" + name + ".rs.txt"]) == 1
    zero = b"    pub const ZERO: Self = Self([0; 32]);\n"
    is_zero = b"    pub fn is_zero(self) -> bool {\n        self == Self::ZERO\n    }\n"
    digest = originals["original_digest.rs.txt"]
    assert digest.count(zero) == digest.count(is_zero) == 1
    original = (prefix + b"use std::collections::BTreeSet;\nimpl Digest32 {\n"
                + zero + b"\n" + is_zero + b"}\n\n" + validator + b"\n"
                + EVALUATE.encode() + b"\n}\n")
    assert original == originals["original.rs.txt"], "derived original changed"
    return original + originals["oracle_main.rs.txt"], manifest


def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file(), "explicit Rust compiler required"
    generated, manifest = source()
    source_path = work / "original_oracle.rs"
    source_path.write_bytes(generated)
    report["original_source"] = identity(source_path)
    report["inputs"][str(source_path)] = report["original_source"]["sha256"]
    report["original_source_authority"] = manifest
    report["original_scaffolding"] = manifest["derivation"]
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
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "3", "no")):
        binary = work / f"original-{name}"
        command([rustc, "--edition=2024", "--crate-name", "intuition_assignment_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 source_path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries
