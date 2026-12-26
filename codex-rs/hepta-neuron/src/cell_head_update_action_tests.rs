use super::*;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

#[path = "cell_head_update_action_only_tests.rs"]
mod action_only;

struct Projection(Arc<AtomicUsize>);
impl SharedEncoderDriver for Projection {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.0.fetch_add(1, Ordering::SeqCst);
        if r.input_features_q24.len() != 5 {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let values = vec![r.input_features_q24[0] - Q, r.input_features_q24[1] - Q];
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

fn projected(
    head: &CellHeadV1,
    generation: Generation,
    xy: &[i64],
    calls: &Arc<AtomicUsize>,
) -> TestResult<SharedFeatureBatchV1> {
    let values = vec![xy[0] + Q, xy[1] + Q, 0, 0, 0];
    let mut owner =
        SharedEncoderOwnerV1::new(head.encoder_digest(), generation, Projection(calls.clone()))?;
    Ok(owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: id("actual-projection"),
            generation,
            encoder_digest: head.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values,
        },
        std::slice::from_ref(head.cell_id()),
    )?)
}

struct ActionFixture {
    data: Fixture,
    binding: CellActionHeadBindingV1,
    supervision: CellActionHeadTrainingSpecV1,
    calls: Arc<AtomicUsize>,
}

impl ActionFixture {
    fn new() -> TestResult<Self> {
        let mut f = Fixture::new()?;
        f.definition.cell_id = id("observe-cell");
        let cell = id("independent-decide-head");
        let generation = f.parent.head().generation();
        let space = d("five-word-source-to-two-feature-projection-v1");
        let weights = vec![0; 6];
        let bias = vec![0, 0, Q / 2];
        let digest = canonical_cell_head_digest_v1(
            &cell, generation, space, /*input_width*/ 2, /*action_width*/ 1, &weights,
            &bias, /*abstain_threshold_q24*/ Q,
        );
        f.parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
            cell.clone(),
            generation,
            space,
            digest,
            /*input_width*/ 2,
            /*action_width*/ 1,
            weights,
            bias,
            /*abstain_threshold_q24*/ Q,
        )?);
        f.data.scope.cell_id = cell;
        let calls = Arc::new(AtomicUsize::new(0));
        for row in &mut f.data.training {
            row.features = projected(
                f.parent.head(),
                generation,
                row.features.feature_vector_q24(),
                &calls,
            )?;
        }
        for row in &mut f.data.retention {
            let xy = row.parent_features.feature_vector_q24().to_vec();
            row.parent_features = projected(f.parent.head(), generation, &xy, &calls)?;
            row.candidate_features = projected(f.parent.head(), generation.next()?, &xy, &calls)?;
        }
        let mut source_scope = f.data.scope.clone();
        source_scope.cell_id = f.definition.cell_id.clone();
        let supervision = CellActionHeadTrainingSpecV1 {
            source_scope,
            route_policy_digest: d("frozen-fixture-routes"),
            action_semantics_digest: d("ordered-fixture-action-meaning"),
            target_recipe_digest: d("explicit-action-and-value-regression-targets"),
        };
        let bytes = f.parent.to_bytes()?;
        let mut port = FrozenCellActionHeadV1::from_bytes(
            &bytes,
            CellActionHeadSpecV1 {
                artifact_digest: Digest32::of_bytes(&bytes),
                source_profile_digest: f.definition.semantic_digest()?,
                source_input_width: 5,
                candidate_ids: vec![id("action")],
            },
            SharedEncoderOwnerV1::new(space, generation, Projection(calls.clone()))?,
        )?;
        let input = vec![Q, Q, 0, 0, 0];
        let request = CellActionHeadRequestV1 {
            request_id: id("actual-source-to-independent-head"),
            binding_digest: port.binding().binding_digest,
            source_cell_id: supervision.source_scope.cell_id.clone(),
            source_evidence_digest: d("controlled-source-observation"),
            source_profile_digest: f.definition.semantic_digest()?,
            input_digest: canonical_shared_encoder_input_digest_v1(&input),
            input_q24: input,
        };
        let attempt = port.execute(&request);
        assert!(attempt.outcome.is_ok());
        assert_eq!(
            (
                attempt.cost.encoder_owner_attempts,
                attempt.cost.head_attempts,
                calls.load(Ordering::SeqCst)
            ),
            (1, 1, 9)
        );
        Ok(Self {
            data: f,
            binding: port.binding().clone(),
            supervision,
            calls,
        })
    }
}

#[test]
fn independent_action_learner_uses_real_batches_and_cold_candidate() -> TestResult {
    let f = ActionFixture::new()?;
    assert_ne!(
        f.data.definition.runtime.head_digest,
        f.data.parent.head().head_digest()
    );
    assert!(f.data.learner().is_err());
    let mut learner = CellHeadUpdateLearnerV1::new_for_action_head(
        &f.binding,
        &f.supervision,
        &f.data.parent,
        &f.data.data,
        &f.data.plan,
    )?;
    let mut request = f.data.request(&learner)?;
    request.base_bundle_digest = learner.proposal_base_digest();
    assert_ne!(request.base_bundle_digest, f.data.definition.bundle_digest);
    assert_ne!(f.supervision.source_scope.cell_id, request.scope.cell_id);
    let result = learner.propose(&request)?;
    let CellUpdateOutcomeV1::Candidate(candidate) = &result else {
        panic!("expected actual fitted action head");
    };
    assert_eq!(candidate.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(f.calls.load(Ordering::SeqCst), 9);
    let receipt = learner
        .attempt_receipt()
        .ok_or("missing retained attempt")?
        .clone();
    assert_eq!(learner.propose(&request)?, result);
    assert_eq!(learner.attempt_receipt(), Some(&receipt));
    let bytes = learner
        .candidate_artifact()
        .ok_or("missing candidate")?
        .to_bytes()?;
    let mut spec = f.binding.spec.clone();
    spec.artifact_digest = Digest32::of_bytes(&bytes);
    let mut cold = FrozenCellActionHeadV1::from_bytes(
        &bytes,
        spec,
        SharedEncoderOwnerV1::new(
            f.binding.feature_space_digest,
            f.binding.head_generation.next()?,
            Projection(f.calls.clone()),
        )?,
    )?;
    let input = vec![Q, Q, 0, 0, 0];
    let attempt = cold.execute(&CellActionHeadRequestV1 {
        request_id: id("cold-trained-head"),
        binding_digest: cold.binding().binding_digest,
        source_cell_id: f.supervision.source_scope.cell_id.clone(),
        source_evidence_digest: d("cold-controlled-observation"),
        source_profile_digest: f.binding.spec.source_profile_digest,
        input_digest: canonical_shared_encoder_input_digest_v1(&input),
        input_q24: input,
    });
    let output = attempt.outcome?;
    assert!(output.action_logits_q24[0].abs_diff(Q / 4) <= 8);
    assert_eq!(
        (output.value_q24, output.uncertainty_q24, output.abstain),
        (0, Q / 2, false)
    );
    assert_eq!(f.calls.load(Ordering::SeqCst), 10);
    Ok(())
}

#[test]
fn action_training_refuses_forged_context_before_numerical_work() -> TestResult {
    let f = ActionFixture::new()?;
    let edits: &[fn(&mut CellActionHeadBindingV1)] = &[
        |b| b.spec.source_profile_digest = d("wrong-source"),
        |b| b.spec.artifact_digest = d("wrong-parent"),
        |b| b.head_cell_id = id("wrong-head"),
        |b| b.feature_space_digest = d("wrong-feature-space"),
        |b| b.feature_generation = b.feature_generation.next().unwrap(),
        |b| b.spec.candidate_ids[0] = id("reinterpreted-action"),
    ];
    for edit in edits {
        let mut binding = f.binding.clone();
        edit(&mut binding);
        assert!(matches!(
            CellHeadUpdateLearnerV1::new_for_action_head(
                &binding,
                &f.supervision,
                &f.data.parent,
                &f.data.data,
                &f.data.plan
            ),
            Err(CellExecutionError::IncompatibleBundle)
        ));
    }
    let mut other = f.supervision.clone();
    other.target_recipe_digest = d("different-target-units");
    let mut first = CellHeadUpdateLearnerV1::new_for_action_head(
        &f.binding,
        &f.supervision,
        &f.data.parent,
        &f.data.data,
        &f.data.plan,
    )?;
    let second = CellHeadUpdateLearnerV1::new_for_action_head(
        &f.binding,
        &other,
        &f.data.parent,
        &f.data.data,
        &f.data.plan,
    )?;
    assert_ne!(
        (first.proposal_base_digest(), first.dataset_digest()),
        (second.proposal_base_digest(), second.dataset_digest())
    );
    let mut request = f.data.request(&first)?;
    request.base_bundle_digest = second.proposal_base_digest();
    assert_eq!(
        first.propose(&request),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(first.attempt_receipt().is_none());
    assert_eq!(f.calls.load(Ordering::SeqCst), 9);
    Ok(())
}
