//! Exact clock arithmetic for the existing public shadow/library API.
//! This module does not grant authority or own a durable state transition.
use super::super::PlasticityError;
use super::Error;
use super::Q;

fn boundary(message: &str) -> Error {
    PlasticityError::NativeBoundary(message.to_owned()).into()
}

fn word(bytes: &[u8], index: usize) -> u64 {
    let mut raw = [0; 8];
    raw.copy_from_slice(&bytes[index * 8..index * 8 + 8]);
    u64::from_le_bytes(raw)
}

fn put(bytes: &mut [u8], index: usize, value: u64) {
    bytes[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
}

#[cfg(test)]
thread_local! {
    static TEST_FAULT: std::cell::Cell<(usize, u8)> = const { std::cell::Cell::new((0, 0)) };
}

#[cfg(test)]
pub(super) fn with_fault<T>(after: usize, mode: u8, operation: impl FnOnce() -> T) -> T {
    struct Reset;
    impl Drop for Reset {
        fn drop(&mut self) {
            TEST_FAULT.with(|state| state.set((0, 0)));
        }
    }
    TEST_FAULT.with(|state| state.set((after, mode)));
    let _reset = Reset;
    operation()
}

fn execute(operation: u64, a: u64, b: u64, c: u64) -> Result<u64, Error> {
    let mut source = [0_u8; 128];
    for (index, value) in [1, operation, a, b, c].into_iter().enumerate() {
        put(&mut source, index, value);
    }
    #[cfg(test)]
    let fault = TEST_FAULT.with(|state| {
        let (remaining, mode) = state.get();
        if remaining == 0 {
            state.set((0, 0));
            mode
        } else {
            state.set((remaining - 1, mode));
            0
        }
    });
    #[cfg(test)]
    if fault == 1 {
        // The real ABI must reject this malformed reserved word before writing.
        source[120] = 1;
    }
    let mut output = [0xa5_u8; 64];
    let written = codex_utils_hia_native::neuron_temporal_credit(&source, &mut output, &mut [])
        .map_err(|error| boundary(&error.to_string()))?;
    #[cfg(test)]
    match fault {
        2 => output[16] ^= 1,
        3 => put(&mut output, 5, i64::MIN as u64),
        4 => output[48] = 1,
        5 => put(&mut output, 5, Q as u64 + 1),
        _ => {}
    }
    if written != 64
        || word(&output, 0) != 1
        || word(&output, 1) != operation
        || word(&output, 2) != a
        || word(&output, 3) != b
        || word(&output, 4) != c
        || word(&output, 6) != 0
        || word(&output, 7) != 0
    {
        return Err(boundary("real-time native reply framing differs"));
    }
    Ok(word(&output, 5))
}

pub(super) fn decay(elapsed: u64, tau: u64) -> Result<i64, Error> {
    let value = execute(3, elapsed, tau, 0)?;
    if value > Q as u64 {
        return Err(boundary("real-time native decay escaped Q24"));
    }
    Ok(value as i64)
}

pub(super) fn weighted(reward: i64, decay: i64) -> Result<i64, Error> {
    let value = execute(4, reward as u64, decay as u64, 0)? as i64;
    if value.unsigned_abs() > reward.unsigned_abs()
        || (value != 0 && value.signum() != reward.signum())
        || (decay == 0 && value != 0)
        || (decay == Q && value != reward)
    {
        return Err(boundary("real-time native reward escaped its input bound"));
    }
    Ok(value)
}

pub(super) fn blend(previous: i64, observed: i64, rho: i64) -> Result<i64, Error> {
    let value = execute(5, previous as u64, observed as u64, rho as u64)? as i64;
    if !(previous.min(observed)..=previous.max(observed)).contains(&value)
        || (rho == 0 && value != observed)
        || (rho == Q && value != previous)
    {
        return Err(boundary(
            "real-time native response escaped its convex bound",
        ));
    }
    Ok(value)
}

pub(super) fn due(elapsed: u64, interval: u64) -> Result<bool, Error> {
    match execute(6, elapsed, interval, 0)? {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(boundary("real-time native due flag is not canonical")),
    }
}
