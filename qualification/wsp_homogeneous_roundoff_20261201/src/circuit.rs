//! Pointwise error propagation for an explicit ordered floating-word circuit.
use crate::Error;
use crate::Result;
use crate::Work;
use crate::dyadic::Dyadic;
use crate::machine::Format;
use crate::machine::Observation;
use crate::machine::Op;
use crate::machine::Word;
use crate::machine::check_mxcsr;
use crate::machine::observe_mxcsr;
use crate::machine::operation;
use std::cmp::Ordering;

pub const MAX_NODES: usize = 256;
pub const MAX_INPUTS: usize = 32;
pub const MAX_TERMS: usize = 16;

#[derive(Clone, Debug)]
pub struct Encoded {
    pub ideal: Dyadic,
    pub word: Word,
}
#[derive(Clone, Debug)]
pub struct Term {
    pub node: usize,
    pub coefficient: Encoded,
}
#[derive(Clone, Debug)]
pub enum Node {
    Input(usize),
    Constant(Encoded),
    /// Start at +0; multiply then add each term in vector order.
    /// A bias must be an explicit constant/term.
    Linear(Vec<Term>),
    Add(usize, usize),
    Subtract(usize, usize),
    Relu(usize),
}
#[derive(Clone, Debug)]
pub struct Program {
    pub format: Format,
    pub nodes: Vec<Node>,
}
impl Program {
    /// Exactly sub(y,x), ReLU, add(x,ReLU), each evaluated separately.
    pub fn append_max(&mut self, x: usize, y: usize) -> Result<usize> {
        let n = self.nodes.len();
        if x >= n || y >= n || n.checked_add(3).ok_or(Error::Capacity)? > MAX_NODES {
            return Err(Error::Invalid("max arguments or node cap"));
        }
        self.nodes.push(Node::Subtract(y, x));
        self.nodes.push(Node::Relu(n));
        self.nodes.push(Node::Add(x, n + 1));
        Ok(n + 2)
    }
    fn validate(&self, inputs: &[Encoded]) -> Result<()> {
        if self.nodes.is_empty() || self.nodes.len() > MAX_NODES || inputs.len() > MAX_INPUTS {
            return Err(Error::Invalid("program dimensions"));
        }
        for input in inputs {
            if input.word.format() != self.format {
                return Err(Error::Invalid("input format"));
            }
            input.word.exact()?;
        }
        for (i, node) in self.nodes.iter().enumerate() {
            let prior = |j: usize| {
                if j < i {
                    Ok(())
                } else {
                    Err(Error::Invalid("forward circuit edge"))
                }
            };
            match node {
                Node::Input(j) => {
                    if *j >= inputs.len() {
                        return Err(Error::Invalid("input index"));
                    }
                }
                Node::Constant(c) => {
                    if c.word.format() != self.format {
                        return Err(Error::Invalid("constant format"));
                    }
                    c.word.exact()?;
                }
                Node::Linear(terms) => {
                    if terms.len() > MAX_TERMS {
                        return Err(Error::Invalid("linear term cap"));
                    }
                    for t in terms {
                        prior(t.node)?;
                        if t.coefficient.word.format() != self.format {
                            return Err(Error::Invalid("coefficient format"));
                        }
                        t.coefficient.word.exact()?;
                    }
                }
                Node::Add(a, b) | Node::Subtract(a, b) => {
                    prior(*a)?;
                    prior(*b)?;
                }
                Node::Relu(a) => prior(*a)?,
            }
        }
        Ok(())
    }
}

/// Private constructor: a caller-provided error bound is not a produced certificate.
#[derive(Clone, Debug)]
pub struct BoundedValue {
    ideal: Dyadic,
    magnitude: Dyadic,
    word: Word,
    error: Dyadic,
}
impl BoundedValue {
    pub fn ideal(&self) -> &Dyadic {
        &self.ideal
    }
    pub fn magnitude(&self) -> &Dyadic {
        &self.magnitude
    }
    pub fn word(&self) -> Word {
        self.word
    }
    pub fn error(&self) -> &Dyadic {
        &self.error
    }
    fn checked(ideal: Dyadic, word: Word, error: Dyadic, work: &mut Work) -> Result<Self> {
        if error.is_negative() {
            return Err(Error::Invalid("negative error bound"));
        }
        let actual = word.exact()?;
        let discrepancy = actual.sub(&ideal, work)?.abs();
        if discrepancy.cmp(&error, work)? == Ordering::Greater {
            return Err(Error::RoundingPremise);
        }
        Ok(Self {
            magnitude: ideal.abs(),
            ideal,
            word,
            error,
        })
    }
    fn from_encoding(value: &Encoded, work: &mut Work) -> Result<Self> {
        let error = value.word.exact()?.sub(&value.ideal, work)?.abs();
        Self::checked(value.ideal.clone(), value.word, error, work)
    }
}
#[derive(Clone, Debug, Default)]
pub struct Prefix {
    pub before_mxcsr: Option<u32>,
    pub after_mxcsr: Option<u32>,
    pub active_node: Option<usize>,
    pub node_attempts: Vec<usize>,
    pub values: Vec<BoundedValue>,
    pub observations: Vec<Observation>,
    pub complete: bool,
}
#[derive(Clone, Debug)]
pub struct CertifiedPoint {
    format: Format,
    values: Vec<BoundedValue>,
    before_mxcsr: u32,
    after_mxcsr: u32,
}
impl CertifiedPoint {
    pub fn format(&self) -> Format {
        self.format
    }
    pub fn value(&self, index: usize) -> Result<&BoundedValue> {
        self.values
            .get(index)
            .ok_or(Error::Invalid("output node index"))
    }
    pub fn len(&self) -> usize {
        self.values.len()
    }
    pub fn is_empty(&self) -> bool {
        self.values.is_empty()
    }
    pub fn mxcsr_observations(&self) -> (u32, u32) {
        (self.before_mxcsr, self.after_mxcsr)
    }
}
fn product_error(c: &Encoded, x: &BoundedValue, format: Format, work: &mut Work) -> Result<Dyadic> {
    let rho = c.word.exact()?.sub(&c.ideal, work)?.abs();
    let abs_w_rho = c.ideal.abs().add(&rho, work)?;
    let term1 = abs_w_rho.mul(&x.error, work)?;
    let term2 = rho.mul(&x.magnitude, work)?;
    let amplitude = x.magnitude.add(&x.error, work)?;
    let product = abs_w_rho.mul(&amplitude, work)?;
    let round = format.unit_roundoff()?.mul(&product, work)?;
    term1
        .add(&term2, work)?
        .add(&round, work)?
        .add(&format.eta()?, work)
}
fn add_error(
    a: &BoundedValue,
    b: &BoundedValue,
    format: Format,
    work: &mut Work,
) -> Result<Dyadic> {
    let inherited = a.error.add(&b.error, work)?;
    let magnitude = a.magnitude.add(&b.magnitude, work)?.add(&inherited, work)?;
    let round = format.unit_roundoff()?.mul(&magnitude, work)?;
    inherited.add(&round, work)?.add(&format.eta()?, work)
}
fn linear(
    terms: &[Term],
    values: &[BoundedValue],
    format: Format,
    work: &mut Work,
    observations: &mut Vec<Observation>,
) -> Result<BoundedValue> {
    let mut ideal = Dyadic::zero();
    let mut observed = Word::zero(format);
    let mut error = Dyadic::zero();
    let mut ideal_absolute_sum = Dyadic::zero();
    let one_plus_u = Dyadic::one().add(&format.unit_roundoff()?, work)?;
    for term in terms {
        let x = &values[term.node];
        let exact_product = term.coefficient.ideal.mul(&x.ideal, work)?;
        let c = product_error(&term.coefficient, x, format, work)?;
        let p = operation(
            Op::Multiply,
            term.coefficient.word,
            Some(x.word),
            work,
            observations,
        )?;
        // The product word is already retained and is this distinct add's input.
        observed = operation(Op::Add, observed, Some(p), work, observations)?;
        ideal = ideal.add(&exact_product, work)?;
        let term_magnitude = term.coefficient.ideal.abs().mul(&x.magnitude, work)?;
        ideal_absolute_sum = ideal_absolute_sum.add(&term_magnitude, work)?;
        let previous_plus_c = error.add(&c, work)?;
        let propagated = one_plus_u.mul(&previous_plus_c, work)?;
        let round = format.unit_roundoff()?.mul(&ideal_absolute_sum, work)?;
        error = propagated.add(&round, work)?.add(&format.eta()?, work)?;
    }
    BoundedValue::checked(ideal, observed, error, work)
}
pub fn evaluate(
    program: &Program,
    inputs: &[Encoded],
    work: &mut Work,
    prefix: &mut Prefix,
) -> Result<CertifiedPoint> {
    if prefix.before_mxcsr.is_some()
        || prefix.after_mxcsr.is_some()
        || prefix.active_node.is_some()
        || !prefix.node_attempts.is_empty()
        || !prefix.values.is_empty()
        || !prefix.observations.is_empty()
        || prefix.complete
    {
        return Err(Error::Invalid("fresh evaluation prefix required"));
    }
    program.validate(inputs)?;
    let before = observe_mxcsr()?;
    prefix.before_mxcsr = Some(before);
    check_mxcsr(before)?;
    for (i, node) in program.nodes.iter().enumerate() {
        prefix.active_node = Some(i);
        prefix.node_attempts.push(i);
        work.charge("circuit_node_attempt", 1)?;
        let value = match node {
            Node::Input(j) => BoundedValue::from_encoding(&inputs[*j], work)?,
            Node::Constant(c) => BoundedValue::from_encoding(c, work)?,
            Node::Linear(terms) => linear(
                terms,
                &prefix.values,
                program.format,
                work,
                &mut prefix.observations,
            )?,
            Node::Add(a, b) | Node::Subtract(a, b) => {
                let x = &prefix.values[*a];
                let y = &prefix.values[*b];
                let op = if matches!(node, Node::Add(..)) {
                    Op::Add
                } else {
                    Op::Subtract
                };
                let ideal = if op == Op::Add {
                    x.ideal.add(&y.ideal, work)?
                } else {
                    x.ideal.sub(&y.ideal, work)?
                };
                let error = add_error(x, y, program.format, work)?;
                let word = operation(op, x.word, Some(y.word), work, &mut prefix.observations)?;
                BoundedValue::checked(ideal, word, error, work)?
            }
            Node::Relu(a) => {
                let x = &prefix.values[*a];
                let word = operation(Op::Relu, x.word, None, work, &mut prefix.observations)?;
                BoundedValue::checked(x.ideal.relu(), word, x.error.clone(), work)?
            }
        };
        prefix.values.push(value);
    }
    let after = observe_mxcsr()?;
    prefix.after_mxcsr = Some(after);
    check_mxcsr(after)?;
    // Sticky arithmetic flags may change, mode/mask bits may not.
    if before & 0xffc0 != after & 0xffc0 {
        return Err(Error::Environment);
    }
    work.charge("circuit_final_admission", 1)?;
    let result = CertifiedPoint {
        format: program.format,
        values: prefix.values.clone(),
        before_mxcsr: before,
        after_mxcsr: after,
    };
    prefix.active_node = None;
    prefix.complete = true;
    Ok(result)
}
