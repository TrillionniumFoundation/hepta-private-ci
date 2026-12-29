//! Registered finite controls; see PROTOCOL_R01_R08_V1.md before execution.
use super::super::super::MemoryCellEditConstraintV1;
use super::super::super::MemoryCellEditGoalV1;
use super::super::super::MemoryCellEditRequestV1;
use super::super::super::MemoryCellHeadEditErrorV1;
use super::super::super::MemoryCellWeightEditErrorV1;
use super::super::super::ridge_trace;
use super::super::super::ridge_trace::Scope as TraceScope;
use super::super::MemoryCellRidgeEpochV1;
use super::super::MemoryCellRidgeExpansionRequestV1;
use super::super::MemoryCellRidgeProposalReceiptV1;
use super::super::rank_one_trace;
use super::super::rank_one_trace::Scope as RankTraceScope;
use super::super::solve::SolvedHead;
use super::*;
use pretty_assertions::assert_eq;

const Q: i64 = 4096;

fn digest(label: &[u8]) -> Digest32 {
    Digest32::of_parts(&[b"rank-one.control.v1:", label])
}

fn encoded(artifact: &MemoryCellArtifactV1) -> Vec<u8> {
    let mut bytes = b"HMCELL3\0".to_vec();
    for word in [
        1_u16,
        artifact.input_dimension as u16,
        artifact.hidden_width as u16,
        artifact.output_bits as u16,
    ] {
        bytes.extend_from_slice(&word.to_le_bytes());
    }
    bytes.extend_from_slice(&(Q as u32).to_le_bytes());
    bytes.extend_from_slice(&(artifact.weights.len() as u32).to_le_bytes());
    for word in &artifact.weights {
        bytes.extend_from_slice(&word.to_le_bytes());
    }
    bytes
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

fn epoch() -> MemoryCellRidgeEpochV1 {
    MemoryCellRidgeEpochV1 {
        epoch: digest(b"epoch"),
        encoder: digest(b"encoder"),
        preprocessor: digest(b"preprocessor"),
        target_projection: digest(b"projection"),
        objective: digest(b"objective"),
        source_scope: digest(b"source-scope"),
        lambda_raw: (Q * Q) as u64,
        identity_capacity: 16,
    }
}

fn row(identity: u8, input: &[i16], targets: &[i64], weight: u16) -> MemoryCellRidgeObservationV1 {
    MemoryCellRidgeObservationV1 {
        identity: digest(&[identity]),
        source_binding: digest(&[b's', identity]),
        input_q12: input.to_vec(),
        target_logits_q24: targets.to_vec(),
        weight,
    }
}

fn sequence() -> Vec<MemoryCellRidgeObservationV1> {
    vec![
        row(
            /*identity*/ 1,
            &[Q as i16],
            &[6 * Q],
            /*weight*/ 1,
        ),
        row(
            /*identity*/ 2,
            &[-(Q as i16)],
            &[6 * Q],
            /*weight*/ 1,
        ),
        row(/*identity*/ 3, &[0], &[8 * Q], /*weight*/ 1),
    ]
}

fn standard_pair() -> (
    MemoryCellArtifactV1,
    MemoryCellRidgeStateV1,
    MemoryCellRidgeRankOneStateV1,
) {
    let anchor = artifact((1, 1, 1), &[Q as i16, 0], &[0, 0]);
    let fresh = MemoryCellRidgeStateV1::new(&anchor, epoch()).unwrap();
    let cached = MemoryCellRidgeRankOneStateV1::from_state(
        MemoryCellRidgeStateV1::new(&anchor, epoch()).unwrap(),
    )
    .unwrap();
    (anchor, fresh, cached)
}

fn observe_exact(state: &mut MemoryCellRidgeStateV1, observation: MemoryCellRidgeObservationV1) {
    assert_eq!(
        state.observe(state.epoch_binding, state.revision, observation),
        Ok(MemoryCellRidgeMutationV1::Applied)
    );
}

fn observe_cached(
    state: &mut MemoryCellRidgeRankOneStateV1,
    observation: MemoryCellRidgeObservationV1,
) -> Result<MemoryCellRidgeRankOneMutationReceiptV1, MemoryCellRidgeRankOneErrorV1> {
    state.observe(state.state.epoch_binding, state.state.revision, observation)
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
                input_q12: vec![0; active.input_dimension],
                goal: MemoryCellEditGoalV1::ReplaceLogitsQ24(vec![0; active.output_bits]),
            }],
            maximum_delta_l2: 1.0,
            maximum_raw_logit_delta_q24: 100 * Q,
            maximum_constraint_residual_q24: 100 * Q,
        },
    }
}

fn exact_unchanged(state: &MemoryCellRidgeStateV1, before: &MemoryCellRidgeStateV1) {
    assert_eq!(state.snapshot(), before.snapshot());
    assert_eq!(state.epoch, before.epoch);
    assert_eq!(encoded(&state.anchor), encoded(&before.anchor));
    assert_eq!(state.statistics, before.statistics);
    assert_eq!(state.identities, before.identities);
    assert_eq!(state.imported, before.imported);
}

fn lower_bits(state: &MemoryCellRidgeRankOneStateV1) -> Vec<u64> {
    state.lower.iter().map(|value| value.to_bits()).collect()
}

fn unchanged(state: &MemoryCellRidgeRankOneStateV1, before: &MemoryCellRidgeRankOneStateV1) {
    exact_unchanged(&state.state, &before.state);
    assert_eq!(lower_bits(state), lower_bits(before));
    assert_eq!(
        (&state.epoch_binding, state.revision, &state.initialization),
        (
            &before.epoch_binding,
            before.revision,
            &before.initialization
        )
    );
}

fn receipt(proposal: &MemoryCellRidgeProposalV1) -> &MemoryCellRidgeProposalReceiptV1 {
    match proposal {
        MemoryCellRidgeProposalV1::NoUpdate(receipt)
        | MemoryCellRidgeProposalV1::Candidate { receipt, .. } => receipt,
    }
}

fn proposal_bytes(active: &MemoryCellArtifactV1, proposal: &MemoryCellRidgeProposalV1) -> Vec<u8> {
    match proposal {
        MemoryCellRidgeProposalV1::NoUpdate(_) => encoded(active),
        MemoryCellRidgeProposalV1::Candidate { artifact, .. } => artifact.clone(),
    }
}

fn proposal_record(proposal: &MemoryCellRidgeProposalV1) -> serde_json::Value {
    let r = receipt(proposal);
    serde_json::json!({
        "kind": match proposal { MemoryCellRidgeProposalV1::NoUpdate(_) => "NoUpdate",
            MemoryCellRidgeProposalV1::Candidate { .. } => "Candidate" },
        "request_digest": r.request_digest.to_string(),
        "candidate_digest": r.candidate_digest.to_string(),
        "active_objective": r.active_objective.total.to_string(),
        "candidate_objective": r.candidate_objective.total.to_string(),
        "maximum_relative_residual": r.solver.maximum_relative_residual,
        "factor_wall_ns": r.solver.factor_wall_nanos.to_string(),
        "solve_wall_ns": r.solver.solve_wall_nanos.to_string(),
        "diagnostic_wall_ns": r.solver.diagnostic_wall_nanos.to_string(),
        "prepare_guards_wall_ns": r.prepare_guards_wall_nanos.to_string(),
        "finalize_wall_ns": r.finalize_wall_nanos.to_string(),
        "objective_wall_ns": r.objective_wall_nanos.to_string(),
        "total_wall_ns": r.total_wall_nanos.to_string()
    })
}

fn mutation_record(r: &MemoryCellRidgeRankOneMutationReceiptV1) -> serde_json::Value {
    serde_json::json!({
        "mutation": format!("{:?}", r.mutation), "revision": r.after.revision,
        "factor_updated": r.factor_updated, "diagonal_steps": r.diagonal_steps,
        "off_diagonal_steps": r.off_diagonal_steps, "removal": r.removal,
        "clone_wall_ns": r.clone_wall_nanos.to_string(),
        "exact_mutation_wall_ns": r.exact_mutation_wall_nanos.to_string(),
        "factor_update_wall_ns": r.factor_update_wall_nanos.to_string(),
        "total_wall_ns": r.total_wall_nanos.to_string()
    })
}

fn compare_proposals(
    active: &MemoryCellArtifactV1,
    cached: &MemoryCellRidgeProposalV1,
    fresh: &MemoryCellRidgeProposalV1,
    inputs: &[Vec<i16>],
    expected_head: &[i16],
) -> serde_json::Value {
    let cached_bytes = proposal_bytes(active, cached);
    assert_eq!(cached_bytes, proposal_bytes(active, fresh));
    let left = MemoryCellArtifactV1::from_bytes(&cached_bytes).unwrap();
    let right = MemoryCellArtifactV1::from_bytes(&proposal_bytes(active, fresh)).unwrap();
    let second = (left.input_dimension + 1) * left.hidden_width;
    assert_eq!(&left.weights[second..], expected_head);
    let (a, b) = (receipt(cached), receipt(fresh));
    assert_eq!(
        (
            &a.state,
            &a.anchor_objective,
            &a.active_objective,
            &a.candidate_objective,
            &a.head_bound,
            &a.integer_constraints
        ),
        (
            &b.state,
            &b.anchor_objective,
            &b.active_objective,
            &b.candidate_objective,
            &b.head_bound,
            &b.integer_constraints
        )
    );
    assert_ne!(a.request_digest, b.request_digest);
    assert_eq!(a.solver.factor_wall_nanos, 0);
    let predictions = inputs
        .iter()
        .map(|input| {
            let a = left.predict_q12(input).unwrap();
            let b = right.predict_q12(input).unwrap();
            assert_eq!(a.logits_q24, b.logits_q24);
            serde_json::json!({"input_q12":input,"logits_q24":a.logits_q24})
        })
        .collect::<Vec<_>>();
    serde_json::json!({
        "artifact_hex": cached_bytes.iter().map(|byte| format!("{byte:02x}")).collect::<String>(),
        "head_words": expected_head, "predictions_each_arm":predictions,
        "cached":proposal_record(cached), "fresh":proposal_record(fresh)
    })
}

fn emit(control: &str, actual: serde_json::Value) {
    let trace = ridge_trace::finish(control);
    let rank_trace = rank_one_trace::finish(control);
    println!(
        "HEPTA_MEMORY_RANK_ONE_CONTROL_V1 {}",
        serde_json::json!({"control":control,"actual":actual,"trace":trace,"rank_trace":rank_trace})
    );
}

#[path = "memory_ridge_rank_one_bench_tests.rs"]
mod bench;
#[path = "memory_ridge_rank_one_lifecycle_tests.rs"]
mod lifecycle;
#[path = "memory_ridge_rank_one_numeric_tests.rs"]
mod numeric;

#[path = "memory_ridge_prequential_tests.rs"]
mod prequential;
