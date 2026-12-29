//! Standalone scalar trace experiment. Neither format is a V1 checkpoint.
//! Binary input: one line per "kind tau dt old_scaled drive" (decimal integers).
//! Output: "new_scaled shown_q24". Kind 37 truncates; 48 rounds ties to even.

pub const H: i64 = 8 * (1_i64 << 24);
pub const MAX_TAU: u64 = 86_400_000_000;
pub const STATE_BYTES: usize = 46;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum Rule {
    TruncV2 = 37,
    NearestEven48 = 48,
}

impl TryFrom<u8> for Rule {
    type Error = &'static str;

    fn try_from(kind: u8) -> Result<Self, Self::Error> {
        match kind {
            37 => Ok(Self::TruncV2),
            48 => Ok(Self::NearestEven48),
            _ => Err("expected kind 37 or 48"),
        }
    }
}

impl Rule {
    pub fn scale(self) -> i128 {
        1_i128 << (self as u8)
    }

    fn valid_value(self, x: i128) -> bool {
        let bound = i128::from(H) * self.scale();
        (-bound..=bound).contains(&x)
    }

    // Called only for bounded numerators and positive denominators. The
    // integral base is part of the rounded value, including at a half tie.
    fn translated(self, base: i128, num: i128, den: i128) -> i128 {
        let b = base + num / den;
        let r = num % den;
        match self {
            Self::TruncV2 => {
                if b > 0 && r < 0 {
                    b - 1
                } else if b < 0 && r > 0 {
                    b + 1
                } else {
                    b
                }
            }
            Self::NearestEven48 => {
                let twice = 2 * r.abs();
                if twice > den || (twice == den && b % 2 != 0) {
                    b + r.signum()
                } else {
                    b
                }
            }
        }
    }

    /// An interval here may span the entire positive u64 range. Actual
    /// checkpoints require strictly increasing, nonzero absolute times.
    pub fn step(self, tau: u64, dt: u64, x: i128, drive: i64) -> Result<i128, &'static str> {
        if !(1..=MAX_TAU).contains(&tau) || dt == 0 {
            return Err("time constant or interval");
        }
        if !self.valid_value(x) || !(-H..=H).contains(&drive) {
            return Err("state or drive");
        }
        let d = i128::from(drive) * self.scale();
        let s = i128::from(tau) + i128::from(dt);
        // |x-d| <= 2^76 in the wider mode and tau < 2^37.
        let n = i128::from(tau) * (x - d);
        let y = self.translated(d, n, s);
        if !(x.min(d)..=x.max(d)).contains(&y) {
            return Err("outside convex interval");
        }
        Ok(y)
    }

    pub fn shown(self, x: i128) -> Result<i64, &'static str> {
        if !self.valid_value(x) {
            return Err("state");
        }
        i64::try_from(self.translated(0, x, self.scale())).map_err(|_| "projection")
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct State {
    rule: Rule,
    tau: u64,
    time: u64,
    sequence: u64,
    value: i128,
}

impl State {
    fn checked(self) -> Result<Self, &'static str> {
        if !(1..=MAX_TAU).contains(&self.tau)
            || self.sequence == 0
            || self.sequence > self.time
            || !self.rule.valid_value(self.value)
        {
            return Err("invalid scalar checkpoint");
        }
        Ok(self)
    }

    pub fn start(rule: Rule, tau: u64, time: u64, drive: i64) -> Result<Self, &'static str> {
        if !(-H..=H).contains(&drive) {
            return Err("drive");
        }
        Self {
            rule,
            tau,
            time,
            sequence: 1,
            value: i128::from(drive) * rule.scale(),
        }
        .checked()
    }

    pub fn next(self, sequence: u64, time: u64, drive: i64) -> Result<Self, &'static str> {
        if self.sequence.checked_add(1) != Some(sequence) || time <= self.time {
            return Err("expected next sequence and increasing time");
        }
        let value = self.rule.step(self.tau, time - self.time, self.value, drive)?;
        Self {
            sequence,
            time,
            value,
            ..self
        }
        .checked()
    }

    pub fn scaled(self) -> i128 {
        self.value
    }

    pub fn shown(self) -> Result<i64, &'static str> {
        self.rule.shown(self.value)
    }

    /// STRC | format 1 | rule | tau, time, sequence (u64 LE) | value (i128 LE).
    pub fn encode(self) -> [u8; STATE_BYTES] {
        let mut bytes = [0_u8; STATE_BYTES];
        bytes[..4].copy_from_slice(b"STRC");
        bytes[4] = 1;
        bytes[5] = self.rule as u8;
        bytes[6..14].copy_from_slice(&self.tau.to_le_bytes());
        bytes[14..22].copy_from_slice(&self.time.to_le_bytes());
        bytes[22..30].copy_from_slice(&self.sequence.to_le_bytes());
        bytes[30..46].copy_from_slice(&self.value.to_le_bytes());
        bytes
    }

    pub fn decode(bytes: &[u8]) -> Result<Self, &'static str> {
        if bytes.len() != STATE_BYTES || &bytes[..4] != b"STRC" || bytes[4] != 1 {
            return Err("scalar encoding");
        }
        let word = |offset: usize| {
            let mut raw = [0_u8; 8];
            raw.copy_from_slice(&bytes[offset..offset + 8]);
            u64::from_le_bytes(raw)
        };
        let mut wide = [0_u8; 16];
        wide.copy_from_slice(&bytes[30..46]);
        Self {
            rule: Rule::try_from(bytes[5])?,
            tau: word(6),
            time: word(14),
            sequence: word(22),
            value: i128::from_le_bytes(wide),
        }
        .checked()
    }
}

#[cfg(not(test))]
fn main() -> Result<(), Box<dyn std::error::Error>> {
    use std::io::{self, BufRead, Write};
    let mut output = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let line = line?;
        let mut fields = line.split_whitespace();
        let rule = Rule::try_from(fields.next().ok_or("kind")?.parse::<u8>()?)?;
        let tau = fields.next().ok_or("tau")?.parse::<u64>()?;
        let dt = fields.next().ok_or("dt")?.parse::<u64>()?;
        let old = fields.next().ok_or("old_scaled")?.parse::<i128>()?;
        let drive = fields.next().ok_or("drive")?.parse::<i64>()?;
        if fields.next().is_some() {
            return Err("expected five fields".into());
        }
        let next = rule.step(tau, dt, old, drive)?;
        writeln!(output, "{} {}", next, rule.shown(next)?)?;
    }
    output.flush()?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use Rule::{NearestEven48, TruncV2};

    #[test]
    fn maximum_clock_difference_both_signs() {
        for (rule, expected, shown) in [
            (TruncV2, -18_446_743_900_909_552_425_i128, -134_217_726_i64),
            (NearestEven48, -37_778_931_509_062_763_367_122_i128, -134_217_727_i64),
        ] {
            let bound = i128::from(H) * rule.scale();
            for sign in [-1_i64, 1] {
                let x = i128::from(sign) * bound;
                let y = rule.step(MAX_TAU, u64::MAX, x, -sign * H).unwrap();
                assert_eq!(y, i128::from(sign) * expected);
                assert_eq!(rule.shown(y).unwrap(), sign * shown);
                assert_eq!(rule.step(1, u64::MAX, x, sign * H), Ok(x));
            }
        }
    }

    #[test]
    fn translated_truncation_and_ties() {
        let f = TruncV2.scale();
        assert_eq!(TruncV2.step(1, 1, f - 1, 1), Ok(f - 1));
        assert_eq!(TruncV2.step(1, 1, 1 - f, -1), Ok(1 - f));
        assert_eq!(TruncV2.shown(1 - f), Ok(0));
        let r = NearestEven48;
        let h = r.scale() / 2;
        for sign in [-1_i128, 1] {
            assert_eq!(r.translated(3 * sign, sign, 2), 4 * sign);
            assert_eq!(r.translated(3 * sign, -sign, 2), 2 * sign);
            assert_eq!(r.step(1, 1, 5 * sign, 0), Ok(2 * sign));
            assert_eq!(r.step(1, 1, 7 * sign, 0), Ok(4 * sign));
            assert_eq!(r.shown(5 * h * sign), Ok(2 * sign as i64));
            assert_eq!(r.shown(7 * h * sign), Ok(4 * sign as i64));
        }
    }

    #[test]
    fn cold_round_trip_keeps_fraction() {
        for rule in [TruncV2, NearestEven48] {
            let prior = State::start(rule, MAX_TAU, 1, -H).unwrap();
            let live = prior.next(2, 2, H).unwrap();
            assert_ne!(live.scaled() % rule.scale(), 0);
            let bytes = live.encode();
            let restored = State::decode(&bytes).unwrap();
            assert_eq!(restored, live);
            assert_eq!(restored.encode(), bytes);
            assert_eq!(
                restored.next(3, u64::MAX, 0).unwrap(),
                live.next(3, u64::MAX, 0).unwrap()
            );
        }
    }

    #[test]
    fn steady_drive_at_one_microsecond() {
        for (rule, expected) in [
            (TruncV2, 160_127_978_363_i128),
            (NearestEven48, 327_942_105_477_170_i128),
        ] {
            let mut state = State::start(rule, MAX_TAU, 1, 0).unwrap();
            for i in 2..=6001 {
                state = state.next(i, i, 1 << 24).unwrap();
            }
            assert_eq!(state.scaled(), expected);
            assert_eq!(state.shown(), Ok(1));
        }
    }
}
