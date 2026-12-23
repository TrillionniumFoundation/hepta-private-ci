//! Boundary and probability-mass pullback of the new reflected phase fields.
use crate::hcsn_qvi::State;
use crate::hcsn_qvi::ACTIVE;
use crate::hcsn_qvi::AGE;
use crate::hcsn_qvi::CELLS;
use crate::hcsn_qvi::DT;
use crate::hcsn_qvi::Q;
use crate::hcsn_qvi::R;
use crate::hcsn_qvi::RESET;
use crate::hcsn_qvi::TAU;
use crate::network::Error;
use crate::reflected_ops::Fields;

#[derive(Clone, Debug)]
pub struct PhasePullback {
    pub boundary: f64,
    pub active: [f64; ACTIVE],
    pub age: [f64; AGE],
}

pub fn phase_pullback(
    fields: &Fields,
    state: &State,
    cell: usize,
    observation_bar: [f64; 2],
) -> Result<PhasePullback, Error> {
    if cell >= CELLS || observation_bar.iter().any(|value| !value.is_finite()) {
        return Err(Error::InvalidInput);
    }
    let phase = fields.phase(state.boundary[cell])?;
    let reset = fields.point(RESET - state.boundary[cell])?;
    let delta = (-R * TAU).exp();
    let missing = -(-R * TAU).exp_m1();
    let denominator = missing + delta * reset.one_minus_hit * reset.one_minus_hit;
    let reset_shape_db = -reset.risk_shape_dy;
    let amplitude_db = phase.amplitude * delta * reset_shape_db / denominator;
    let intercept_db = Q / R;
    let reset_value_db = intercept_db - reset.call_dy;
    let mut output = PhasePullback {
        boundary: 0.0,
        active: [0.0; ACTIVE],
        age: [0.0; AGE],
    };
    for j in 0..ACTIVE {
        // Fixed L means C(y)/C(L) and psi(y) are independent of b.
        let risk_db = amplitude_db / phase.amplitude * phase.risk_active[j];
        output.boundary += observation_bar[1] * state.active[cell][j] * risk_db;
        output.active[j] =
            observation_bar[0] * phase.call_active[j] + observation_bar[1] * phase.risk_active[j];
    }
    for j in 0..AGE {
        let waiting = (-R * (j as f64 + 0.5) * DT).exp();
        let call_db = (waiting * reset_value_db - intercept_db) / fields.call_scale;
        let risk_db =
            waiting * (amplitude_db * reset.risk_shape + phase.amplitude * reset_shape_db);
        output.boundary +=
            state.age[cell][j] * (observation_bar[0] * call_db + observation_bar[1] * risk_db);
        output.age[j] =
            observation_bar[0] * phase.call_age[j] + observation_bar[1] * phase.risk_age[j];
    }
    if !output.boundary.is_finite()
        || output
            .active
            .iter()
            .chain(output.age.iter())
            .any(|value| !value.is_finite())
    {
        return Err(Error::NonfiniteComputation);
    }
    Ok(output)
}
