//! Canonical identity of the owned, normalized cohort; not data authentication.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CellHeadHoldoutCohortV1;

pub(super) fn cohort_digest(cohort: &CellHeadHoldoutCohortV1) -> Digest32 {
    let mut bytes = b"hepta.cell-head.holdout-cohort.v1\0".to_vec();
    bytes.extend_from_slice(cohort.source_binding_digest.as_array());
    length(&mut bytes, cohort.training.len());
    for row in &cohort.training {
        for id in [
            &row.decision_id,
            &row.principal_lineage,
            &row.episode_lineage,
            &row.window_id,
            &row.action_id,
        ] {
            crate::push_id(&mut bytes, id);
        }
        bytes.extend_from_slice(&row.outcome.raw().to_be_bytes());
        bytes.extend_from_slice(&row.observed_at.to_be_bytes());
        bytes.extend_from_slice(row.evidence_digest.as_array());
    }
    length(&mut bytes, cohort.targets.len());
    for row in &cohort.targets {
        for id in [
            &row.decision_id,
            &row.principal_lineage,
            &row.episode_lineage,
            &row.window_id,
        ] {
            crate::push_id(&mut bytes, id);
        }
        bytes.extend_from_slice(&row.decision_at.to_be_bytes());
        ids(&mut bytes, &row.actions);
    }
    length(&mut bytes, cohort.observations.len());
    for row in &cohort.observations {
        crate::push_id(&mut bytes, &row.decision_id);
        crate::push_id(&mut bytes, &row.chosen_action);
        bytes.extend_from_slice(&row.finalized_outcome.raw().to_be_bytes());
        bytes.extend_from_slice(&row.outcome_observed_at.to_be_bytes());
        bytes.extend_from_slice(row.outcome_evidence.as_array());
        length(&mut bytes, row.actions.len());
        for action in &row.actions {
            crate::push_id(&mut bytes, &action.action_id);
            bytes.extend_from_slice(&action.behavior_probability.raw().to_be_bytes());
        }
    }
    length(&mut bytes, cohort.features.len());
    for row in &cohort.features {
        crate::push_id(&mut bytes, &row.decision_id);
        bytes.extend_from_slice(&row.available_at.to_be_bytes());
        crate::push_id(&mut bytes, row.batch.request_id());
        bytes.extend_from_slice(&row.batch.generation().get().to_be_bytes());
        for digest in [
            row.batch.encoder_digest(),
            row.batch.input_digest(),
            row.batch.feature_digest(),
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        ids(&mut bytes, row.batch.cell_ids());
    }
    length(&mut bytes, cohort.assignments.len());
    for row in &cohort.assignments {
        crate::push_id(&mut bytes, &row.decision_id);
        crate::push_id(&mut bytes, &row.cluster_id);
    }
    ids(&mut bytes, &cohort.snapshot_ids);
    ids(&mut bytes, &cohort.future_window_ids);
    Digest32::of_bytes(&bytes)
}

fn ids(bytes: &mut Vec<u8>, values: &[StableId]) {
    length(bytes, values.len());
    for value in values {
        crate::push_id(bytes, value);
    }
}

fn length(bytes: &mut Vec<u8>, value: usize) {
    bytes.extend_from_slice(&(value as u64).to_be_bytes());
}
