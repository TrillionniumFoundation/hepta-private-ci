//! Exact shared numerical encoding only. Neither these checks nor a payload
//! digest proves a training event, CURRENT, calibration or permission to use it.
use super::model::{FreshGoalErrorFitPlanV1,Measurements,WIDTH};
use super::Result;

pub(super) fn encode_parameters(domain:&[u8],coefficients:&[f64],bias:f64) -> Vec<u8> {
    let mut numbers=domain.to_vec();
    for value in std::iter::repeat_n(0.0_f64,WIDTH).chain(std::iter::repeat_n(32.0_f64,WIDTH))
        .chain(coefficients.iter().copied()).chain([bias]) {numbers.extend_from_slice(&value.to_le_bytes());}
    numbers
}

pub(super) fn decode_parameters(domain:&[u8],bytes:&[u8]) -> Result<(Vec<f64>,f64)> {
    let raw=bytes.strip_prefix(domain).ok_or("full readout parameter domain differs")?;
    if raw.len()!=(3*WIDTH+1)*8 {return Err("all 3073 original f64 readout parameters required".into());}
    let numbers=raw.chunks_exact(8).map(|v|Ok(f64::from_le_bytes(v.try_into()?))).collect::<Result<Vec<_>>>()?;
    if numbers.iter().any(|v|!v.is_finite()) || numbers[..WIDTH].iter().any(|v|v.to_bits()!=0.0_f64.to_bits())
        || numbers[WIDTH..2*WIDTH].iter().any(|v|v.to_bits()!=32.0_f64.to_bits()) {
        return Err("learned or substituted normalization cannot enter the fresh root".into());
    }
    Ok((numbers[2*WIDTH..3*WIDTH].to_vec(),numbers[3*WIDTH]))
}

pub(super) fn encode_measurements(plan:&FreshGoalErrorFitPlanV1,m:&Measurements) -> Vec<u8> {
    [plan.requested_learning_rate,plan.l2,m.hessian_upper_bound,m.effective_learning_rate,
        m.initial_bce,m.final_bce,m.maximum_training_probability_change].into_iter()
        .chain(m.objectives.iter().copied()).chain(m.descent_bound_gaps.iter().copied()).flat_map(f64::to_le_bytes).collect()
}

pub(super) fn restore_measurements(plan:&mut FreshGoalErrorFitPlanV1,m:&mut Measurements,bytes:&[u8]) -> Result<()> {
    plan.validate()?;let steps=plan.steps as usize;
    if bytes.len()!=(2*steps+8)*8 {return Err("complete original numerical measurement bytes required".into());}
    let values=bytes.chunks_exact(8).map(|v|Ok(f64::from_le_bytes(v.try_into()?))).collect::<Result<Vec<_>>>()?;
    plan.requested_learning_rate=values[0];plan.l2=values[1];m.hessian_upper_bound=values[2];m.effective_learning_rate=values[3];
    m.initial_bce=values[4];m.final_bce=values[5];m.maximum_training_probability_change=values[6];
    m.objectives=values[7..8+steps].to_vec();m.descent_bound_gaps=values[8+steps..].to_vec();
    plan.validate()
}

pub(super) fn validate_measurements(plan:&FreshGoalErrorFitPlanV1,m:&Measurements) -> Result<()> {
    plan.validate()?;
    if !(1..=16).contains(&m.rows) || m.steps!=plan.steps || m.elapsed_nanos==0
        || m.objectives.len()!=m.steps as usize+1 || m.descent_bound_gaps.len()!=m.steps as usize
        || m.logit_multiply_accumulates!=m.rows as u64*WIDTH as u64*(2*u64::from(m.steps)+2)
        || m.gradient_multiply_accumulates!=m.rows as u64*WIDTH as u64*u64::from(m.steps)
        || !m.hessian_upper_bound.is_finite() || m.hessian_upper_bound<=0.0 || !m.effective_learning_rate.is_finite()
        || m.effective_learning_rate<=0.0 || m.effective_learning_rate>plan.requested_learning_rate
        || m.effective_learning_rate>1.0/m.hessian_upper_bound
        || [m.initial_bce,m.final_bce,m.maximum_training_probability_change].iter().any(|v|!v.is_finite() || *v<0.0)
        || m.maximum_training_probability_change>1.0 || m.objectives.iter().any(|v|!v.is_finite() || *v<0.0)
        || m.descent_bound_gaps.iter().any(|v|!v.is_finite()) {
        return Err("readout measured gradient profile differs".into());
    }
    Ok(())
}
