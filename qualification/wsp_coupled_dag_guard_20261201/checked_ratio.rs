//! Canonical checked rational arithmetic for this fixed public mechanism.
use std::cmp::Ordering;
pub type Check<T> = Result<T, String>;
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct R {
    n: i128,
    d: i128,
}
pub fn require(ok: bool, why: &str) -> Check<()> {
    if ok {
        Ok(())
    } else {
        Err(why.to_owned())
    }
}
fn gcd(mut a: i128, mut b: i128) -> i128 {
    while b != 0 {
        let r = a % b;
        a = b;
        b = r;
    }
    a
}
fn overflow() -> String {
    "checked i128 arithmetic overflow".to_owned()
}
impl R {
    pub const ZERO: Self = Self { n: 0, d: 1 };
    pub const ONE: Self = Self { n: 1, d: 1 };
    pub const NEG_ONE: Self = Self { n: -1, d: 1 };
    pub fn new(mut n: i128, mut d: i128) -> Check<Self> {
        require(d != 0, "zero rational denominator")?;
        require(
            n != i128::MIN && d != i128::MIN,
            "excluded i128 minimum magnitude",
        )?;
        if d < 0 {
            n = n.checked_neg().ok_or_else(overflow)?;
            d = d.checked_neg().ok_or_else(overflow)?;
        }
        if n == 0 {
            return Ok(Self::ZERO);
        }
        let g = gcd(n.checked_abs().ok_or_else(overflow)?, d);
        Ok(Self { n: n / g, d: d / g })
    }
    pub fn add(self, rhs: Self) -> Check<Self> {
        let a = self.n.checked_mul(rhs.d).ok_or_else(overflow)?;
        let b = rhs.n.checked_mul(self.d).ok_or_else(overflow)?;
        Self::new(
            a.checked_add(b).ok_or_else(overflow)?,
            self.d.checked_mul(rhs.d).ok_or_else(overflow)?,
        )
    }
    pub fn neg(self) -> Check<Self> {
        Self::new(self.n.checked_neg().ok_or_else(overflow)?, self.d)
    }
    pub fn sub(self, rhs: Self) -> Check<Self> {
        self.add(rhs.neg()?)
    }
    pub fn mul(self, rhs: Self) -> Check<Self> {
        Self::new(
            self.n.checked_mul(rhs.n).ok_or_else(overflow)?,
            self.d.checked_mul(rhs.d).ok_or_else(overflow)?,
        )
    }
    pub fn div(self, rhs: Self) -> Check<Self> {
        require(rhs.n != 0, "division by zero rational")?;
        Self::new(
            self.n.checked_mul(rhs.d).ok_or_else(overflow)?,
            self.d.checked_mul(rhs.n).ok_or_else(overflow)?,
        )
    }
    pub fn cmp(self, rhs: Self) -> Check<Ordering> {
        Ok(self
            .n
            .checked_mul(rhs.d)
            .ok_or_else(overflow)?
            .cmp(&rhs.n.checked_mul(self.d).ok_or_else(overflow)?))
    }
    pub fn nonnegative(self) -> bool {
        self.n >= 0
    }
    pub fn positive(self) -> bool {
        self.n > 0
    }
    pub fn json(self) -> String {
        format!(
            "{{\"numerator\":\"{}\",\"denominator\":\"{}\"}}",
            self.n, self.d
        )
    }
}
pub fn sum(xs: &[R]) -> Check<R> {
    let mut out = R::ZERO;
    for x in xs {
        out = out.add(*x)?;
    }
    Ok(out)
}
pub fn vector_json(xs: &[R]) -> String {
    format!(
        "[{}]",
        xs.iter().map(|x| x.json()).collect::<Vec<_>>().join(",")
    )
}
pub fn matrix_json<const N: usize, const M: usize>(xs: &[[R; M]; N]) -> String {
    format!(
        "[{}]",
        xs.iter()
            .map(|x| vector_json(x))
            .collect::<Vec<_>>()
            .join(",")
    )
}
pub fn quote(s: &str) -> String {
    let mut out = String::from("\"");
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 32 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}
