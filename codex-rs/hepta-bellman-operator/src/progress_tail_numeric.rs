//! Deterministic delta=1 arithmetic; separate from all qualified older kernels.
use super::ErrorKind;
use super::NumericStats;
use crate::MomentContinuationAtomV1;
use crate::MomentNduProfileV1;
use crate::WorkControlV1;
use crate::moment_ndu;

const SERIES_TAIL_TARGET: f64 = 1e-14;

#[derive(Clone, Copy, Debug)]
struct Interval {
    lo: f64,
    hi: f64,
}
impl Interval {
    fn point(value: f64) -> Self {
        Self {
            lo: value,
            hi: value,
        }
    }
    fn checked(self) -> Result<Self, ErrorKind> {
        if !self.lo.is_finite() || !self.hi.is_finite() || self.lo > self.hi {
            return Err(ErrorKind::InvalidInput("invalid arithmetic interval"));
        }
        Ok(self)
    }
    fn array(self) -> [f64; 2] {
        [self.lo, self.hi]
    }
}

pub(super) struct Numeric<'a> {
    pub control: &'a WorkControlV1,
    pub completed: &'a mut u64,
    pub stats: &'a mut NumericStats,
}

impl Numeric<'_> {
    pub fn tick(&mut self) -> Result<(), ErrorKind> {
        moment_ndu::tick(self.control, self.completed).map_err(ErrorKind::Backup)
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
        let values = [a.lo * b.lo, a.lo * b.hi, a.hi * b.lo, a.hi * b.hi];
        Interval {
            lo: values.into_iter().fold(f64::INFINITY, f64::min).next_down(),
            hi: values
                .into_iter()
                .fold(f64::NEG_INFINITY, f64::max)
                .next_up(),
        }
        .checked()
    }
    fn div(&mut self, a: Interval, b: Interval) -> Result<Interval, ErrorKind> {
        self.tick()?;
        if b.lo <= 0.0 {
            return Err(ErrorKind::InvalidInput("nonpositive interval denominator"));
        }
        let values = [a.lo / b.lo, a.lo / b.hi, a.hi / b.lo, a.hi / b.hi];
        Interval {
            lo: values.into_iter().fold(f64::INFINITY, f64::min).next_down(),
            hi: values
                .into_iter()
                .fold(f64::NEG_INFINITY, f64::max)
                .next_up(),
        }
        .checked()
    }
    fn clip(&mut self, value: Interval, lower: f64, upper: f64) -> Result<Interval, ErrorKind> {
        self.tick()?;
        Interval {
            lo: value.lo.max(lower),
            hi: value.hi.min(upper),
        }
        .checked()
    }
    fn checked_input(&mut self, value: [f64; 2], bound: f64) -> Result<Interval, ErrorKind> {
        self.tick()?;
        let interval = Interval {
            lo: value[0],
            hi: value[1],
        }
        .checked()?;
        if interval.lo < -bound || interval.hi > 0.0 {
            return Err(ErrorKind::InvalidInput(
                "input interval outside admitted negative domain",
            ));
        }
        Ok(interval)
    }
    fn log_cosh(&mut self, value: f64) -> Result<Interval, ErrorKind> {
        self.tick()?;
        if !value.is_finite() || value.abs() > 4.0 {
            return Err(ErrorKind::InvalidInput("log cosh domain"));
        }
        if value == 0.0 {
            return Ok(Interval::point(/*value*/ 0.0));
        }
        let one = Interval::point(/*value*/ 1.0);
        let raw_square = self.mul(Interval::point(value), Interval::point(value))?;
        let square = self.clip(raw_square, /*lower*/ 0.0, f64::MAX)?;
        let (mut term, mut sum, mut cosh) = (one, one, one);
        for k in 1_u32..=32 {
            self.tick()?;
            self.stats.cosh_terms += 1;
            let product = self.mul(term, square)?;
            term = self.div(product, Interval::point(f64::from((2 * k - 1) * (2 * k))))?;
            sum = self.add(sum, term)?;
            let product = self.mul(term, square)?;
            let next = self.div(
                product,
                Interval::point(f64::from((2 * k + 1) * (2 * k + 2))),
            )?;
            let ratio = self.div(
                square,
                Interval::point(f64::from((2 * k + 3) * (2 * k + 4))),
            )?;
            let denominator = self.sub(one, ratio)?;
            let tail = self.div(next, denominator)?;
            let upper = self.add(sum, tail)?;
            cosh = Interval {
                lo: sum.lo.max(1.0),
                hi: upper.hi,
            }
            .checked()?;
            if tail.hi <= SERIES_TAIL_TARGET {
                break;
            }
        }
        let numerator = self.sub(cosh, one)?;
        let denominator = self.add(cosh, one)?;
        let raw_t = self.div(numerator, denominator)?;
        let t = self.clip(raw_t, /*lower*/ 0.0, f64::MAX)?;
        if t.hi >= 1.0 {
            return Err(ErrorKind::InvalidInput("log series domain"));
        }
        let raw_t_squared = self.mul(t, t)?;
        let t_squared = self.clip(raw_t_squared, /*lower*/ 0.0, f64::MAX)?;
        let denominator_base = self.sub(one, t_squared)?;
        let two = Interval::point(/*value*/ 2.0);
        let mut power = t;
        let mut logarithm = Interval::point(/*value*/ 0.0);
        let mut answer = Interval::point(/*value*/ 0.0);
        for k in 0_u32..256 {
            self.tick()?;
            self.stats.log_terms += 1;
            let term = self.div(power, Interval::point(f64::from(2 * k + 1)))?;
            logarithm = self.add(logarithm, term)?;
            power = self.mul(power, t_squared)?;
            let denominator = self.mul(Interval::point(f64::from(2 * k + 3)), denominator_base)?;
            let tail = self.div(power, denominator)?;
            let lower = self.mul(logarithm, two)?;
            let upper_sum = self.add(logarithm, tail)?;
            let upper = self.mul(upper_sum, two)?;
            answer = Interval {
                lo: lower.lo.max(0.0),
                hi: upper.hi,
            }
            .checked()?;
            if (2.0 * tail.hi).next_up() <= SERIES_TAIL_TARGET {
                break;
            }
        }
        Ok(answer)
    }
    fn radius(&mut self, interval: Interval, center: f64) -> Result<f64, ErrorKind> {
        self.tick()?;
        let radius = (center - interval.lo).max(interval.hi - center).next_up();
        if !radius.is_finite() || radius < 0.0 {
            return Err(ErrorKind::InvalidInput("invalid midpoint radius"));
        }
        Ok(radius)
    }
    pub fn backup(
        &mut self,
        profile: &MomentNduProfileV1,
        next: [f64; 2],
        reward: [f64; 2],
    ) -> Result<[f64; 2], ErrorKind> {
        self.tick()?;
        let p = profile.parameters;
        let next = self.checked_input(next, p.bound)?;
        let reward = self.checked_input(reward, p.reward_bound)?;
        if p.delta != 1.0 {
            return Err(ErrorKind::InvalidInput(
                "deterministic macro requires delta one",
            ));
        }
        let a = self.add(Interval::point(/*value*/ 1.0), Interval::point(p.rho))?;
        if p.lambda == 0.0 {
            self.stats.linear_backups += 1;
            let rhs = self.add(next, reward)?;
            let answer = self.div(rhs, a)?;
            return Ok(self.clip(answer, -p.bound, /*upper*/ 0.0)?.array());
        }
        let center = (next.lo + (next.hi - next.lo) * 0.5).clamp(next.lo, next.hi);
        let rate = (reward.lo + (reward.hi - reward.lo) * 0.5).clamp(reward.lo, reward.hi);
        self.stats.center_point_calls += 1;
        let atoms = [MomentContinuationAtomV1 {
            count: 1,
            value: center,
        }];
        let point = moment_ndu::evaluate(profile, &atoms, rate, self.control, self.completed)
            .map_err(ErrorKind::Backup)?
            .value_f64;
        if !point.is_finite() || point < -p.bound || point > 0.0 {
            return Err(ErrorKind::InvalidInput("invalid scalar point"));
        }
        let linear = self.mul(a, Interval::point(point))?;
        let logarithm = self.log_cosh(point)?;
        let nonlinear = self.mul(Interval::point(p.lambda), logarithm)?;
        let lhs = self.add(linear, nonlinear)?;
        let rhs = self.add(Interval::point(center), Interval::point(rate))?;
        let residual = self.sub(lhs, rhs)?;
        let absolute = residual.lo.abs().max(residual.hi.abs());
        let error = self
            .mul(
                Interval::point(absolute),
                Interval::point(profile.contraction_f64()),
            )?
            .hi;
        let dv = self.radius(next, center)?;
        let dr = self.radius(reward, rate)?;
        let distance = self.add(Interval::point(dv), Interval::point(dr))?;
        let enlargement = self.mul(distance, Interval::point(profile.contraction_f64()))?;
        let total = self.add(Interval::point(error), enlargement)?.hi;
        self.tick()?;
        let answer = Interval {
            lo: (point - total).next_down(),
            hi: (point + total).next_up(),
        }
        .checked()?;
        Ok(self.clip(answer, -p.bound, /*upper*/ 0.0)?.array())
    }
    fn geometric(&mut self, q: Interval, n: u32) -> Result<(Interval, Interval), ErrorKind> {
        self.tick()?;
        self.stats.geometric_nodes += 1;
        if n == 0 {
            return Ok((
                Interval::point(/*value*/ 1.0),
                Interval::point(/*value*/ 0.0),
            ));
        }
        let (power, sum) = self.geometric(q, n / 2)?;
        let squared = self.mul(power, power)?;
        let one_plus = self.add(Interval::point(/*value*/ 1.0), power)?;
        let doubled = self.mul(sum, one_plus)?;
        if n.is_multiple_of(2) {
            return Ok((squared, doubled));
        }
        let odd = self.mul(squared, q)?;
        Ok((odd, self.add(doubled, odd)?))
    }
    fn linear_tail(
        &mut self,
        terminal: Interval,
        reward: Interval,
        slope: Interval,
        n: u32,
    ) -> Result<Interval, ErrorKind> {
        let q = self.div(Interval::point(/*value*/ 1.0), slope)?;
        let (power, sum) = self.geometric(q, n)?;
        let end = self.mul(terminal, power)?;
        let fees = self.mul(reward, sum)?;
        self.add(end, fees)
    }
    pub fn tail_coarse(
        &mut self,
        profile: &MomentNduProfileV1,
        terminal: [f64; 2],
        reward: [f64; 2],
        n: u32,
    ) -> Result<[f64; 2], ErrorKind> {
        self.tick()?;
        let p = profile.parameters;
        if n > 39 || p.delta != 1.0 {
            return Err(ErrorKind::InvalidInput("tail horizon or delta"));
        }
        let terminal = self.checked_input(terminal, p.bound)?;
        let reward = self.checked_input(reward, p.reward_bound)?;
        if n == 0 {
            return Ok(terminal.array());
        }
        let a = self.add(Interval::point(/*value*/ 1.0), Interval::point(p.rho))?;
        let upper = self.linear_tail(terminal, reward, a, n)?;
        let answer = if p.lambda == 0.0 {
            upper
        } else {
            let lower_slope = self.sub(a, Interval::point(p.lambda))?;
            let lower = self.linear_tail(terminal, reward, lower_slope, n)?;
            Interval {
                lo: lower.lo,
                hi: upper.hi,
            }
            .checked()?
        };
        Ok(self.clip(answer, -p.bound, /*upper*/ 0.0)?.array())
    }
}
