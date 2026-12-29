use std::cmp::Ordering;

use super::*;

pub(super) struct Engine<'a> {
    pub(super) attempt: &'a mut EpisodeCompactQpV1,
    armed: bool,
}
#[derive(Clone, Copy)]
enum Meter {
    Rational,
    Integer,
    IntegerCompare,
    Gcd,
    Compare,
    Structure,
}
#[derive(Clone, Copy)]
enum Integer {
    Add,
    Subtract,
    Multiply,
    Divide,
    Negate,
}
impl Engine<'_> {
    pub(super) fn new(attempt: &mut EpisodeCompactQpV1) -> Engine<'_> {
        attempt.progress.started = true;
        attempt.progress.in_flight = true;
        Engine {
            attempt,
            armed: true,
        }
    }

    pub(super) fn finish(mut self, result: QpResult<()>) -> QpResult<()> {
        if let Err(error) = result {
            self.attempt.progress.first_error.get_or_insert(error);
            let failure = match error {
                CompactQpErrorV1::Work(failure) => failure,
                CompactQpErrorV1::ArithmeticOverflow(_)
                | CompactQpErrorV1::DivisionByZero
                | CompactQpErrorV1::InternalInvariant => EpisodeWorkFailureV1::Arithmetic,
                _ => EpisodeWorkFailureV1::Consumer("compact_qp_failed"),
            };
            self.attempt.counter.reject(failure);
        }
        self.attempt.progress.in_flight = false;
        self.armed = false;
        result
    }

    fn count(&mut self, meter: Meter, units: u64) -> QpResult<()> {
        let m = self.attempt.progress.metrics;
        let (current, cap, label) = match meter {
            Meter::Rational => (m.rational_requests, 75_000, "rational"),
            Meter::Integer => (m.integer_operations, 18_900_000, "integer"),
            Meter::IntegerCompare => (m.integer_comparisons, 18_600_000, "integer_compare"),
            Meter::Gcd => (m.gcd_steps, 18_400_000, "gcd"),
            Meter::Compare => (m.rational_comparisons, 50_000, "rational_compare"),
            Meter::Structure => (m.structure_units, 900_000, "structure"),
        };
        let next = current
            .checked_add(units)
            .filter(|next| *next <= cap)
            .ok_or(CompactQpErrorV1::LocalBudget(label))?;
        self.attempt
            .counter
            .charge(units)
            .map_err(CompactQpErrorV1::Work)?;
        let m = &mut self.attempt.progress.metrics;
        // Mirror every successful private admission before any subsequent work.
        m.charged_work_units = self.attempt.counter.spent();
        match meter {
            Meter::Rational => m.rational_requests = next,
            Meter::Integer => m.integer_operations = next,
            Meter::IntegerCompare => m.integer_comparisons = next,
            Meter::Gcd => m.gcd_steps = next,
            Meter::Compare => m.rational_comparisons = next,
            Meter::Structure => m.structure_units = next,
        }
        Ok(())
    }

    pub(super) fn structure(&mut self, units: usize) -> QpResult<()> {
        let units = u64::try_from(units)
            .map_err(|_| CompactQpErrorV1::ArithmeticOverflow("structure_size"))?;
        self.count(Meter::Structure, units)
    }

    fn observe(&mut self, value: u128) {
        let bits = (128 - value.leading_zeros()) as u16;
        let m = &mut self.attempt.progress.metrics;
        m.maximum_observed_magnitude_bits = m.maximum_observed_magnitude_bits.max(bits);
    }

    fn int(&mut self, operation: Integer, a: i128, b: i128) -> QpResult<i128> {
        self.count(Meter::Integer, 1)?;
        self.observe(a.unsigned_abs());
        self.observe(b.unsigned_abs());
        let a_bits = (128 - a.unsigned_abs().leading_zeros()) as u16;
        let b_bits = (128 - b.unsigned_abs().leading_zeros()) as u16;
        let preflight = match operation {
            Integer::Add | Integer::Subtract => a_bits.max(b_bits) + 1,
            Integer::Multiply if a != 0 && b != 0 => a_bits + b_bits,
            Integer::Multiply => 0,
            Integer::Divide | Integer::Negate => a_bits,
        };
        let m = &mut self.attempt.progress.metrics;
        m.maximum_preflight_magnitude_bits = m.maximum_preflight_magnitude_bits.max(preflight);
        let (label, value) = match operation {
            Integer::Add => ("add", a.checked_add(b)),
            Integer::Subtract => ("subtract", a.checked_sub(b)),
            Integer::Multiply => ("multiply", a.checked_mul(b)),
            Integer::Divide => ("divide", a.checked_div(b)),
            Integer::Negate => ("negate", a.checked_neg()),
        };
        let value = value.ok_or(CompactQpErrorV1::ArithmeticOverflow(label))?;
        self.observe(value.unsigned_abs());
        Ok(value)
    }

    fn int_compare(&mut self, a: i128, b: i128) -> QpResult<Ordering> {
        self.count(Meter::IntegerCompare, 1)?;
        self.observe(a.unsigned_abs());
        self.observe(b.unsigned_abs());
        Ok(a.cmp(&b))
    }

    fn gcd(&mut self, mut a: u128, mut b: u128) -> QpResult<u128> {
        loop {
            self.count(Meter::IntegerCompare, 1)?;
            self.observe(a);
            self.observe(b);
            if b == 0 {
                return Ok(a);
            }
            self.count(Meter::Gcd, 1)?;
            self.count(Meter::Integer, 1)?;
            let remainder = a % b;
            self.observe(remainder);
            a = b;
            b = remainder;
        }
    }

    fn normalized(&mut self, mut n: i128, mut d: i128) -> QpResult<Rat> {
        let sign = self.int_compare(d, 0)?;
        if sign == Ordering::Equal {
            return Err(CompactQpErrorV1::DivisionByZero);
        }
        if sign == Ordering::Less {
            n = self.int(Integer::Negate, n, 0)?;
            d = self.int(Integer::Negate, d, 0)?;
        }
        let gcd = self.gcd(n.unsigned_abs(), d.unsigned_abs())?;
        // d is strictly positive and <=i128::MAX, so 1<=gcd<=d.
        self.count(Meter::Integer, 1)?;
        let divisor =
            i128::try_from(gcd).map_err(|_| CompactQpErrorV1::ArithmeticOverflow("gcd_cast"))?;
        let numerator = self.int(Integer::Divide, n, divisor)?;
        let denominator = self.int(Integer::Divide, d, divisor)?;
        let result = Rat {
            numerator,
            denominator,
        };
        let m = &mut self.attempt.progress.metrics;
        m.rational_returns = m
            .rational_returns
            .checked_add(1)
            .ok_or(CompactQpErrorV1::InternalInvariant)?;
        Ok(result)
    }

    pub(super) fn read(&mut self, value: CompactQpFractionInputV1) -> QpResult<Rat> {
        self.count(Meter::Rational, 1)?;
        if self.int_compare(value.denominator, 0)? != Ordering::Greater {
            return Err(CompactQpErrorV1::InvalidFraction);
        }
        self.normalized(value.numerator, value.denominator)
    }

    pub(super) fn add(&mut self, a: Rat, b: Rat) -> QpResult<Rat> {
        self.count(Meter::Rational, 1)?;
        let left = self.int(Integer::Multiply, a.numerator, b.denominator)?;
        let right = self.int(Integer::Multiply, b.numerator, a.denominator)?;
        let n = self.int(Integer::Add, left, right)?;
        let d = self.int(Integer::Multiply, a.denominator, b.denominator)?;
        self.normalized(n, d)
    }

    pub(super) fn sub(&mut self, a: Rat, b: Rat) -> QpResult<Rat> {
        self.count(Meter::Rational, 1)?;
        let left = self.int(Integer::Multiply, a.numerator, b.denominator)?;
        let right = self.int(Integer::Multiply, b.numerator, a.denominator)?;
        let n = self.int(Integer::Subtract, left, right)?;
        let d = self.int(Integer::Multiply, a.denominator, b.denominator)?;
        self.normalized(n, d)
    }

    pub(super) fn mul(&mut self, a: Rat, b: Rat) -> QpResult<Rat> {
        self.count(Meter::Rational, 1)?;
        let n = self.int(Integer::Multiply, a.numerator, b.numerator)?;
        let d = self.int(Integer::Multiply, a.denominator, b.denominator)?;
        self.normalized(n, d)
    }

    pub(super) fn div(&mut self, a: Rat, b: Rat) -> QpResult<Rat> {
        self.count(Meter::Rational, 1)?;
        if self.int_compare(b.numerator, 0)? == Ordering::Equal {
            return Err(CompactQpErrorV1::DivisionByZero);
        }
        let n = self.int(Integer::Multiply, a.numerator, b.denominator)?;
        let d = self.int(Integer::Multiply, a.denominator, b.numerator)?;
        self.normalized(n, d)
    }

    pub(super) fn abs(&mut self, a: Rat) -> QpResult<Rat> {
        self.count(Meter::Rational, 1)?;
        let n = if self.int_compare(a.numerator, 0)? == Ordering::Less {
            self.int(Integer::Negate, a.numerator, 0)?
        } else {
            a.numerator
        };
        self.normalized(n, a.denominator)
    }

    pub(super) fn compare(&mut self, a: Rat, b: Rat) -> QpResult<Ordering> {
        self.count(Meter::Compare, 1)?;
        let left = self.int(Integer::Multiply, a.numerator, b.denominator)?;
        let right = self.int(Integer::Multiply, b.numerator, a.denominator)?;
        self.int_compare(left, right)
    }

    pub(super) fn dot(&mut self, a: &[Rat], b: &[Rat]) -> QpResult<Rat> {
        if a.len() != b.len() {
            return Err(CompactQpErrorV1::InternalInvariant);
        }
        let mut total = Rat::ZERO;
        for (&a, &b) in a.iter().zip(b) {
            self.structure(1)?;
            let term = self.mul(a, b)?;
            total = self.add(total, term)?;
        }
        Ok(total)
    }
}
impl Drop for Engine<'_> {
    fn drop(&mut self) {
        if self.armed {
            self.attempt
                .progress
                .first_error
                .get_or_insert(CompactQpErrorV1::Unwound);
            self.attempt.progress.in_flight = false;
            self.attempt
                .counter
                .reject(EpisodeWorkFailureV1::Consumer("compact_qp_unwound"));
        }
    }
}
