use super::Q24;
use super::Q32;
use super::checked;
use super::complete;
use super::exact;
use super::fraction;
use super::hash;
use super::id;
use super::projector;
use super::seed;
use crate::ContinuousAffineSeedV1;
use crate::ContinuousAffineVjpErrorV1;
use crate::ContinuousAffineVjpProgressV1;
use crate::EpisodeWorkFailureV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::ModalityInputV1;
use codex_hepta_neuron::MultimodalStemProjectionV1;
use codex_hepta_neuron::MultimodalStemRequestV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::canonical_multimodal_source_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::encode_multimodal_for_cells_v1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

// This fixture is explicitly identity, with no trainable Encoder parameters.
// It must not be described as an actual model backend's backward qualification.
struct Identity;
impl SharedEncoderDriver for Identity {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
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
fn make_head(threshold: i64) -> CellHeadV1 {
    let generation = checked(Generation::new(1));
    let cell = id("cell");
    let encoder = hash("fixture-identity-not-a-learned-encoder");
    let weights = vec![Q24, 0, 0, 0, Q24, 0, -Q24, Q24, Q24 / 4, Q24 / 2, 0, 0];
    let biases = vec![0, 0, 0, Q24 / 2];
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, /*input_width*/ 3, /*action_width*/ 2, &weights,
        &biases, threshold,
    );
    checked(CellHeadV1::new(
        cell, generation, encoder, digest, /*input_width*/ 3, /*action_width*/ 2,
        weights, biases, threshold,
    ))
}
fn make_batch(head: &CellHeadV1, features: &[i64]) -> SharedFeatureBatchV1 {
    let mut owner = checked(SharedEncoderOwnerV1::new(
        head.encoder_digest(),
        head.generation(),
        Identity,
    ));
    checked(owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: id("fixture-identity-request"),
            generation: head.generation(),
            encoder_digest: head.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(features),
            input_features_q24: features.to_vec(),
        },
        &[head.cell_id().clone()],
    ))
}
fn head_seed(head: &CellHeadV1, batch: &SharedFeatureBatchV1) -> ContinuousAffineSeedV1 {
    ContinuousAffineSeedV1 {
        parameter_digest: head.head_digest(),
        input_feature_digest: batch.feature_digest(),
        cotangents: vec![exact(0), exact(0), exact(Q32), exact(0)],
    }
}

#[test]
fn existing_stem_identity_and_cell_head_rows_compose_under_one_private_account() {
    let p = projector(/*width*/ 2, vec![2 * Q24, 0, 0, Q24 / 2], vec![0, 0]);
    let input = [Q24 / 4, -Q24 / 2];
    let stem = checked(MultimodalStemProjectionV1::new(
        p.generation(),
        vec![p.clone()],
    ));
    let inputs = vec![ModalityInputV1 {
        modality_id: p.modality_id().clone(),
        features_q24: input.to_vec(),
    }];
    let projected = checked(stem.project(&MultimodalStemRequestV1 {
        generation: p.generation(),
        source_digest: canonical_multimodal_source_digest_v1(&inputs),
        modality_manifest_digest: stem.manifest_digest(),
        inputs,
    }));
    let h = make_head(Q24 / 2);
    let mut encoder = checked(SharedEncoderOwnerV1::new(
        h.encoder_digest(),
        h.generation(),
        Identity,
    ));
    let combined = checked(encode_multimodal_for_cells_v1(
        &mut encoder,
        id("combined-fixture"),
        &projected,
        &[h.cell_id().clone()],
    ));
    let batch = combined.features();
    let forward = checked(h.evaluate(batch));
    assert_eq!(forward.action_logits_q24.as_ref(), &[Q24 / 2, -Q24 / 4]);
    assert_eq!(
        (forward.value_q24, forward.uncertainty_q24, forward.abstain),
        (-3 * Q24 / 4, 3 * Q24 / 4, true)
    );
    let (account, mut graph) = complete();
    let primal = graph.solution().cloned();
    let before = account.snapshot().spent_units;
    let mut head_vjp = ContinuousAffineVjpProgressV1::default();
    checked(graph.continuous_cell_head_pullback(&h, batch, &head_seed(&h, batch), &mut head_vjp));
    assert!(head_vjp.completed());
    let binding = checked(head_vjp.binding().ok_or("missing affine binding"));
    assert_eq!(binding.batch_request_id.as_ref(), Some(batch.request_id()));
    assert_eq!(binding.batch_input_digest, Some(batch.input_digest()));
    assert_eq!(binding.encoder_digest, Some(batch.encoder_digest()));
    assert_eq!(
        head_vjp
            .rows()
            .iter()
            .map(|x| x.native_q24)
            .collect::<Vec<_>>(),
        vec![Q24 / 2, -Q24 / 4, -3 * Q24 / 4, 3 * Q24 / 4]
    );
    assert_eq!(head_vjp.native_abstain(), Some(true));
    assert_eq!(
        head_vjp.input_cotangents(),
        [fraction(-1, 1), fraction(1, 1), fraction(1, 4)]
    );
    assert_eq!(
        &head_vjp.weight_cotangents()[6..9],
        &[fraction(1, 2), fraction(-1, 4), fraction(0, 1)]
    );
    assert_eq!(head_vjp.bias_cotangents()[2], fraction(1, 1));
    // The appended mask is a fixed public presence bit. Its nonzero head
    // cotangent is NOT a derivative of modality presence or a projector row.
    let seeds = head_vjp.input_cotangents()[..2]
        .iter()
        .map(|x| checked(x.outward_q32()))
        .collect();
    let mut stem_vjp = ContinuousAffineVjpProgressV1::default();
    checked(graph.continuous_present_projector_pullback(
        &p,
        &input,
        &seed(&p, &input, seeds),
        &mut stem_vjp,
    ));
    assert_eq!(
        stem_vjp.weight_cotangents(),
        [
            fraction(-1, 4),
            fraction(1, 2),
            fraction(1, 4),
            fraction(-1, 2)
        ]
    );
    assert_eq!(
        stem_vjp.bias_cotangents(),
        [fraction(-1, 1), fraction(1, 1)]
    );
    assert_eq!(
        stem_vjp.input_cotangents(),
        [fraction(-2, 1), fraction(1, 2)]
    );
    assert_eq!(
        account.snapshot().spent_units - before,
        head_vjp.charged_work_units() + stem_vjp.charged_work_units()
    );
    assert_eq!(graph.solution().cloned(), primal);
    assert_eq!(checked(h.evaluate(batch)), forward);
}

#[test]
fn uncertainty_threshold_boundary_preserves_native_acceptance_and_failed_prefix() {
    let h = make_head(3 * Q24 / 4);
    let batch = make_batch(&h, &[Q24 / 2, -Q24 / 4, 0]);
    let native = checked(h.evaluate(&batch));
    assert!(!native.abstain);
    let (account, mut graph) = complete();
    let mut out = ContinuousAffineVjpProgressV1::default();
    assert_eq!(
        graph.continuous_cell_head_pullback(&h, &batch, &head_seed(&h, &batch), &mut out),
        Err(ContinuousAffineVjpErrorV1::Boundary)
    );
    assert!(!out.completed());
    assert_eq!(
        (
            out.rows().len(),
            out.weight_cotangents().len(),
            out.bias_cotangents().len()
        ),
        (3, 9, 3)
    );
    assert_eq!(out.native_abstain(), None);
    assert_eq!(
        account.snapshot().first_failure,
        Some(EpisodeWorkFailureV1::Consumer("affine VJP"))
    );
    assert_eq!(checked(h.evaluate(&batch)), native);
}

#[test]
fn stale_head_parameter_and_input_bindings_do_not_become_valid_seeds() {
    for changed_input in [false, true] {
        let old = make_head(Q24 / 2);
        let old_batch = make_batch(&old, &[Q24 / 2, -Q24 / 4, 0]);
        let request = head_seed(&old, &old_batch);
        let h = if changed_input {
            old
        } else {
            make_head(Q24 / 4)
        };
        let input = if changed_input {
            [Q24 / 2 + 1, -Q24 / 4, 0]
        } else {
            [Q24 / 2, -Q24 / 4, 0]
        };
        let batch = make_batch(&h, &input);
        let (account, mut graph) = complete();
        let mut out = ContinuousAffineVjpProgressV1::default();
        assert_eq!(
            graph.continuous_cell_head_pullback(&h, &batch, &request, &mut out),
            Err(ContinuousAffineVjpErrorV1::Binding)
        );
        assert!(!out.completed());
        assert!(
            out.binding().is_none() && out.rows().is_empty() && out.input_cotangents().is_empty()
        );
        assert!(out.charged_work_units() > 0);
        assert!(account.snapshot().first_failure.is_some());
    }
}
