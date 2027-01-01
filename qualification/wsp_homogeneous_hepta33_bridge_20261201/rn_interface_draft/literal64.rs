//! DRAFT integer-only finite binary64 RN-even operations.
//! No native floating arithmetic, installed-kernel or external-source authority.
//! This module is not part of the two already-reviewed public controls.
use crate::wide_dyadic::Dyadic;
use crate::wide_dyadic::Limits as ExactLimits;
use crate::wide_dyadic::Refusal as ExactRefusal;
use crate::wide_dyadic::Work as ExactWork;

pub const SIGN: u64 = 1 << 63;
pub const ABS: u64 = SIGN - 1;
const EXP: u64 = 0x7ff0_0000_0000_0000;
const FRAC: u64 = (1 << 52) - 1;
pub const ONE: u64 = 0x3ff0_0000_0000_0000;
pub const HALF: u64 = 0x3fe0_0000_0000_0000;

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Error {
    NonFinite,
    ZeroDenominator,
    RoundedOverflow,
    OperationBudget,
    BitBudget,
    CounterOverflow,
    InternalInvariant,
    Exact(ExactRefusal),
}
impl From<ExactRefusal> for Error {
    fn from(x: ExactRefusal) -> Self {
        Self::Exact(x)
    }
}

#[derive(Clone, Debug)]
pub struct LastOperation {
    pub index: u64,
    pub operator: &'static str,
    pub left: u64,
    pub right: Option<u64>,
    pub stage: &'static str,
    pub returned_word: Option<u64>,
    pub error: Option<Error>,
}
#[derive(Clone, Debug)]
pub struct Work {
    operation_limit: u64,
    bit_limit: u64,
    pub attempted: u64,
    pub returned: u64,
    pub bit_visits_attempted: u64,
    pub bit_visits_admitted: u64,
    pub integer_ratio_steps: u64,
    pub exact: ExactWork,
    pub last: Option<LastOperation>,
}
impl Work {
    pub fn new(operation_limit: u64, bit_limit: u64) -> Result<Self, Error> {
        if operation_limit == 0 || operation_limit > 1_000_000 || bit_limit > 64_000_000 {
            return Err(Error::OperationBudget);
        }
        Ok(Self {
            operation_limit,
            bit_limit,
            attempted: 0,
            returned: 0,
            bit_visits_attempted: 0,
            bit_visits_admitted: 0,
            integer_ratio_steps: 0,
            exact: ExactWork::new(ExactLimits {
                magnitude_bits: 4096,
                absolute_exponent: 4096,
                operation_attempts: 4_000_000,
                limb_iterations: 64_000_000,
            })?,
            last: None,
        })
    }
    fn begin(
        &mut self,
        operator: &'static str,
        left: u64,
        right: Option<u64>,
    ) -> Result<(), Error> {
        self.attempted = self
            .attempted
            .checked_add(1)
            .ok_or(Error::CounterOverflow)?;
        self.last = Some(LastOperation {
            index: self.attempted,
            operator,
            left,
            right,
            stage: "ADMISSION",
            returned_word: None,
            error: None,
        });
        if self.attempted > self.operation_limit {
            return Err(Error::OperationBudget);
        }
        Ok(())
    }
    fn phase(&mut self, stage: &'static str) {
        if let Some(last) = &mut self.last {
            last.stage = stage;
        }
    }
    fn finish(&mut self, result: Result<u64, Error>) -> Result<u64, Error> {
        match result {
            Ok(word) => {
                if let Err(error) = finite(word) {
                    if let Some(last) = &mut self.last {
                        last.error = Some(error.clone());
                    }
                    return Err(error);
                }
                let completed = match self.returned.checked_add(1) {
                    Some(value) => value,
                    None => {
                        if let Some(last) = &mut self.last {
                            last.error = Some(Error::CounterOverflow);
                        }
                        return Err(Error::CounterOverflow);
                    }
                };
                self.returned = completed;
                if let Some(last) = &mut self.last {
                    last.stage = "RETURNED";
                    last.returned_word = Some(word);
                }
                Ok(word)
            }
            Err(error) => {
                if let Some(last) = &mut self.last {
                    last.error = Some(error.clone());
                }
                Err(error)
            }
        }
    }
    fn bit(&mut self, limbs: &[u32], position: usize) -> Result<bool, Error> {
        self.bit_visits_attempted = self
            .bit_visits_attempted
            .checked_add(1)
            .ok_or(Error::CounterOverflow)?;
        if self.bit_visits_attempted > self.bit_limit {
            return Err(Error::BitBudget);
        }
        self.bit_visits_admitted = self
            .bit_visits_admitted
            .checked_add(1)
            .ok_or(Error::CounterOverflow)?;
        Ok(limbs
            .get(position / 32)
            .is_some_and(|x| ((x >> (position % 32)) & 1) != 0))
    }
    fn ratio_step(&mut self) -> Result<(), Error> {
        self.integer_ratio_steps = self
            .integer_ratio_steps
            .checked_add(1)
            .ok_or(Error::CounterOverflow)?;
        Ok(())
    }
}
pub fn finite(word: u64) -> Result<(), Error> {
    if word & EXP == EXP {
        Err(Error::NonFinite)
    } else {
        Ok(())
    }
}
pub fn numeric_key(word: u64) -> Result<u64, Error> {
    finite(word)?;
    Ok(if word & ABS == 0 {
        SIGN
    } else if word & SIGN != 0 {
        !word
    } else {
        word | SIGN
    })
}
pub fn nonnegative(word: u64) -> Result<(), Error> {
    if numeric_key(word)? < SIGN {
        Err(Error::InternalInvariant)
    } else {
        Ok(())
    }
}
fn mantissa_exponent(word: u64) -> Result<(u128, i32), Error> {
    finite(word)?;
    let e = ((word >> 52) & 2047) as i32;
    let n = (word & FRAC) as u128;
    Ok(if e == 0 {
        (n, -1074)
    } else {
        (n | (1u128 << 52), e - 1075)
    })
}
fn bits_u128(n: u128) -> i32 {
    (128 - n.leading_zeros()) as i32
}
fn shifted(n: u128, count: i32) -> Result<u128, Error> {
    if count < 0 || count >= 128 || bits_u128(n) + count > 127 {
        return Err(Error::InternalInvariant);
    }
    n.checked_shl(count as u32).ok_or(Error::InternalInvariant)
}
fn encode_rounded(negative: bool, mut q: u64, mut quantum: i32) -> Result<u64, Error> {
    let sign = if negative { SIGN } else { 0 };
    if q == 0 {
        return Ok(sign);
    }
    if quantum == -1074 && q < (1u64 << 52) {
        return Ok(sign | q);
    }
    if q == (1u64 << 53) {
        q >>= 1;
        quantum = quantum.checked_add(1).ok_or(Error::InternalInvariant)?;
    }
    if !((1u64 << 52)..(1u64 << 53)).contains(&q) {
        return Err(Error::InternalInvariant);
    }
    let exponent = quantum.checked_add(52).ok_or(Error::InternalInvariant)?;
    if exponent > 1023 {
        return Err(Error::RoundedOverflow);
    }
    if exponent < -1022 {
        return Err(Error::InternalInvariant);
    }
    Ok(sign | (((exponent + 1023) as u64) << 52) | (q - (1u64 << 52)))
}
fn round_exact(value: &Dyadic, negative_zero: bool, work: &mut Work) -> Result<u64, Error> {
    let (negative, exponent, limbs) = value.components();
    if value.is_zero() {
        return Ok(if negative_zero { SIGN } else { 0 });
    }
    let last = *limbs.last().ok_or(Error::InternalInvariant)?;
    if last == 0 {
        return Err(Error::InternalInvariant);
    }
    let length = (limbs.len() - 1)
        .checked_mul(32)
        .ok_or(Error::InternalInvariant)?
        + (32 - last.leading_zeros()) as usize;
    let leading = exponent
        .checked_add(i32::try_from(length).map_err(|_| Error::InternalInvariant)? - 1)
        .ok_or(Error::InternalInvariant)?;
    if leading > 1023 {
        return Err(Error::RoundedOverflow);
    }
    if leading < -1075 {
        return Ok(if negative { SIGN } else { 0 });
    }
    let quantum = (leading - 52).max(-1074);
    let shift = quantum
        .checked_sub(exponent)
        .ok_or(Error::InternalInvariant)?;
    let mut q = 0u64;
    if shift >= 0 {
        let start = shift as usize;
        let width = length.saturating_sub(start);
        if width > 53 {
            return Err(Error::InternalInvariant);
        }
        for k in 0..width {
            if work.bit(limbs, start + k)? {
                q |= 1u64 << k;
            }
        }
        if start > 0 {
            let guard = work.bit(limbs, start - 1)?;
            let mut sticky = false;
            for k in 0..start.saturating_sub(1) {
                if work.bit(limbs, k)? {
                    sticky = true;
                }
            }
            if guard && (sticky || q & 1 != 0) {
                q = q.checked_add(1).ok_or(Error::InternalInvariant)?;
            }
        }
    } else {
        let left = usize::try_from(-shift).map_err(|_| Error::InternalInvariant)?;
        if length.checked_add(left).ok_or(Error::InternalInvariant)? > 53 {
            return Err(Error::InternalInvariant);
        }
        for k in 0..length {
            if work.bit(limbs, k)? {
                q |= 1u64 << (k + left);
            }
        }
    }
    encode_rounded(negative, q, quantum)
}
pub fn add(left: u64, right: u64, work: &mut Work) -> Result<u64, Error> {
    if let Err(e) = work.begin("ADD", left, Some(right)) {
        return work.finish(Err(e));
    }
    let result = (|| {
        finite(left)?;
        finite(right)?;
        work.phase("EXACT_ADD");
        let a = Dyadic::from_f64_word(left, &mut work.exact)?;
        let b = Dyadic::from_f64_word(right, &mut work.exact)?;
        let exact = a.add(&b, &mut work.exact)?;
        work.phase("ROUND");
        round_exact(&exact, left == SIGN && right == SIGN, work)
    })();
    work.finish(result)
}
pub fn subtract(left: u64, right: u64, work: &mut Work) -> Result<u64, Error> {
    if let Err(e) = work.begin("SUBTRACT", left, Some(right)) {
        return work.finish(Err(e));
    }
    let result = (|| {
        finite(left)?;
        finite(right)?;
        work.phase("EXACT_SUBTRACT");
        let a = Dyadic::from_f64_word(left, &mut work.exact)?;
        let b = Dyadic::from_f64_word(right, &mut work.exact)?;
        let exact = a.subtract(&b, &mut work.exact)?;
        work.phase("ROUND");
        round_exact(&exact, left == SIGN && right == 0, work)
    })();
    work.finish(result)
}
pub fn multiply(left: u64, right: u64, work: &mut Work) -> Result<u64, Error> {
    if let Err(e) = work.begin("MULTIPLY", left, Some(right)) {
        return work.finish(Err(e));
    }
    let result = (|| {
        finite(left)?;
        finite(right)?;
        work.phase("EXACT_PRODUCT");
        let a = Dyadic::from_f64_word(left, &mut work.exact)?;
        let b = Dyadic::from_f64_word(right, &mut work.exact)?;
        let exact = a.multiply(&b, &mut work.exact)?;
        work.phase("ROUND");
        round_exact(&exact, (left ^ right) & SIGN != 0, work)
    })();
    work.finish(result)
}
pub fn divide(left: u64, right: u64, work: &mut Work) -> Result<u64, Error> {
    if let Err(e) = work.begin("DIVIDE", left, Some(right)) {
        return work.finish(Err(e));
    }
    let result = (|| {
        work.phase("EXACT_RATIO");
        let (n, en) = mantissa_exponent(left)?;
        let (d, ed) = mantissa_exponent(right)?;
        if d == 0 {
            return Err(Error::ZeroDenominator);
        }
        let negative = (left ^ right) & SIGN != 0;
        if n == 0 {
            return Ok(if negative { SIGN } else { 0 });
        }
        let e = en.checked_sub(ed).ok_or(Error::InternalInvariant)?;
        let mut t = bits_u128(n) - bits_u128(d);
        work.ratio_step()?;
        let below = if t >= 0 {
            n < shifted(d, t)?
        } else {
            shifted(n, -t)? < d
        };
        if below {
            t -= 1;
        }
        let leading = e.checked_add(t).ok_or(Error::InternalInvariant)?;
        if leading > 1023 {
            return Err(Error::RoundedOverflow);
        }
        if leading < -1075 {
            return Ok(if negative { SIGN } else { 0 });
        }
        let quantum = (leading - 52).max(-1074);
        let shift = e.checked_sub(quantum).ok_or(Error::InternalInvariant)?;
        work.ratio_step()?;
        let (a, b) = if shift >= 0 {
            (shifted(n, shift)?, d)
        } else {
            (n, shifted(d, -shift)?)
        };
        // For finite F64 operands surviving the early exponent gates both
        // scaled integers need at most 106 bits; this check refuses any mismatch.
        if bits_u128(a) > 106 || bits_u128(b) > 106 {
            return Err(Error::InternalInvariant);
        }
        work.ratio_step()?;
        let mut q = a / b;
        let rem = a % b;
        let twice = rem.checked_mul(2).ok_or(Error::InternalInvariant)?;
        if twice > b || (twice == b && q & 1 != 0) {
            q = q.checked_add(1).ok_or(Error::InternalInvariant)?;
        }
        encode_rounded(
            negative,
            u64::try_from(q).map_err(|_| Error::InternalInvariant)?,
            quantum,
        )
    })();
    work.finish(result)
}
pub fn native_machine_equivalence_certified() -> bool {
    false
}
pub fn original_numpy_dispatch_qualified() -> bool {
    false
}
