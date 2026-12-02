//! Literal, separately observed FP operations. Does not alter the FP environment.
use crate::Error;
use crate::Result;
use crate::Work;
use crate::dyadic::Dyadic;
use std::cmp::Ordering;
use std::hint::black_box;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Format {
    F32,
    F64,
}
impl Format {
    pub fn unit_roundoff(self) -> Result<Dyadic> {
        Dyadic::pow2(match self {
            Self::F32 => -24,
            Self::F64 => -53,
        })
    }
    pub fn eta(self) -> Result<Dyadic> {
        Dyadic::pow2(match self {
            Self::F32 => -150,
            Self::F64 => -1075,
        })
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Word {
    format: Format,
    bits: u64,
}
impl Word {
    pub fn new(format: Format, bits: u64) -> Result<Self> {
        let value = Self { format, bits };
        value.exact()?;
        Ok(value)
    }
    pub fn bits(self) -> u64 {
        self.bits
    }
    pub fn format(self) -> Format {
        self.format
    }
    pub fn zero(format: Format) -> Self {
        Self { format, bits: 0 }
    }
    pub fn exact(self) -> Result<Dyadic> {
        match self.format {
            Format::F32 => {
                if self.bits >> 32 != 0 {
                    return Err(Error::Invalid("f32 high bits"));
                }
                let sign = self.bits >> 31 != 0;
                let e = ((self.bits >> 23) & 255) as i32;
                let frac = self.bits & 0x7fffff;
                if e == 255 {
                    return Err(Error::NonFinite);
                }
                Dyadic::from_parts(
                    sign,
                    if e == 0 { frac } else { frac | (1 << 23) },
                    if e == 0 { -149 } else { e - 127 - 23 },
                )
            }
            Format::F64 => {
                let sign = self.bits >> 63 != 0;
                let e = ((self.bits >> 52) & 2047) as i32;
                let frac = self.bits & 0x000f_ffff_ffff_ffff;
                if e == 2047 {
                    return Err(Error::NonFinite);
                }
                Dyadic::from_parts(
                    sign,
                    if e == 0 { frac } else { frac | (1 << 52) },
                    if e == 0 { -1074 } else { e - 1023 - 52 },
                )
            }
        }
    }
}
pub fn observe_mxcsr() -> Result<u32> {
    #[cfg(all(target_arch = "x86_64", target_os = "linux"))]
    {
        let mut value = 0u32;
        unsafe {
            std::arch::asm!("stmxcsr [{p}]", p=in(reg) &mut value, options(nostack,preserves_flags));
        }
        Ok(value)
    }
    #[cfg(not(all(target_arch = "x86_64", target_os = "linux")))]
    {
        Err(Error::Environment)
    }
}
pub fn check_mxcsr(value: u32) -> Result<()> {
    if value & 0xe040 != 0 || value & 0x1f80 != 0x1f80 {
        return Err(Error::Environment);
    }
    Ok(())
}
pub fn admitted_mxcsr() -> Result<u32> {
    let value = observe_mxcsr()?;
    check_mxcsr(value)?;
    Ok(value)
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Op {
    Multiply,
    Add,
    Subtract,
    Relu,
}
#[derive(Clone, Debug)]
pub struct Observation {
    pub op: Op,
    pub a_bits: u64,
    pub b_bits: Option<u64>,
    pub returned_bits: u64,
    pub format: Format,
    pub finite: bool,
    pub exact_local_error: Option<Dyadic>,
    pub allowed_local_error: Option<Dyadic>,
}
#[inline(never)]
fn multiply32(a: u32, b: u32) -> u32 {
    black_box(black_box(f32::from_bits(a)) * black_box(f32::from_bits(b))).to_bits()
}
#[inline(never)]
fn add32(a: u32, b: u32) -> u32 {
    black_box(black_box(f32::from_bits(a)) + black_box(f32::from_bits(b))).to_bits()
}
#[inline(never)]
fn subtract32(a: u32, b: u32) -> u32 {
    black_box(black_box(f32::from_bits(a)) - black_box(f32::from_bits(b))).to_bits()
}
#[inline(never)]
fn multiply64(a: u64, b: u64) -> u64 {
    black_box(black_box(f64::from_bits(a)) * black_box(f64::from_bits(b))).to_bits()
}
#[inline(never)]
fn add64(a: u64, b: u64) -> u64 {
    black_box(black_box(f64::from_bits(a)) + black_box(f64::from_bits(b))).to_bits()
}
#[inline(never)]
fn subtract64(a: u64, b: u64) -> u64 {
    black_box(black_box(f64::from_bits(a)) - black_box(f64::from_bits(b))).to_bits()
}

/// Retain returned words before finite/residual gates. This certifies observations,
/// not all future machine executions or full external source provenance.
pub fn operation(
    op: Op,
    a: Word,
    b: Option<Word>,
    w: &mut Work,
    records: &mut Vec<Observation>,
) -> Result<Word> {
    if op == Op::Relu {
        if b.is_some() {
            return Err(Error::Invalid("unary ReLU"));
        }
        a.exact()?;
        w.charge("native_relu_word_select", 1)?;
        let sign = match a.format {
            Format::F32 => a.bits >> 31,
            Format::F64 => a.bits >> 63,
        };
        let result = if sign != 0 { Word::zero(a.format) } else { a };
        records.push(Observation {
            op,
            a_bits: a.bits,
            b_bits: None,
            returned_bits: result.bits,
            format: a.format,
            finite: true,
            exact_local_error: Some(Dyadic::zero()),
            allowed_local_error: Some(Dyadic::zero()),
        });
        return Ok(result);
    }
    let b = b.ok_or(Error::Invalid("binary operation"))?;
    if a.format != b.format {
        return Err(Error::Invalid("mixed format"));
    }
    let x = a.exact()?;
    let y = b.exact()?;
    let ideal = match op {
        Op::Multiply => x.mul(&y, w)?,
        Op::Add => x.add(&y, w)?,
        Op::Subtract => x.sub(&y, w)?,
        Op::Relu => return Err(Error::Invalid("ReLU branch")),
    };
    w.charge("native_binary_op_started", 1)?;
    let bits = match (a.format, op) {
        (Format::F32, Op::Multiply) => multiply32(a.bits as u32, b.bits as u32) as u64,
        (Format::F32, Op::Add) => add32(a.bits as u32, b.bits as u32) as u64,
        (Format::F32, Op::Subtract) => subtract32(a.bits as u32, b.bits as u32) as u64,
        (Format::F64, Op::Multiply) => multiply64(a.bits, b.bits),
        (Format::F64, Op::Add) => add64(a.bits, b.bits),
        (Format::F64, Op::Subtract) => subtract64(a.bits, b.bits),
        (_, Op::Relu) => return Err(Error::Invalid("ReLU branch")),
    };
    records.push(Observation {
        op,
        a_bits: a.bits,
        b_bits: Some(b.bits),
        returned_bits: bits,
        format: a.format,
        finite: false,
        exact_local_error: None,
        allowed_local_error: None,
    });
    let result = Word {
        format: a.format,
        bits,
    };
    let exact = result.exact()?;
    let error = exact.sub(&ideal, w)?.abs();
    let allowance = a
        .format
        .unit_roundoff()?
        .mul(&ideal.abs(), w)?
        .add(&a.format.eta()?, w)?;
    let last = records
        .last_mut()
        .ok_or(Error::Invalid("missing observation"))?;
    last.finite = true;
    last.exact_local_error = Some(error.clone());
    last.allowed_local_error = Some(allowance.clone());
    if error.cmp(&allowance, w)? == Ordering::Greater {
        return Err(Error::RoundingPremise);
    }
    Ok(result)
}
