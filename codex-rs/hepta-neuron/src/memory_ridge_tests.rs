use super::super::MemoryCellEditConstraintV1;
use super::super::MemoryCellEditGoalV1;
use super::super::MemoryCellEditRequestV1;
use super::super::MemoryCellWeightEditErrorV1;
use super::super::ridge_trace::Scope as TraceScope;
use super::*;
use pretty_assertions::assert_eq;

const Q: i64 = 4096;

#[derive(Clone, Copy)]
enum Feature {
    Identity,
    Zero,
}

fn artifact(feature: Feature, head: &[i16]) -> MemoryCellArtifactV1 {
    let bits = head.len() / 2;
    let mut bytes = b"HMCELL3\0".to_vec();
    for word in [1_u16, 1, 1, bits as u16] {
        bytes.extend_from_slice(&word.to_le_bytes());
    }
    bytes.extend_from_slice(&(Q as u32).to_le_bytes());
    bytes.extend_from_slice(&((head.len() + 2) as u32).to_le_bytes());
    let first = match feature {
        Feature::Identity => Q as i16,
        Feature::Zero => 0,
    };
    for word in [first, 0].iter().chain(head) {
        bytes.extend_from_slice(&word.to_le_bytes());
    }
    MemoryCellArtifactV1::from_bytes(&bytes).unwrap()
}

fn digest(label: &[u8]) -> Digest32 {
    Digest32::of_parts(&[b"ridge.control.v1:", label])
}

fn epoch() -> MemoryCellRidgeEpochV1 {
    MemoryCellRidgeEpochV1 {
        epoch: digest(b"epoch"),
        encoder: digest(b"encoder"),
        preprocessor: digest(b"preprocessor"),
        target_projection: digest(b"projection"),
        objective: digest(b"objective"),
        source_scope: digest(b"source-scope"),
        lambda_raw: (Q * Q) as u64,
        identity_capacity: 8,
    }
}

fn row(identity: u8, input: i16, targets: &[i64]) -> MemoryCellRidgeObservationV1 {
    MemoryCellRidgeObservationV1 {
        identity: digest(&[identity]),
        source_binding: digest(&[b's', identity]),
        input_q12: vec![input],
        target_logits_q24: targets.to_vec(),
        weight: 1,
    }
}

fn observe(
    state: &mut MemoryCellRidgeStateV1,
    row: MemoryCellRidgeObservationV1,
) -> Result<MemoryCellRidgeMutationV1, MemoryCellRidgeErrorV1> {
    state.observe(state.epoch_binding, state.revision, row)
}

fn request(
    state: &MemoryCellRidgeStateV1,
    active: &MemoryCellArtifactV1,
) -> MemoryCellRidgeProposalRequestV1 {
    MemoryCellRidgeProposalRequestV1 {
        expected_epoch: state.epoch_binding,
        expected_revision: state.revision,
        expected_active_digest: active.digest,
        active_generation: 1,
        minimum_objective_improvement: 1,
        hard_guards: MemoryCellEditRequestV1 {
            encoder_digest: state.epoch.encoder,
            objective_digest: state.epoch.objective,
            constraints: vec![MemoryCellEditConstraintV1 {
                input_q12: vec![-(Q as i16)],
                goal: MemoryCellEditGoalV1::PreserveLogits,
            }],
            maximum_delta_l2: 1.0,
            maximum_raw_logit_delta_q24: 100 * Q,
            maximum_constraint_residual_q24: 0,
        },
    }
}

fn unchanged(state: &MemoryCellRidgeStateV1, before: &MemoryCellRidgeStateV1) {
    assert_eq!(state.snapshot(), before.snapshot());
    assert_eq!(state.statistics, before.statistics);
    assert_eq!(state.identities, before.identities);
    assert_eq!(state.imported, before.imported);
}

fn noisy_state() -> (MemoryCellArtifactV1, MemoryCellRidgeStateV1) {
    let anchor = artifact(Feature::Identity, &[0, 0]);
    let mut state = MemoryCellRidgeStateV1::new(&anchor, epoch()).unwrap();
    observe(&mut state, row(/*identity*/ 1, Q as i16, &[4 * Q])).unwrap();
    observe(&mut state, row(/*identity*/ 2, Q as i16, &[8 * Q])).unwrap();
    (anchor, state)
}

#[path = "memory_ridge_lifecycle_tests.rs"]
mod lifecycle;
#[path = "memory_ridge_proposal_tests.rs"]
mod proposal;

fn emit(control: &str, actual: serde_json::Value) {
    let trace = super::super::ridge_trace::finish(control);
    println!(
        "HEPTA_MEMORY_RIDGE_CONTROL_V1 {}",
        serde_json::json!({"control": control, "actual": actual, "trace": trace})
    );
}
