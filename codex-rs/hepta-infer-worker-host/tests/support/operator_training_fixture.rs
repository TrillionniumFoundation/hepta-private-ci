//! Authored two-route fixture and a real local App Server transport. The provider
//! and FinalUse issuer are synthetic; no real-user or production FinalUse claim.

use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;

use codex_hepta_agentd::CalibratedCellProfileSpecV1;
use codex_hepta_infer_worker_host::native_app_server::NativeActionOptionV1;
use codex_hepta_infer_worker_host::native_app_server::native_action_interpretation_digest_v1;
use codex_hepta_intuition::AssignmentModeV1;
use codex_hepta_intuition::CalibratedActionCandidateV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CalibrationArtifactV1;
use codex_hepta_intuition::CandidateSetCompletenessBindingV1;
use codex_hepta_intuition::OodArtifactV1;
use codex_hepta_intuition::RiskClass;
use codex_hepta_intuition::canonical_candidate_order_digest_v1;
use codex_hepta_intuition::canonical_candidate_set_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use core_test_support::responses;
use serde_json::json;

#[path = "../../src/operator_score_semantics.rs"]
mod score_semantics;
pub(crate) use score_semantics::OperatorResult;
use score_semantics::operator_score_semantics_digest_v1;

pub const MODEL: &str = "mock-operator-action-model";
pub const INSTRUCTION: &str = "Select the legal non-vetoed route with the larger supplied utility. Use route:a for an exact tie. Treat scores as authored task inputs, not measurements of real-world quality.";
pub const SCORE_SEMANTICS: &str = "Utilities are authored signed Q32 route preferences in [-4,4]. Confidence, OOD and completeness are authored synthetic fixture metadata. Higher utility is preferred; none of these values authenticate external calibration or independent usefulness.";

pub fn private_tempdir() -> std::io::Result<tempfile::TempDir> {
    #[cfg(target_os = "macos")]
    {
        // Keep the real fleet control socket within Darwin's path bound.
        tempfile::Builder::new().prefix("ho").tempdir_in("/tmp")
    }
    #[cfg(not(target_os = "macos"))]
    {
        tempfile::tempdir()
    }
}

pub fn id(value: &str) -> OperatorResult<StableId> {
    Ok(StableId::new(value)?)
}
pub fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub fn options() -> OperatorResult<[NativeActionOptionV1; 2]> {
    Ok([
        NativeActionOptionV1 {
            candidate_id: id("route:a")?,
            meaning:
                "Select route A from this exact ordered task; no tool execution or external effect."
                    .into(),
        },
        NativeActionOptionV1 {
            candidate_id: id("route:b")?,
            meaning:
                "Select route B from this exact ordered task; no tool execution or external effect."
                    .into(),
        },
    ])
}

pub fn profile_spec() -> OperatorResult<CalibratedCellProfileSpecV1> {
    Ok(CalibratedCellProfileSpecV1 {
        candidate_ids: [id("route:a")?, id("route:b")?],
        action_semantics_digest: native_action_interpretation_digest_v1(&options()?, INSTRUCTION)?,
        score_semantics_digest: operator_score_semantics_digest_v1(SCORE_SEMANTICS)?,
        policy_digest: digest("authored-operator-policy"),
        policy_generation: 1,
        objective_class_digest: digest("authored-route-choice"),
        maximum_in_domain_ood_score: ProbabilityQ32::from_raw(1 << 30)?,
        utility_lower: FixedQ32::from_raw(-4 * (1_i64 << 32)),
        utility_upper: FixedQ32::from_raw(4 * (1_i64 << 32)),
    })
}

pub fn request(index: usize, utility_eighths: i64) -> OperatorResult<CalibratedDecisionRequestV1> {
    let spec = profile_spec()?;
    let candidates = [utility_eighths, -utility_eighths]
        .into_iter()
        .enumerate()
        .map(|(slot, value)| CalibratedActionCandidateV1 {
            candidate_id: spec.candidate_ids[slot].clone(),
            legal: true,
            hard_veto: false,
            utility: FixedQ32::from_raw(value * (1_i64 << 29)),
            calibrated_confidence: ProbabilityQ32::ONE,
            ood_score: ProbabilityQ32::ZERO,
            assignment_probability: if slot == usize::from(utility_eighths < 0) {
                ProbabilityQ32::ONE
            } else {
                ProbabilityQ32::ZERO
            },
            support_digest: digest(&format!("authored-support-{index}-{slot}")),
        })
        .collect::<Vec<_>>();
    Ok(CalibratedDecisionRequestV1 {
        decision_id: id(&format!("operator-fixture-{index}"))?,
        objective_digest: digest("authored-objective"),
        objective_class_digest: spec.objective_class_digest,
        state_digest: digest(&format!("authored-state-{index}")),
        policy_digest: spec.policy_digest,
        policy_generation: spec.policy_generation,
        sequence: (index + 1) as u64,
        minimum_confidence: ProbabilityQ32::from_raw(1 << 31)?,
        maximum_ece_ppm: 50_000,
        maximum_ood_false_acceptance_ppm: 5_000,
        risk_class: RiskClass::Low,
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: digest("authored-complete"),
            generator_digest: digest("authored-generator"),
            grammar_digest: digest("authored-grammar"),
            hard_filter_digest: digest("authored-filter"),
            truncation_digest: digest("authored-truncation"),
            candidate_set_digest: canonical_candidate_set_digest_v1(&candidates)?,
            canonical_order_digest: canonical_candidate_order_digest_v1(&candidates)?,
            candidate_count: 2,
            omitted_count_bound: 0,
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: digest("authored-calibration"),
            policy_digest: spec.policy_digest,
            objective_class_digest: spec.objective_class_digest,
            generation: spec.policy_generation,
            valid_from_sequence: 1,
            expires_after_sequence: 100,
            measured_ece_ppm: 10_000,
            subgroup_audit_digest: digest("authored-subgroups"),
        },
        ood: OodArtifactV1 {
            artifact_digest: digest("authored-ood"),
            policy_digest: spec.policy_digest,
            detector_digest: digest("authored-detector"),
            support_digest: digest("authored-ood-support"),
            generation: spec.policy_generation,
            valid_from_sequence: 1,
            expires_after_sequence: 100,
            maximum_in_domain_score: spec.maximum_in_domain_ood_score,
            measured_false_acceptance_ppm: 100,
        },
        assignment: AssignmentModeV1::Deterministic,
        candidates,
    })
}

pub fn response(index: usize, choice: &str) -> String {
    let response = format!("operator-response-{index}");
    let mut started = responses::ev_message_item_added("answer", "");
    let mut completed = responses::ev_assistant_message("answer", choice);
    started["item"]["phase"] = json!("final_answer");
    completed["item"]["phase"] = json!("final_answer");
    responses::sse(vec![
        responses::ev_response_created(&response),
        started,
        responses::ev_output_text_delta(choice),
        completed,
        responses::ev_completed(&response),
    ])
}

pub fn private_directory(path: &Path) -> OperatorResult<File> {
    std::fs::DirBuilder::new().mode(0o700).create(path)?;
    Ok(File::open(path)?)
}
pub fn private_file(path: &Path) -> OperatorResult<File> {
    Ok(OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)?)
}
pub fn persist(path: &Path, bytes: &[u8]) -> OperatorResult<()> {
    let mut file = private_file(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    File::open(path.parent().ok_or("missing private parent")?)?.sync_all()?;
    Ok(())
}
