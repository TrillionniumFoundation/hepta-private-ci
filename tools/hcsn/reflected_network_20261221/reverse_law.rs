//! Transpose of the reflected finite-volume/FIFO law on the escape=0 subspace.
use crate::hcsn_qvi::State;
use crate::hcsn_qvi::ACTIVE;
use crate::hcsn_qvi::AGE;
use crate::hcsn_qvi::CELLS;
use crate::hcsn_qvi::DT;
use crate::hcsn_qvi::MU;
use crate::hcsn_qvi::RESET;
use crate::hcsn_qvi::SIGMA;
use crate::hcsn_qvi::SPACING;
use crate::hcsn_qvi::{self};
use crate::network::Error;

#[derive(Clone, Debug)]
pub struct StateCotangent {
    pub boundary: [f64; CELLS],
    pub active: [[f64; ACTIVE]; CELLS],
    pub age: [[f64; AGE]; CELLS],
}
impl StateCotangent {
    pub fn zero() -> Self {
        Self {
            boundary: [0.0; CELLS],
            active: [[0.0; ACTIVE]; CELLS],
            age: [[0.0; AGE]; CELLS],
        }
    }
    pub fn finite(&self) -> bool {
        self.boundary
            .iter()
            .chain(self.active.iter().flatten())
            .chain(self.age.iter().flatten())
            .all(|value| value.is_finite())
    }
}

/// Differentiate the actual B3 partition normalization, including at knots.
pub fn deposit_derivative(boundary: f64) -> Result<[f64; ACTIVE], Error> {
    hcsn_qvi::deposit(boundary)?;
    let coordinate = (RESET - boundary) / SPACING - 0.5;
    let base = coordinate.floor() as isize;
    let t = coordinate - base as f64;
    let weights = [
        (1.0 - t).powi(3) / 6.0,
        (3.0 * t.powi(3) - 6.0 * t.powi(2) + 4.0) / 6.0,
        (-3.0 * t.powi(3) + 3.0 * t.powi(2) + 3.0 * t + 1.0) / 6.0,
        t.powi(3) / 6.0,
    ];
    let derivative = [
        -(1.0 - t).powi(2) / 2.0,
        1.5 * t * t - 2.0 * t,
        -1.5 * t * t + t + 0.5,
        t * t / 2.0,
    ]
    .map(|value| -value / SPACING);
    let total = weights.iter().sum::<f64>();
    let total_derivative = derivative.iter().sum::<f64>();
    let mut result = [0.0_f64; ACTIVE];
    for j in 0..4 {
        result[(base - 1 + j as isize) as usize] =
            (derivative[j] * total - weights[j] * total_derivative) / (total * total);
    }
    Ok(result)
}

/// Pull back one valid recorded law transition, treating velocity as independent.
/// The upper-loss diagnostic is not an objective; escape has no degree of freedom.
pub fn law_pullback(
    state: &State,
    next: &State,
    velocity: &[f64; CELLS],
    cotangent: &StateCotangent,
) -> Result<(StateCotangent, [f64; CELLS]), Error> {
    crate::reflected_ops::validate_reflected_state(state)?;
    crate::reflected_ops::validate_reflected_state(next)?;
    if !cotangent.finite() || velocity.iter().any(|value| !value.is_finite()) {
        return Err(Error::InvalidInput);
    }
    let mut previous = StateCotangent::zero();
    let mut velocity_bar = [0.0_f64; CELLS];
    let diffusion = 0.5 * SIGMA * SIGMA;
    let kill = 2.0 * diffusion / (SPACING * SPACING);
    for cell in 0..CELLS {
        let weights = hcsn_qvi::deposit(next.boundary[cell])?;
        let derivative = deposit_derivative(next.boundary[cell])?;
        let mut boundary_bar = cotangent.boundary[cell];
        for j in 0..ACTIVE {
            previous.age[cell][0] += cotangent.active[cell][j] * weights[j];
            boundary_bar += state.age[cell][0] * cotangent.active[cell][j] * derivative[j];
        }
        for j in 0..AGE - 1 {
            previous.age[cell][j + 1] += cotangent.age[cell][j];
        }
        previous.boundary[cell] = boundary_bar;
        velocity_bar[cell] = DT * boundary_bar;
        let relative = MU - velocity[cell];
        let right = diffusion / (SPACING * SPACING) + relative / (2.0 * SPACING);
        let left = diffusion / (SPACING * SPACING) - relative / (2.0 * SPACING);
        for j in 0..ACTIVE {
            let mass = state.active[cell][j];
            let bar = cotangent.active[cell][j];
            let outgoing =
                (if j < ACTIVE - 1 { right } else { kill }) + (if j > 0 { left } else { kill });
            previous.active[cell][j] += bar * (1.0 - DT * outgoing);
            if j < ACTIVE - 1 {
                previous.active[cell][j] += DT * right * cotangent.active[cell][j + 1];
                velocity_bar[cell] -=
                    DT * mass * (cotangent.active[cell][j + 1] - bar) / (2.0 * SPACING);
            } else {
                // Returned top mass receives the top active cotangent.
                previous.active[cell][j] += DT * kill * bar;
            }
            if j > 0 {
                previous.active[cell][j] += DT * left * cotangent.active[cell][j - 1];
                velocity_bar[cell] +=
                    DT * mass * (cotangent.active[cell][j - 1] - bar) / (2.0 * SPACING);
            } else {
                previous.active[cell][j] += DT * kill * cotangent.age[cell][AGE - 1];
            }
        }
    }
    if !previous.finite() || velocity_bar.iter().any(|value| !value.is_finite()) {
        return Err(Error::NonfiniteComputation);
    }
    Ok((previous, velocity_bar))
}
