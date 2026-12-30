//! Integer Q56 realization of the input-conditioned two-state renewal flow.
//! This is a versioned numerical profile, not the Torch or x/v/b phase ABI.

pub(super) const SCALE: i128 = 1_i128 << 56;
const POISSON_TERMS: u32 = 24;

fn mul(left: i128, right: i128) -> i128 {
    left * right / SCALE
}

// All callers supply 0 <= value <= 36*SCALE. Reduce to [0, 1/8],
// evaluate the degree-14 alternating series, then undo the reduction by
// squaring. Every division is toward zero; no platform libm is involved.
// Intermediate products are below 2^120, strictly within i128.
fn exp_negative(mut value: i128) -> i128 {
    let mut squarings = 0;
    while value > SCALE / 8 {
        value /= 2;
        squarings += 1;
    }
    let mut result = SCALE;
    let mut term = SCALE;
    for degree in 1..=14 {
        term = term * value / (SCALE * degree);
        if degree % 2 == 1 {
            result -= term;
        } else {
            result += term;
        }
    }
    for _ in 0..squarings {
        result = mul(result, result);
    }
    result
}

/// Call/Put/Hit, in that order. Input is a Q24 preactivation in [-8,8].
pub(super) fn channels(drive_q24: i64) -> [i128; 3] {
    let x = 33 * SCALE / 40 - (i128::from(drive_q24) << 32);
    if x < 0 {
        return [0, SCALE, SCALE - 3 * exp_negative(-2 * x) / 8];
    }
    let a = 469 * SCALE / 2474;
    let u = 2944 * SCALE / 11133;
    let w = 640 * SCALE / 3711;
    let z = exp_negative(x);
    let zz = mul(z, z);
    let gap = SCALE - z;
    let call = mul(
        mul(gap, gap),
        mul(a, 2 * SCALE + z) + mul(u, 3 * SCALE + 2 * z + zz),
    ) + mul(w, mul(x, mul(zz, zz)) - gap);
    let put = mul(SCALE + 3 * x, exp_negative(3 * x));
    let hit = mul(5 * SCALE / 8 + x / 2, exp_negative(2 * x));
    // The real channels lie in [0,1]. This explicitly specified endpoint
    // projection handles the integer evaluation of their analytic formulas.
    [call, put, hit].map(|value| value.clamp(0, SCALE))
}

/// Advance [boundary, ready] by a fixed Q24 model duration in (0,1].
/// Uniformization at rate 3/2 avoids division by lambda - mu, including
/// exactly equal rates. The remaining Poisson mass is assigned to P^24.
pub(super) fn flow(state: [u64; 2], rates: [i128; 3], duration_q24: u32) -> [u64; 2] {
    let [call, put, hit] = rates;
    let z = (i128::from(duration_q24) << 32) * 3 / 2;
    let mut weight = exp_negative(z);
    let mut remaining = SCALE;
    let [mut boundary, mut ready] = state.map(i128::from);
    let mut boundary_sum = 0;
    let mut ready_sum = 0;
    for degree in 0..POISSON_TERMS {
        let used = weight.min(remaining);
        boundary_sum += used * boundary;
        ready_sum += used * ready;
        remaining -= used;
        // Both updates read the same old ready. P maps the whole legal box
        // into itself, even for independently selected endpoint rates.
        let next_boundary = (16 * SCALE * boundary
            + (3 * call + 9 * put) * SCALE
            + 4 * hit * ready)
            / (32 * SCALE);
        ready = (2 * (SCALE - hit) * ready + SCALE * SCALE) / (3 * SCALE);
        boundary = next_boundary;
        weight = weight * z / (SCALE * i128::from(degree + 1));
    }
    // Exact total integer mass is SCALE. Accumulate before dividing, so
    // intermediate output rounding cannot remove one unit per summand.
    boundary_sum += remaining * boundary;
    ready_sum += remaining * ready;
    [(boundary_sum / SCALE) as u64, (ready_sum / SCALE) as u64]
}
