"""Execute the unchanged original Rust filtering and risk-routing blocks."""
import hashlib
from pathlib import Path

from automation_interval_math_oracle import identity
import intuition_distribution_oracle as original_distribution

HERE = Path(__file__).resolve().parent
FILTER_SHA = "5c92feebdc48531575b3d4053d3d5e86697f7c002c61b1ffea56dc337175ca15"
ROUTE_SHA = "c4f02b9956e2a061e049ac6122ff5e66e1e6b26371c5ad1c6c93bae210a13cda"

PREPARE = r'''
#[derive(Clone, Copy, PartialEq)]
enum KernelRiskRouting { RequestRisk, ProfileSlowPath }

// Only signal entry to the separately qualified selector. This oracle evaluates
// the original filter and pre-selection route, not candidate scoring or draws.
fn select(_: &CalibratedDecisionRequestV1, eligible: &[&CalibratedActionCandidateV1])
    -> Result<CalibratedDispositionV1, CalibratedError> {
    Ok(CalibratedDispositionV1::Selected(eligible[0].candidate_id.clone()))
}

pub fn evaluate(source: &[u8]) -> Result<Vec<u8>, CalibratedError> {
    let words = source.chunks_exact(8).map(|raw| u64::from_le_bytes(raw.try_into().unwrap()))
        .collect::<Vec<_>>();
    let count = words[1] as usize;
    assert_eq!(words[0], 1);
    assert!((1..=128).contains(&count));
    assert_eq!(source.len(), 64 + 32 * count);
    assert_eq!(&words[6..8], &[0, 0]);
    let digest = Digest32::from_array([1; 32]);
    let candidates = source[64..].chunks_exact(32).enumerate().map(|(index, bytes)| {
        let row = bytes.chunks_exact(8).map(|raw| u64::from_le_bytes(raw.try_into().unwrap()))
            .collect::<Vec<_>>();
        assert!(row[0] <= 1 && row[1] <= 1);
        CalibratedActionCandidateV1 {
            candidate_id: StableId::new(format!("candidate.{index:03}")).unwrap(),
            legal: row[0] == 1, hard_veto: row[1] == 1,
            utility: FixedQ32::from_raw(0),
            calibrated_confidence: ProbabilityQ32::from_raw(row[2]).unwrap(),
            ood_score: ProbabilityQ32::from_raw(row[3]).unwrap(),
            assignment_probability: ProbabilityQ32::ZERO, support_digest: digest,
        }
    }).collect::<Vec<_>>();
    let request = CalibratedDecisionRequestV1 {
        decision_id: StableId::new("oracle.decision").unwrap(),
        objective_digest: digest, objective_class_digest: digest, state_digest: digest,
        policy_digest: digest, policy_generation: 1, sequence: 1,
        minimum_confidence: ProbabilityQ32::from_raw(words[2]).unwrap(),
        maximum_ece_ppm: 0, maximum_ood_false_acceptance_ppm: 0,
        risk_class: match words[4] { 0 => RiskClass::Low, 1 => RiskClass::Elevated,
                                    2 => RiskClass::High, _ => panic!("risk") },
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
            support_digest: digest, generation: 1, valid_from_sequence: 0,
            expires_after_sequence: 1,
            maximum_in_domain_score: ProbabilityQ32::from_raw(words[3]).unwrap(),
            measured_false_acceptance_ppm: 0,
        },
        assignment: AssignmentModeV1::Deterministic, candidates,
    };
    let routing = match words[5] { 0 => KernelRiskRouting::RequestRisk,
                                  1 => KernelRiskRouting::ProfileSlowPath, _ => panic!("routing") };
'''

FINISH = r'''
    let route = match disposition {
        CalibratedDispositionV1::Selected(_) => 0,
        CalibratedDispositionV1::SlowPath(SlowPathReasonV1::HighRisk) => 1,
        CalibratedDispositionV1::Abstained(AbstentionReasonV1::NoLegalCandidate) => 2,
        CalibratedDispositionV1::SlowPath(SlowPathReasonV1::OutOfDistribution) => 3,
        CalibratedDispositionV1::SlowPath(SlowPathReasonV1::LowConfidence) => 4,
        CalibratedDispositionV1::SlowPath(SlowPathReasonV1::Unsupported) => 5,
        _ => panic!("route outside the original pre-selector branches"),
    };
    let mut output = Vec::new();
    for word in [1, count as u64, route, eligible.len() as u64, legal_count as u64,
                 ood_count as u64, low_confidence_count as u64, source.len() as u64] {
        output.extend_from_slice(&word.to_le_bytes());
    }
    output.extend_from_slice(source);
    for candidate in &request.candidates {
        let included = eligible.iter().any(|reference| std::ptr::eq(*reference, candidate));
        output.extend_from_slice(&u64::from(included).to_le_bytes());
    }
    output.extend_from_slice(&[0; 16]);
    Ok(output)
}
}
fn main() {
    use std::io::{Read, Write};
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    let mut at = 0usize;
    let mut output = Vec::new();
    while at < input.len() {
        let size = u32::from_le_bytes(input[at..at + 4].try_into().unwrap()) as usize;
        at += 4;
        let result = original::evaluate(&input[at..at + size]).unwrap();
        at += size;
        output.extend_from_slice(&(result.len() as u32).to_le_bytes());
        output.extend_from_slice(&result);
    }
    std::io::stdout().write_all(&output).unwrap();
}
'''


def source():
    _, manifest = original_distribution.source()
    original = (HERE / "fixtures/intuition_distribution/original_decide_calibrated_with_routing.rs.txt").read_bytes()
    assert hashlib.sha256(original).hexdigest() == "4b3eaaa8238a5155bbbe4e5eba85e951b6f0d87675e239e0f2b2b1796e5933de"
    filter_block = original[original.index(b"    let mut legal_count"):original.index(b"    validate_assignment")].rstrip() + b"\n"
    route_block = original[original.index(b"    let disposition ="):original.index(b"    let (propensities")].rstrip() + b"\n"
    assert len(filter_block) == 650 and hashlib.sha256(filter_block).hexdigest() == FILTER_SHA
    assert len(route_block) == 791 and hashlib.sha256(route_block).hexdigest() == ROUTE_SHA
    prefix_row = manifest["unchanged_type_prefix_source"]
    prefix = (HERE.parent.parent / prefix_row["path"]).read_bytes()[:prefix_row["prefix_bytes"]]
    assert hashlib.sha256(prefix).hexdigest() == prefix_row["prefix_sha256"]
    generated = prefix + PREPARE.encode() + filter_block + route_block + FINISH.encode()
    return generated, {"revision": manifest["revision"], "tree": manifest["tree"],
                       "filter_sha256": FILTER_SHA, "route_sha256": ROUTE_SHA,
                       "type_prefix": prefix_row, "gate": identity(Path(__file__).resolve()),
                       "scope": "Unchanged original filter and pre-selector route only; assignment, selection and receipt have separate original gates."}
