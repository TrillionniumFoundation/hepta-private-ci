//! Artificial finite-dimensional math cases only, never native training.
use super::*;
use pretty_assertions::assert_eq;

#[path="fresh_goal_error_continuation_tests.rs"]
mod continuation;

fn fixture() -> Result<(AuthoredGoalErrorRootV1,Vec<FreshGoalErrorRowV1>)> {
    let digest=Digest32::of_bytes(b"authored numerical test; no model or owner").to_string();
    let root=AuthoredGoalErrorRootV1::initialize(crate::FrozenSoftwareFeatureBasisV1::new(crate::SemanticEncoderIdentityV1 {
        model_repository:"unit/no-model".into(),model_revision:"a".repeat(40),weight_files:std::collections::BTreeMap::from([("model.safetensors".into(),digest.clone())]),
        tokenizer_sha256:digest.clone(),prompt_template_sha256:digest.clone(),hidden_layer:-1,
        normalization:"none; final prompt token float32; no train/test shared whitening".into(),backend_sha256:digest.clone(),
    },digest.parse()?)?)?;
    let rows=[false,true].into_iter().map(|goal_error|FreshGoalErrorRowV1 {relation:digest.clone(),decision_event:digest.clone(),outcome_event:digest.clone(),
        selected_candidate:"program.left".into(),feature_operation:"authored-fixture".into(),outcome_operation:digest.clone(),feature_f32le_sha256:digest.clone(),
        semantic_source:digest.clone(),outcome_source:digest.clone(),signed_source:digest.clone(),features:vec![if goal_error {32.0} else {-32.0};WIDTH],goal_error}).collect();
    Ok((root,rows))
}
#[test]
fn actual_gradient_uses_hessian_cap_and_restores_every_parameter_byte() -> Result<()> {
    let (root,rows)=fixture()?;let digest=Digest32::of_bytes(b"explicit artificial math only");
    let plan=FreshGoalErrorFitPlanV1 {steps:3,requested_learning_rate:1.0,l2:0.01,maximum_elapsed_micros:1_000_000};
    let attempted=fit(FitSources {root:&root,rows:&rows,dataset:digest,native_dataset:digest,training_code:digest,
        protected_started_unix_ms:None,training_attempt_offset_nanos:0},&plan,&||Ok(()));
    assert_eq!((attempted.progress.completed_parameter_steps,attempted.progress.completed_descent_checks),(3,3));
    let model=attempted.model?;
    let m=&model.metadata.measurements;
    assert!(m.effective_learning_rate<plan.requested_learning_rate);
    assert!(m.objectives.windows(2).all(|v|v[1]<v[0]));
    assert!(m.final_bce<m.initial_bce);
    assert!(model.estimate_uncalibrated_goal_error(&rows[0].features)?<0.5);
    assert!(model.estimate_uncalibrated_goal_error(&rows[1].features)?>0.5);
    let recovered=FreshGoalErrorReadoutV1::from_original_bytes(model.payload(),model.digest())?;
    assert_eq!(recovered.payload(),model.payload());
    assert_eq!(recovered.coefficients.iter().map(|v|v.to_bits()).collect::<Vec<_>>(),model.coefficients.iter().map(|v|v.to_bits()).collect::<Vec<_>>());
    let mut changed=model.payload().to_vec();
    let domain=b"hepta.fresh-software-goal-error-parameters.f64le.v1";
    let parameter_start=changed.windows(domain.len()).position(|bytes|bytes==domain).ok_or("complete parameter domain")?+domain.len();
    changed[parameter_start+7]=0x80; // rehashed -0 is not the authored +0 mean.
    assert!(FreshGoalErrorReadoutV1::from_original_bytes(&changed,Digest32::of_bytes(&changed)).is_err());
    let checks=std::cell::Cell::new(0);
    let failed=fit(FitSources {root:&root,rows:&rows,dataset:digest,native_dataset:digest,training_code:digest,
        protected_started_unix_ms:None,training_attempt_offset_nanos:0},&plan,&|| {
            checks.set(checks.get()+1);if checks.get()==3 {Err("source check refused after one complete step".into())} else {Ok(())}
        });
    assert!(failed.model.is_err());
    assert_eq!((failed.progress.completed_parameter_steps,failed.progress.completed_descent_checks,failed.progress.current_step),(1,1,Some(2)));
    assert_eq!(failed.progress.phase,"before_step_current_check");
    assert_eq!(failed.progress.logit_multiply_accumulates,rows.len() as u64*WIDTH as u64*3);
    assert_eq!(failed.progress.gradient_multiply_accumulates,rows.len() as u64*WIDTH as u64);
    assert!(failed.progress.elapsed_nanos>0);
    Ok(())
}

#[test]
fn continuation_kernel_preserves_every_nonzero_prior_parameter_and_matches_uninterrupted_steps() -> Result<()> {
    let (root,rows)=fixture()?;let digest=Digest32::of_bytes(b"artificial continuation math only");
    let source=FitSources {root:&root,rows:&rows,dataset:digest,native_dataset:digest,training_code:digest,
        protected_started_unix_ms:None,training_attempt_offset_nanos:0};
    let plan=FreshGoalErrorFitPlanV1 {steps:3,requested_learning_rate:1.0,l2:0.01,maximum_elapsed_micros:1_000_000};
    let parent=fit_parameters(&source,&plan,&||Ok(()),ParameterStart::AuthoredZero).parameters?;
    assert!(parent.weights.iter().any(|v|*v!=0.0));
    let continued=fit_parameters(&source,&plan,&||Ok(()),ParameterStart::CompletePrior {weights:&parent.weights,bias:parent.bias});
    let six=FreshGoalErrorFitPlanV1 {steps:6,..plan.clone()};
    let uninterrupted=fit_parameters(&source,&six,&||Ok(()),ParameterStart::AuthoredZero).parameters?;
    let result=continued.parameters?;
    assert_eq!((result.weights.iter().map(|v|v.to_bits()).collect::<Vec<_>>(),result.bias.to_bits()),
        (uninterrupted.weights.iter().map(|v|v.to_bits()).collect::<Vec<_>>(),uninterrupted.bias.to_bits()));
    assert_eq!(result.measurements.initial_bce.to_bits(),parent.measurements.final_bce.to_bits());
    assert!(result.measurements.final_bce<result.measurements.initial_bce);
    assert_ne!(result.weights,parent.weights);
    assert_eq!(continued.progress.completed_parameter_steps,3);
    assert_eq!(continued.progress.logit_multiply_accumulates,rows.len() as u64*WIDTH as u64*8);
    let checks=std::cell::Cell::new(0);
    let failed=fit_parameters(&source,&plan,&|| {
        checks.set(checks.get()+1);if checks.get()==3 {Err("actual guard fixture refuses second continued step".into())} else {Ok(())}
    },ParameterStart::CompletePrior {weights:&parent.weights,bias:parent.bias});
    assert!(failed.parameters.is_err());
    assert_eq!((failed.progress.completed_parameter_steps,failed.progress.current_step),(1,Some(2)));
    assert!(fit_parameters(&source,&plan,&||Ok(()),ParameterStart::CompletePrior {weights:&parent.weights[..1023],bias:parent.bias}).parameters.is_err());
    Ok(())
}
