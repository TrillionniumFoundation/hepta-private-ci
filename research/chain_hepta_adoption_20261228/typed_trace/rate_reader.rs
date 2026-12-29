//! Read the HRQ1 external rate table for a separately approved anchored configuration.
//! Only the original expanded HTE5 identity is authoritative. No state is installed here.

use codex_hepta_types::{Digest32, Generation};
use crate::temporal_trace_anchored::AnchoredTraceConfig;

type Checked<T> = Result<T, &'static str>;

struct Fields<'a>(&'a [u8]);

impl<'a> Fields<'a> {
    fn take(&mut self, n: usize) -> Checked<&'a [u8]> {
        let (part, rest) = self.0.split_at_checked(n).ok_or("incomplete field")?;
        self.0 = rest;
        Ok(part)
    }

    fn field<const N: usize>(&mut self) -> Checked<[u8; N]> {
        self.take(N)?.try_into().map_err(|_| "field size")
    }

    fn byte(&mut self) -> Checked<u8> {
        Ok(self.field::<1>()?[0])
    }

    fn count(&mut self) -> Checked<usize> {
        Ok(usize::from(self.byte()?) + 1)
    }

    fn rate(&mut self) -> Checked<u128> {
        Ok(u128::from_be_bytes(self.field()?))
    }

    // An entire group is padded at the left. The first bit of a 129-bit
    // symbol is passed separately, so the remaining 128 fit in one word.
    fn group(
        &mut self,
        n: usize,
        bits: usize,
        mut emit: impl FnMut(bool, u128) -> Checked<()>,
    ) -> Checked<()> {
        if n > 256 || bits > 129 {
            return Err("group size");
        }
        let count = n * bits;
        let bytes = self.take(count.div_ceil(8))?;
        let pad = bytes.len() * 8 - count;
        if pad != 0 && bytes[0] >> (8 - pad) != 0 {
            return Err("padding");
        }
        let mut at = pad;
        let mut bit = || {
            let v = (bytes[at / 8] >> (7 - at % 8)) & 1;
            at += 1;
            v
        };
        for _ in 0..n {
            let high = bits == 129 && bit() == 1;
            let mut low = 0_u128;
            for _ in 0..bits.min(128) {
                low = (low << 1) | u128::from(bit());
            }
            emit(high, low)?;
        }
        Ok(())
    }
}

// Return (high, low) of the full 256-bit square using base 2^64.
fn square(x: u128) -> (u128, u128) {
    let mask = u128::from(u64::MAX);
    let (a, b) = (x >> 64, x & mask);
    let p = b * b;
    let cross = a * b;
    let middle = (p >> 64) + 2 * (cross & mask);
    let high = a * a + 2 * (cross >> 64) + (middle >> 64);
    let low = ((middle & mask) << 64) | (p & mask);
    (high, low)
}

fn predict(previous: &[u128]) -> u128 {
    let &[.., divisor, last] = previous else {
        return previous.last().copied().unwrap_or(0);
    };
    if divisor == 0 {
        return last;
    }
    let (mut rem, low) = square(last);
    if rem >= divisor {
        return u128::MAX;
    }
    // rem < divisor. Compare rem + bit with divisor - rem to avoid a
    // 129-bit intermediate when bringing down one more dividend bit.
    let mut quotient = 0_u128;
    for shift in (0..128).rev() {
        let add = rem + ((low >> shift) & 1);
        let gap = divisor - rem;
        if add >= gap {
            rem = add - gap;
            quotient |= 1_u128 << shift;
        } else {
            rem += add;
        }
    }
    quotient
}

fn reconstruct(prediction: u128, high: bool, low: u128) -> Checked<u128> {
    let half = (u128::from(high) << 127) | (low >> 1);
    if low & 1 == 0 {
        prediction.checked_add(half)
    } else {
        prediction.checked_sub(half).and_then(|x| x.checked_sub(1))
    }
    .ok_or("rate out of range")
}

fn unpack(fields: &mut Fields<'_>, width: usize, mode: u8) -> Checked<Vec<u128>> {
    let mut rates = Vec::with_capacity(width);
    match mode {
        0 => {
            for _ in 0..width {
                rates.push(fields.rate()?);
            }
        }
        1 => rates.resize(width, fields.rate()?),
        2 => {
            while rates.len() < width {
                let end = rates.len() + fields.count()?;
                if end > width {
                    return Err("run size");
                }
                rates.resize(end, fields.rate()?);
            }
        }
        3 => {
            let k = fields.count()?;
            if k > width {
                return Err("dictionary size");
            }
            let mut words = Vec::with_capacity(k);
            for _ in 0..k {
                words.push(fields.rate()?);
            }
            let bits = (usize::BITS - (k - 1).leading_zeros()) as usize;
            fields.group(width, bits, |_, index| {
                let i = usize::try_from(index).map_err(|_| "index")?;
                rates.push(*words.get(i).ok_or("dictionary index")?);
                Ok(())
            })?;
        }
        4 | 5 => {
            while rates.len() < width {
                let n = fields.count()?;
                let bits = usize::from(fields.byte()?);
                if n > width - rates.len() || (mode == 4 && bits > 128) {
                    return Err("packed group");
                }
                fields.group(n, bits, |high, low| {
                    let x = if mode == 5 {
                        reconstruct(predict(&rates), high, low)?
                    } else {
                        low
                    };
                    rates.push(x);
                    Ok(())
                })?;
            }
        }
        _ => return Err("codec"),
    }
    Ok(rates)
}

/// Decode all six HRQ1 modes and return the original HTE5 configuration.
/// Supply the trusted digest independently of the sidecar. This does not
/// load a checkpoint, change authorization, or replace journal recovery.
pub fn read_config(
    bytes: &[u8],
    expected: Digest32,
) -> Result<AnchoredTraceConfig, &'static str> {
    let mut fields = Fields(bytes);
    if fields.take(4)? != b"HRQ1" {
        return Err("format");
    }
    let mode = fields.byte()?;
    let width = fields.count()?;
    let model = Digest32::from_array(fields.field()?);
    let norm = Digest32::from_array(fields.field()?);
    let weights = Digest32::from_array(fields.field()?);
    let generation = Generation::new(u64::from_be_bytes(fields.field()?))
        .map_err(|_| "generation")?;
    if Digest32::from_array(fields.field()?) != expected {
        return Err("descriptor identity");
    }
    let rates = unpack(&mut fields, width, mode)?;
    if !fields.0.is_empty() {
        return Err("length");
    }
    let cfg = AnchoredTraceConfig::new(model, norm, weights, generation, rates)
        .map_err(|_| "configuration")?;
    if cfg.digest().map_err(|_| "configuration")? != expected {
        return Err("expanded identity");
    }
    Ok(cfg)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::cell_test_support::{checked, definition};

    fn check(mode: u8, values: &[u128], payload: &[u8]) {
        let base = definition();
        let cfg = checked(AnchoredTraceConfig::new(
            base.native.model_digest,
            base.native.normalization_digest,
            base.runtime.weights_digest,
            base.native.generation,
            values.to_vec(),
        ));
        let pin = checked(cfg.digest());
        let mut bytes = b"HRQ1".to_vec();
        bytes.push(mode);
        bytes.push(checked(u8::try_from(values.len() - 1)));
        for id in [cfg.model_digest, cfg.normalization_digest, cfg.weights_digest] {
            bytes.extend_from_slice(id.as_array());
        }
        bytes.extend_from_slice(&cfg.generation.get().to_be_bytes());
        bytes.extend_from_slice(pin.as_array());
        assert_eq!(bytes.len(), 142);
        bytes.extend_from_slice(payload);
        let got = checked(read_config(&bytes, pin));
        assert_eq!(got, cfg);
        assert_eq!(got.rates_q102.as_slice(), values);
        assert_eq!(checked(got.digest()), pin);
    }

    #[test]
    fn wide_products_and_residuals() {
        let m = u128::MAX;
        assert_eq!(square(m), (m - 1, 1));
        assert_eq!(square(1_u128 << 64), (1, 0));
        assert_eq!(predict(&[]), 0);
        assert_eq!(predict(&[13]), 13);
        assert_eq!(predict(&[0, m]), m);
        assert_eq!(predict(&[1, m]), m);
        assert_eq!(predict(&[m, m]), m);
        assert_eq!(predict(&[m, m - 1]), m - 2);
        assert_eq!(predict(&[m - 9, (1_u128 << 127) + 5]),
                   85070591730234615865843651857942052871_u128);
        assert_eq!(predict(&[1_u128 << 82, (1_u128 << 100) + 123]),
                   332306998946228968225951765134573568_u128);
        assert_eq!(checked(reconstruct(0, true, m - 1)), m);
        assert_eq!(checked(reconstruct(m, true, m - 2)), 0);
        // Two consecutive 129-bit symbols, +MAX then -MAX, with six pad bits.
        let mut payload = vec![1, 129, 3];
        payload.extend_from_slice(&(m - 2).to_be_bytes());
        payload.extend_from_slice(&(m - 2).to_be_bytes());
        check(5, &[m, 0], &payload);
    }

    #[test]
    fn all_modes_round_trip() {
        let m = u128::MAX;
        let words: Vec<u8> = [0_u128, 1, m].into_iter()
            .flat_map(u128::to_be_bytes).collect();
        check(0, &[0, 1, m], &words);
        check(1, &[m; 256], &m.to_be_bytes());
        let mut runs = vec![127];
        runs.extend_from_slice(&0_u128.to_be_bytes());
        runs.push(127);
        runs.extend_from_slice(&m.to_be_bytes());
        let mut series = [0_u128; 256];
        series[128..].fill(m);
        check(2, &series, &runs);
        let mut dict = vec![2];
        dict.extend_from_slice(&words);
        dict.extend_from_slice(&[2, 33]);
        check(3, &[0, m, 0, m, 0, 1], &dict);
        let mut same = vec![0];
        same.extend_from_slice(&1_u128.to_be_bytes());
        check(3, &[1; 256], &same);
        check(4, &[0; 256], &[255, 0]);
        check(4, &[5, 6, 7, 8, 9], &[4, 4, 5, 103, 137]);
        let mut full = vec![0, 128];
        full.extend_from_slice(&m.to_be_bytes());
        check(4, &[m], &full);
        // Crossing a group boundary must retain the previous two rates.
        check(5, &[5, 6, 7, 8, 9], &[1, 4, 162, 2, 0]);
        check(5, &[1, 2, 3, 2, 1, 0], &[5, 2, 10, 112]);
    }
}
