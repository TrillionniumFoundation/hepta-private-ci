//! Fixed feature-expansion controls. All literals are frozen before execution.
use super::super::super::MemoryCellEditConstraintV1;
use super::super::super::MemoryCellEditGoalV1;
use super::super::super::MemoryCellEditRequestV1;
use super::super::super::ridge_trace::Scope as TraceScope;
use super::super::MemoryCellRidgeEpochV1;
use super::super::MemoryCellRidgeMutationV1;
use super::super::MemoryCellRidgeObservationV1;
use super::super::MemoryCellRidgeProposalRequestV1;
use super::super::MemoryCellRidgeProposalV1;
use super::*;
use pretty_assertions::assert_eq;

const Q: i64 = 4096;

fn digest(label: &[u8]) -> Digest32 {
    Digest32::of_parts(&[b"feature-expansion.control.v1:", label])
}

fn artifact(shape: (usize, usize, usize), first: &[i16], head: &[i16]) -> MemoryCellArtifactV1 {
    let (d, h, k) = shape;
    assert_eq!(first.len(), (d + 1) * h);
    assert_eq!(head.len(), (h + 1) * k);
    let mut bytes = b"HMCELL3\0".to_vec();
    for word in [1_u16, d as u16, h as u16, k as u16] {
        bytes.extend_from_slice(&word.to_le_bytes());
    }
    bytes.extend_from_slice(&(Q as u32).to_le_bytes());
    bytes.extend_from_slice(&((first.len() + head.len()) as u32).to_le_bytes());
    for word in first.iter().chain(head) {
        bytes.extend_from_slice(&word.to_le_bytes());
    }
    MemoryCellArtifactV1::from_bytes(&bytes).unwrap()
}

fn epoch(capacity: usize) -> MemoryCellRidgeEpochV1 {
    MemoryCellRidgeEpochV1 {
        epoch: digest(b"original-epoch"),
        encoder: digest(b"encoder"),
        preprocessor: digest(b"preprocessor"),
        target_projection: digest(b"projection"),
        objective: digest(b"objective"),
        source_scope: digest(b"source-scope"),
        lambda_raw: (Q * Q) as u64,
        identity_capacity: capacity,
    }
}

fn row(identity: u8, input: &[i16], target: &[i64], weight: u16) -> MemoryCellRidgeObservationV1 {
    MemoryCellRidgeObservationV1 {
        identity: digest(&[identity]),
        source_binding: digest(&[b's', identity]),
        input_q12: input.to_vec(),
        target_logits_q24: target.to_vec(),
        weight,
    }
}

fn observe(state: &mut MemoryCellRidgeStateV1, row: MemoryCellRidgeObservationV1) {
    assert_eq!(
        state
            .observe(state.epoch_binding, state.revision, row)
            .unwrap(),
        MemoryCellRidgeMutationV1::Applied
    );
}

fn request(
    state: &MemoryCellRidgeStateV1,
    active: &MemoryCellArtifactV1,
    columns: &[i16],
    additional: usize,
) -> MemoryCellRidgeExpansionRequestV1 {
    MemoryCellRidgeExpansionRequestV1 {
        expected_epoch: state.epoch_binding,
        expected_revision: state.revision,
        expected_active_digest: active.digest,
        active_generation: 7,
        new_epoch: digest(b"expanded-epoch"),
        additional_hidden_width: additional,
        first_layer_columns: columns.to_vec(),
    }
}

fn unchanged(state: &MemoryCellRidgeStateV1, before: &MemoryCellRidgeStateV1) {
    assert_eq!(state.snapshot(), before.snapshot());
    assert_eq!(state.statistics, before.statistics);
    assert_eq!(state.identities, before.identities);
    assert_eq!(state.imported, before.imported);
    assert_eq!(state.epoch, before.epoch);
    assert_eq!(state.anchor.weights, before.anchor.weights);
    assert_eq!(state.anchor.digest, before.anchor.digest);
}

fn head(artifact: &MemoryCellArtifactV1) -> &[i16] {
    &artifact.weights[(artifact.input_dimension + 1) * artifact.hidden_width..]
}

fn proposal_request(
    state: &MemoryCellRidgeStateV1,
    active: &MemoryCellArtifactV1,
    guard: MemoryCellEditGoalV1,
) -> MemoryCellRidgeProposalRequestV1 {
    MemoryCellRidgeProposalRequestV1 {
        expected_epoch: state.epoch_binding,
        expected_revision: state.revision,
        expected_active_digest: active.digest,
        active_generation: 7,
        minimum_objective_improvement: 1,
        hard_guards: MemoryCellEditRequestV1 {
            encoder_digest: state.epoch.encoder,
            objective_digest: state.epoch.objective,
            constraints: vec![MemoryCellEditConstraintV1 {
                input_q12: vec![0],
                goal: guard,
            }],
            maximum_delta_l2: 1.0,
            maximum_raw_logit_delta_q24: 100 * Q,
            maximum_constraint_residual_q24: 0,
        },
    }
}

fn symmetric_state(first: i16) -> (MemoryCellArtifactV1, MemoryCellRidgeStateV1) {
    let anchor = artifact(/*shape*/ (1, 1, 1), &[first, 0], &[0, 0]);
    let mut state = MemoryCellRidgeStateV1::new(&anchor, epoch(/*capacity*/ 8)).unwrap();
    observe(
        &mut state,
        row(
            /*identity*/ 1,
            &[Q as i16],
            &[4 * Q],
            /*weight*/ 1,
        ),
    );
    observe(
        &mut state,
        row(
            /*identity*/ 2,
            &[-(Q as i16)],
            &[-4 * Q],
            /*weight*/ 1,
        ),
    );
    (anchor, state)
}

fn assert_non_authorizing(receipt: &MemoryCellRidgeExpansionReceiptV1) {
    assert!(!receipt.source_authority_revalidated);
    assert!(!receipt.serving_adoption_authorized);
    assert!(!receipt.feature_novelty_established);
    assert!(!receipt.useful_work_established);
}

fn emit(control: &str, actual: serde_json::Value) {
    let trace = super::super::super::ridge_trace::finish(control);
    println!(
        "HEPTA_MEMORY_FEATURE_EXPANSION_CONTROL_V1 {}",
        serde_json::json!({"control": control, "actual": actual, "trace": trace})
    );
}

#[path = "memory_ridge_expand_lifecycle_tests.rs"]
mod lifecycle;
#[path = "memory_ridge_expand_numeric_tests.rs"]
mod numeric;
