//! Original synthetic learning bundle and receipt helpers. No production authority.

use codex_hepta_learning_artifacts::CellBundleComponentsV1;
use codex_hepta_learning_artifacts::CellCompatibilityBundleV1;
use codex_hepta_learning_artifacts::LearningIterationCoordinatorV1;
use codex_hepta_learning_artifacts::LearningIterationObservationV1;
use codex_hepta_learning_artifacts::LearningIterationReceiptV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

fn d(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

pub(crate) fn baseline() -> anyhow::Result<CellCompatibilityBundleV1> {
    Ok(CellCompatibilityBundleV1 {
        artifact_id: StableId::new("fixture-baseline")?,
        generation: Generation::new(/*value*/ 1)?,
        components: CellBundleComponentsV1 {
            base: d("base"),
            organ_adapter: None,
            cell_adapter: None,
            heads: d("heads"),
            composition: d("composition"),
            encoder: d("encoder"),
            tokenizer: d("tokenizer"),
            normalizer: d("normalizer"),
            calibration: d("calibration"),
            numeric_profile: d("numeric"),
            output_schema: d("output"),
            state_schema: d("state"),
            state_semantics: d("semantics"),
        },
        training_lineage: None,
        rollback_predecessor: None,
    })
}

pub(crate) fn observed(
    coordinator: &LearningIterationCoordinatorV1,
    observation: LearningIterationObservationV1,
) -> LearningIterationReceiptV1 {
    let snapshot = coordinator.snapshot();
    LearningIterationReceiptV1 {
        operation_id: snapshot.request.operation_id.clone(),
        predecessor: snapshot.head_digest,
        actor_id: snapshot.owners.owner(observation.stage()).clone(),
        evidence_digest: d("fixture-role-attestation"),
        observed_unix_seconds: 20,
        observation,
    }
}
