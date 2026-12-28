//! Synthetic numerical fixtures, never a claim of an encoder capture.
use super::*;
use pretty_assertions::assert_eq;
use serde_json::json;

const Q: i64 = 1_i64 << 32;

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("task-loss fixture: {error:?}"),
    }
}
fn contains(value: TaskHeadPullbackIntervalV1, expected: f64) {
    assert!(value.lower <= expected && expected <= value.upper);
    assert!(value.upper - value.lower < 1e-8);
}
fn values() -> Vec<f32> {
    let mut values = vec![0.0; 29];
    values[5] = 7.0; // The pinned zero-state coefficient must not change.
    values
}
fn load(values: &[f32]) -> LoadedTaskHeadV1 {
    let bytes: Vec<u8> = values
        .iter()
        .flat_map(|value| value.to_le_bytes())
        .collect();
    let digest = Digest32::of_bytes(b"synthetic-task-loss-fixture");
    let header = json!({
        "schema":"hepta.native-task-head.v1",
        "numeric_profile":"f32-io-f64-accum-gelu-erf-v1",
        "state_contract":"zero_state_only", "mode":"SHADOW_ONLY", "authority":"DENY_ALL",
        "feature_layout":"concat-text-image-product-absolute-difference-cosine-v1",
        "feature_identity":{"encoder_sha256":digest.to_string(),
            "checkpoint_revision":"a".repeat(40), "preprocess_sha256":digest.to_string(),
            "generation":7,"scope_id":"synthetic-loss-test","purpose":"research","revocation_epoch":3},
        "width":5,"state_width":1,"adapter_rank":1,"task_count":2,"required_present_mask":3,
        "temperature":1.0,"confidence_threshold":0.5,
        "source_head_manifest_sha256":digest.to_string(),
        "source_head_weights_sha256":digest.to_string(),
        "weights_sha256":Digest32::of_bytes(&bytes).to_string(),"weights_bytes":bytes.len()
    });
    let manifest = must(serde_json::to_vec(&header));
    must(LoadedTaskHeadV1::from_artifact(
        &manifest,
        &bytes,
        Digest32::of_bytes(&manifest),
    ))
}
fn loss(head: &LoadedTaskHeadV1, target: usize) -> TaskHeadLossProgressV1 {
    let mut out = TaskHeadLossProgressV1::default();
    must(head.task_loss_v1(
        &[1.0, 0.0, 0.0, 1.0, 0.0],
        head.feature_identity(),
        /*present_mask*/ 3,
        target,
        &mut out,
    ));
    out
}
fn pullback(head: &LoadedTaskHeadV1, target: usize) -> TaskHeadPullbackProgressV1 {
    let assessed = loss(head, target);
    let seed = must(head.task_loss_seed_v1(&assessed, Q, Q, /*present_mask*/ 3));
    let mut out = TaskHeadPullbackProgressV1::default();
    must(head.continuous_pullback_v1(
        &[1.0, 0.0, 0.0, 1.0, 0.0],
        head.feature_identity(),
        /*present_mask*/ 3,
        &seed,
        &mut out,
        &mut || true,
    ));
    out
}
fn step(trainable: TaskHeadTrainableV1) -> TaskHeadStepV1 {
    TaskHeadStepV1 {
        learning_rate: 0.5,
        maximum_coordinate_delta: 1.0,
        maximum_squared_l2_delta: 4.0,
        trainable,
    }
}

#[test]
fn fixed_brier_target_generates_the_actual_probability_seed() {
    let head = load(&values());
    let a = loss(&head, 0);
    let b = loss(&head, 1);
    assert_eq!(
        a.native_prediction().unwrap().task_probabilities,
        vec![0.5, 0.5]
    );
    assert_eq!(a.gross_q32(), Some(-Q / 8));
    assert_eq!(b.gross_q32(), Some(-Q / 8));
    contains(a.loss().unwrap(), 1.0 / 8.0);
    assert_ne!(a.evidence_digest(), b.evidence_digest());
    let seed_a = must(head.task_loss_seed_v1(&a, Q, Q, /*present_mask*/ 3));
    let seed_b = must(head.task_loss_seed_v1(&b, Q, Q, /*present_mask*/ 3));
    contains(seed_a.probabilities[0], 0.25);
    contains(seed_a.probabilities[1], -0.25);
    contains(seed_b.probabilities[0], -0.25);
    contains(seed_b.probabilities[1], 0.25);
    assert_eq!(seed_a.logits, vec![TaskHeadPullbackIntervalV1::zero(); 2]);
    let gradient = pullback(&head, 0);
    contains(gradient.parameter_cotangents()[17], 0.125);
    contains(gradient.parameter_cotangents()[22], -0.125);
    contains(gradient.parameter_cotangents()[27], 0.125);
    contains(gradient.parameter_cotangents()[28], -0.125);
    assert_eq!(
        gradient.parameter_cotangents()[5],
        TaskHeadPullbackIntervalV1::zero()
    );
}

#[test]
fn invalid_target_and_reentry_keep_the_first_loss_failure() {
    let head = load(&values());
    let mut out = TaskHeadLossProgressV1::default();
    assert_eq!(
        head.task_loss_v1(
            &[0.0; 5],
            head.feature_identity(),
            /*present_mask*/ 3,
            2,
            &mut out
        ),
        Err(TaskHeadLossErrorV1::Target),
    );
    assert!(out.native_prediction().is_none());
    assert_eq!(
        head.task_loss_v1(
            &[0.0; 5],
            head.feature_identity(),
            /*present_mask*/ 3,
            0,
            &mut out
        ),
        Err(TaskHeadLossErrorV1::ReusedAttempt),
    );
    assert_eq!(out.first_error(), Some(TaskHeadLossErrorV1::Target));
}

#[test]
fn loss_seed_rejects_old_payload_wrong_mask_and_negative_credit() {
    let head = load(&values());
    let assessed = loss(&head, 0);
    let mut changed = values();
    changed[17] = 0.25;
    let other = load(&changed);
    assert_eq!(
        other.task_loss_seed_v1(&assessed, Q, Q, /*present_mask*/ 3),
        Err(TaskHeadLossErrorV1::Binding),
    );
    assert_eq!(
        head.task_loss_seed_v1(&assessed, Q, Q, /*present_mask*/ 7),
        Err(TaskHeadLossErrorV1::Binding),
    );
    assert_eq!(
        head.task_loss_seed_v1(
            &assessed, /*credit_lower_q32*/ -1, Q, /*present_mask*/ 3
        ),
        Err(TaskHeadLossErrorV1::Binding),
    );
}

#[test]
fn stored_f32_proposal_reloads_and_preserves_encoder_identity_and_lineage() {
    let head = load(&values());
    let gradient = pullback(&head, 0);
    let original = head.weights.clone();
    let mut out = TaskHeadUpdateProgressV1::default();
    must(head.propose_parameter_step_v1(
        &[&gradient],
        step(TaskHeadTrainableV1::AllLive),
        &mut out,
        &mut || true,
    ));
    assert!(out.completed());
    let artifact = out.candidate().unwrap();
    let candidate = must(artifact.load());
    assert_eq!(artifact.base_manifest_digest(), head.manifest_sha256());
    assert_ne!(candidate.manifest_sha256(), head.manifest_sha256());
    assert_eq!(candidate.feature_identity(), head.feature_identity());
    assert_eq!(candidate.weights[5].to_bits(), head.weights[5].to_bits());
    assert_eq!(head.weights, original);
    assert!(!artifact.changed_words().is_empty());
    let manifest: serde_json::Value = must(serde_json::from_slice(artifact.manifest_bytes()));
    assert_eq!(
        manifest["source_head_manifest_sha256"],
        head.manifest_sha256().to_string()
    );
    assert_eq!(
        manifest["source_head_weights_sha256"],
        head.manifest.weights_sha256
    );
    assert_eq!(
        Digest32::of_bytes(artifact.weights_le()),
        artifact.weights_digest()
    );
    for (word, bytes) in candidate
        .weights
        .iter()
        .zip(artifact.weights_le().chunks_exact(4))
    {
        assert_eq!(word.to_le_bytes().as_slice(), bytes);
    }
    let next = loss(&candidate, 0);
    assert!(next.gross_q32() > loss(&head, 0).gross_q32());
    assert_eq!(next.native_prediction().unwrap().authority, "DENY_ALL");
    assert_eq!(next.native_prediction().unwrap().mode, "SHADOW_ONLY");
}

#[test]
fn task_output_mask_does_not_change_live_adapter_or_zero_state_words() {
    let mut weights = values();
    weights[7] = 0.5;
    weights[12] = 0.25;
    weights[17] = 0.25;
    weights[22] = -0.25;
    let head = load(&weights);
    let gradient = pullback(&head, 0);
    assert!(gradient.parameter_cotangents()[7].upper != 0.0);
    let mut out = TaskHeadUpdateProgressV1::default();
    must(head.propose_parameter_step_v1(
        &[&gradient],
        step(TaskHeadTrainableV1::TaskOutput),
        &mut out,
        &mut || true,
    ));
    let candidate = must(out.candidate().unwrap().load());
    assert_eq!(
        candidate.weights[..17]
            .iter()
            .map(|value| value.to_bits())
            .collect::<Vec<_>>(),
        weights[..17]
            .iter()
            .map(|value| value.to_bits())
            .collect::<Vec<_>>(),
    );
    assert!(
        out.candidate()
            .unwrap()
            .changed_words()
            .iter()
            .all(|index| *index >= 17)
    );
}

#[test]
fn update_rejects_a_pullback_from_another_actual_artifact() {
    let head = load(&values());
    let gradient = pullback(&head, 0);
    let mut changed = values();
    changed[17] = 0.25;
    let other = load(&changed);
    let mut out = TaskHeadUpdateProgressV1::default();
    assert_eq!(
        other.propose_parameter_step_v1(
            &[&gradient],
            step(TaskHeadTrainableV1::AllLive),
            &mut out,
            &mut || true,
        ),
        Err(TaskHeadUpdateErrorV1::Binding),
    );
    assert!(out.candidate().is_none());
    assert!(!out.completed());
}

#[test]
fn actual_stored_parameter_bound_rejects_without_dropping_the_gradient() {
    let head = load(&values());
    let gradient = pullback(&head, 0);
    let mut limits = step(TaskHeadTrainableV1::AllLive);
    limits.maximum_coordinate_delta = 1e-9;
    let mut out = TaskHeadUpdateProgressV1::default();
    assert_eq!(
        head.propose_parameter_step_v1(&[&gradient], limits, &mut out, &mut || true),
        Err(TaskHeadUpdateErrorV1::StepBounds),
    );
    assert_eq!(out.gradient().len(), 29);
    assert!(out.candidate().is_none());
    assert_eq!(head.weights, values());
}

#[test]
fn a_zero_numeric_seed_returns_no_parameter_change() {
    let head = load(&values());
    let assessed = loss(&head, 0);
    let seed = must(head.task_loss_seed_v1(
        &assessed, /*credit_lower_q32*/ 0, /*credit_upper_q32*/ 0,
        /*present_mask*/ 3,
    ));
    let mut gradient = TaskHeadPullbackProgressV1::default();
    must(head.continuous_pullback_v1(
        &[1.0, 0.0, 0.0, 1.0, 0.0],
        head.feature_identity(),
        /*present_mask*/ 3,
        &seed,
        &mut gradient,
        &mut || true,
    ));
    let mut out = TaskHeadUpdateProgressV1::default();
    must(head.propose_parameter_step_v1(
        &[&gradient],
        step(TaskHeadTrainableV1::AllLive),
        &mut out,
        &mut || true,
    ));
    assert!(out.completed() && out.candidate().is_none());
    assert!(
        out.gradient()
            .iter()
            .all(|value| *value == TaskHeadPullbackIntervalV1::zero())
    );
}

#[test]
fn final_checkpoint_failure_retains_the_reloaded_candidate() {
    let head = load(&values());
    let gradient = pullback(&head, 0);
    let mut calls = 0;
    let mut out = TaskHeadUpdateProgressV1::default();
    let result = head.propose_parameter_step_v1(
        &[&gradient],
        step(TaskHeadTrainableV1::AllLive),
        &mut out,
        &mut || {
            calls += 1;
            calls < 5
        },
    );
    assert_eq!(
        result,
        Err(TaskHeadUpdateErrorV1::Numeric(
            TaskHeadPullbackErrorV1::Interrupted
        ))
    );
    assert!(!out.completed());
    assert!(out.candidate().is_some());
    must(out.candidate().unwrap().load());
    let pin = out.candidate().unwrap().manifest_digest();
    assert_eq!(
        head.propose_parameter_step_v1(
            &[&gradient],
            step(TaskHeadTrainableV1::AllLive),
            &mut out,
            &mut || true,
        ),
        Err(TaskHeadUpdateErrorV1::ReusedAttempt),
    );
    assert_eq!(out.candidate().unwrap().manifest_digest(), pin);
}

#[test]
fn caught_real_checkpoint_unwind_keeps_candidate_and_unwound_status() {
    let head = load(&values());
    let gradient = pullback(&head, 0);
    let mut calls = 0;
    let mut out = TaskHeadUpdateProgressV1::default();
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        let _ = head.propose_parameter_step_v1(
            &[&gradient],
            step(TaskHeadTrainableV1::AllLive),
            &mut out,
            &mut || {
                calls += 1;
                assert!(calls < 5, "fixture actual checkpoint panic");
                true
            },
        );
    }));
    assert!(result.is_err());
    assert_eq!(out.first_error(), Some(TaskHeadUpdateErrorV1::Unwound));
    assert!(!out.completed() && out.candidate().is_some());
    must(out.candidate().unwrap().load());
}

#[test]
fn coordinate_cap_encloses_the_exact_difference_of_stored_f32_words() {
    let mut weights = values();
    weights[17] = -f32::from_bits(27_u32 << 23); // Exactly -2^-100, still normal f32.
    let head = load(&weights);
    let input = [1.0, 0.0, 0.0, 0.0, 0.0];
    let zero = TaskHeadPullbackIntervalV1::zero();
    let seed = TaskHeadPullbackSeedV1 {
        manifest_sha256: head.manifest_sha256(),
        feature_words_digest: must(task_head_pullback_feature_digest_v1(
            &input, /*present_mask*/ 3,
        )),
        present_mask: 3,
        logits: vec![must(TaskHeadPullbackIntervalV1::point(1.0)), zero],
        probabilities: vec![zero; 2],
    };
    let mut gradient = TaskHeadPullbackProgressV1::default();
    must(head.continuous_pullback_v1(
        &input,
        head.feature_identity(),
        /*present_mask*/ 3,
        &seed,
        &mut gradient,
        &mut || true,
    ));
    let mut limits = step(TaskHeadTrainableV1::TaskOutput);
    limits.learning_rate = 1.0;
    limits.maximum_coordinate_delta = 1.0;
    let mut out = TaskHeadUpdateProgressV1::default();
    // The stored proposed word is +1; its exact delta from -2^-100 exceeds 1.
    // Treating the rounded f64 subtraction as a point would incorrectly admit it.
    assert_eq!(
        head.propose_parameter_step_v1(&[&gradient], limits, &mut out, &mut || true),
        Err(TaskHeadUpdateErrorV1::StepBounds),
    );
    assert!(out.candidate().is_none());
    assert_eq!(head.weights[17].to_bits(), weights[17].to_bits());
}
