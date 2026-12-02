use super::*;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

const Q: i64 = 1 << 24;
fn d(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn id(s: &str) -> StableId {
    StableId::new(s).unwrap()
}

// The numerical checkpoint is real kernel output. Owner/header assertions are
// deliberately a data fixture; these tests do not authenticate a live journal.
fn observation_source() -> CellWitnessedCheckpointV1 {
    let scope = CellScopeV1 {
        agent_id: id("agent"),
        cell_id: id("observe"),
        run_id: id("run"),
        principal_digest: d("principal"),
    };
    let config = SparseConfig {
        model_digest: d("model"),
        normalization_digest: d("normalizer"),
        generation: Generation::new(1).unwrap(),
        width: 5,
        top_k: 1,
        temporal_decay_q24: 0,
        inhibition_gain_q24: 0,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q / 8,
        threshold_rate_q24: 0,
        threshold_min_q24: 0,
        threshold_max_q24: Q,
        eligibility_decay_q24: 0,
    };
    let (checkpoint, signal) = sparse_tick(
        &config,
        &SparseTick {
            scope_digest: scope.digest(),
            objective_digest: d("objective"),
            ndu_digest: d("ndu"),
            body_digest: d("body"),
            input_digest: d("input"),
            sequence: 1,
            monotonic_micros: 7,
            drive_q24: vec![Q, 0, 0, 0, 0],
            prediction_q24: vec![0; 5],
        },
        None,
    )
    .unwrap();
    let receipt = CellDecisionReceiptV1 {
        operation_id: id("operation"),
        operation_digest: d("operation"),
        semantic_request_digest: d("request"),
        scope: scope.clone(),
        bundle_digest: d("bundle"),
        source_frontier: d("frontier"),
        checkpoint_before: signal.checkpoint_before,
        checkpoint_after: checkpoint.digest(),
        model_output_digest: d("output"),
        representation: Arc::new(CellRepresentationV1 {
            drive_q24: vec![Q, 0, 0, 0, 0],
            prediction_q24: vec![0; 5],
        }),
        policy: vec![],
        selected_candidate: id("abstain"),
        confidence_ppm: 0,
        ood_ppm: 0,
        deadline_exceeded: false,
        cost: CellExecutionCostV1 {
            model_latency_micros: 1,
            queue_age_micros: 0,
            resident_bytes: 0,
            transient_allocation_bytes: 0,
            checkpoint_bytes: 0,
            consumed_input_bytes: 1,
            truncated_input_bytes: 0,
        },
        authority: AuthorityPosture::DENY_ALL,
    };
    CellWitnessedCheckpointV1 {
        journal_header_digest: d("header"),
        shared_frame_anchor: JournalAnchor {
            sequence: 3,
            checkpoint_digest: d("shared frame"),
        },
        partition_snapshot: CellOwnerSnapshotV1 {
            scope,
            definition_digest: d("definition"),
            source_frontier: d("frontier"),
            writer_epoch: 1,
            revision: 1,
            checkpoint: Some(checkpoint),
        },
        receipt,
    }
}

struct Encoder {
    failure: Option<SharedEncoderDriverError>,
    calls: Arc<AtomicUsize>,
}
impl SharedEncoderDriver for Encoder {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        if let Some(error) = self.failure {
            return Err(error);
        }
        let feature_vector_q24 = vec![r.input_features_q24[0]];
        Ok(SharedEncoderOutputV1 {
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&feature_vector_q24),
            feature_vector_q24,
        })
    }
}

fn head_port(
    failure: Option<SharedEncoderDriverError>,
    uncertainty: i64,
    invalid: bool,
) -> (
    FrozenCellActionHeadV1<Encoder>,
    CellActionHeadRequestV1,
    Arc<AtomicUsize>,
) {
    let generation = Generation::new(1).unwrap();
    let weights = vec![Q, Q, 0];
    let bias = vec![0, 0, uncertainty];
    let digest = canonical_cell_head_digest_v1(
        &id("decide"),
        generation,
        d("encoder"),
        1,
        1,
        &weights,
        &bias,
        Q / 2,
    );
    let head = CellHeadV1::new(
        id("decide"),
        generation,
        d("encoder"),
        digest,
        1,
        1,
        weights,
        bias,
        Q / 2,
    )
    .unwrap();
    let bytes = CellHeadArtifactV1::from_head(head).to_bytes().unwrap();
    let spec = CellActionHeadSpecV1 {
        artifact_digest: Digest32::of_bytes(&bytes),
        source_profile_digest: d("definition"),
        source_input_width: 5,
        candidate_ids: vec![id("edge")],
    };
    let calls = Arc::new(AtomicUsize::new(0));
    let owner = SharedEncoderOwnerV1::new(
        d("encoder"),
        generation,
        Encoder {
            failure,
            calls: calls.clone(),
        },
    )
    .unwrap();
    let port = FrozenCellActionHeadV1::from_bytes(&bytes, spec, owner).unwrap();
    let input_q24 = if invalid {
        vec![-1, 0, 0, 0, 0]
    } else {
        vec![Q, 0, 0, 0, 0]
    };
    let request = CellActionHeadRequestV1 {
        request_id: id("head-request"),
        binding_digest: port.binding().binding_digest,
        source_cell_id: id("observe"),
        source_evidence_digest: d("frozen observation"),
        source_profile_digest: d("definition"),
        input_digest: canonical_shared_encoder_input_digest_v1(&input_q24),
        input_q24,
    };
    (port, request, calls)
}

fn head_attempt(
    reject: bool,
    uncertainty: i64,
    invalid: bool,
) -> (CellActionHeadBindingV1, CellActionHeadAttemptV1) {
    let (mut port, request, _) = head_port(
        reject.then_some(SharedEncoderDriverError::Rejected),
        uncertainty,
        invalid,
    );
    let attempt = port.execute(&request);
    (port.binding().clone(), attempt)
}

#[test]
fn canonical_observation_preserves_actual_projection_and_checks_receipt_correspondence() {
    let source = observation_source();
    let observation = CellCircuitObservationV1::capture(&source).unwrap();
    assert_eq!(observation.activation_q24, vec![Q, 0, 0, 0, 0]);
    assert_eq!(
        observation.checkpoint_digest,
        source.receipt.checkpoint_after.into_array()
    );
    assert_ne!(
        observation.checkpoint_digest,
        observation.shared_frame_digest
    );
    assert_eq!(observation.authority, 0);
    let bytes = observation.to_bytes().unwrap();
    assert_eq!(
        CellCircuitObservationV1::from_bytes(&bytes).unwrap(),
        observation
    );
    let mut wrong = source.clone();
    wrong.receipt.scope.cell_id = id("other");
    assert!(CellCircuitObservationV1::capture(&wrong).is_err());
    wrong = source.clone();
    wrong.receipt.source_frontier = d("other");
    assert!(CellCircuitObservationV1::capture(&wrong).is_err());
    wrong = source.clone();
    wrong.receipt.checkpoint_after = d("other");
    assert!(CellCircuitObservationV1::capture(&wrong).is_err());
    wrong = source;
    wrong.partition_snapshot.checkpoint = None;
    assert_eq!(wrong.activation_q24(), None);
    assert!(CellCircuitObservationV1::capture(&wrong).is_err());
}

#[test]
fn canonical_attempt_preserves_success_features_and_actual_failure_costs() {
    for (reject, uncertainty, invalid, stage, code, owners, heads) in [
        (false, Q / 4, false, None, 0, 1, 1),
        (true, Q / 4, false, Some(2), 17, 1, 0),
        (false, -Q / 4, false, Some(3), 13, 1, 1),
        (false, Q / 4, true, Some(0), 1, 0, 0),
    ] {
        let (binding, raw) = head_attempt(reject, uncertainty, invalid);
        let attempt = CellCircuitAttemptV1::capture(&binding, &raw).unwrap();
        assert_eq!(
            (
                attempt.cost.encoder_owner_attempts,
                attempt.cost.head_attempts
            ),
            (owners, heads)
        );
        assert_eq!(attempt.cost.elapsed_nanos, raw.cost.elapsed_nanos);
        assert_eq!(
            attempt.head_binding_digest,
            binding.binding_digest.into_array()
        );
        assert_eq!(attempt.features.is_some(), heads == 1);
        if let Some(stage) = stage {
            let failure = attempt.failure.as_ref().unwrap();
            assert_eq!((failure.stage, failure.code), (stage, code));
            assert_eq!(attempt.success, None);
        } else {
            let success = attempt.success.as_ref().unwrap();
            assert_eq!(success.action_logits_q24, vec![Q]);
            assert_eq!(
                (success.value_q24, success.uncertainty_q24, success.abstain),
                (Q, Q / 4, false)
            );
            assert_eq!(attempt.features.as_ref().unwrap().values_q24, vec![Q]);
        }
        let bytes = attempt.to_bytes().unwrap();
        assert_eq!(CellCircuitAttemptV1::from_bytes(&bytes).unwrap(), attempt);
    }
}

#[test]
fn decoding_rejects_noncanonical_unknown_oversized_and_semantically_mutated_data() {
    let observation = CellCircuitObservationV1::capture(&observation_source()).unwrap();
    let mut bytes = observation.to_bytes().unwrap();
    bytes.push(b'\n');
    assert_eq!(
        CellCircuitObservationV1::from_bytes(&bytes),
        Err(CellCircuitEvidenceErrorV1::NonCanonical)
    );
    let mut unknown = serde_json::to_value(&observation).unwrap();
    unknown["new_field"] = serde_json::json!(1);
    assert_eq!(
        CellCircuitObservationV1::from_bytes(&serde_json::to_vec(&unknown).unwrap()),
        Err(CellCircuitEvidenceErrorV1::Encoding)
    );
    assert_eq!(
        CellCircuitObservationV1::from_bytes(&vec![b' '; 65_537]),
        Err(CellCircuitEvidenceErrorV1::ByteLimit)
    );
    let mut edited = observation.clone();
    edited.semantic_digest = d("wrong").into_array();
    assert_eq!(edited.to_bytes(), Err(CellCircuitEvidenceErrorV1::Digest));
    edited = observation.clone();
    edited.activation_q24[0] += 1;
    assert_eq!(edited.to_bytes(), Err(CellCircuitEvidenceErrorV1::Semantic));
    edited = observation;
    edited.authority = 1;
    assert_eq!(edited.to_bytes(), Err(CellCircuitEvidenceErrorV1::Semantic));
    let (binding, raw) = head_attempt(false, Q / 4, false);
    let attempt = CellCircuitAttemptV1::capture(&binding, &raw).unwrap();
    for mutation in 0..6 {
        let mut edited = attempt.clone();
        match mutation {
            0 => edited.features.as_mut().unwrap().feature_digest = [0; 32],
            1 => edited.success.as_mut().unwrap().action_logits_q24.push(0),
            2 => edited.cost.encoder_owner_attempts = 0,
            3 => edited.request_digest = None,
            4 => {
                edited.failure = Some(CellCircuitFailureV1 {
                    stage: 3,
                    code: 13,
                    detail: String::new(),
                })
            }
            5 => edited.candidate_ids = vec!["bad space".into()],
            _ => unreachable!(),
        }
        assert_eq!(edited.to_bytes(), Err(CellCircuitEvidenceErrorV1::Semantic));
    }
}

#[test]
fn failure_mapping_is_finite_bounded_and_keeps_machine_readable_shape_detail() {
    let error = CellActionHeadErrorV1::Encoder(SharedEncoderError::OutputWidthMismatch {
        expected: 2,
        actual: 3,
    });
    assert_eq!(
        failure(&error).unwrap(),
        CellCircuitFailureV1 {
            stage: 2,
            code: 15,
            detail: "2:3".into()
        }
    );
    assert!(
        failure(&CellActionHeadErrorV1::Encoder(
            SharedEncoderError::DuplicateCellId("x".repeat(257))
        ))
        .is_err()
    );
    let (binding, raw) = head_attempt(true, Q / 4, false);
    let attempt = CellCircuitAttemptV1::capture(&binding, &raw).unwrap();
    for mutation in 0..4 {
        let mut edited = attempt.clone();
        match mutation {
            0 => edited.failure.as_mut().unwrap().stage = 9,
            1 => edited.failure.as_mut().unwrap().code = 19,
            2 => edited.failure.as_mut().unwrap().detail = "x".repeat(257),
            3 => edited.cost.encoder_owner_attempts = 0,
            _ => unreachable!(),
        }
        assert_eq!(edited.to_bytes(), Err(CellCircuitEvidenceErrorV1::Semantic));
    }
}

#[test]
fn unresolved_dispatch_and_zero_call_fence_roundtrip_without_terminalizing_unknown() {
    let (mut port, request, calls) =
        head_port(Some(SharedEncoderDriverError::Indeterminate), Q / 4, false);
    let raw_unknown = port.execute(&request);
    let unknown = CellCircuitAttemptV1::capture(port.binding(), &raw_unknown).unwrap();
    assert!(unknown.dispatch_is_unresolved());
    assert_eq!(unknown.cost.encoder_owner_attempts, 1);
    let mut next = request.clone();
    next.request_id = id("different-head-request");
    let raw_refused = port.execute(&next);
    let refused = CellCircuitAttemptV1::capture(port.binding(), &raw_refused).unwrap();
    assert!(refused.dispatch_is_unresolved());
    assert_eq!(refused.cost.encoder_owner_attempts, 0);
    assert_eq!(refused.cost.head_attempts, 0);
    assert_eq!(
        refused.request_digest,
        Some(next.digest_for(port.binding()).unwrap().into_array())
    );
    next.input_q24[0] = -1;
    let raw_invalid = port.execute(&next);
    let invalid_refusal = CellCircuitAttemptV1::capture(port.binding(), &raw_invalid).unwrap();
    assert!(invalid_refusal.dispatch_is_unresolved());
    assert_eq!(invalid_refusal.request_digest, None);
    for attempt in [&unknown, &refused, &invalid_refusal] {
        let bytes = attempt.to_bytes().unwrap();
        assert_eq!(CellCircuitAttemptV1::from_bytes(&bytes).unwrap(), *attempt);
    }
    assert_eq!(port.last_attempt(), Some(&raw_unknown));
    assert_eq!(port.execute(&request), raw_unknown);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    for mutation in 0..3 {
        let mut invalid = refused.clone();
        match mutation {
            0 => invalid.cost.encoder_owner_attempts = 1,
            1 => invalid.failure.as_mut().unwrap().code = 4,
            2 => invalid.failure.as_mut().unwrap().code = 1,
            _ => unreachable!(),
        }
        assert_eq!(
            invalid.to_bytes(),
            Err(CellCircuitEvidenceErrorV1::Semantic)
        );
    }
    let (binding, known_rejection) = head_attempt(true, Q / 4, false);
    assert!(
        !CellCircuitAttemptV1::capture(&binding, &known_rejection)
            .unwrap()
            .dispatch_is_unresolved()
    );
    let (binding, success) = head_attempt(false, Q / 4, false);
    assert!(
        !CellCircuitAttemptV1::capture(&binding, &success)
            .unwrap()
            .dispatch_is_unresolved()
    );
}
