//! Typed byte seam for the frozen HIA riccati40 outward entry.
//! The scalar ELF has finite native qualification; this Rust seam is source-only.
//! This module does not load a library or authenticate a provider invocation.
//! Keep every returned or failed callback prefix before propagating its error.

const Q: u64 = 1_u64 << 32;
const S: u64 = 1_u64 << 48;
pub(crate) const OUTWARD_BYTES: usize = 104;
const INPUT_BYTES: usize = 32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct NumericRequest {
    pub u: u64,
    pub z_lower: u64,
    pub z_upper: u64,
    pub mass: u32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WireError {
    InputDomain,
    Arithmetic,
    InputChanged,
    Status(u64),
    ResultDomain,
    ExpTrace,
}

impl NumericRequest {
    /// This is called only after the existing law/clock/cost/partition checks.
    pub fn from_sums(
        u: u128,
        lower_sum: i128,
        upper_sum: i128,
        mass: u32,
    ) -> Result<Self, WireError> {
        let z_lower = lower_sum.checked_neg().ok_or(WireError::Arithmetic)?;
        let z_upper = upper_sum.checked_neg().ok_or(WireError::Arithmetic)?;
        let request = Self {
            u: u64::try_from(u).map_err(|_| WireError::InputDomain)?,
            z_lower: u64::try_from(z_lower).map_err(|_| WireError::InputDomain)?,
            z_upper: u64::try_from(z_upper).map_err(|_| WireError::InputDomain)?,
            mass,
        };
        request.validate()?;
        Ok(request)
    }

    /// The counted evaluator forms this outward mean for EVERY original mass.
    /// Original counts, law identity and mean-rounding work stay in its receipt.
    /// This constructor does not redo, remove or hide that earlier rounding.
    pub fn from_counted_mean(
        u: u128,
        lower_mean_q32: i64,
        upper_mean_q32: i64,
    ) -> Result<Self, WireError> {
        Self::from_sums(
            u,
            i128::from(lower_mean_q32),
            i128::from(upper_mean_q32),
            /*mass*/ 1,
        )
    }

    fn validate(self) -> Result<(), WireError> {
        if self.u > 54 * Q || !(1..=64).contains(&self.mass) {
            return Err(WireError::InputDomain);
        }
        let max_z = (4 * Q)
            .checked_mul(u64::from(self.mass))
            .ok_or(WireError::Arithmetic)?;
        if self.z_upper > self.z_lower || self.z_lower > max_z {
            return Err(WireError::InputDomain);
        }
        Ok(())
    }

    pub fn encode(self) -> Result<[u8; OUTWARD_BYTES], WireError> {
        self.validate()?;
        let mut frame = [0_u8; OUTWARD_BYTES];
        for word in frame.chunks_exact_mut(8) {
            word.copy_from_slice(&0xa55a_a55a_a55a_a55a_u64.to_le_bytes());
        }
        for (index, value) in [self.u, self.z_lower, self.z_upper, u64::from(self.mass)]
            .into_iter()
            .enumerate()
        {
            frame[index * 8..(index + 1) * 8].copy_from_slice(&value.to_le_bytes());
        }
        Ok(frame)
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct NumericOutput {
    pub lower_q32: i64,
    pub upper_q32: i64,
    pub exp_lower_q48: u64,
    pub exp_upper_q48: u64,
    pub terms: u16,
    pub final_lower_term_q48: u64,
    pub final_upper_term_q48: u64,
    pub tail_q48: u64,
    pub width_q48: u64,
}

/// Owned mutable bytes are installed in the port attempt before callback entry.
/// If the callback unwinds, this frame remains with every byte written so far.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RetainedFrame {
    pub request: NumericRequest,
    pub before: [u8; OUTWARD_BYTES],
    pub after: [u8; OUTWARD_BYTES],
}

impl RetainedFrame {
    pub(crate) fn new(request: NumericRequest) -> Result<Self, WireError> {
        let before = request.encode()?;
        Ok(Self {
            request,
            before,
            after: before,
        })
    }
}

/// Full returned bytes/status remain available even when validation rejects them.
/// These bytes do not themselves authenticate a loaded ELF or a real invocation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RetainedAttempt {
    pub request: NumericRequest,
    pub before: [u8; OUTWARD_BYTES],
    pub after: [u8; OUTWARD_BYTES],
    pub status: u64,
}

impl RetainedAttempt {
    pub fn validate_return(&self) -> Result<NumericOutput, WireError> {
        if self.before != self.request.encode()? {
            return Err(WireError::InputDomain);
        }
        if self.after[..INPUT_BYTES] != self.before[..INPUT_BYTES] {
            return Err(WireError::InputChanged);
        }
        if self.status != 0 {
            return Err(WireError::Status(self.status));
        }
        let mut words = [0_u64; 9];
        for (index, slot) in words.iter_mut().enumerate() {
            let begin = INPUT_BYTES + index * 8;
            let mut bytes = [0_u8; 8];
            bytes.copy_from_slice(&self.after[begin..begin + 8]);
            *slot = u64::from_le_bytes(bytes);
        }
        let lower = i64::from_le_bytes(words[0].to_le_bytes());
        let upper = i64::from_le_bytes(words[1].to_le_bytes());
        if lower < -i64::try_from(4 * Q).map_err(|_| WireError::Arithmetic)?
            || upper > 0
            || lower > upper
        {
            return Err(WireError::ResultDomain);
        }
        let (elo, ehi, terms, lo40, hi40, tail, width) = (
            words[2], words[3], words[4], words[5], words[6], words[7], words[8],
        );
        if elo < S
            || ehi < elo
            || ehi >= 5 * S / 2
            || ehi.checked_sub(elo) != Some(width)
            || width > 54
        {
            return Err(WireError::ExpTrace);
        }
        if self.request.u == 0 {
            if (elo, ehi, terms, lo40, hi40, tail, width) != (S, S, 0, S, S, 0, 0) {
                return Err(WireError::ExpTrace);
            }
        } else if terms != 40 || lo40 != 0 || hi40 != 1 || tail != 1 {
            // These equalities follow from the frozen full-domain 17-step bound.
            return Err(WireError::ExpTrace);
        }
        Ok(NumericOutput {
            lower_q32: lower,
            upper_q32: upper,
            exp_lower_q48: elo,
            exp_upper_q48: ehi,
            terms: u16::try_from(terms).map_err(|_| WireError::ExpTrace)?,
            final_lower_term_q48: lo40,
            final_upper_term_q48: hi40,
            tail_q48: tail,
            width_q48: width,
        })
    }
}

/// No synthetic success status or arithmetic fallback after transport failure.
/// Retain this whole outcome before mapping it to the existing caller's error.
#[derive(Debug)]
pub enum ObservedCall<E> {
    Returned {
        attempt: RetainedAttempt,
        validation: Result<NumericOutput, WireError>,
    },
    NotReturned {
        request: NumericRequest,
        before: [u8; OUTWARD_BYTES],
        after: [u8; OUTWARD_BYTES],
        error: E,
    },
}

/// Exactly one provider callback, after typed input validation.
/// A callback does not itself prove a native invocation. The real provider must
/// separately bind ELF/source identity and its native attempt/return journal.
/// Test callbacks are synthetic; they are never counted as native calls.
pub(crate) fn invoke_once<E>(
    frame: &mut RetainedFrame,
    call: impl FnOnce(&mut [u8; OUTWARD_BYTES]) -> Result<u64, E>,
) -> ObservedCall<E> {
    match call(&mut frame.after) {
        Ok(status) => {
            let attempt = RetainedAttempt {
                request: frame.request,
                before: frame.before,
                after: frame.after,
                status,
            };
            let validation = attempt.validate_return();
            ObservedCall::Returned {
                attempt,
                validation,
            }
        }
        Err(error) => ObservedCall::NotReturned {
            request: frame.request,
            before: frame.before,
            after: frame.after,
            error,
        },
    }
}
