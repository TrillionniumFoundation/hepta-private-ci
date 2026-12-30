//! Cold, charged cubic enclosures; the qualified scalar kernel is unchanged.
use super::ErrorKind;
use super::TableStats;
use super::original_numeric;
use crate::MomentNduProfileV1;

const STEP: f64 = 1.0 / 64.0;
const MAX_LOCAL_REMAINDER: f64 = 1e-10;
type Pair = [f64; 2];

#[derive(Clone, Copy, Debug)]
struct Interval {
    lo: f64,
    hi: f64,
}
impl Interval {
    fn point(x: f64) -> Self {
        Self { lo: x, hi: x }
    }
    fn pair(x: Pair) -> Self {
        Self { lo: x[0], hi: x[1] }
    }
    fn array(self) -> Pair {
        [self.lo, self.hi]
    }
    fn checked(self) -> Result<Self, ErrorKind> {
        if !self.lo.is_finite() || !self.hi.is_finite() || self.lo > self.hi {
            return Err(ErrorKind::InvalidInput("table interval"));
        }
        Ok(self)
    }
}

pub(super) struct Numeric<'a> {
    pub original: original_numeric::Numeric<'a>,
    pub table_stats: &'a mut TableStats,
    domain: f64,
    first: f64,
    remainder: f64,
    coefficients: Vec<[Interval; 4]>,
    upper_tail: Vec<[Interval; 2]>,
    lower_tail: Vec<[Interval; 2]>,
}
impl<'a> Numeric<'a> {
    pub fn tick(&mut self) -> Result<(), ErrorKind> {
        self.original.tick()
    }
    fn add(&mut self, a: Interval, b: Interval) -> Result<Interval, ErrorKind> {
        self.tick()?;
        Interval {
            lo: (a.lo + b.lo).next_down(),
            hi: (a.hi + b.hi).next_up(),
        }
        .checked()
    }
    fn sub(&mut self, a: Interval, b: Interval) -> Result<Interval, ErrorKind> {
        self.tick()?;
        Interval {
            lo: (a.lo - b.hi).next_down(),
            hi: (a.hi - b.lo).next_up(),
        }
        .checked()
    }
    fn mul(&mut self, a: Interval, b: Interval) -> Result<Interval, ErrorKind> {
        self.tick()?;
        let q = [a.lo * b.lo, a.lo * b.hi, a.hi * b.lo, a.hi * b.hi];
        Interval {
            lo: q.into_iter().fold(f64::INFINITY, f64::min).next_down(),
            hi: q.into_iter().fold(f64::NEG_INFINITY, f64::max).next_up(),
        }
        .checked()
    }
    fn div(&mut self, a: Interval, b: Interval) -> Result<Interval, ErrorKind> {
        self.tick()?;
        if b.lo <= 0.0 {
            return Err(ErrorKind::InvalidInput("table denominator"));
        }
        let q = [a.lo / b.lo, a.lo / b.hi, a.hi / b.lo, a.hi / b.hi];
        Interval {
            lo: q.into_iter().fold(f64::INFINITY, f64::min).next_down(),
            hi: q.into_iter().fold(f64::NEG_INFINITY, f64::max).next_up(),
        }
        .checked()
    }
    fn pow(&mut self, x: Interval, n: u32) -> Result<Interval, ErrorKind> {
        let mut y = Interval::point(/*x*/ 1.0);
        for _ in 0..n {
            y = self.mul(y, x)?;
        }
        Ok(y)
    }
    fn input(&mut self, x: Pair, bound: f64) -> Result<Interval, ErrorKind> {
        self.tick()?;
        let x = Interval::pair(x).checked()?;
        if x.lo < -bound || x.hi > 0.0 {
            return Err(ErrorKind::InvalidInput("table input domain"));
        }
        Ok(x)
    }
    fn clip(&mut self, x: Interval) -> Result<Pair, ErrorKind> {
        self.tick()?;
        Ok(Interval {
            lo: x.lo.max(-self.domain),
            hi: x.hi.min(0.0),
        }
        .checked()?
        .array())
    }
    fn geometric_rows(
        &mut self,
        slope: Interval,
        horizon: u32,
    ) -> Result<Vec<[Interval; 2]>, ErrorKind> {
        let q = self.div(Interval::point(/*x*/ 1.0), slope)?;
        let mut rows = vec![[Interval::point(/*x*/ 1.0), Interval::point(/*x*/ 0.0)]];
        for _ in 0..horizon {
            self.tick()?;
            let last = rows[rows.len() - 1];
            let power = self.mul(last[0], q)?;
            let sum = self.add(last[1], power)?;
            rows.push([power, sum]);
            self.table_stats.geometric_rows += 1;
        }
        Ok(rows)
    }
    fn derivative_remainder(&mut self, profile: &MomentNduProfileV1) -> Result<f64, ErrorKind> {
        let p = profile.parameters;
        let one = Interval::point(/*x*/ 1.0);
        let a = self.add(one, Interval::point(p.rho))?;
        let a = self.sub(a, Interval::point(p.lambda))?;
        let l = Interval::point(p.lambda);
        let l2 = self.mul(l, l)?;
        let l3 = self.mul(l2, l)?;
        let a5 = self.pow(a, /*n*/ 5)?;
        let a6 = self.mul(a5, a)?;
        let a7 = self.mul(a6, a)?;
        let t1 = self.mul(Interval::point(/*x*/ 15.0), l3)?;
        let t1 = self.div(t1, a7)?;
        let t2 = self.mul(Interval::point(/*x*/ 20.0), l2)?;
        let t2 = self.div(t2, a6)?;
        let t3 = self.mul(Interval::point(/*x*/ 6.0), l)?;
        let t3 = self.div(t3, a5)?;
        let first = self.add(t1, t2)?;
        let total = self.add(first, t3)?;
        let h4 = self.pow(Interval::point(STEP), /*n*/ 4)?;
        let product = self.mul(total, h4)?;
        Ok(self.div(product, Interval::point(/*x*/ 24.0))?.hi.max(0.0))
    }
    pub fn new(
        original: original_numeric::Numeric<'a>,
        table_stats: &'a mut TableStats,
        profile: &MomentNduProfileV1,
        domain: f64,
        max_fee: f64,
        horizon: u32,
    ) -> Result<Self, ErrorKind> {
        let mut out = Self {
            original,
            table_stats,
            domain,
            first: 0.0,
            remainder: 0.0,
            coefficients: Vec::new(),
            upper_tail: Vec::new(),
            lower_tail: Vec::new(),
        };
        out.tick()?;
        let p = profile.parameters;
        if p.delta != 1.0
            || horizon > 39
            || !domain.is_finite()
            || domain < 0.0
            || domain > p.bound
            || !max_fee.is_finite()
            || max_fee < 0.0
            || max_fee > p.reward_bound
        {
            return Err(ErrorKind::InvalidInput("cold table admission"));
        }
        out.table_stats.value_domain_bound_f64 = domain;
        let a = out.add(Interval::point(/*x*/ 1.0), Interval::point(p.rho))?;
        out.upper_tail = out.geometric_rows(a, horizon)?;
        if p.lambda == 0.0 {
            out.lower_tail = out.upper_tail.clone();
            return Ok(out);
        }
        let lower = out.sub(a, Interval::point(p.lambda))?;
        out.lower_tail = out.geometric_rows(lower, horizon)?;
        out.remainder = out.derivative_remainder(profile)?;
        out.table_stats.remainder_upper_f64 = out.remainder;
        if out.remainder > MAX_LOCAL_REMAINDER {
            return Ok(out);
        }
        let rhs_lower = out
            .sub(Interval::point(-domain), Interval::point(max_fee))?
            .lo
            .max(-p.bound);
        out.tick()?;
        let first_index = (rhs_lower * 64.0).ceil();
        if !(-256.0..=0.0).contains(&first_index) {
            return Err(ErrorKind::InvalidInput("cold grid index"));
        }
        let intervals = (-first_index) as usize;
        if intervals < 3 {
            return Ok(out);
        }
        out.first = first_index * STEP;
        if out.first < rhs_lower {
            return Err(ErrorKind::InvalidInput("cold grid lower"));
        }
        out.table_stats.grid_first_f64 = out.first;
        let mut nodes = Vec::with_capacity(intervals + 1);
        for index in 0..=intervals {
            out.tick()?;
            let x = out.first + index as f64 * STEP;
            let value = if index == intervals {
                out.table_stats.exact_zero_nodes += 1;
                [0.0, 0.0]
            } else {
                out.table_stats.cold_grid_roots += 1;
                out.original.backup(profile, [x, x], [0.0, 0.0])?
            };
            nodes.push(Interval::pair(value).checked()?);
        }
        for j in 0..nodes.len() - 3 {
            out.tick()?;
            let d0 = out.sub(nodes[j + 1], nodes[j])?;
            let d1 = out.sub(nodes[j + 2], nodes[j + 1])?;
            let d2 = out.sub(nodes[j + 3], nodes[j + 2])?;
            let second = out.sub(d1, d0)?;
            let next_second = out.sub(d2, d1)?;
            let third = out.sub(next_second, second)?;
            let a2 = out.div(second, Interval::point(/*x*/ 2.0))?;
            let a3 = out.div(third, Interval::point(/*x*/ 6.0))?;
            out.coefficients.push([nodes[j], d0, a2, a3]);
            out.table_stats.coefficient_windows += 1;
        }
        out.table_stats.table_enabled = true;
        Ok(out)
    }
    pub fn backup(
        &mut self,
        profile: &MomentNduProfileV1,
        next: Pair,
        reward: Pair,
    ) -> Result<Pair, ErrorKind> {
        self.tick()?;
        let p = profile.parameters;
        let n = self.input(next, p.bound)?;
        let r = self.input(reward, p.reward_bound)?;
        let rhs = self.add(n, r)?;
        if !self.coefficients.is_empty() {
            self.tick()?;
            let center = rhs.lo + (rhs.hi - rhs.lo) * 0.5;
            let cell = ((center - self.first) * 64.0).floor() as isize;
            let j = (cell - 1).clamp(0, self.coefficients.len() as isize - 1) as usize;
            let x0 = self.first + j as f64 * STEP;
            if rhs.lo >= x0 && rhs.hi <= x0 + 3.0 * STEP {
                let c = self.coefficients[j];
                let offset = self.sub(rhs, Interval::point(x0))?;
                let t = self.mul(offset, Interval::point(/*x*/ 64.0))?;
                let t1 = self.sub(t, Interval::point(/*x*/ 1.0))?;
                let t2 = self.sub(t, Interval::point(/*x*/ 2.0))?;
                let y = self.mul(t2, c[3])?;
                let y = self.add(c[2], y)?;
                let y = self.mul(t1, y)?;
                let y = self.add(c[1], y)?;
                let y = self.mul(t, y)?;
                let y = self.add(c[0], y)?;
                self.tick()?;
                let answer = Interval {
                    lo: (y.lo - self.remainder).next_down(),
                    hi: (y.hi + self.remainder).next_up(),
                }
                .checked()?;
                self.table_stats.interpolated_backups += 1;
                return self.clip(answer);
            }
            self.table_stats.window_rejections += 1;
        }
        self.table_stats.fallback_backups += 1;
        let answer = self.original.backup(profile, next, reward)?;
        self.clip(Interval::pair(answer))
    }
    fn cached_tail(
        &mut self,
        terminal: Interval,
        reward: Interval,
        c: [Interval; 2],
    ) -> Result<Interval, ErrorKind> {
        let end = self.mul(terminal, c[0])?;
        let fees = self.mul(reward, c[1])?;
        self.add(end, fees)
    }
    pub fn tail_coarse(
        &mut self,
        profile: &MomentNduProfileV1,
        terminal: Pair,
        reward: Pair,
        n: u32,
    ) -> Result<Pair, ErrorKind> {
        self.tick()?;
        let terminal = self.input(terminal, profile.parameters.bound)?;
        let reward = self.input(reward, profile.parameters.reward_bound)?;
        let i = n as usize;
        if i >= self.upper_tail.len() {
            return Err(ErrorKind::InvalidInput("cached tail horizon"));
        }
        if n == 0 {
            return self.clip(terminal);
        }
        let upper = self.cached_tail(terminal, reward, self.upper_tail[i])?;
        let lower = if profile.parameters.lambda == 0.0 {
            upper
        } else {
            self.cached_tail(terminal, reward, self.lower_tail[i])?
        };
        self.table_stats.cached_tail_lookups += 1;
        self.clip(
            Interval {
                lo: lower.lo,
                hi: upper.hi,
            }
            .checked()?,
        )
    }
}
