//! Explicit transport/numerical fixtures, not model execution or task benefit.

use super::fit;
use super::math_tests;
use super::model::ObservedGoalErrorModelV1;
use super::model::WIDTH;
use crate::SemanticEncoderIdentityV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwareInferenceRequestV1;
use crate::SoftwarePredictionObservationV1;
use crate::cell_semantic_source::SemanticProcessSourceV1;
use crate::cell_semantic_source::SemanticSourceExpectationV1;
use crate::cell_semantic_wire::public_canonical_bytes;
use codex_hepta_types::Digest32;
use serde_json::json;

struct Fixture {
    encoder: SemanticEncoderIdentityV1,
    checkpoint: Digest32,
    base: Digest32,
    width: usize,
    order: [usize; 2],
}

impl Fixture {
    fn for_model(model: &ObservedGoalErrorModelV1) -> SemanticPredictionResultV1<Self> {
        Ok(Self {
            encoder: model.encoder().clone(),
            checkpoint: model.original_checkpoint()?,
            base: crate::cell_semantic_wire::require_digest(&model.base)?,
            width: WIDTH,
            order: [0, 1],
        })
    }

    fn observation(&self) -> SemanticPredictionResultV1<SoftwarePredictionObservationV1> {
        let candidates = [
            json!({"candidate_id":"program.left","view":{"schema":"hepta.software-view.v1",
                "context":"numeric","specification":"explicit source-contract fixture",
                "source":"def solve(value): return value"}}),
            json!({"candidate_id":"program.right","view":{"schema":"hepta.software-view.v1",
                "context":"numeric","specification":"explicit source-contract fixture",
                "source":"def solve(value): return 0"}}),
        ];
        let request: SoftwareInferenceRequestV1 = serde_json::from_value(json!({
            "schema":"hepta.software-inference-request.v1","request_id":"source-bound-fixture",
            "candidates":self.order.map(|index| candidates[index].clone())
        }))?;
        let mut responses = Vec::new();
        let mut operations = Vec::new();
        for (index, candidate) in request.candidates.iter().enumerate() {
            let mut values = vec![0.0_f32; self.width];
            values[self.width - 1] = if candidate.candidate_id == "program.left" {
                1.0
            } else {
                -1.0
            };
            let tensor = values
                .iter()
                .flat_map(|value| value.to_le_bytes())
                .collect::<Vec<_>>();
            let tensor_digest = Digest32::of_bytes(&tensor).to_string();
            let evidence = Digest32::of_bytes(&public_canonical_bytes(&serde_json::to_value(
                &candidate.view,
            )?)?)
            .to_string();
            let feature = format!("fixture-feature-{index}");
            let readout = format!("fixture-readout-{index}");
            let context = json!({"request_id":request.request_id,"candidate_id":candidate.candidate_id,"stage":"predecision"});
            let counters =
                json!({"assessments":index+1,"forward_passes":index+1,"input_tokens":index+1});
            operations.push(json!({"operation_id":feature,"kind":"model_features","status":"completed",
                "context":context,"wall_ns":1,"cpu_ns":1,"view":candidate.view,"evidence_sha256":evidence,
                "feature_dimension":self.width,"model":"qwen","role":"neutral","inference_kind":"frozen_final_hidden",
                "base_sha256":self.base.to_string(),"prompt_token_ids":[1],"prompt_tokens":1,"counters":counters}));
            operations.push(json!({"operation_id":readout,"kind":"trained_pred_readout","status":"completed",
                "context":context,"wall_ns":1,"cpu_ns":1,"feature_operation_id":feature,
                "checkpoint_sha256":self.checkpoint.to_string(),"features_f32le_sha256":tensor_digest,
                "estimated_goal_error":0.5,"raw_goal_error_score":0.5,"counters":counters}));
            responses.push(json!({"candidate_id":candidate.candidate_id,"evidence_sha256":evidence,
                "features":values,"features_f32le_sha256":tensor_digest,"feature_operation_id":feature,
                "prediction_operation_id":readout,"estimated_goal_error":0.5,"estimated_success":0.5,"raw_goal_error_score":0.5}));
        }
        let mut source = Vec::new();
        for operation in operations {
            source.extend_from_slice(&serde_json::to_vec(&operation)?);
            source.push(b'\n');
        }
        let mut plan = serde_json::to_vec(&json!({"schema":"hepta.software-live-pred-plan.v1",
            "checkpoint_sha256":self.checkpoint.to_string(),"fixture":"no-model-execution"}))?;
        let plan_digest = Digest32::of_bytes(&plan);
        plan.push(b'\n');
        let response = serde_json::to_vec(
            &json!({"schema":"hepta.software-inference-response.v1",
            "status":"COMPLETED","request_id":request.request_id,
            "request_sha256":Digest32::of_bytes(&request.canonical_bytes()?).to_string(),
            "journal_id":plan_digest.to_string(),"checkpoint_sha256":self.checkpoint.to_string(),
            "encoder_identity":self.encoder,"candidates":responses,
            "score_semantics":"development-calibrated estimated goal_error; not a correctness certificate",
            "source_journal":{"name":"operations.jsonl","prefix_bytes":source.len(),"prefix_sha256":Digest32::of_bytes(&source).to_string()},
            "inference_cost":{"assessments":2,"forward_passes":2,"input_tokens":2},
            "request_wall_seconds":0.0,"session_wall_seconds":0.0}),
        )?;
        SoftwarePredictionObservationV1::from_completed_process(
            request,
            SemanticSourceExpectationV1 {
                encoder: &self.encoder,
                checkpoint: self.checkpoint,
                base: self.base,
                width: self.width,
                implementation_manifest: b"explicit-transport-fixture-no-model-execution",
            },
            SemanticProcessSourceV1 {
                response: &response,
                operations: &source,
                plan: &plan,
                elapsed_nanos: 1,
            },
        )
    }
}

pub(super) fn observation(
    model: &ObservedGoalErrorModelV1,
) -> SemanticPredictionResultV1<SoftwarePredictionObservationV1> {
    Fixture::for_model(model)?.observation()
}

fn fitted_last_coordinate() -> SemanticPredictionResultV1<ObservedGoalErrorModelV1> {
    let (_, parent) = math_tests::original();
    let mut row = math_tests::row(/*error*/ true);
    row.features.fill(/*value*/ 0.0);
    row.features[WIDTH - 1] = 1.0;
    let tensor = row
        .features
        .iter()
        .flat_map(|value| value.to_le_bytes())
        .collect::<Vec<_>>();
    row.feature_f32le_sha256 = Digest32::of_bytes(&tensor).to_string();
    let (model, _) = fit::fit(&parent, &[row], &math_tests::plan(), &|| Ok(()))?;
    Ok(model)
}

#[test]
fn source_bound_estimate_uses_the_complete_tensor_and_candidate_identity()
-> SemanticPredictionResultV1<()> {
    let model = fitted_last_coordinate()?;
    let source = observation(&model)?;
    let left = model.estimate_semantic_candidate_v1(&source, "program.left")?;
    let right = model.estimate_semantic_candidate_v1(&source, "program.right")?;
    assert_eq!(
        (left, right),
        (
            model.estimate_goal_error(source.activations()[0].values())?,
            model.estimate_goal_error(source.activations()[1].values())?,
        )
    );
    // The candidates differ only at coordinate 1023; no 64D prefix can explain it.
    assert!(left > right);
    let mut reversed = Fixture::for_model(&model)?;
    reversed.order = [1, 0];
    let reversed = reversed.observation()?;
    assert_eq!(
        (left, right),
        (
            model.estimate_semantic_candidate_v1(&reversed, "program.left")?,
            model.estimate_semantic_candidate_v1(&reversed, "program.right")?,
        )
    );
    assert!(
        model
            .estimate_semantic_candidate_v1(&source, "program.absent")
            .is_err()
    );
    Ok(())
}

#[test]
fn source_bound_estimate_rejects_same_width_foreign_encoder_base_and_checkpoint()
-> SemanticPredictionResultV1<()> {
    let model = fitted_last_coordinate()?;
    let mut encoder = Fixture::for_model(&model)?;
    encoder.encoder.backend_sha256 = Digest32::of_bytes(b"other-encoder-backend").to_string();
    let mut checkpoint = Fixture::for_model(&model)?;
    checkpoint.checkpoint = Digest32::of_bytes(b"other-original-checkpoint");
    let mut base = Fixture::for_model(&model)?;
    base.base = Digest32::of_bytes(b"other-feature-base");
    for fixture in [encoder, base, checkpoint] {
        let source = fixture.observation()?;
        // The original numerical API has no source identity and returns a value.
        assert!(
            model
                .estimate_goal_error(source.activations()[0].values())?
                .is_finite()
        );
        let error = model
            .estimate_semantic_candidate_v1(&source, "program.left")
            .unwrap_err();
        assert!(
            error
                .to_string()
                .contains("frozen encoder, base or checkpoint")
        );
    }
    Ok(())
}

#[test]
fn source_bound_estimate_rejects_projection_and_checks_identity_before_arithmetic()
-> SemanticPredictionResultV1<()> {
    let model = fitted_last_coordinate()?;
    for width in [14, 64] {
        let mut fixture = Fixture::for_model(&model)?;
        fixture.width = width;
        let source = fixture.observation()?;
        let error = model
            .estimate_semantic_candidate_v1(&source, "program.left")
            .unwrap_err();
        assert!(
            error
                .to_string()
                .contains("complete finite original signed FP32")
        );
        fixture.encoder.backend_sha256 = Digest32::of_bytes(b"foreign-and-projected").to_string();
        let source = fixture.observation()?;
        let error = model
            .estimate_semantic_candidate_v1(&source, "program.left")
            .unwrap_err();
        assert!(
            error
                .to_string()
                .contains("frozen encoder, base or checkpoint")
        );
    }
    Ok(())
}

#[test]
fn source_bound_estimate_does_not_accept_a_changed_target() -> SemanticPredictionResultV1<()> {
    let model = fitted_last_coordinate()?;
    let source = observation(&model)?;
    let mut value = serde_json::to_value(&model)?;
    value["target"] = json!("success-or-calibrated-confidence");
    let changed: ObservedGoalErrorModelV1 = serde_json::from_value(value)?;
    assert!(
        changed
            .estimate_semantic_candidate_v1(&source, "program.left")
            .is_err()
    );
    Ok(())
}
