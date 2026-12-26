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
