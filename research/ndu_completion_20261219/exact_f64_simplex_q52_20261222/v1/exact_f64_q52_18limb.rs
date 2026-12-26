//! Source-only exact binary64 -> simplex -> Hamilton Q52.
//! No floating arithmetic, allocation, GCD, or multi-limb division.
//! This file has not been compiled or run by the author.
use core::cmp::Ordering;

const Q: u64 = 1u64 << 52;
const MAX_LIMB_VISITS: u32 = 8192;
type R<T> = Result<T, Reject>;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Reject { BudgetProfile, WorkBudget, NonFinite, ScoreBound, Overflow, Invariant }
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Phase { Admission, Decode, Sort, Active, Numerators, Quantize, Hamilton, Verify, Complete }
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Work {
    pub limb_visits: u32,
    pub limb_limit: u32,
    pub additions: u32,
    pub negations: u32,
    pub comparisons: u32,
    pub shifts: u32,
    pub small_divisions: u32,
    pub hamilton_increments: u32,
    pub decode_returns: u32,
}
impl Work {
    fn visit(&mut self) -> R<()> {
        if self.limb_visits >= self.limb_limit { return Err(Reject::WorkBudget); }
        self.limb_visits += 1;
        Ok(())
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct I1152([u64; 18]);
impl I1152 {
    const ZERO: Self = Self([0; 18]);
    const fn power(bit: usize) -> Self {
        let mut a = [0u64; 18];
        a[bit / 64] = 1u64 << (bit % 64);
        Self(a)
    }
    fn negative(self) -> bool { self.0[17] >> 63 != 0 }
    fn from_shifted(m: u64, shift: u32, w: &mut Work) -> R<Self> {
        if shift >= 1152 { return Err(Reject::Overflow); }
        w.shifts += 1;
        let index = (shift / 64) as usize;
        let bits = shift % 64;
        let mut a = [0u64; 18];
        w.visit()?;
        a[index] = m << bits;
        if bits != 0 {
            let high = m >> (64 - bits);
            if index + 1 < 18 {
                w.visit()?;
                a[index + 1] = high;
            } else if high != 0 { return Err(Reject::Overflow); }
        }
        let out = Self(a);
        if out.negative() { return Err(Reject::Overflow); }
        Ok(out)
    }
    fn cmp(self, b: Self, w: &mut Work) -> R<Ordering> {
        w.comparisons += 1;
        if self.negative() != b.negative() {
            return Ok(if self.negative() { Ordering::Less } else { Ordering::Greater });
        }
        for i in (0..18).rev() {
            w.visit()?;
            match self.0[i].cmp(&b.0[i]) {
                Ordering::Equal => (),
                x => return Ok(x),
            }
        }
        Ok(Ordering::Equal)
    }
    fn add(self, b: Self, w: &mut Work) -> R<Self> {
        w.additions += 1;
        let mut a = [0u64; 18];
        let mut carry = false;
        for (i, cell) in a.iter_mut().enumerate() {
            w.visit()?;
            let (x, c0) = self.0[i].overflowing_add(b.0[i]);
            let (y, c1) = x.overflowing_add(if carry { 1u64 } else { 0u64 });
            *cell = y;
            carry = c0 || c1;
        }
        let out = Self(a);
        if self.negative() == b.negative() && out.negative() != self.negative() {
            return Err(Reject::Overflow);
        }
        Ok(out)
    }
    fn neg(self, w: &mut Work) -> R<Self> {
        w.negations += 1;
        let mut a = [0u64; 18];
        let mut carry = true;
        for (i, cell) in a.iter_mut().enumerate() {
            w.visit()?;
            let (v, c) = (!self.0[i]).overflowing_add(if carry { 1u64 } else { 0u64 });
            *cell = v;
            carry = c;
        }
        let out = Self(a);
        if self.negative() && out.negative() { return Err(Reject::Overflow); }
        Ok(out)
    }
    fn sub(self, b: Self, w: &mut Work) -> R<Self> {
        let negative_b = b.neg(w)?;
        self.add(negative_b, w)
    }
    fn abs(self, w: &mut Work) -> R<Self> { if self.negative() { self.neg(w) } else { Ok(self) } }
    fn mul_small(self, n: u8, w: &mut Work) -> R<Self> {
        if n > 4 { return Err(Reject::Invariant); }
        let mut out = Self::ZERO;
        for _ in 0..n { out = out.add(self, w)?; }
        Ok(out)
    }
    fn shl52(self, w: &mut Work) -> R<Self> {
        if self.negative() || self.0[17] >> 12 != 0 { return Err(Reject::Overflow); }
        w.shifts += 1;
        let mut a = [0u64; 18];
        for (i, cell) in a.iter_mut().enumerate() {
            w.visit()?;
            *cell = (self.0[i] << 52) | if i == 0 { 0 } else { self.0[i - 1] >> 12 };
        }
        let out = Self(a);
        if out.negative() { return Err(Reject::Overflow); }
        Ok(out)
    }
    fn above1074_u64(self, w: &mut Work) -> R<u64> {
        if self.negative() || self.0[17] >> 50 != 0 { return Err(Reject::Overflow); }
        w.shifts += 1;
        w.visit()?;
        w.visit()?;
        Ok((self.0[16] >> 50) | (self.0[17] << 14))
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Output {
    pub counts: [u64; 4],
    pub rho: u8,
    pub active_mask: u8,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Prefix {
    pub decoded: [Option<[u64; 18]>; 4],
    pub order: Option<[u8; 4]>,
    pub active_tests: [Option<bool>; 4],
    pub rho: u8,
    pub numerators: [Option<[u64; 18]>; 4],
    pub floors: [Option<u64>; 4],
    pub remainders: [Option<[u64; 18]>; 4],
    pub remainder_order: Option<[u8; 4]>,
}
impl Prefix {
    fn new() -> Self {
        Self { decoded: [None; 4], order: None, active_tests: [None; 4], rho: 0,
            numerators: [None; 4], floors: [None; 4], remainders: [None; 4],
            remainder_order: None }
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Receipt {
    pub input_words: [u64; 4],
    pub complete: bool,
    pub first_error: Option<Reject>,
    pub phase: Phase,
    pub work: Work,
    pub prefix: Prefix,
    pub output: Option<Output>,
}
fn descending(values: &[I1152; 4], work: &mut Work) -> R<[u8; 4]> {
    let mut order = [0u8, 1, 2, 3];
    for i in 1..4 {
        let index = order[i];
        let mut j = i;
        while j > 0 && values[index as usize].cmp(values[order[j - 1] as usize], work)? == Ordering::Greater {
            order[j] = order[j - 1];
            j -= 1;
        }
        order[j] = index;
    }
    Ok(order)
}

fn inner(r: &mut Receipt) -> R<Output> {
    if r.work.limb_limit > MAX_LIMB_VISITS { return Err(Reject::BudgetProfile); }
    for word in r.input_words {
        let exponent = ((word >> 52) & 2047) as u32;
        let fraction = word & ((1u64 << 52) - 1);
        if exponent == 2047 { return Err(Reject::NonFinite); }
        if exponent > 1087 || (exponent == 1087 && fraction != 0) { return Err(Reject::ScoreBound); }
    }
    const D: I1152 = I1152::power(1074);
    const PREMAX: I1152 = I1152::power(1142);
    const BMAX: I1152 = I1152::power(1128);
    r.phase = Phase::Decode;
    let mut k = [I1152::ZERO; 4];
    for (i, word) in r.input_words.iter().copied().enumerate() {
        let exponent = ((word >> 52) & 2047) as u32;
        let fraction = word & ((1u64 << 52) - 1);
        let (mantissa, shift) = if exponent == 0 { (fraction, 0) } else { ((1u64 << 52) | fraction, exponent - 1) };
        let magnitude = I1152::from_shifted(mantissa, shift, &mut r.work)?;
        k[i] = if word >> 63 != 0 { magnitude.neg(&mut r.work)? } else { magnitude };
        r.prefix.decoded[i] = Some(k[i].0);
        r.work.decode_returns += 1;
    }
    r.phase = Phase::Sort;
    let order = descending(&k, &mut r.work)?;
    r.prefix.order = Some(order);
    r.phase = Phase::Active;
    let mut sum = I1152::ZERO;
    let mut sum_rho = I1152::ZERO;
    let mut rho = 0u8;
    for j in 1u8..=4 {
        let value = k[order[(j - 1) as usize] as usize];
        sum = sum.add(value, &mut r.work)?;
        let left = value.mul_small(j, &mut r.work)?;
        let right = sum.sub(D, &mut r.work)?;
        let active = left.cmp(right, &mut r.work)? == Ordering::Greater;
        r.prefix.active_tests[(j - 1) as usize] = Some(active);
        if active { rho = j; sum_rho = sum; r.prefix.rho = rho; }
    }
    if rho == 0 { return Err(Reject::Invariant); }
    r.phase = Phase::Numerators;
    let denominator = D.mul_small(rho, &mut r.work)?;
    let mut numerator = [I1152::ZERO; 4];
    let mut sum_a = I1152::ZERO;
    for i in 0..4 {
        let times = k[i].mul_small(rho, &mut r.work)?;
        let difference = times.sub(sum_rho, &mut r.work)?;
        let raw = difference.add(D, &mut r.work)?;
        if raw.abs(&mut r.work)?.cmp(PREMAX, &mut r.work)? != Ordering::Less { return Err(Reject::Invariant); }
        numerator[i] = if raw.cmp(I1152::ZERO, &mut r.work)? == Ordering::Greater { raw } else { I1152::ZERO };
        if numerator[i].cmp(denominator, &mut r.work)? == Ordering::Greater { return Err(Reject::Invariant); }
        sum_a = sum_a.add(numerator[i], &mut r.work)?;
        r.prefix.numerators[i] = Some(numerator[i].0);
    }
    if sum_a.cmp(denominator, &mut r.work)? != Ordering::Equal { return Err(Reject::Invariant); }
    r.phase = Phase::Quantize;
    let mut scaled = [I1152::ZERO; 4];
    let mut remainders = [I1152::ZERO; 4];
    let mut counts = [0u64; 4];
    let mut total = 0u64;
    for i in 0..4 {
        scaled[i] = numerator[i].shl52(&mut r.work)?;
        if scaled[i].cmp(BMAX, &mut r.work)? == Ordering::Greater { return Err(Reject::Invariant); }
        let top = scaled[i].above1074_u64(&mut r.work)?;
        if top > (rho as u64) * Q { return Err(Reject::Invariant); }
        r.work.small_divisions += 1;
        let floor = top / (rho as u64);
        if floor > Q { return Err(Reject::Invariant); }
        let factor = floor.checked_mul(rho as u64).ok_or(Reject::Overflow)?;
        let product = I1152::from_shifted(factor, 1074, &mut r.work)?;
        let remainder = scaled[i].sub(product, &mut r.work)?;
        if remainder.negative() || remainder.cmp(denominator, &mut r.work)? != Ordering::Less { return Err(Reject::Invariant); }
        counts[i] = floor;
        remainders[i] = remainder;
        total = total.checked_add(floor).ok_or(Reject::Overflow)?;
        r.prefix.floors[i] = Some(floor);
        r.prefix.remainders[i] = Some(remainder.0);
    }
    if total > Q || Q - total > 3 { return Err(Reject::Invariant); }
    r.phase = Phase::Hamilton;
    let remainder_order = descending(&remainders, &mut r.work)?;
    r.prefix.remainder_order = Some(remainder_order);
    for j in 0..((Q - total) as usize) {
        let i = remainder_order[j] as usize;
        counts[i] = counts[i].checked_add(1).ok_or(Reject::Overflow)?;
        r.work.hamilton_increments += 1;
    }
    r.phase = Phase::Verify;
    let mut sum_counts = 0u64;
    for i in 0..4 {
        if counts[i] > Q { return Err(Reject::Invariant); }
        sum_counts = sum_counts.checked_add(counts[i]).ok_or(Reject::Overflow)?;
        let factor = counts[i].checked_mul(rho as u64).ok_or(Reject::Overflow)?;
        let whole = I1152::from_shifted(factor, 1074, &mut r.work)?;
        let error = whole.sub(scaled[i], &mut r.work)?.abs(&mut r.work)?;
        if error.cmp(denominator, &mut r.work)? != Ordering::Less { return Err(Reject::Invariant); }
    }
    if sum_counts != Q { return Err(Reject::Invariant); }
    let mut active_mask = 0u8;
    for j in 0..rho as usize { active_mask |= 1u8 << order[j]; }
    Ok(Output { counts, rho, active_mask })
}
/// Input words are raw IEEE binary64 bit patterns, not converted through f64.
/// Limbs are little-endian two's-complement u64 words.
/// The full fixed profile uses limb_limit=8192; lower limits are explicit failure tests.
pub fn project_q52(words: [u64; 4], limb_limit: u32) -> Receipt {
    let mut receipt = Receipt {
        input_words: words, complete: false, first_error: None, phase: Phase::Admission,
        work: Work { limb_limit, ..Work::default() }, prefix: Prefix::new(), output: None,
    };
    let answer: R<Output> = inner(&mut receipt);
    match answer {
        Ok(output) => {
            receipt.output = Some(output);
            receipt.phase = Phase::Complete;
            receipt.complete = true;
        }
        Err(error) => {
            receipt.complete = false;
            receipt.first_error = Some(error);
        }
    }
    receipt
}
