//! HWQ1 predict (mode 11). Identity is the ordered u48be table bound by HTE5.
//! Decoding is independent of any live owner, clock or authorization service.
use crate::temporal_trace_anchored::AnchoredTraceConfig;
use codex_hepta_types::Digest32;

const M: i128 = 1_i128 << 48;
type Checked<T> = Result<T, &'static str>;

fn even(n: i128, den: i128) -> i128 {
    let q = n.div_euclid(den);
    let r = n.rem_euclid(den);
    q + i128::from(r * 2 > den || (r * 2 == den && q % 2 != 0))
}

// Group words are written most significant first, zero padded on the left.
// A zero-bit group represents count zeros. All predict residuals fit in 64 bits.
fn groups(mut src: &[u8], count: usize) -> Checked<Vec<i128>> {
    let mut values = Vec::with_capacity(count);
    while values.len() < count {
        let (head, rest) = src.split_at_checked(2).ok_or("group header")?;
        let n = usize::from(head[0]) + 1;
        let bits = usize::from(head[1]);
        if n > count - values.len() || bits > 64 {
            return Err("residual shape");
        }
        let (data, tail) = rest.split_at_checked((bits * n).div_ceil(8)).ok_or("group")?;
        let mut at = data.len() * 8 - bits * n;
        if at > 0 && data[0] >> (8 - at) != 0 {
            return Err("padding");
        }
        for _ in 0..n {
            let mut z = 0_i128;
            for _ in 0..bits {
                z = (z << 1) | i128::from((data[at / 8] >> (7 - at % 8)) & 1);
                at += 1;
            }
            values.push(if z % 2 == 0 { z / 2 } else { -(z / 2) - 1 });
        }
        src = tail;
    }
    if !src.is_empty() {
        return Err("trailing group bytes");
    }
    Ok(values)
}

fn positive(x: i128) -> Checked<i128> {
    if (1..M).contains(&x) { Ok(x) } else { Err("Q48 weight") }
}

/// Recover a predict-mode table of odd width 7..=255. The expected identity
/// must come from a separately verified configuration, never from the frame.
pub fn read_weights(frame: &[u8], expected: Digest32) -> Checked<Vec<i128>> {
    let (head, tail) = frame.split_at_checked(12).ok_or("frame")?;
    let n = usize::from(head[5]) + 1;
    if &head[..5] != b"HWQ1\x0b" || n < 7 || n % 2 == 0 {
        return Err("HWQ1 predict header");
    }
    let m = n / 2;
    let u = positive(head[6..12].iter().fold(0_i128, |v, &b| (v << 8) | i128::from(b)))?;
    let residuals = groups(tail, n - 1)?;
    let x = even(u * u, M);
    let mut power = M;
    let mut coeff = [M, 0, 0, 0, 0];
    // In-place descending update uses only the old polynomial coefficients.
    for order in 1..=4 {
        power = even(power * x, M);
        for k in (1..=order).rev() {
            let term = even(power * coeff[k - 1], M);
            coeff[k] -= term;
        }
    }
    let mut q = vec![0_i128; n];
    let mut diff = Vec::<i128>::with_capacity(m);
    let mut remaining = M;
    let mut previous = 0;
    power = M;
    for i in 0..m {
        let p = even(power * x, M);
        let ratio = even(u * (M + power), M + p);
        let r = positive(even(previous * ratio, M) + residuals[i])?;
        let mut sum = 0;
        for j in 1..=i.min(4) {
            sum += diff[i - j] * coeff[j];
        }
        let d = residuals[m + i] - even(sum, M);
        let l = positive(r + d)?;
        diff.push(d);
        q[m - i - 1] = l;
        q[m + i + 1] = r;
        remaining -= l + r;
        previous = r;
        power = p;
    }
    q[m] = positive(remaining)?;
    let mut ordered = Vec::with_capacity(6 * n);
    for value in &q {
        ordered.extend_from_slice(&value.to_be_bytes()[10..]);
    }
    if q.iter().sum::<i128>() != M || Digest32::of_bytes(&ordered) != expected {
        return Err("ordered table");
    }
    Ok(q)
}

/// The positive rates are an increasing prefix. Any unused coordinates have
/// zero rate and no readout weight. This profile never changes the HTE5 pin.
pub fn read_bundle(
    hrq: &[u8],
    frame: &[u8],
    expected: Digest32,
) -> Checked<(AnchoredTraceConfig, Vec<i128>)> {
    let cfg = crate::rate_reader::read_config(hrq, expected)?;
    let weights = read_weights(frame, cfg.weights_digest)?;
    let (active, unused) = cfg.rates_q102.split_at_checked(weights.len()).ok_or("active width")?;
    if active.contains(&0) || active.windows(2).any(|r| r[0] >= r[1]) || unused.iter().any(|&r| r != 0) {
        return Err("rate order");
    }
    Ok((cfg, weights))
}
