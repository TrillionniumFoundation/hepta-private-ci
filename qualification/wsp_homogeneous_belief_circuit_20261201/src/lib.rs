//! Explicit two-mass homogeneous affine/ReLU prototype, not a Hepta runtime profile.
//! No floats, random draws, checkpoint readers, optimizer, or production authority.
pub mod rational;
pub use rational::Error;
pub use rational::Rat;
pub use rational::Result;
pub use rational::Work;
use std::cmp::Ordering;

pub const STOP: usize = 0;
pub const WAIT: usize = 1;
pub const READ: usize = 2;
pub const REPAIR: usize = 3;
pub const SUBMIT_0: usize = 4;
pub const SUBMIT_1: usize = 5;
pub type Matrix = [[Rat; 3]; 3];

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Pending {
    pub source_tick: usize,
    pub due_tick: usize,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Observation {
    pub source_tick: usize,
    pub due_tick: usize,
    pub symbol: usize,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct State {
    pub tick: usize,
    pub budget: usize,
    pub broken: bool,
    pub pending: Option<Pending>,
    pub elapsed: Rat,
    pub charges: Rat,
    pub history: Vec<Observation>,
}
impl State {
    pub fn initial() -> Self {
        Self {
            tick: 0,
            budget: 1,
            broken: false,
            pending: None,
            elapsed: Rat::ZERO,
            charges: Rat::ZERO,
            history: Vec::new(),
        }
    }
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Completion {
    None,
    Failure,
    Symbol(usize),
}

#[derive(Clone, Debug)]
pub struct Model {
    pub transition: Vec<[[Rat; 2]; 2]>, // T[source][destination]
    pub emission: Vec<[[Rat; 2]; 2]>,   // e[physical class][observed symbol]
    pub delay: Vec<usize>,
    pub read_fee: Vec<Rat>,
    pub duration: Vec<Rat>,
    pub latency_price: Rat,
    pub repair_price: Rat,
    pub failure: Rat,
}
impl Model {
    pub fn deadline(&self) -> usize {
        self.transition.len()
    }
    pub fn admit(&self, w: &mut Work) -> Result<()> {
        w.charge("model_admission_attempts")?;
        let n = self.deadline();
        if !(1..=2).contains(&n)
            || self.emission.len() != n
            || self.delay.len() != n
            || self.read_fee.len() != n
            || self.duration.len() != n
        {
            return Err(Error::Invalid(
                "only bounded two-class, one/two-tick public models",
            ));
        }
        if !self.failure.nonnegative()
            || self.failure.cmp(Rat::ONE, w)? == Ordering::Greater
            || !self.latency_price.nonnegative()
            || !self.repair_price.nonnegative()
        {
            return Err(Error::Invalid(
                "nonnegative fees and failure in [0,1] required",
            ));
        }
        for t in 0..n {
            if ![1, 2].contains(&self.delay[t])
                || !self.duration[t].positive()
                || !self.read_fee[t].nonnegative()
            {
                return Err(Error::Invalid("public tick contract"));
            }
            for i in 0..2 {
                for j in 0..2 {
                    if !self.transition[t][i][j].nonnegative()
                        || !self.emission[t][i][j].nonnegative()
                    {
                        return Err(Error::Invalid("negative map coefficient"));
                    }
                }
            }
        }
        // Deliberately no exact stochastic row-sum assumption.
        Ok(())
    }
    pub fn admit_state(&self, s: &State) -> Result<()> {
        if s.tick > self.deadline()
            || s.budget > 1
            || !s.charges.nonnegative()
            || !s.elapsed.nonnegative()
            || s.history.len() > 1
        {
            return Err(Error::Invalid("complete controller state bound"));
        }
        if let Some(p) = &s.pending {
            if s.broken
                || p.source_tick >= s.tick
                || p.due_tick <= s.tick
                || p.due_tick > self.deadline()
            {
                return Err(Error::Invalid("pending/sensor invariant"));
            }
        }
        for o in &s.history {
            if o.symbol > 1 || o.source_tick >= o.due_tick || o.due_tick > s.tick {
                return Err(Error::Invalid("noncausal history"));
            }
        }
        Ok(())
    }
    pub fn legal(&self, s: &State) -> [bool; 6] {
        let before = s.tick < self.deadline();
        let read = before
            && s.budget > 0
            && !s.broken
            && s.pending.is_none()
            && s.tick + self.delay[s.tick] <= self.deadline();
        [true, before, read, before && s.broken, true, true]
    }
}

#[derive(Clone, Debug)]
pub struct Branch {
    pub after: State,
    pub completion: Completion,
    pub map: Matrix,
    pub fee: Rat,
}

pub fn branches(model: &Model, state: &State, action: usize, w: &mut Work) -> Result<Vec<Branch>> {
    w.charge("controller_branch_attempts")?;
    model.admit_state(state)?;
    if !(WAIT..=REPAIR).contains(&action) || !model.legal(state)[action] {
        return Err(Error::Invalid("legal continuation required"));
    }
    let t = state.tick;
    let mut advanced = state.clone();
    if action == READ {
        advanced.budget = advanced.budget.checked_sub(1).ok_or(Error::Overflow)?;
        advanced.pending = Some(Pending {
            source_tick: t,
            due_tick: t + model.delay[t],
        });
        advanced.charges = advanced.charges.add(model.read_fee[t], w)?;
    } else if action == REPAIR {
        advanced.broken = false;
        advanced.charges = advanced.charges.add(model.repair_price, w)?;
    }
    advanced.tick += 1;
    advanced.elapsed = advanced.elapsed.add(model.duration[t], w)?;
    advanced.charges = advanced
        .charges
        .add(model.latency_price.mul(model.duration[t], w)?, w)?;
    // The full stored charge prefix is retained; derive the exact edge fee from it.
    let fee = advanced.charges.sub(state.charges, w)?;
    let due = advanced
        .pending
        .as_ref()
        .is_some_and(|p| p.due_tick == advanced.tick);
    let completions = if due {
        vec![
            Completion::Failure,
            Completion::Symbol(0),
            Completion::Symbol(1),
        ]
    } else {
        vec![Completion::None]
    };
    let mut result = Vec::new();
    for completion in completions {
        w.charge("branch_map_attempts")?;
        let mut after = advanced.clone();
        let mut map = [[Rat::ZERO; 3]; 3];
        match completion {
            Completion::None => {
                for j in 0..2 {
                    for i in 0..2 {
                        map[j][i] = model.transition[t][i][j];
                    }
                }
                map[2][2] = Rat::ONE;
            }
            Completion::Failure => {
                for j in 0..2 {
                    for i in 0..2 {
                        map[j][i] = model.failure.mul(model.transition[t][i][j], w)?;
                    }
                }
                map[2][2] = model.failure;
                after.pending = None;
                after.broken = true;
            }
            Completion::Symbol(y) => {
                let scale = Rat::ONE.sub(model.failure, w)?;
                for j in 0..2 {
                    let emission = scale.mul(model.emission[t][j][y], w)?;
                    for i in 0..2 {
                        map[j][i] = emission.mul(model.transition[t][i][j], w)?;
                    }
                }
                for i in 0..2 {
                    map[2][i] = map[0][i].add(map[1][i], w)?;
                }
                let request = after
                    .pending
                    .take()
                    .ok_or(Error::Invalid("missing due request"))?;
                after.history.push(Observation {
                    source_tick: request.source_tick,
                    due_tick: t + 1,
                    symbol: y,
                });
            }
        }
        model.admit_state(&after)?;
        result.push(Branch {
            after,
            completion,
            map,
            fee,
        });
    }
    Ok(result)
}

#[derive(Clone, Debug)]
pub enum Node {
    Input(usize),
    Linear(Vec<(usize, Rat)>),
    Relu(usize),
}
#[derive(Clone, Debug)]
pub struct Outputs {
    pub q: [Option<usize>; 6],
    pub value: usize,
}
#[derive(Clone, Debug)]
pub struct Site {
    pub state: State,
    pub inputs: [usize; 3],
    pub outputs: Outputs,
}
#[derive(Clone, Debug)]
pub struct Edge {
    pub before: State,
    pub action: usize,
    pub branch: Branch,
    pub child_inputs: [usize; 3],
}
#[derive(Clone, Debug, Default)]
pub struct Program {
    pub nodes: Vec<Node>,
    pub sites: Vec<Site>,
    pub edges: Vec<Edge>,
    pub root: Option<Outputs>,
    pub started: bool,
    pub complete: bool,
    pub site_calls_started: u64,
}
pub struct Compiler {
    pub model: Model,
    pub program: Program,
}
impl Compiler {
    pub fn new(model: Model) -> Self {
        Self {
            model,
            program: Program::default(),
        }
    }
    fn emit(&mut self, node: Node, w: &mut Work) -> Result<usize> {
        w.charge("compile_node_attempts")?;
        if self.program.nodes.len() >= 4096 {
            return Err(Error::Invalid("node cap"));
        }
        let index = self.program.nodes.len();
        match &node {
            Node::Input(i) if *i > 2 => return Err(Error::Invalid("input index")),
            Node::Linear(terms) if terms.len() > 3 || terms.iter().any(|(i, _)| *i >= index) => {
                return Err(Error::Invalid("linear topological references"));
            }
            Node::Relu(i) if *i >= index => {
                return Err(Error::Invalid("relu topological reference"));
            }
            _ => {}
        }
        self.program.nodes.push(node);
        Ok(index)
    }
    fn linear(&mut self, input: [usize; 3], row: [Rat; 3], w: &mut Work) -> Result<usize> {
        self.emit(
            Node::Linear((0..3).map(|i| (input[i], row[i])).collect()),
            w,
        )
    }
    fn max_value(&mut self, left: usize, right: usize, w: &mut Work) -> Result<usize> {
        let minus_one = Rat::ONE.neg(w)?;
        let difference = self.emit(Node::Linear(vec![(right, Rat::ONE), (left, minus_one)]), w)?;
        let relu = self.emit(Node::Relu(difference), w)?;
        self.emit(Node::Linear(vec![(left, Rat::ONE), (relu, Rat::ONE)]), w)
    }
    fn compile_site(&mut self, state: &State, input: [usize; 3], w: &mut Work) -> Result<Outputs> {
        w.charge("compile_site_attempts")?;
        self.program.site_calls_started = self
            .program
            .site_calls_started
            .checked_add(1)
            .ok_or(Error::Overflow)?;
        if self.program.site_calls_started > 128 {
            return Err(Error::Invalid("site cap"));
        }
        self.model.admit_state(state)?;
        let legal = self.model.legal(state);
        let mut g = [Rat::ZERO, Rat::ONE];
        // Pull the deadline mask back through every remaining transition, in order.
        for t in (state.tick..self.model.deadline()).rev() {
            let mut next = [Rat::ZERO; 2];
            for (i, value) in next.iter_mut().enumerate() {
                for (j, coefficient) in g.iter().enumerate() {
                    *value = value.add(self.model.transition[t][i][j].mul(*coefficient, w)?, w)?;
                }
            }
            g = next;
        }
        let two = Rat::new(2, 1)?;
        let positive = [two.mul(g[0], w)?, two.mul(g[1], w)?, Rat::ONE.neg(w)?];
        let negative = [positive[0].neg(w)?, positive[1].neg(w)?, Rat::ONE];
        let mut q = [None; 6];
        q[STOP] = Some(self.emit(Node::Linear(Vec::new()), w)?);
        q[SUBMIT_0] = Some(self.linear(input, negative, w)?);
        q[SUBMIT_1] = Some(self.linear(input, positive, w)?);
        for action in WAIT..=REPAIR {
            if !legal[action] {
                continue;
            }
            let outgoing = branches(&self.model, state, action, w)?;
            let mut pieces = Vec::new();
            for branch in outgoing {
                let mut child_inputs = [0; 3];
                for (j, id) in child_inputs.iter_mut().enumerate() {
                    *id = self.linear(input, branch.map[j], w)?;
                }
                // Every call is expanded with its actual mapped input. No function-key cache.
                self.program.edges.push(Edge {
                    before: state.clone(),
                    action,
                    branch: branch.clone(),
                    child_inputs,
                });
                let child = self.compile_site(&branch.after, child_inputs, w)?;
                let fee_term = branch.fee.neg(w)?;
                pieces.push((
                    self.emit(
                        Node::Linear(vec![(child.value, Rat::ONE), (child_inputs[2], fee_term)]),
                        w,
                    )?,
                    Rat::ONE,
                ));
            }
            q[action] = Some(self.emit(Node::Linear(pieces), w)?);
        }
        let mut value = q[STOP].ok_or(Error::Invalid("STOP missing"))?;
        for id in q.iter().skip(1).flatten() {
            value = self.max_value(value, *id, w)?;
        }
        let outputs = Outputs { q, value };
        self.program.sites.push(Site {
            state: state.clone(),
            inputs: input,
            outputs: outputs.clone(),
        });
        Ok(outputs)
    }
    pub fn compile_once(&mut self, state: State, w: &mut Work) -> Result<()> {
        if self.program.started {
            return Err(Error::Invalid("compiler already attempted"));
        }
        self.program.started = true;
        self.model.admit(w)?;
        self.model.admit_state(&state)?;
        let mut input = [0; 3];
        for (i, id) in input.iter_mut().enumerate() {
            *id = self.emit(Node::Input(i), w)?;
        }
        let outputs = self.compile_site(&state, input, w)?;
        self.program.root = Some(outputs);
        self.program.complete = true; // Last mutation after all fallible compilation.
        Ok(())
    }
}

#[derive(Clone, Debug, Default)]
pub struct Trace {
    pub values: Vec<Rat>,
    pub started: bool,
    pub complete: bool,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Evaluation {
    pub q: [Option<Rat>; 6],
    pub value: Rat,
    pub action: usize,
}
impl Program {
    pub fn evaluate_once(
        &self,
        z: [Rat; 3],
        w: &mut Work,
        trace: &mut Trace,
    ) -> Result<Evaluation> {
        if !self.complete || trace.started || !trace.values.is_empty() || trace.complete {
            return Err(Error::Invalid("complete program and unused trace required"));
        }
        trace.started = true;
        if z.iter().any(|x| !x.nonnegative()) || (z[2].zero() && (!z[0].zero() || !z[1].zero())) {
            return Err(Error::Invalid("homogeneous cone"));
        }
        for (index, node) in self.nodes.iter().enumerate() {
            w.charge("forward_node_attempts")?;
            let value = match node {
                Node::Input(i) => *z.get(*i).ok_or(Error::Invalid("input index"))?,
                Node::Linear(terms) => {
                    let mut sum = Rat::ZERO;
                    for (id, weight) in terms {
                        if *id >= index {
                            return Err(Error::Invalid("noncausal node"));
                        }
                        sum = sum.add(trace.values[*id].mul(*weight, w)?, w)?;
                    }
                    sum
                }
                Node::Relu(id) => {
                    if *id >= index {
                        return Err(Error::Invalid("noncausal relu"));
                    }
                    if trace.values[*id].nonnegative() {
                        trace.values[*id]
                    } else {
                        Rat::ZERO
                    }
                }
            };
            trace.values.push(value); // Preserve all returned successful node values on failure.
        }
        let root = self.root.as_ref().ok_or(Error::Invalid("missing root"))?;
        let mut q = [None; 6];
        let mut chosen: Option<usize> = None;
        for (action, id) in root.q.iter().enumerate() {
            if let Some(id) = id {
                let value = *trace
                    .values
                    .get(*id)
                    .ok_or(Error::Invalid("root output index"))?;
                q[action] = Some(value);
                if chosen.is_none()
                    || value.cmp(q[chosen.unwrap()].unwrap(), w)? == Ordering::Greater
                {
                    chosen = Some(action);
                }
            }
        }
        let action = chosen.ok_or(Error::Invalid("no legal output"))?;
        let value = *trace
            .values
            .get(root.value)
            .ok_or(Error::Invalid("root value index"))?;
        if q[action] != Some(value) {
            return Err(Error::Invalid("ReLU max / argmax mismatch"));
        }
        trace.complete = true; // No later fallible arithmetic or ledger operation.
        Ok(Evaluation { q, value, action })
    }
}

#[cfg(test)]
mod controls;
#[cfg(test)]
mod reference;
