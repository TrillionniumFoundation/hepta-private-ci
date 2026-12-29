//! Standalone numerical candidate. Preserves the legacy Q24 public range.
//! No wire format or production dispatch is registered by this module.

pub const LIMIT: i64 = 8 << 24;
pub const MAX_TAU: u64 = 86_400_000_000;
pub const SCALE: i128 = 1 << 37;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct FineTrace {
    tau: u64,
    time: u64,
    values: Vec<i128>,
}

#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub enum InputError {
    Tau,
    Width,
    Clock,
    Drive,
    State,
}

fn validate(x: &[i64]) -> Result<(), InputError> {
    if !(1..=256).contains(&x.len()) {
        return Err(InputError::Width);
    }
    if x.iter().any(|v| !(-LIMIT..=LIMIT).contains(v)) {
        return Err(InputError::Drive);
    }
    Ok(())
}

/// Equivalent to truncating (tau * old + elapsed * target) / (tau + elapsed)
/// once, toward zero. Forming elapsed * target directly can overflow i128.
fn interpolate(old: i128, drive: i64, tau: u64, elapsed: u64) -> i128 {
    let target = i128::from(drive) * SCALE;
    let sum = i128::from(tau) + i128::from(elapsed);
    let offset = i128::from(tau) * (old - target);
    let base = target + offset / sum;
    let remainder = offset % sum;
    if base > 0 && remainder < 0 {
        base - 1
    } else if base < 0 && remainder > 0 {
        base + 1
    } else {
        base
    }
}

impl FineTrace {
    pub fn first(tau: u64, time: u64, drive: &[i64]) -> Result<Self, InputError> {
        validate(drive)?;
        Self::resume(
            tau,
            time,
            drive.iter().map(|&v| i128::from(v) * SCALE).collect(),
        )
    }

    /// Rehydrate a local numerical snapshot. The caller owns lineage and authorization.
    pub fn resume(tau: u64, time: u64, values: Vec<i128>) -> Result<Self, InputError> {
        if !(1..=MAX_TAU).contains(&tau) {
            return Err(InputError::Tau);
        }
        if !(1..=256).contains(&values.len()) {
            return Err(InputError::Width);
        }
        let bound = i128::from(LIMIT) * SCALE;
        if values.iter().any(|x| !(-bound..=bound).contains(x)) {
            return Err(InputError::State);
        }
        Ok(Self { tau, time, values })
    }

    pub fn advance(&mut self, time: u64, drive: &[i64]) -> Result<(), InputError> {
        validate(drive)?;
        if self.values.len() != drive.len() {
            return Err(InputError::Width);
        }
        let elapsed = time
            .checked_sub(self.time)
            .filter(|dt| *dt > 0)
            .ok_or(InputError::Clock)?;
        for (old, &d) in self.values.iter_mut().zip(drive) {
            *old = interpolate(*old, d, self.tau, elapsed);
        }
        self.time = time;
        Ok(())
    }

    pub fn snapshot(&self) -> (u64, u64, &[i128]) {
        (self.tau, self.time, &self.values)
    }

    pub fn projected(&self) -> Vec<i64> {
        self.values.iter().map(|v| (v / SCALE) as i64).collect()
    }
}
