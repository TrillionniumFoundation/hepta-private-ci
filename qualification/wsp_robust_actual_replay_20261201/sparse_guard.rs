//! Sparse interval counterpart of the retained residual and shared-action bounds.
//! All input numbers are exact binary64 words; every new arithmetic result is
//! rounded outward. This executable only evaluates frozen policy tables.
use std::fs;
use std::io::Write;
use std::io::{self};

type Result<T> = std::result::Result<T, String>;
#[derive(Clone, Copy, Debug)]
struct Iv {
    lo: f64,
    hi: f64,
}
fn require(ok: bool, msg: &str) -> Result<()> {
    if ok {
        Ok(())
    } else {
        Err(msg.to_owned())
    }
}
fn up(x: f64) -> f64 {
    if x == f64::INFINITY {
        x
    } else if x == 0.0 {
        f64::from_bits(1)
    } else {
        f64::from_bits(if x > 0.0 {
            x.to_bits() + 1
        } else {
            x.to_bits() - 1
        })
    }
}
fn down(x: f64) -> f64 {
    -up(-x)
}
impl Iv {
    const ZERO: Self = Self { lo: 0.0, hi: 0.0 };
    fn point(x: f64) -> Self {
        Self { lo: x, hi: x }
    }
    fn check(self) -> Result<Self> {
        require(
            self.lo.is_finite() && self.hi.is_finite() && self.lo <= self.hi,
            "NONFINITE_OR_REVERSED_INTERVAL",
        )?;
        Ok(self)
    }
    fn add(self, b: Self) -> Result<Self> {
        // Exact zero identity avoids manufacturing mass on structural zero edges.
        if b.lo == 0.0 && b.hi == 0.0 {
            return Ok(self);
        }
        if self.lo == 0.0 && self.hi == 0.0 {
            return Ok(b);
        }
        Self {
            lo: down(self.lo + b.lo),
            hi: up(self.hi + b.hi),
        }
        .check()
    }
    fn sub(self, b: Self) -> Result<Self> {
        if self.lo == self.hi && self.lo == b.lo && b.lo == b.hi {
            return Ok(Self::ZERO);
        }
        self.add(Self {
            lo: -b.hi,
            hi: -b.lo,
        })
    }
    fn mul(self, b: Self) -> Result<Self> {
        if (self.lo == 0.0 && self.hi == 0.0) || (b.lo == 0.0 && b.hi == 0.0) {
            return Ok(Self::ZERO);
        }
        let values = [
            self.lo * b.lo,
            self.lo * b.hi,
            self.hi * b.lo,
            self.hi * b.hi,
        ];
        require(values.iter().all(|x| x.is_finite()), "PRODUCT_OVERFLOW")?;
        Self {
            lo: down(values.iter().copied().fold(f64::INFINITY, f64::min)),
            hi: up(values.iter().copied().fold(f64::NEG_INFINITY, f64::max)),
        }
        .check()
    }
    fn abs_upper(self) -> f64 {
        self.lo.abs().max(self.hi.abs())
    }
    fn intersect(self, b: Self) -> Result<Self> {
        Self {
            lo: self.lo.max(b.lo),
            hi: self.hi.min(b.hi),
        }
        .check()
    }
}
#[derive(Clone)]
struct Edge {
    p: f64,
    to: usize,
    fee: f64,
}
struct State {
    legal: u8,
    terminal: [f64; 6],
    edges: [Vec<Edge>; 3],
}
struct Policy {
    actions: Vec<u8>,
    saved: Vec<f64>,
}
struct Graph {
    root: usize,
    states: Vec<State>,
    policies: Vec<Policy>,
}
struct Reader<'a> {
    raw: &'a [u8],
    at: usize,
}
impl Reader<'_> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N]> {
        let end = self.at.checked_add(N).ok_or("INPUT_OFFSET_OVERFLOW")?;
        let x = self.raw.get(self.at..end).ok_or("TRUNCATED_INPUT")?;
        self.at = end;
        x.try_into().map_err(|_| "INPUT_WIDTH".to_owned())
    }
    fn u32(&mut self) -> Result<usize> {
        Ok(u32::from_le_bytes(self.take()?) as usize)
    }
    fn f64(&mut self) -> Result<f64> {
        let x = f64::from_bits(u64::from_le_bytes(self.take()?));
        require(x.is_finite(), "NONFINITE_INPUT")?;
        Ok(x)
    }
}
fn parse(raw: &[u8]) -> Result<Graph> {
    require(raw.len() <= 16 * 1024 * 1024, "FILE_BUDGET")?;
    let mut r = Reader { raw, at: 0 };
    require(&r.take::<8>()? == b"HWSPDG01", "MAGIC")?;
    let n = r.u32()?;
    require(n > 0 && n <= 20000, "STATE_BUDGET")?;
    let root = r.u32()?;
    require(root < n && r.u32()? == 4, "ROOT_OR_ARM_COUNT")?;
    let mut states = Vec::with_capacity(n);
    let mut edge_count = 0usize;
    for i in 0..n {
        let legal = r.take::<1>()?[0];
        require(legal != 0 && legal < 64, "LEGAL_MASK")?;
        let mut terminal = [0.0; 6];
        for t in &mut terminal {
            *t = r.f64()?;
        }
        let mut edges: [Vec<Edge>; 3] = std::array::from_fn(|_| Vec::new());
        for outgoing in &mut edges {
            let count = r.u32()?;
            edge_count = edge_count.checked_add(count).ok_or("EDGE_COUNT_OVERFLOW")?;
            require(edge_count <= 2000000, "EDGE_BUDGET")?;
            for _ in 0..count {
                let p = r.f64()?;
                let to = r.u32()?;
                let fee = r.f64()?;
                require(
                    p >= 0.0 && fee >= 0.0 && to > i && to < n,
                    "INVALID_DAG_EDGE",
                )?;
                outgoing.push(Edge { p, to, fee });
            }
        }
        states.push(State {
            legal,
            terminal,
            edges,
        });
    }
    let mut policies = Vec::new();
    for _ in 0..4 {
        let mut actions = Vec::with_capacity(n);
        let mut saved = Vec::with_capacity(n);
        for s in &states {
            let a = r.take::<1>()?[0];
            require(a < 6 && (s.legal & (1 << a)) != 0, "ILLEGAL_SAVED_ACTION")?;
            actions.push(a);
            saved.push(r.f64()?);
        }
        policies.push(Policy { actions, saved });
    }
    require(r.at == raw.len(), "TRAILING_INPUT")?;
    Ok(Graph {
        root,
        states,
        policies,
    })
}
fn terminal(action: u8) -> bool {
    action == 0 || action == 4 || action == 5
}
fn probability(edge: &Edge, radius: f64) -> Result<(f64, Iv)> {
    let error = Iv::point(edge.p).mul(Iv::point(radius))?.hi;
    if error == 0.0 {
        return Ok((0.0, Iv::point(edge.p)));
    }
    let range = Iv::point(edge.p).add(Iv {
        lo: -error,
        hi: error,
    })?;
    Ok((
        error,
        Iv {
            lo: range.lo.max(0.0),
            hi: range.hi,
        },
    ))
}
fn envelope(g: &Graph, p: &Policy, radius: f64) -> Result<Vec<f64>> {
    let mut errors = vec![0.0; g.states.len()];
    for i in (0..g.states.len()).rev() {
        let s = &g.states[i];
        let a = p.actions[i];
        let (nominal, perturbation) = if terminal(a) {
            (Iv::point(s.terminal[a as usize]), Iv::point(radius))
        } else {
            let mut nominal = Iv::ZERO;
            let mut perturbation = Iv::ZERO;
            for edge in &s.edges[a as usize - 1] {
                let (dp, range) = probability(edge, radius)?;
                nominal = nominal.add(
                    Iv::point(edge.p).mul(Iv::point(p.saved[edge.to]).sub(Iv::point(edge.fee))?)?,
                )?;
                // Fee uncertainty is induced by the same probability. Fees are fixed.
                let scale = Iv::point(p.saved[edge.to].abs()).add(Iv::point(edge.fee))?;
                perturbation = perturbation
                    .add(Iv::point(dp).mul(scale)?)?
                    .add(Iv::point(range.hi).mul(Iv::point(errors[edge.to]))?)?;
            }
            (nominal, perturbation)
        };
        let residual = nominal.sub(Iv::point(p.saved[i]))?.abs_upper();
        errors[i] = perturbation.add(Iv::point(residual))?.hi;
        require(errors[i] >= 0.0, "NEGATIVE_ERROR")?;
    }
    Ok(errors)
}
fn difference(
    g: &Graph,
    arm: usize,
    radius: f64,
    ce: &[f64],
    ke: &[f64],
) -> Result<(Vec<Iv>, Vec<Iv>)> {
    let c = &g.policies[arm];
    let k = &g.policies[0];
    let n = g.states.len();
    let mut base = vec![Iv::ZERO; n];
    let mut coupled = base.clone();
    for i in (0..n).rev() {
        let gap = Iv::point(c.saved[i]).sub(Iv::point(k.saved[i]))?;
        let error = Iv::point(ce[i]).add(Iv::point(ke[i]))?.hi;
        base[i] = gap.add(Iv {
            lo: -error,
            hi: error,
        })?;
        if c.actions[i] == k.actions[i] {
            let a = c.actions[i];
            let mut propagated = Iv::ZERO;
            if !terminal(a) {
                for edge in &g.states[i].edges[a as usize - 1] {
                    propagated =
                        propagated.add(probability(edge, radius)?.1.mul(coupled[edge.to])?)?;
                }
            }
            coupled[i] = base[i].intersect(propagated)?;
        } else {
            coupled[i] = base[i];
        }
    }
    Ok((base, coupled))
}
fn decision(iv: Iv) -> &'static str {
    if iv.lo > 0.0 {
        "STRICT_IMPROVEMENT"
    } else if iv.lo == 0.0 {
        "NONINFERIOR"
    } else if iv.hi < 0.0 {
        "STRICT_REGRESSION"
    } else {
        "INCONCLUSIVE"
    }
}
fn main_run() -> Result<()> {
    let args: Vec<String> = std::env::args().collect();
    require(args.len() == 2, "USAGE: sparse_guard INPUT.bin")?;
    let raw = fs::read(&args[1]).map_err(|e| e.to_string())?;
    let g = parse(&raw)?;
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    let radii = [0.0, 1.0 / 1048576.0, 1.0 / 4096.0, 1.0 / 256.0];
    for radius in radii {
        let keep_errors = envelope(&g, &g.policies[0], radius)?;
        for arm in 0..4 {
            let errors = if arm == 0 {
                keep_errors.clone()
            } else {
                envelope(&g, &g.policies[arm], radius)?
            };
            let (base, coupled) = difference(&g, arm, radius, &errors, &keep_errors)?;
            let root = coupled[g.root];
            write!(
                out,
                "{{\"radius\":{radius:?},\"arm\":{arm},\"root\":{},\"decision\":\"{}\",\"rows\":[",
                g.root,
                decision(root)
            )
            .map_err(|e| e.to_string())?;
            for i in 0..g.states.len() {
                if i != 0 {
                    write!(out, ",").map_err(|e| e.to_string())?;
                }
                write!(
                    out,
                    "[{},{},{},{},{},{}]",
                    base[i].lo, base[i].hi, coupled[i].lo, coupled[i].hi, errors[i], keep_errors[i]
                )
                .map_err(|e| e.to_string())?;
            }
            writeln!(out, "]}}").map_err(|e| e.to_string())?;
            out.flush().map_err(|e| e.to_string())?;
        }
    }
    Ok(())
}
fn main() {
    if let Err(e) = main_run() {
        eprintln!("{e}");
        std::process::exit(1);
    }
}
