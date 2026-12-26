use super::*;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use crate::CellEdgeTopologyV1;
use crate::SharedFeatureBatchV1;
use crate::canonical_cell_head_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;

struct Identity {
    calls: Arc<AtomicUsize>,
}

impl SharedEncoderDriver for Identity {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn base(calls: &Arc<AtomicUsize>) -> SharedEncoderOwnerV1<Identity> {
    SharedEncoderOwnerV1::new(
        Digest32::of_bytes(b"actual-identity-vector-driver"),
        Generation::new(2).unwrap(),
        Identity {
            calls: calls.clone(),
        },
    )
    .unwrap()
}

fn head(
    cell_name: &str,
    encoder: Digest32,
    generation: Generation,
    rows: Vec<Vec<i64>>,
) -> CellHeadV1 {
    let cell = StableId::new(cell_name).unwrap();
    let width = rows[0].len();
    let actions = rows.len() - 2;
    let weights: Vec<_> = rows.into_iter().flatten().collect();
    let bias = vec![0; actions + 2];
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, width, actions, &weights, &bias,
        /*abstain_threshold_q24*/ 0,
    );
    CellHeadV1::new(
        cell, generation, encoder, digest, width, actions, weights, bias,
        /*abstain_threshold_q24*/ 0,
    )
    .unwrap()
}

fn artifact_source(head: CellHeadV1) -> CellEdgeSourceV1 {
    CellEdgeSourceV1::Relu {
        artifact_bytes: CellHeadArtifactV1::from_head(head).to_bytes().unwrap(),
    }
}

fn encode<D: SharedEncoderDriver>(
    owner: &mut SharedEncoderOwnerV1<CellEdgeEncoderV1<D>>,
    cell: &StableId,
    values: Vec<i64>,
) -> Result<SharedFeatureBatchV1, SharedEncoderError> {
    owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: StableId::new("numeric-row").unwrap(),
            generation: owner.generation(),
            encoder_digest: owner.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values,
        },
        std::slice::from_ref(cell),
    )
}

#[test]
fn real_cold_upstream_relu_feeds_the_original_downstream_head() {
    let calls = Arc::new(AtomicUsize::new(0));
    let owner = base(&calls);
    let upstream = head(
        "numeric-upstream",
        owner.encoder_digest(),
        owner.generation(),
        vec![vec![Q, -Q], vec![-Q, Q], vec![0; 2], vec![0; 2]],
    );
    let raw = CellHeadArtifactV1::from_head(upstream.clone())
        .to_bytes()
        .unwrap();
    let driver = CellEdgeEncoderV1::new(
        owner,
        CellEdgeSourceV1::Relu {
            artifact_bytes: raw.clone(),
        },
    )
    .unwrap();
    assert_eq!(
        driver.binding().upstream_artifact_digest,
        Some(Digest32::of_bytes(&raw))
    );
    assert_eq!(
        driver.binding().upstream_head_digest,
        Some(upstream.head_digest())
    );
    let digest = driver.binding().encoder_digest;
    let mut owner = driver.into_owner(Generation::new(3).unwrap()).unwrap();
    let downstream = head(
        "numeric-downstream",
        digest,
        owner.generation(),
        vec![vec![0, 0, Q, Q], vec![0; 4], vec![0; 4]],
    );
    let batch = encode(&mut owner, downstream.cell_id(), vec![2 * Q, -Q]).unwrap();
    assert_eq!(batch.feature_vector_q24(), &[2 * Q, -Q, 3 * Q, 0]);
    assert_eq!(
        downstream
            .evaluate(&batch)
            .unwrap()
            .action_logits_q24
            .as_ref(),
        &[3 * Q]
    );
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    let mut cost = owner.into_driver().cost().clone();
    cost.construction_nanos = 0;
    cost.elapsed_nanos = 0;
    assert_eq!(
        cost,
        CellEdgeCostV1 {
            calls: 1,
            base_owner_attempts: 1,
            upstream_head_attempts: 1,
            upstream_affine_products_bound: 8,
            relu_values: 2,
            produced_feature_words: 4,
            ..CellEdgeCostV1::default()
        }
    );
}

#[test]
fn direct_path_does_not_call_the_upstream_that_would_refuse() {
    let calls = Arc::new(AtomicUsize::new(0));
    let cell = StableId::new("downstream").unwrap();
    let direct =
        CellEdgeEncoderV1::new(base(&calls), CellEdgeSourceV1::Direct { input_width: 1 }).unwrap();
    let mut owner = direct.into_owner(Generation::new(3).unwrap()).unwrap();
    let batch = encode(&mut owner, &cell, vec![2 * Q]).unwrap();
    assert_eq!(batch.feature_vector_q24(), &[2 * Q]);
    assert_eq!(owner.into_driver().cost().upstream_head_attempts, 0);
    let source = base(&calls);
    let invalid_output = head(
        "numeric-upstream",
        source.encoder_digest(),
        source.generation(),
        vec![vec![8 * Q], vec![0], vec![0]],
    );
    let driver = CellEdgeEncoderV1::new(source, artifact_source(invalid_output)).unwrap();
    let mut owner = driver.into_owner(Generation::new(3).unwrap()).unwrap();
    assert!(encode(&mut owner, &cell, vec![2 * Q]).is_err());
    let driver = owner.into_driver();
    assert_eq!(
        (
            driver.cost().calls,
            driver.cost().failed_calls,
            driver.cost().upstream_head_attempts,
            driver.cost().produced_feature_words
        ),
        (1, 1, 1, 0)
    );
    assert_eq!(calls.load(Ordering::SeqCst), 2);
}

#[test]
fn absent_mismatched_and_oversized_sources_refuse_before_encoding() {
    let calls = Arc::new(AtomicUsize::new(0));
    assert!(matches!(
        CellEdgeEncoderV1::new(
            base(&calls),
            CellEdgeSourceV1::Relu {
                artifact_bytes: Vec::new()
            }
        ),
        Err(CellEdgeError::Artifact)
    ));
    let encoder = base(&calls).encoder_digest();
    let generation = Generation::new(2).unwrap();
    let other_encoder = Digest32::of_bytes(b"another-real-encoder");
    for (encoder, generation, width, error) in [
        (other_encoder, generation, 2, CellEdgeError::Binding),
        (
            encoder,
            Generation::new(3).unwrap(),
            2,
            CellEdgeError::Binding,
        ),
        (encoder, generation, 64, CellEdgeError::Width),
    ] {
        let upstream = head(
            "numeric-upstream",
            encoder,
            generation,
            vec![vec![0; width]; 3],
        );
        assert!(matches!(CellEdgeEncoderV1::new(base(&calls),
            artifact_source(upstream)), Err(actual) if actual == error));
    }
    assert_eq!(calls.load(Ordering::SeqCst), 0);
}

#[test]
fn wrong_base_width_and_abstaining_upstream_retain_failed_call_costs() {
    let calls = Arc::new(AtomicUsize::new(0));
    let source = base(&calls);
    let upstream = head(
        "numeric-upstream",
        source.encoder_digest(),
        source.generation(),
        vec![vec![Q, 0], vec![0; 2], vec![Q, 0]],
    );
    let driver = CellEdgeEncoderV1::new(source, artifact_source(upstream)).unwrap();
    let mut owner = driver.into_owner(Generation::new(3).unwrap()).unwrap();
    let cell = StableId::new("downstream").unwrap();
    for values in [vec![Q], vec![Q, 0]] {
        assert!(encode(&mut owner, &cell, values).is_err());
    }
    let cost = owner.into_driver().cost().clone();
    assert_eq!(
        (
            cost.calls,
            cost.base_owner_attempts,
            cost.upstream_head_attempts,
            cost.failed_calls,
            cost.produced_feature_words
        ),
        (2, 2, 1, 2, 0)
    );
    assert_eq!(calls.load(Ordering::SeqCst), 2);
}

#[path = "cell_edge_selection_tests.rs"]
mod selection;

struct FailedBackend {
    calls: Arc<AtomicUsize>,
    error: SharedEncoderDriverError,
}

impl SharedEncoderDriver for FailedBackend {
    fn encode(
        &mut self,
        _: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Err(self.error)
    }
}

#[test]
fn edge_preserves_backend_status_and_counts_failed_work_for_both_topologies() {
    for error in [
        SharedEncoderDriverError::Unavailable,
        SharedEncoderDriverError::Rejected,
        SharedEncoderDriverError::Indeterminate,
    ] {
        for topology in [CellEdgeTopologyV1::Direct, CellEdgeTopologyV1::Relu] {
            let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
            let original = base(&calls);
            let source = match topology {
                CellEdgeTopologyV1::Direct => CellEdgeSourceV1::Direct { input_width: 1 },
                CellEdgeTopologyV1::Relu => artifact_source(head(
                    "numeric-upstream",
                    original.encoder_digest(),
                    original.generation(),
                    vec![vec![Q], vec![0], vec![0]],
                )),
            };
            let backend = SharedEncoderOwnerV1::new(
                original.encoder_digest(),
                original.generation(),
                FailedBackend {
                    calls: Arc::clone(&calls),
                    error,
                },
            )
            .unwrap();
            let driver = CellEdgeEncoderV1::new(backend, source).unwrap();
            let mut owner = driver
                .into_owner(Generation::new(/*value*/ 3).unwrap())
                .unwrap();
            let cell = StableId::new("downstream").unwrap();
            assert_eq!(
                encode(&mut owner, &cell, vec![Q]),
                Err(SharedEncoderError::Driver(error))
            );
            let mut cost = owner.into_driver().cost().clone();
            cost.construction_nanos = 0;
            cost.elapsed_nanos = 0;
            assert_eq!(
                cost,
                CellEdgeCostV1 {
                    calls: 1,
                    base_owner_attempts: 1,
                    failed_calls: 1,
                    ..CellEdgeCostV1::default()
                }
            );
            assert_eq!(calls.load(Ordering::SeqCst), 1);
        }
    }
}

#[test]
fn edge_indeterminacy_keeps_outer_action_head_fenced_without_redispatch() {
    use crate::CellActionHeadErrorV1;
    use crate::CellActionHeadPortV1;
    use crate::CellActionHeadRequestV1;
    use crate::CellActionHeadSpecV1;
    use crate::FrozenCellActionHeadV1;

    let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let original = base(&calls);
    let backend = SharedEncoderOwnerV1::new(
        original.encoder_digest(),
        original.generation(),
        FailedBackend {
            calls: Arc::clone(&calls),
            error: SharedEncoderDriverError::Indeterminate,
        },
    )
    .unwrap();
    let edge =
        CellEdgeEncoderV1::new(backend, CellEdgeSourceV1::Direct { input_width: 1 }).unwrap();
    let owner = edge
        .into_owner(Generation::new(/*value*/ 3).unwrap())
        .unwrap();
    let artifact = CellHeadArtifactV1::from_head(head(
        "downstream",
        owner.encoder_digest(),
        owner.generation(),
        vec![vec![Q], vec![0], vec![0]],
    ))
    .to_bytes()
    .unwrap();
    let profile = Digest32::of_bytes(b"edge-source-profile");
    let spec = CellActionHeadSpecV1 {
        artifact_digest: Digest32::of_bytes(&artifact),
        source_profile_digest: profile,
        source_input_width: 5,
        candidate_ids: vec![StableId::new("action").unwrap()],
    };
    let mut port = FrozenCellActionHeadV1::from_bytes(&artifact, spec, owner).unwrap();
    let request = CellActionHeadRequestV1 {
        request_id: StableId::new("original-request").unwrap(),
        binding_digest: port.binding().binding_digest,
        source_cell_id: StableId::new("observe").unwrap(),
        source_evidence_digest: Digest32::of_bytes(b"original-observation"),
        source_profile_digest: profile,
        input_digest: canonical_shared_encoder_input_digest_v1(&[Q, 0, 0, 0, 0]),
        input_q24: vec![Q, 0, 0, 0, 0],
    };
    let attempt = port.execute(&request);
    assert_eq!(
        attempt.outcome,
        Err(CellActionHeadErrorV1::Encoder(SharedEncoderError::Driver(
            SharedEncoderDriverError::Indeterminate
        )))
    );
    assert_eq!(port.execute(&request), attempt);
    let mut next = request.clone();
    next.request_id = StableId::new("another-request").unwrap();
    assert_eq!(
        port.execute(&next).outcome,
        Err(CellActionHeadErrorV1::DispatchFenced)
    );
    assert_eq!(port.last_attempt(), Some(&attempt));
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}
