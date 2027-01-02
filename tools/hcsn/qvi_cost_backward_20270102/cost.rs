//! Conditional cost pairing for the unchanged HCSNQ001 law_step.
//! This module does not change its classifier, decode checkpoints, or compute
//! parameter gradients or a Bellman optimum over law-dependent feedback.
#![forbid(unsafe_code)]
use crate::hcsn_qvi as q;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

pub const STATES: usize = q::ACTIVE + q::AGE + 1;
pub const ESCAPE: usize = STATES - 1;
pub const MAX_COST_STEPS: usize = 256;
pub const PRIMAL_BLOB: &str = "2494aed61430e9b3b712dd669d8b1e8de253cc67";
pub const VALUE_SCOPE: &str = "conditional-frozen-single-cell-path-cost";
pub type Vector = [f64; STATES];

static ATTEMPTS: AtomicUsize = AtomicUsize::new(0);
static SUCCESSES: AtomicUsize = AtomicUsize::new(0);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Scope {
    FrozenPath,
    FeedbackBellman,
    ParameterGradient,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Error {
    Primal(q::Error),
    UnsupportedScope,
    Horizon,
    Length,
    Nonfinite,
    Probability,
    Discount,
    InvalidColumn,
}
impl std::fmt::Display for Error {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "QVI conditional cost rejected: {self:?}")
    }
}
impl std::error::Error for Error {}
impl From<q::Error> for Error {
    fn from(value: q::Error) -> Self {
        Self::Primal(value)
    }
}
pub fn law_counters() -> (usize, usize) {
    (
        ATTEMPTS.load(Ordering::Relaxed),
        SUCCESSES.load(Ordering::Relaxed),
    )
}
pub fn dot(a: &Vector, b: &Vector) -> f64 {
    a.iter().zip(b).map(|(x, y)| x * y).sum()
}
fn finite(values: &[f64]) -> Result<(), Error> {
    if values.iter().all(|value| value.is_finite()) {
        Ok(())
    } else {
        Err(Error::Nonfinite)
    }
}
fn state(boundary: f64, mass: &Vector) -> Result<q::State, Error> {
    finite(mass)?;
    if mass.iter().any(|value| *value < 0.0) || (mass.iter().sum::<f64>() - 1.0).abs() > 1e-9 {
        return Err(Error::Probability);
    }
    let result = q::State {
        boundary: [boundary; q::CELLS],
        active: [std::array::from_fn(|j| mass[j]); q::CELLS],
        age: [std::array::from_fn(|j| mass[q::ACTIVE + j]); q::CELLS],
        escape: [mass[ESCAPE]; q::CELLS],
    };
    result.validate()?;
    Ok(result)
}
fn flatten(state: &q::State) -> Vector {
    std::array::from_fn(|j| match j {
        0..40 => state.active[0][j],
        40..48 => state.age[0][j - q::ACTIVE],
        _ => state.escape[0],
    })
}
fn primal(boundary: f64, velocity: f64, mass: &Vector) -> Result<(q::State, f64), Error> {
    let before = state(boundary, mass)?;
    ATTEMPTS.fetch_add(1, Ordering::Relaxed);
    let (after, events) = q::law_step(&before, [velocity; q::CELLS])?;
    SUCCESSES.fetch_add(1, Ordering::Relaxed);
    Ok((after, events[0]))
}

/// A step's source-time present-valued running cost and two end-time fees.
/// The running array includes any explicitly chosen age/escape occupancy cost.
#[derive(Clone, Debug)]
pub struct StepCost {
    pub running_present: Vector,
    pub lower_hit_end: f64,
    pub escape_entry_end: f64,
}
impl StepCost {
    pub fn zero() -> Self {
        Self {
            running_present: [0.0; STATES],
            lower_hit_end: 0.0,
            escape_entry_end: 0.0,
        }
    }
    fn validate(&self) -> Result<(), Error> {
        finite(&self.running_present)?;
        finite(&[self.lower_hit_end, self.escape_entry_end])
    }
}
#[derive(Clone, Debug)]
pub struct Flow {
    pub mass: Vector,
    pub lower_hit: f64,
    pub escape_entry: f64,
}
/// Immutable conditional matrix. columns[source][destination] is obtained only
/// from original law_step basis calls, never from a copied rate/reset formula.
#[derive(Clone, Debug)]
pub struct Kernel {
    boundary: f64,
    next_boundary: f64,
    velocity: f64,
    columns: [Vector; STATES],
    lower: Vector,
    escape_entry: Vector,
}
impl Kernel {
    pub fn new(boundary: f64, velocity: f64) -> Result<Self, Error> {
        let mut kernel = Self {
            boundary,
            next_boundary: boundary,
            velocity,
            columns: [[0.0; STATES]; STATES],
            lower: [0.0; STATES],
            escape_entry: [0.0; STATES],
        };
        for source in 0..STATES {
            let mut basis = [0.0; STATES];
            basis[source] = 1.0;
            let (next, lower) = primal(boundary, velocity, &basis)?;
            let column = flatten(&next);
            finite(&column)?;
            if column.iter().any(|value| *value < 0.0)
                || (column.iter().sum::<f64>() - 1.0).abs() > 1e-12
            {
                return Err(Error::InvalidColumn);
            }
            kernel.next_boundary = next.boundary[0];
            kernel.columns[source] = column;
            kernel.lower[source] = lower;
            kernel.escape_entry[source] = if source == ESCAPE {
                0.0
            } else {
                column[ESCAPE]
            };
        }
        Ok(kernel)
    }
    pub fn columns(&self) -> &[Vector; STATES] {
        &self.columns
    }
    pub fn lower_marks(&self) -> &Vector {
        &self.lower
    }
    pub fn escape_marks(&self) -> &Vector {
        &self.escape_entry
    }
    pub fn next_boundary(&self) -> f64 {
        self.next_boundary
    }
    /// Calls original law_step for the probability update. Escape entry uses
    /// its basis-derived mark, avoiding cancellation in escaped_after-before.
    pub fn forward(&self, mass: &Vector) -> Result<Flow, Error> {
        let (next, lower_hit) = primal(self.boundary, self.velocity, mass)?;
        let escape_entry = dot(&self.escape_entry, mass);
        finite(&[lower_hit, escape_entry])?;
        Ok(Flow {
            mass: flatten(&next),
            lower_hit,
            escape_entry,
        })
    }
    /// A value transpose, not a parameter or controller pullback.
    pub fn continuation_values(&self, next: &Vector) -> Result<Vector, Error> {
        finite(next)?;
        let result = std::array::from_fn(|source| dot(&self.columns[source], next));
        finite(&result)?;
        Ok(result)
    }
    pub fn backward(&self, cost: &StepCost, next: &Vector, beta: f64) -> Result<Vector, Error> {
        cost.validate()?;
        if !beta.is_finite() || beta <= 0.0 || beta > 1.0 {
            return Err(Error::Discount);
        }
        let continuation = self.continuation_values(next)?;
        let result = std::array::from_fn(|source| {
            cost.running_present[source]
                + beta
                    * (continuation[source]
                        + self.lower[source] * cost.lower_hit_end
                        + self.escape_entry[source] * cost.escape_entry_end)
        });
        finite(&result)?;
        Ok(result)
    }
}
#[derive(Clone, Debug)]
pub struct FrozenPath {
    initial_boundary: f64,
    kernels: Vec<Kernel>,
}
#[derive(Clone, Debug)]
pub struct ForwardCost {
    pub value: f64,
    pub final_mass: Vector,
    pub total_lower_hits: f64,
    pub total_escape_entries: f64,
}
impl FrozenPath {
    pub fn new(boundary: f64, velocities: &[f64], scope: Scope) -> Result<Self, Error> {
        match scope {
            Scope::FrozenPath => {}
            Scope::FeedbackBellman | Scope::ParameterGradient => {
                return Err(Error::UnsupportedScope)
            }
        }
        if velocities.len() > MAX_COST_STEPS {
            return Err(Error::Horizon);
        }
        let mut basis = [0.0; STATES];
        basis[0] = 1.0;
        state(boundary, &basis)?;
        let mut current = boundary;
        let mut kernels = Vec::with_capacity(velocities.len());
        for velocity in velocities {
            let kernel = Kernel::new(current, *velocity)?;
            current = kernel.next_boundary();
            kernels.push(kernel);
        }
        Ok(Self {
            initial_boundary: boundary,
            kernels,
        })
    }
    fn validate_costs(
        &self,
        costs: &[StepCost],
        terminal: &Vector,
        beta: f64,
    ) -> Result<(), Error> {
        if costs.len() != self.kernels.len() {
            return Err(Error::Length);
        }
        finite(terminal)?;
        if !beta.is_finite() || beta <= 0.0 || beta > 1.0 {
            return Err(Error::Discount);
        }
        for cost in costs {
            cost.validate()?;
        }
        Ok(())
    }
    pub fn backward(
        &self,
        costs: &[StepCost],
        terminal: Vector,
        beta: f64,
    ) -> Result<Vec<Vector>, Error> {
        self.validate_costs(costs, &terminal, beta)?;
        let mut values = vec![[0.0; STATES]; self.kernels.len() + 1];
        values[self.kernels.len()] = terminal;
        for n in (0..self.kernels.len()).rev() {
            values[n] = self.kernels[n].backward(&costs[n], &values[n + 1], beta)?;
        }
        Ok(values)
    }
    pub fn forward_cost(
        &self,
        initial: Vector,
        costs: &[StepCost],
        terminal: &Vector,
        beta: f64,
    ) -> Result<ForwardCost, Error> {
        self.validate_costs(costs, terminal, beta)?;
        state(self.initial_boundary, &initial)?;
        let mut mass = initial;
        let mut value = 0.0;
        let mut discount = 1.0;
        let mut total_lower_hits = 0.0;
        let mut total_escape_entries = 0.0;
        for (kernel, cost) in self.kernels.iter().zip(costs) {
            let flow = kernel.forward(&mass)?;
            value += discount
                * (dot(&mass, &cost.running_present)
                    + beta
                        * (flow.lower_hit * cost.lower_hit_end
                            + flow.escape_entry * cost.escape_entry_end));
            total_lower_hits += flow.lower_hit;
            total_escape_entries += flow.escape_entry;
            discount *= beta;
            mass = flow.mass;
            finite(&[value, discount, total_lower_hits, total_escape_entries])?;
        }
        value += discount * dot(&mass, terminal);
        finite(&[value])?;
        Ok(ForwardCost {
            value,
            final_mass: mass,
            total_lower_hits,
            total_escape_entries,
        })
    }
}
