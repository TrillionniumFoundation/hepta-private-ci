use super::*;
use crate::CellHeadV1;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderOutputV1;
use crate::canonical_cell_head_digest_v1;
use crate::canonical_shared_encoder_feature_digest_v1;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

const Q: i64 = 1 << 24;
#[derive(Clone, Copy)]
enum Mode {
    Project,
    Refuse,
    WrongWidth,
    IndeterminateOnce,
}
struct Projection {
    calls: Arc<AtomicUsize>,
    mode: Mode,
}
impl SharedEncoderDriver for Projection {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        if matches!(self.mode, Mode::IndeterminateOnce) {
            self.mode = Mode::Project;
            return Err(SharedEncoderDriverError::Indeterminate);
        }
        if matches!(self.mode, Mode::Refuse) {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let mut values = vec![r.input_features_q24[0], r.input_features_q24[1]];
        if matches!(self.mode, Mode::WrongWidth) {
            values.push(0);
        }
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&values),
            feature_vector_q24: values,
        })
    }
}

struct Fixture {
    bytes: Vec<u8>,
    spec: CellActionHeadSpecV1,
    calls: Arc<AtomicUsize>,
    encoder: Digest32,
    generation: Generation,
}
impl Fixture {
    fn new(uncertainty: i64) -> Self {
        let cell = StableId::new("decide-cell").unwrap();
        let encoder = Digest32::of_bytes(b"actual-two-coordinate-projection");
        let generation = Generation::new(/*value*/ 3).unwrap();
        let weights = vec![Q, 0, 0, Q, Q, Q, 0, 0];
        let bias = vec![0, 0, 0, uncertainty];
        let digest = canonical_cell_head_digest_v1(
            &cell,
            generation,
            encoder,
            /*input_width*/ 2,
            /*action_width*/ 2,
            &weights,
            &bias,
            Q / 4,
        );
        let head = CellHeadV1::new(
            cell,
            generation,
            encoder,
            digest,
            /*input_width*/ 2,
            /*action_width*/ 2,
            weights,
            bias,
            Q / 4,
        )
        .unwrap();
        let bytes = CellHeadArtifactV1::from_head(head).to_bytes().unwrap();
        let spec = CellActionHeadSpecV1 {
            artifact_digest: Digest32::of_bytes(&bytes),
            source_profile_digest: Digest32::of_bytes(b"admitted-activation-source-profile"),
            source_input_width: 5,
            candidate_ids: vec![
                StableId::new("edge-a").unwrap(),
                StableId::new("edge-b").unwrap(),
            ],
        };
        Self {
            bytes,
            spec,
            calls: Arc::new(AtomicUsize::new(0)),
            encoder,
            generation,
        }
    }
    fn owner(&self, mode: Mode) -> SharedEncoderOwnerV1<Projection> {
        SharedEncoderOwnerV1::new(
            self.encoder,
            self.generation,
            Projection {
                calls: self.calls.clone(),
                mode,
            },
        )
        .unwrap()
    }
    fn request(&self, binding: &CellActionHeadBindingV1) -> CellActionHeadRequestV1 {
        let input_q24 = vec![Q, 2 * Q, 0, 0, 0];
        CellActionHeadRequestV1 {
            request_id: StableId::new("admitted-head-request").unwrap(),
            binding_digest: binding.binding_digest,
            source_cell_id: StableId::new("observe-cell").unwrap(),
            source_evidence_digest: Digest32::of_bytes(b"owner-supplied-frozen-evidence"),
            source_profile_digest: self.spec.source_profile_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&input_q24),
            input_q24,
        }
    }
}

#[test]
fn cold_dense_readout_preserves_typed_channels_and_candidate_order_binding() {
    let f = Fixture::new(Q / 2);
    let mut port =
        FrozenCellActionHeadV1::from_bytes(&f.bytes, f.spec.clone(), f.owner(Mode::Project))
            .unwrap();
    assert_eq!(f.calls.load(Ordering::SeqCst), 0);
    let request = f.request(port.binding());
    assert_ne!(request.source_cell_id, port.binding().head_cell_id);
    let attempt = port.execute(&request);
    let output = attempt.outcome.as_ref().unwrap();
    assert_eq!(
        attempt.features,
        Some(CellActionHeadFeaturesV1 {
            feature_digest: canonical_shared_encoder_feature_digest_v1(&[Q, 2 * Q]),
            values_q24: Arc::from([Q, 2 * Q]),
        })
    );
    assert_eq!(
        (
            &*output.action_logits_q24,
            output.value_q24,
            output.uncertainty_q24,
            output.abstain
        ),
        (&[Q, 2 * Q][..], 3 * Q, Q / 2, true)
    );
    assert_eq!(
        attempt.request_digest,
        Some(request.digest_for(port.binding()).unwrap())
    );
    assert_eq!(
        (
            attempt.cost.encoder_owner_attempts,
            attempt.cost.head_attempts
        ),
        (1, 1)
    );
    assert_eq!(f.calls.load(Ordering::SeqCst), 1);
    assert_eq!(port.last_attempt(), Some(&attempt));
    assert_eq!(attempt.authority, AuthorityPosture::DENY_ALL);
    let mut reordered = f.spec.clone();
    reordered.candidate_ids.reverse();
    let other =
        FrozenCellActionHeadV1::from_bytes(&f.bytes, reordered, f.owner(Mode::Project)).unwrap();
    assert_ne!(
        other.binding().binding_digest,
        port.binding().binding_digest
    );
    assert!(request.digest_for(other.binding()).is_err());
}

#[test]
fn cold_load_rejects_wrong_artifact_owner_generation_and_schema_without_work() {
    for mutation in 0..8 {
        let mut f = Fixture::new(Q / 2);
        match mutation {
            0 => f.spec.artifact_digest = Digest32::of_bytes(b"other-artifact"),
            1 => f.spec.source_profile_digest = Digest32::ZERO,
            2 => f.spec.source_input_width = 4,
            3 => f.spec.candidate_ids[1] = f.spec.candidate_ids[0].clone(),
            4 => f.encoder = Digest32::of_bytes(b"other-feature-space"),
            5 => f.generation = f.generation.next().unwrap(),
            6 => f.bytes = vec![0; MAX_CELL_HEAD_ARTIFACT_BYTES_V1 + 1],
            7 => {
                let mut wire: serde_json::Value = serde_json::from_slice(&f.bytes).unwrap();
                wire["profile"] = "different-model-family".into();
                f.bytes = serde_json::to_vec(&wire).unwrap();
                f.spec.artifact_digest = Digest32::of_bytes(&f.bytes);
            }
            _ => unreachable!(),
        }
        assert!(
            FrozenCellActionHeadV1::from_bytes(&f.bytes, f.spec.clone(), f.owner(Mode::Project))
                .is_err()
        );
        assert_eq!(f.calls.load(Ordering::SeqCst), 0);
    }
}

#[test]
fn malformed_frozen_requests_refuse_before_encoder_work() {
    let f = Fixture::new(Q / 2);
    let mut port =
        FrozenCellActionHeadV1::from_bytes(&f.bytes, f.spec.clone(), f.owner(Mode::Project))
            .unwrap();
    for mutation in 0..7 {
        let mut request = f.request(port.binding());
        match mutation {
            0 => request.binding_digest = Digest32::ZERO,
            1 => request.source_profile_digest = Digest32::ZERO,
            2 => request.source_evidence_digest = Digest32::ZERO,
            3 => request.input_q24 = vec![0; 4097],
            4 => request.input_q24[0] = -1,
            5 => request.input_q24[0] = MAX_CELL_HEAD_Q24_V1 + 1,
            6 => request.input_digest = Digest32::of_bytes(b"wrong-input"),
            _ => unreachable!(),
        }
        let attempt = port.execute(&request);
        assert_eq!(attempt.outcome, Err(CellActionHeadErrorV1::Request));
        assert_eq!(attempt.request_digest, None);
        assert_eq!(attempt.features, None);
        assert_eq!(
            (
                attempt.cost.encoder_owner_attempts,
                attempt.cost.head_attempts
            ),
            (0, 0)
        );
        assert_eq!(port.last_attempt(), Some(&attempt));
    }
    assert_eq!(f.calls.load(Ordering::SeqCst), 0);
}

#[test]
fn failed_forward_and_head_attempts_remain_readable_with_actual_costs() {
    for (mode, uncertainty, overflow, heads) in [
        (Mode::Refuse, Q / 2, false, 0),
        (Mode::WrongWidth, Q / 2, false, 1),
        (Mode::Project, -1, false, 1),
        (Mode::Project, Q / 2, true, 1),
    ] {
        let f = Fixture::new(uncertainty);
        let mut port =
            FrozenCellActionHeadV1::from_bytes(&f.bytes, f.spec.clone(), f.owner(mode)).unwrap();
        let mut request = f.request(port.binding());
        if overflow {
            request.input_q24[0] = 8 * Q;
            request.input_digest = canonical_shared_encoder_input_digest_v1(&request.input_q24);
        }
        let attempt = port.execute(&request);
        assert!(attempt.outcome.is_err());
        assert_eq!(attempt.features.is_some(), heads != 0);
        assert_eq!(
            attempt.request_digest,
            Some(request.digest_for(port.binding()).unwrap())
        );
        assert_eq!(
            (
                attempt.cost.encoder_owner_attempts,
                attempt.cost.head_attempts
            ),
            (1, heads)
        );
        assert_eq!(f.calls.load(Ordering::SeqCst), 1);
        assert_eq!(port.last_attempt(), Some(&attempt));
    }
}

#[test]
fn edge_dispatch_preserves_indeterminate_state_for_downstream_fence() {
    let f = Fixture::new(Q / 2);
    let edge = crate::CellEdgeEncoderV1::new(
        f.owner(Mode::IndeterminateOnce),
        crate::CellEdgeSourceV1::Direct { input_width: 2 },
    )
    .unwrap();
    let owner = edge.into_owner(f.generation).unwrap();
    let parent = CellHeadArtifactV1::from_bytes(&f.bytes)
        .unwrap()
        .into_head();
    let encoder = owner.encoder_digest();
    let digest = canonical_cell_head_digest_v1(
        parent.cell_id(),
        parent.generation(),
        encoder,
        parent.input_width(),
        parent.action_width(),
        parent.weights_q24(),
        parent.bias_q24(),
        parent.abstain_threshold_q24(),
    );
    let head = CellHeadV1::new(
        parent.cell_id().clone(),
        parent.generation(),
        encoder,
        digest,
        parent.input_width(),
        parent.action_width(),
        parent.weights_q24().to_vec(),
        parent.bias_q24().to_vec(),
        parent.abstain_threshold_q24(),
    )
    .unwrap();
    let bytes = CellHeadArtifactV1::from_head(head).to_bytes().unwrap();
    let mut spec = f.spec.clone();
    spec.artifact_digest = Digest32::of_bytes(&bytes);
    let mut port = FrozenCellActionHeadV1::from_bytes(&bytes, spec, owner).unwrap();
    let request = f.request(port.binding());
    let original = port.execute(&request);
    assert_eq!(
        original.outcome,
        Err(CellActionHeadErrorV1::Encoder(SharedEncoderError::Driver(
            SharedEncoderDriverError::Indeterminate
        )))
    );
    assert_eq!(original.cost.encoder_owner_attempts, 1);
    assert_eq!(original.cost.head_attempts, 0);

    let mut next = request.clone();
    next.request_id = StableId::new("another-edge-request").unwrap();
    let refused = port.execute(&next);
    assert_eq!(refused.outcome, Err(CellActionHeadErrorV1::DispatchFenced));
    assert_eq!(refused.cost.encoder_owner_attempts, 0);
    assert_eq!(refused.cost.head_attempts, 0);
    assert_eq!(refused.features, None);
    assert_eq!(port.last_attempt(), Some(&original));
    assert_eq!(port.execute(&request), original);
    assert_eq!(f.calls.load(Ordering::SeqCst), 1);
}

#[test]
fn indeterminate_dispatch_fences_reuse_and_preserves_exact_original_readback() {
    let f = Fixture::new(Q / 2);
    let mut port = FrozenCellActionHeadV1::from_bytes(
        &f.bytes,
        f.spec.clone(),
        f.owner(Mode::IndeterminateOnce),
    )
    .unwrap();
    let request = f.request(port.binding());
    let original = port.execute(&request);
    assert_eq!(
        original.outcome,
        Err(CellActionHeadErrorV1::Encoder(SharedEncoderError::Driver(
            SharedEncoderDriverError::Indeterminate
        )))
    );
    assert_eq!(original.cost.encoder_owner_attempts, 1);
    assert_eq!(original.cost.head_attempts, 0);
    for mutation in 0..3 {
        let mut next = request.clone();
        match mutation {
            0 => next.request_id = StableId::new("another-request").unwrap(),
            1 => next.source_evidence_digest = Digest32::of_bytes(b"other-observation"),
            2 => next.input_q24[0] = -1,
            _ => unreachable!(),
        }
        let refused = port.execute(&next);
        assert_eq!(refused.outcome, Err(CellActionHeadErrorV1::DispatchFenced));
        assert_eq!(refused.request_digest, next.digest_for(port.binding()).ok());
        assert_eq!(refused.cost.encoder_owner_attempts, 0);
        assert_eq!(refused.cost.head_attempts, 0);
        assert_eq!(refused.features, None);
        assert_eq!(port.last_attempt(), Some(&original));
        assert_eq!(port.execute(&request), original);
        assert_eq!(port.last_attempt(), Some(&original));
        assert_eq!(f.calls.load(Ordering::SeqCst), 1);
    }
}
