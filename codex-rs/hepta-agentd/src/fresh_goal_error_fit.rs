//! Full-batch BCE from the new constant root, with an explicit smoothness
//! bound. Only the private ModelUpdate path may call this numerical helper.
use super::*;
use super::model::{WIDTH,Measurements,Metadata,normalize,logit,sigmoid};

pub(super) struct FitSources<'a> {
    pub root:&'a AuthoredGoalErrorRootV1,pub rows:&'a [FreshGoalErrorRowV1],
    pub dataset:Digest32,pub native_dataset:Digest32,pub training_code:Digest32,
    pub protected_started_unix_ms:Option<u64>,pub training_attempt_offset_nanos:u128,
}
#[derive(serde::Serialize)]
pub(super) struct Progress {
    pub protected_started_unix_ms:Option<u64>,pub training_attempt_offset_nanos:u128,pub elapsed_nanos:u128,
    pub phase:&'static str,pub current_step:Option<u32>,pub planned_steps:u32,pub rows:usize,
    pub completed_parameter_steps:u32,pub completed_descent_checks:u32,
    pub normalized_feature_values:u64,pub hessian_feature_square_accumulates:u64,
    pub logit_multiply_accumulates:u64,pub gradient_multiply_accumulates:u64,pub gradient_bias_accumulates:u64,
    pub regularization_gradient_updates:u64,pub regularization_square_accumulates:u64,pub parameter_scalar_updates:u64,
}
pub(super) struct NumericalAttempt {pub model:Result<FreshGoalErrorReadoutV1>,pub progress:Progress}
/// Numerical input only. This private kernel grants no permission to consume a
/// previous model: the owning learner must prove CURRENT, selection and sources.
pub(super) enum ParameterStart<'a> {
    AuthoredZero,
    CompletePrior { weights:&'a [f64],bias:f64 },
}
pub(super) struct Parameters {pub weights:Vec<f64>,pub bias:f64,pub measurements:Measurements}
pub(super) struct ParameterAttempt {pub parameters:Result<Parameters>,pub progress:Progress}
fn counted_logit(weights:&[f64],bias:f64,x:&[f64],progress:&mut Progress) -> Result<f64> {
    progress.logit_multiply_accumulates+=weights.len().min(x.len()) as u64;
    logit(weights,bias,x)
}
fn loss(weights:&[f64],bias:f64,vectors:&[Vec<f64>],rows:&[FreshGoalErrorRowV1],l2:f64,progress:&mut Progress) -> Result<(f64,f64,Vec<f64>)> {
    let mut bce=0.0;let mut probabilities=Vec::with_capacity(rows.len());
    for (x,row) in vectors.iter().zip(rows) {
        let z=counted_logit(weights,bias,x,progress)?;
        bce+=z.max(0.0)+(-z.abs()).exp().ln_1p()-f64::from(u8::from(row.goal_error))*z;
        probabilities.push(sigmoid(z));
    }
    bce/=rows.len() as f64;
    progress.regularization_square_accumulates+=weights.len() as u64+1;
    let objective=bce+0.5*l2*(bias*bias+weights.iter().map(|w|w*w).sum::<f64>());
    if !bce.is_finite() || !objective.is_finite() { return Err("fresh BCE or regularized objective overflow".into()); }
    Ok((bce,objective,probabilities))
}
pub(super) fn fit(source:FitSources<'_>,plan:&FreshGoalErrorFitPlanV1,check:&dyn Fn()->Result<()>) -> NumericalAttempt {
    let started=std::time::Instant::now();
    let ParameterAttempt {parameters,mut progress}=fit_parameters(&source,plan,check,ParameterStart::AuthoredZero);
    let model=parameters.and_then(|parameters| {
        progress.phase="encode_complete_model";
        FreshGoalErrorReadoutV1::from_parameters(source.root.clone(),parameters.weights,parameters.bias,Metadata {
            schema:super::model::PROFILE.into(),recipe:RECIPE.into(),authority:"NO_ADOPTION".into(),
            root:source.root.digest().to_string(),basis:source.root.basis().digest().to_string(),dataset:source.dataset.to_string(),native_dataset:source.native_dataset.to_string(),
            training_code:source.training_code.to_string(),plan:plan.clone(),measurements:parameters.measurements})
    });
    progress.elapsed_nanos=started.elapsed().as_nanos();
    if model.is_ok() {progress.phase="returned_full_model";}
    NumericalAttempt {model,progress}
}

pub(super) fn fit_parameters(source:&FitSources<'_>,plan:&FreshGoalErrorFitPlanV1,check:&dyn Fn()->Result<()>,initial:ParameterStart<'_>) -> ParameterAttempt {
    let started=std::time::Instant::now();
    let mut progress=Progress {protected_started_unix_ms:source.protected_started_unix_ms,training_attempt_offset_nanos:source.training_attempt_offset_nanos,
        elapsed_nanos:0,phase:"validate_plan",current_step:None,planned_steps:plan.steps,rows:source.rows.len(),
        completed_parameter_steps:0,completed_descent_checks:0,normalized_feature_values:0,hessian_feature_square_accumulates:0,
        logit_multiply_accumulates:0,gradient_multiply_accumulates:0,gradient_bias_accumulates:0,
        regularization_gradient_updates:0,regularization_square_accumulates:0,parameter_scalar_updates:0};
    let parameters=run(source,plan,check,&mut progress,started,initial);
    progress.elapsed_nanos=started.elapsed().as_nanos();
    if parameters.is_ok() {progress.phase="returned_complete_parameters";}
    ParameterAttempt {parameters,progress}
}
fn run(source:&FitSources<'_>,plan:&FreshGoalErrorFitPlanV1,check:&dyn Fn()->Result<()>,progress:&mut Progress,
    started:std::time::Instant,initial:ParameterStart<'_>) -> Result<Parameters> {
    plan.validate()?;
    if !(1..=16).contains(&source.rows.len()) { return Err("bounded actual selected-software rows required".into()); }
    progress.phase="initial_source_check";check()?;
    progress.phase="normalize_original_features";
    let mut vectors=Vec::new();
    for row in source.rows { let vector=normalize(&row.features)?;progress.normalized_feature_values+=vector.len() as u64;vectors.push(vector); }
    progress.phase="hessian_bound";progress.hessian_feature_square_accumulates+=vectors.len() as u64*WIDTH as u64;
    let beta=0.25*vectors.iter().map(|x|1.0+x.iter().map(|v|v*v).sum::<f64>()).sum::<f64>()/vectors.len() as f64+plan.l2;
    if !beta.is_finite() || beta<=0.0 { return Err("finite augmented-feature Hessian bound required".into()); }
    let rate=plan.requested_learning_rate.min(1.0/beta);
    progress.phase="complete_initial_parameters";
    let (mut weights,mut bias)=match initial {
        ParameterStart::AuthoredZero=>(vec![0.0;WIDTH],0.0),
        ParameterStart::CompletePrior {weights,bias}=> {
            if weights.len()!=WIDTH || weights.iter().any(|v|!v.is_finite()) || !bias.is_finite() {
                return Err("the entire finite prior weight vector and bias are required".into());
            }(weights.to_vec(),bias)
        }
    };
    progress.phase="initial_loss";
    let (before,initial,initial_probabilities)=loss(&weights,bias,&vectors,source.rows,plan.l2,progress)?;
    let mut objectives=vec![initial];let mut gaps=Vec::new();let mut final_bce=before;
    for step in 0..plan.steps {
        progress.current_step=Some(step+1);progress.phase="before_step_current_check";check()?;
        progress.phase="before_step_deadline";
        if started.elapsed().as_micros()>=u128::from(plan.maximum_elapsed_micros) { return Err("original bounded BCE deadline reached".into()); }
        progress.phase="gradient";let mut gradient=vec![0.0;WIDTH];let mut bias_gradient=0.0;
        for (x,row) in vectors.iter().zip(source.rows) {
            let residual=(sigmoid(counted_logit(&weights,bias,x,progress)?)-f64::from(u8::from(row.goal_error)))/vectors.len() as f64;
            for (g,x) in gradient.iter_mut().zip(x) { *g+=residual*x; }bias_gradient+=residual;
            progress.gradient_multiply_accumulates+=WIDTH as u64;progress.gradient_bias_accumulates+=1;
        }
        progress.phase="regularized_gradient";
        for (g,w) in gradient.iter_mut().zip(&weights) { *g+=plan.l2*w; }bias_gradient+=plan.l2*bias;
        progress.regularization_gradient_updates+=WIDTH as u64+1;
        let norm_squared=bias_gradient*bias_gradient+gradient.iter().map(|g|g*g).sum::<f64>();
        progress.phase="parameter_update";
        for (w,g) in weights.iter_mut().zip(gradient) { *w-=rate*g; }bias-=rate*bias_gradient;
        progress.parameter_scalar_updates+=WIDTH as u64+1;progress.completed_parameter_steps+=1;
        progress.phase="step_objective";
        let (bce,objective,_)=loss(&weights,bias,&vectors,source.rows,plan.l2,progress)?;
        let previous=*objectives.last().ok_or("initial loss absent")?;
        let gap=previous-0.5*rate*norm_squared-objective;
        // This is an FP64 diagnostic of the exact-arithmetic descent lemma,
        // not a certified floating-point proof or generalization guarantee.
        let tolerance=1e-10*(1.0+previous.abs()+objective.abs()+(rate*norm_squared).abs());
        progress.phase="descent_diagnostic";
        if !norm_squared.is_finite() || !gap.is_finite() || gap < -tolerance { return Err("measured BCE step violates its stated descent diagnostic".into()); }
        progress.completed_descent_checks+=1;
        objectives.push(objective);gaps.push(gap);final_bce=bce;
    }
    progress.phase="final_training_probability_scan";let mut maximum_change=0.0_f64;
    for (x,initial) in vectors.iter().zip(initial_probabilities) { maximum_change=maximum_change.max((sigmoid(counted_logit(&weights,bias,x,progress)?)-initial).abs()); }
    progress.phase="final_numerical_deadline";
    if started.elapsed().as_micros()>=u128::from(plan.maximum_elapsed_micros) { return Err("BCE measurements exceeded original numerical budget".into()); }
    let measurements=Measurements {rows:source.rows.len(),steps:plan.steps,elapsed_nanos:started.elapsed().as_nanos(),
        logit_multiply_accumulates:progress.logit_multiply_accumulates,
        gradient_multiply_accumulates:progress.gradient_multiply_accumulates,hessian_upper_bound:beta,effective_learning_rate:rate,
        initial_bce:before,final_bce,objectives,descent_bound_gaps:gaps,maximum_training_probability_change:maximum_change};
    Ok(Parameters {weights,bias,measurements})
}

#[cfg(test)]
#[path="fresh_goal_error_fit_tests.rs"]
mod tests;
