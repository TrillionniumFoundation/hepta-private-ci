//! Standalone numeric admission candidate for the frozen scalar HIA Q61 ABI.
//!
//! No native dispatch, checkpoint publication, owner grant, or utility pricing
//! occurs here. Full Temporal V2 identity/sequence validation remains upstream.

const F: i128 = 1_i128 << 37;
const H: i64 = 1_i64 << 27;
const LIMIT: i128 = 1_i128 << 64;
const MAX_TAU: u64 = 86_400_000_000;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Rejected {
    Shape,
    RequestDomain,
    Echo,
    StateDomain,
    Transition,
    Projection,
    Readout,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct AdmittedScalar {
    pub state_q61: i128,
    pub activation_q24: i64,
    pub prediction_error_q24: u64,
    pub active: bool,
    pub division_rounds: u64,
}

/// Verify the whole value's truncation toward zero without a host quotient.
/// Validated n = tau * (old - target) has |n| < 2^102. For a correct candidate,
/// |a * (state - target)| < |n| + a < 2^103, so checked i128 cannot reject it.
pub fn admits_transition(tau: u64, dt: u64, old: i128, drive: i64, state: i128) -> bool {
    if !(1..=MAX_TAU).contains(&tau)
        || dt == 0
        || !(-LIMIT..=LIMIT).contains(&old)
        || !(-H..=H).contains(&drive)
        || !(-LIMIT..=LIMIT).contains(&state)
    {
        return false;
    }
    let target = i128::from(drive) * F;
    let denominator = i128::from(tau) + i128::from(dt);
    let numerator = i128::from(tau) * (old - target);
    let Some(product) = denominator.checked_mul(state - target) else {
        return false;
    };
    let Some(residual) = numerator.checked_sub(product) else {
        return false;
    };
    if state > 0 {
        0 <= residual && residual < denominator
    } else if state < 0 {
        -denominator < residual && residual <= 0
    } else {
        -denominator < residual && residual < denominator
    }
}

fn word(bytes: &[u8], offset: usize) -> Result<u64, Rejected> {
    let end = offset.checked_add(8).ok_or(Rejected::Shape)?;
    let raw = bytes.get(offset..end).ok_or(Rejected::Shape)?;
    Ok(u64::from_le_bytes(raw.try_into().map_err(|_| Rejected::Shape)?))
}

fn state(bytes: &[u8], offset: usize) -> Result<i128, Rejected> {
    let end = offset.checked_add(16).ok_or(Rejected::Shape)?;
    let raw = bytes.get(offset..end).ok_or(Rejected::Shape)?;
    Ok(i128::from_le_bytes(raw.try_into().map_err(|_| Rejected::Shape)?))
}

/// Every request/reply field is checked. The original 64 bytes are echoed in full.
pub fn admit_reply(source: &[u8], reply: &[u8], written: u32) -> Result<AdmittedScalar, Rejected> {
    if source.len() != 64 || reply.len() != 112 || written != 112 {
        return Err(Rejected::Shape);
    }
    let previous = word(source, 8)?;
    let tau = word(source, 16)?;
    let dt = word(source, 24)?;
    let old = state(source, 32)?;
    let drive = word(source, 48)? as i64;
    let prediction = word(source, 56)? as i64;
    if word(source, 0)? != 2
        || previous > 1
        || !(1..=MAX_TAU).contains(&tau)
        || !(-LIMIT..=LIMIT).contains(&old)
        || !(-H..=H).contains(&drive)
        || !(-H..=H).contains(&prediction)
        || (previous == 1 && dt == 0)
        || (previous == 0 && (dt != 0 || old != 0))
    {
        return Err(Rejected::RequestDomain);
    }
    if reply.get(..64) != Some(source) {
        return Err(Rejected::Echo);
    }
    let next = state(reply, 64)?;
    if !(-LIMIT..=LIMIT).contains(&next) {
        return Err(Rejected::StateDomain);
    }
    if (previous == 0 && next != i128::from(drive) * F)
        || (previous == 1 && !admits_transition(tau, dt, old, drive, next))
    {
        return Err(Rejected::Transition);
    }
    let magnitude = next.unsigned_abs() >> 37;
    let projection = if next < 0 { -(magnitude as i64) } else { magnitude as i64 };
    let activation = word(reply, 80)? as i64;
    let error = word(reply, 88)?;
    let active = word(reply, 96)?;
    let rounds = word(reply, 104)?;
    if activation != projection {
        return Err(Rejected::Projection);
    }
    if error != (activation - prediction).unsigned_abs()
        || active != u64::from(activation > 0)
        || rounds != if previous == 1 { 102 } else { 0 }
    {
        return Err(Rejected::Readout);
    }
    Ok(AdmittedScalar {
        state_q61: next,
        activation_q24: activation,
        prediction_error_q24: error,
        active: active == 1,
        division_rounds: rounds,
    })
}
