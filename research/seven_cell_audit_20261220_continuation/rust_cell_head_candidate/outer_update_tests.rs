use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::credit_update_tests::Fixture;
use crate::decode_head_v1;
use crate::encode_head_v1;

const Q: i64 = 1 << 24;

fn d(name: &str) -> Digest32 {
    Digest32::of_bytes(name.as_bytes())
}

fn id(name: &str) -> StableId {
    StableId::new(name).unwrap()
}

// Valid declared fixture using real product types. These declarations do not
// authenticate an artifacts owner's bundle-to-head relationship or calibration.
fn definition(head: &CellHeadV1, request: &CellUpdateRequestV1) -> CellDefinitionV1 {
    let native = SparseConfig {
        model_digest: head.head_digest(),
        normalization_digest: d("normalizer"),
        generation: head.generation(),
        width: 5,
        top_k: 1,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: Q,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q / 8,
        threshold_rate_q24: Q / 8,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("outer.config"),
        generation: head.generation(),
        model_id: id("outer.model"),
        model_manifest_digest: d("manifest"),
        encoder_digest: head.encoder_digest(),
        head_digest: head.head_digest(),
        weights_digest: Digest32::of_bytes(&encode_head_v1(head).unwrap()),
        tokenizer_digest: d("tokenizer"),
        preprocessor_digest: d("preprocessor"),
        quantization_digest: d("quantization"),
        runtime_digest: d("runtime"),
        device_digest: d("device"),
        normalization_digest: native.normalization_digest,
        native_config_digest: native.digest().unwrap(),
        input_feature_dimension: head.input_width(),
        state_width: native.width,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: d("calibration"),
            ood_artifact_digest: d("ood"),
            generation: head.generation(),
            valid_from_sequence: 1,
            expires_after_sequence: 32,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 1000,
            maximum_ece_ppm: 50_000,
            measured_false_acceptance_ppm: 1000,
            maximum_false_acceptance_ppm: 20_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1000,
            p99_latency_micros: 2000,
            transient_allocation_bytes: 16384,
            checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    };
    CellDefinitionV1 {
        cell_id: head.cell_id().clone(),
        bundle_digest: request.base_bundle_digest,
        state_schema_digest: d("schema"),
        runtime,
        native,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("a"),
                activation_index: 0,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("b"),
                activation_index: 1,
                kind: CellCandidateKindV1::SlowPath,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 4,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: 64,
        max_queue_age_micros: 1000,
        max_resident_bytes: 16384,
    }
}

#[test]
fn outer_owner_proposes_real_head_without_mutating_snapshot() {
    let f = Fixture::new();
    let mut port = f.port();
    let request = f.request(&port);
    let source = crate::tests::source();
    let definition = definition(&source, &request);
    let mut owner = CellPartitionOwnerV1::new(
        /*max_partitions*/ 1, /*max_receipts_per_partition*/ 4,
    )
    .unwrap();
    owner
        .admit(
            request.scope.clone(),
            &definition,
            request.source_frontier,
            /*writer_epoch*/ 1,
        )
        .unwrap();
    let before = owner.snapshot(&request.scope).unwrap();
    let CellUpdateOutcomeV1::Candidate(meta) =
        propose_cell_update(&definition, &owner, &mut port, &request).unwrap()
    else {
        panic!("candidate required")
    };
    assert_eq!(owner.snapshot(&request.scope).unwrap(), before);
    let artifact = port.candidate().unwrap();
    let candidate = decode_head_v1(artifact.payload(), meta.candidate_artifact_digest).unwrap();
    let old = source.evaluate(&crate::tests::batch(&source)).unwrap();
    let new = candidate
        .evaluate(&crate::tests::batch(&candidate))
        .unwrap();
    assert_eq!(new.action_logits_q24.as_ref(), &[9 * Q / 8, -Q / 2]);
    assert_eq!(
        (new.value_q24, new.uncertainty_q24, new.abstain),
        (old.value_q24, old.uncertainty_q24, old.abstain)
    );
    assert_eq!(
        (candidate.generation(), meta.changed_parameters),
        (request.candidate_generation, request.trainable_parameters)
    );
    assert_eq!(port.attempt().unwrap().credit_calls_attempted, 1);
}

#[test]
fn outer_owner_rejects_stale_source_before_credit_dispatch() {
    let f = Fixture::new();
    let mut port = f.port();
    let request = f.request(&port);
    let definition = definition(&crate::tests::source(), &request);
    let mut owner = CellPartitionOwnerV1::new(
        /*max_partitions*/ 1, /*max_receipts_per_partition*/ 4,
    )
    .unwrap();
    owner
        .admit(
            request.scope.clone(),
            &definition,
            request.source_frontier,
            /*writer_epoch*/ 1,
        )
        .unwrap();
    owner
        .reset_at_frontier(&request.scope, d("new-frontier"), /*writer_epoch*/ 2)
        .unwrap();
    let before = owner.snapshot(&request.scope).unwrap();
    assert_eq!(
        propose_cell_update(&definition, &owner, &mut port, &request),
        Err(CellExecutionError::StaleSource)
    );
    assert_eq!(owner.snapshot(&request.scope).unwrap(), before);
    assert!(port.attempt().is_none());
    assert!(port.candidate().is_none());
}
