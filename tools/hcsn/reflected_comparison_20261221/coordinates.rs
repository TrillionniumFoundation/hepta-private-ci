//! Effective upper32 coordinates; no forward or reverse evaluation.
use std::error::Error;
pub type Effective = [[f64; 8]; 4];
pub type Result<T> = std::result::Result<T, Box<dyn Error>>;
pub const GAIN_MIN: f64 = 1e-8;
pub const DIRECTION_CAP: f64 = 0.01;
pub const TAUS: [f64; 8] = [-1.0, -0.5, -0.25, -0.125, 1.0, 0.5, 0.25, 0.125];

pub fn parameter_index(upper: usize, column: usize) -> usize {
    match column {
        0 => 24 + upper,
        1 => 48 + upper,
        2..=5 => 52 + 4 * upper + column - 2,
        6 => 36 + 2 * upper,
        7 => 37 + 2 * upper,
        _ => panic!("effective column outside 0..8"),
    }
}
fn softplus(value: f64) -> f64 {
    value.max(0.0) + (-value.abs()).exp().ln_1p()
}
pub fn validate(values: &Effective) -> Result<()> {
    if values.iter().flatten().any(|value| !value.is_finite())
        || values
            .iter()
            .any(|row| row[6] < GAIN_MIN || row[7] < GAIN_MIN)
    {
        return Err("nonfinite effective coefficient or gain below 1e-8".into());
    }
    Ok(())
}
pub fn extract(parameters: &[f64; 166]) -> Result<Effective> {
    if parameters.iter().any(|value| !value.is_finite()) {
        return Err("nonfinite initializer parameter".into());
    }
    let result = std::array::from_fn(|upper| {
        std::array::from_fn(|column| {
            let value = parameters[parameter_index(upper, column)];
            if column >= 6 {
                softplus(value)
            } else {
                value
            }
        })
    });
    validate(&result)?;
    Ok(result)
}
pub fn frozen_equal(anchor: &[f64; 166], candidate: &[f64; 166]) -> bool {
    let mut mutable = [false; 166];
    for upper in 0..4 {
        for column in 0..8 {
            mutable[parameter_index(upper, column)] = true;
        }
    }
    (0..166).all(|index| mutable[index] || anchor[index].to_bits() == candidate[index].to_bits())
}
pub fn install(current: &[f64; 166], target: &Effective) -> Result<[f64; 166]> {
    let previous = extract(current)?;
    validate(target)?;
    let mut result = *current;
    for upper in 0..4 {
        for column in 0..8 {
            // Zero edits must not softplus-roundtrip unchanged gains.
            if target[upper][column].to_bits() == previous[upper][column].to_bits() {
                continue;
            }
            let value = target[upper][column];
            result[parameter_index(upper, column)] = if column >= 6 {
                value + (-(-value).exp_m1()).ln()
            } else {
                value
            };
        }
    }
    if result.iter().any(|value| !value.is_finite()) || !frozen_equal(current, &result) {
        return Err("installation violated finiteness or frozen support".into());
    }
    extract(&result)?;
    Ok(result)
}
pub fn shifted(current: &[f64; 166], direction: &Effective, tau: f64) -> Result<[f64; 166]> {
    if !tau.is_finite() || direction.iter().flatten().any(|value| !value.is_finite()) {
        return Err("nonfinite proposed effective step".into());
    }
    let mut target = extract(current)?;
    for upper in 0..4 {
        for column in 0..8 {
            if tau != 0.0 && direction[upper][column] != 0.0 {
                target[upper][column] += tau * direction[upper][column];
            }
        }
    }
    install(current, &target)
}
pub fn effective_gradient(parameters: &[f64; 166], raw_gradient: &[f64; 166]) -> Result<Effective> {
    extract(parameters)?;
    let mut result = [[0.0_f64; 8]; 4];
    for upper in 0..4 {
        for column in 0..8 {
            let index = parameter_index(upper, column);
            result[upper][column] = if column >= 6 {
                let exponential = (-parameters[index].abs()).exp();
                let slope = if parameters[index] >= 0.0 {
                    1.0 / (1.0 + exponential)
                } else {
                    exponential / (1.0 + exponential)
                };
                raw_gradient[index] / slope
            } else {
                raw_gradient[index]
            };
        }
    }
    if result.iter().flatten().any(|value| !value.is_finite()) {
        return Err("nonfinite effective gradient".into());
    }
    Ok(result)
}
pub fn infinity_norm(values: &Effective) -> f64 {
    values
        .iter()
        .flatten()
        .fold(0.0_f64, |current, value| current.max(value.abs()))
}
pub fn cap_direction(direction: &Effective) -> Result<(Effective, f64)> {
    if direction.iter().flatten().any(|value| !value.is_finite()) {
        return Err("nonfinite direction".into());
    }
    let norm = infinity_norm(direction);
    let factor = if norm > DIRECTION_CAP {
        DIRECTION_CAP / norm
    } else {
        1.0
    };
    Ok((direction.map(|row| row.map(|value| factor * value)), factor))
}
