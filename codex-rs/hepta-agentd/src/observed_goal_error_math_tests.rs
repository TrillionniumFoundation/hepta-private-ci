//! Explicit mathematical/protocol fixtures, not model or environment evidence.
//! These cannot create a public source-owned dataset or an adoption receipt.

use super::fit::ObservedGoalErrorRow;
use super::model::RECIPE;
use super::model::WIDTH;
use super::*;
use crate::SemanticPredictionResultV1;
use codex_hepta_types::Digest32;
use serde_json::json;

pub(super) fn original() -> (Vec<u8>, ObservedGoalErrorModelV1) {
    let digest = Digest32::of_bytes(b"explicit-mathematical-fixture");
    let head = json!({"kind":"trained_frozen_feature_logistic_readout", "parameters_sha256":digest.to_string(),
        "base_sha256":digest.to_string(), "base_weights_updated":false, "feature_count":WIDTH,
        "mean":vec![0.0;WIDTH], "scale":vec![1.0;WIDTH], "coefficients":vec![0.0;WIDTH], "bias":0.0});
    let bytes = serde_json::to_vec(&json!({"schema":"hepta.software-pred-checkpoint.v1","target":"goal_error",
        "base_sha256":digest.to_string(),"heads":[head],"encoder_identity":{
            "model_repository":"protocol/artificial","model_revision":"1".repeat(40),
            "weight_files":{"artificial.safetensors":digest.to_string()},"tokenizer_sha256":digest.to_string(),
            "prompt_template_sha256":digest.to_string(),"hidden_layer":-1,"normalization":"protocol-none",
            "backend_sha256":digest.to_string()}})).unwrap();
    let model =
        ObservedGoalErrorModelV1::from_frozen_readout(&bytes, Digest32::of_bytes(&bytes), digest)
            .unwrap();
    (bytes, model)
}

pub(super) fn row(error: bool) -> ObservedGoalErrorRow {
    let features = (0..WIDTH)
        .map(|i| ((i % 17) as f32 - 8.0) / 32.0)
        .collect::<Vec<_>>();
    let bytes = features
        .iter()
        .flat_map(|x| x.to_le_bytes())
        .collect::<Vec<_>>();
    let digest = Digest32::of_bytes(b"explicit-protocol-source-no-model-execution").to_string();
    ObservedGoalErrorRow {
        relation_sha256: digest.clone(),
        decision_event_sha256: digest.clone(),
        outcome_event_sha256: digest.clone(),
        selected_candidate_id: "program.left".into(),
        feature_operation_id: "protocol-feature".into(),
        outcome_operation_id: digest.clone(),
        feature_f32le_sha256: Digest32::of_bytes(&bytes).to_string(),
        semantic_source_sha256: digest.clone(),
        outcome_source_sha256: digest.clone(),
        signed_source_sha256: digest,
        features,
        goal_error: error,
    }
}

pub(super) fn plan() -> ObservedGoalErrorUpdatePlanV1 {
    ObservedGoalErrorUpdatePlanV1 {
        steps: 1,
        learning_rate: 0.1,
        parent_anchor_l2: 0.0,
        maximum_elapsed_micros: 5_000_000,
    }
}

#[test]
fn observed_binary_loss_and_residual_preserve_label_symmetry() {
    for logit in [
        0.0,
        0.1,
        1.0,
        8.0,
        35.0,
        40.0,
        100.0,
        700.0,
        1_000.0,
        f64::MAX,
    ] {
        for target in [false, true] {
            let loss = fit::binary_log_loss(logit, target);
            let residual = fit::binary_residual(logit, target);
            assert!(loss.is_finite() && loss >= 0.0);
            assert!(residual.is_finite() && (-1.0..=1.0).contains(&residual));
            assert_eq!(loss, fit::binary_log_loss(-logit, !target));
            assert_eq!(residual, -fit::binary_residual(-logit, !target));
        }
    }
    assert_eq!(
        fit::binary_log_loss(/*logit*/ 0.0, /*goal_error*/ true),
        std::f64::consts::LN_2
    );
    assert_eq!(
        fit::binary_residual(/*logit*/ 0.0, /*goal_error*/ true),
        -0.5
    );
    assert_eq!(
        fit::binary_residual(/*logit*/ 0.0, /*goal_error*/ false),
        0.5
    );
    // The elementary formula is an independent, well-conditioned oracle only
    // for this moderate interval. Both target values have the same semantics.
    for logit in [-8.0_f64, -1.0, -0.1, 0.0, 0.1, 1.0, 8.0] {
        for target in [false, true] {
            let y = f64::from(u8::from(target));
            let expected_loss = logit.exp().ln_1p() - y * logit;
            let expected_residual = logit.exp() / (1.0 + logit.exp()) - y;
            assert!((fit::binary_log_loss(logit, target) - expected_loss).abs() < 1e-14);
            assert!((fit::binary_residual(logit, target) - expected_residual).abs() < 1e-15);
        }
    }
}

#[test]
fn observed_binary_tail_is_not_rounded_to_zero_before_underflow() {
    for logit in [35.0_f64, 40.0, 100.0, 700.0] {
        let tail = (-logit).exp();
        let loss = fit::binary_log_loss(logit, /*goal_error*/ true);
        let residual = fit::binary_residual(logit, /*goal_error*/ true);
        assert!(loss > 0.0 && residual < 0.0);
        assert!((loss / tail - 1.0).abs() < 1e-14);
        assert!((-residual / tail - 1.0).abs() < 1e-14);
    }
    // At this margin the exact tail is outside binary64's representable range.
    assert_eq!(
        fit::binary_log_loss(/*logit*/ 1_000.0, /*goal_error*/ true),
        0.0
    );
    assert_eq!(
        fit::binary_residual(/*logit*/ 1_000.0, /*goal_error*/ true),
        0.0
    );
}

#[test]
fn observed_fit_keeps_a_representable_gradient_at_a_saturated_positive_logit()
-> SemanticPredictionResultV1<()> {
    let (_, mut parent) = original();
    parent.bias = 40.0;
    let mut observed = row(/*error*/ true);
    observed.features.fill(/*value*/ 0.0);
    observed.features[0] = 1e10;
    let tensor = observed
        .features
        .iter()
        .flat_map(|x| x.to_le_bytes())
        .collect::<Vec<_>>();
    observed.feature_f32le_sha256 = Digest32::of_bytes(&tensor).to_string();
    let expected = 0.1 * f64::from(observed.features[0]) / (1.0 + 40.0_f64.exp());
    let (candidate, measured) = fit::fit(&parent, &[observed], &plan(), &|| Ok(()))?;
    assert!(candidate.coefficients[0] > 0.0);
    assert!((candidate.coefficients[0] / expected - 1.0).abs() < 1e-14);
    assert!(measured.parent_observed_log_loss > 0.0);
    assert!(measured.candidate_observed_log_loss < measured.parent_observed_log_loss);
    Ok(())
}

#[test]
fn observed_binary_gradient_uses_all_signed_features_and_actual_label_not_slot()
-> SemanticPredictionResultV1<()> {
    let (_, parent) = original();
    let observed = row(true);
    let (positive, measured) = fit::fit(
        &parent,
        std::slice::from_ref(&observed),
        &plan(),
        &|| Ok(()),
    )?;
    // At zero logits, one Bernoulli loss gradient is exactly (0.5 - y)*phi.
    let expected = observed
        .features
        .iter()
        .map(|x| 0.05 * f64::from(*x))
        .collect::<Vec<_>>();
    assert_eq!(positive.coefficients, expected);
    assert_eq!(positive.bias, 0.05);
    assert!(
        positive.estimate_goal_error(&observed.features)?
            > parent.estimate_goal_error(&observed.features)?
    );
    assert!(measured.candidate_observed_log_loss < measured.parent_observed_log_loss);
    assert_eq!(
        (
            measured.observed_programs,
            measured.fabricated_counterfactual_targets,
            measured.independent_evaluation_performed,
            measured.feature_multiply_accumulates
        ),
        (1, 0, false, 6144)
    );
    let (negative, _) = fit::fit(&parent, &[row(false)], &plan(), &|| Ok(()))?;
    assert_eq!(
        negative.coefficients,
        expected.iter().map(|value| -value).collect::<Vec<_>>()
    );
    assert_eq!(negative.bias, -0.05);
    let mut moved_slot = observed;
    moved_slot.selected_candidate_id = "program.right".into();
    let (same, _) = fit::fit(&parent, &[moved_slot], &plan(), &|| Ok(()))?;
    assert_eq!(same, positive);
    // No unexecuted program entered the rows. Shared-head generalization to a
    // second feature vector is allowed and is not a fabricated second target.
    assert!(positive.estimate_goal_error(&vec![0.0; WIDTH])? > 0.5);
    Ok(())
}

#[test]
fn observed_fit_stops_at_current_source_failure_and_rejects_invalid_numeric_inputs() {
    let (_, parent) = original();
    let checks = std::cell::Cell::new(0);
    let mut plan = plan();
    plan.steps = 4;
    let result = fit::fit(&parent, &[row(true)], &plan, &|| {
        checks.set(checks.get() + 1);
        if checks.get() == 3 {
            Err("injected current-source revocation".into())
        } else {
            Ok(())
        }
    });
    assert!(
        result
            .unwrap_err()
            .to_string()
            .contains("current-source revocation")
    );
    assert_eq!(checks.get(), 3);
    let mut bad = row(true);
    bad.features[511] = f32::NAN;
    assert!(fit::fit(&parent, &[bad], &plan, &|| Ok(())).is_err());
    let mut bad = row(true);
    bad.features.pop();
    assert!(fit::fit(&parent, &[bad], &plan, &|| Ok(())).is_err());
    assert!(fit::fit(&parent, &[], &plan, &|| Ok(())).is_err());
}

#[test]
fn research_candidate_cold_restore_is_bit_exact_and_partial_or_changed_sources_refuse()
-> SemanticPredictionResultV1<()> {
    let (checkpoint, parent) = original();
    let rows = vec![row(true)];
    let plan = plan();
    let (model, measured) = fit::fit(&parent, &rows, &plan, &|| Ok(()))?;
    let temp = tempfile::tempdir()?;
    let root = temp.path();
    let parent_bytes = serde_json::to_vec(&parent)?;
    let parent_parameters = parent.parameter_bytes();
    let row_bytes = serde_json::to_vec(&rows)?;
    let sources = b"[]".to_vec();
    let archive = b"explicit-storage-protocol-fixture-no-original-authority".to_vec();
    let ledger = Digest32::of_bytes(b"storage-protocol-ledger").to_string();
    let dataset = Digest32::of_bytes(&serde_json::to_vec(&(
        RECIPE,
        parent.digest()?.to_string(),
        &ledger,
        &rows,
    ))?);
    let intent = serde_json::to_vec(
        &json!({"schema":"hepta.observed-program-risk-training-intent.v1",
        "recipe":RECIPE,"authority":"NO_ADOPTION","unobserved_program_targets":"absent",
        "parent_sha256":parent.digest()?.to_string(),"parent_parameters_sha256":parent.numerical_digest().to_string(),
        "dataset_sha256":dataset.to_string(),"ledger_dataset_sha256":ledger,"rows_sha256":Digest32::of_bytes(&row_bytes).to_string(),
        "sources_sha256":Digest32::of_bytes(&sources).to_string(),"original_checkpoint_sha256":Digest32::of_bytes(&checkpoint).to_string(),
        "original_source_archive_sha256":Digest32::of_bytes(&archive).to_string()}),
    )?;
    for (name, bytes) in [
        ("parent.json", &parent_bytes),
        ("parent-parameters.f64le", &parent_parameters),
        ("rows.json", &row_bytes),
        ("sources.json", &sources),
        ("original-checkpoint.json", &checkpoint),
        ("original-sources.bin", &archive),
        ("intent.json", &intent),
    ] {
        std::fs::write(root.join(name), bytes)?;
    }
    for name in ["preview.json", "model-lease.json", "admitted.json"] {
        std::fs::write(root.join(name), b"explicit-protocol-only")?;
    }
    assert!(
        recover_observed_goal_error_candidate_v1(root, Digest32::of_bytes(b"missing-completion"))
            .is_err()
    );
    let completed = storage::persist_candidate(
        root,
        &intent,
        Digest32::of_bytes(b"explicit-protocol-only"),
        &parent,
        model,
        measured,
    )?;
    let recovered = recover_observed_goal_error_candidate_v1(root, completed.completion_digest())?;
    assert_eq!(
        (
            recovered.model(),
            recovered.measurements(),
            recovered.parent_digest(),
            recovered.dataset_digest()
        ),
        (
            completed.model(),
            completed.measurements(),
            parent.digest()?,
            dataset
        )
    );
    assert_eq!(
        recovered.model().parameter_bytes(),
        completed.model().parameter_bytes()
    );
    assert_eq!(
        recovered.model().estimate_goal_error(&rows[0].features)?,
        completed.model().estimate_goal_error(&rows[0].features)?
    );
    let source = super::inference_tests::observation(&parent)?;
    assert_eq!(
        recovered
            .model()
            .estimate_semantic_candidate_v1(&source, "program.left")?,
        completed
            .model()
            .estimate_semantic_candidate_v1(&source, "program.left")?
    );
    assert_ne!(
        recovered.model().numerical_digest(),
        parent.numerical_digest()
    );
    std::fs::write(
        root.join("original-sources.bin"),
        b"substituted-original-observation",
    )?;
    assert!(recover_observed_goal_error_candidate_v1(root, completed.completion_digest()).is_err());
    Ok(())
}
