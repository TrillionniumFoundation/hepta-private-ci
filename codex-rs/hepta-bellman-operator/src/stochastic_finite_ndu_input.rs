use super::Action;
use super::Graph;
use super::Node;
use super::Outcome;
use super::StochasticFiniteNduErrorV1 as E;
use super::tick;
use crate::MomentNduParametersV1;
use crate::MomentNduProfileV1;
use crate::WorkControlV1;
use codex_hepta_types::Digest32;

const SCALE: u64 = 10_000_000_000;
const MAX_TICKS: u64 = 40_000_000_000;

struct Reader<'a, 'c> {
    lines: std::str::Lines<'a>,
    control: &'c WorkControlV1,
    completed: &'c mut u64,
}
impl<'a> Reader<'a, '_> {
    fn row(&mut self, tag: &str, count: usize) -> Result<Vec<&'a str>, E> {
        tick(self.control, self.completed)?;
        let line = self.lines.next().ok_or(E::InvalidInput("missing record"))?;
        if line.len() > 512 {
            return Err(E::InvalidInput("line bound"));
        }
        let fields: Vec<_> = line.split('\t').collect();
        if fields.len() != count || fields[0] != tag {
            return Err(E::InvalidInput("record shape"));
        }
        Ok(fields)
    }
}

fn integer(word: &str) -> Result<u64, E> {
    if word.is_empty()
        || !word.bytes().all(|b| b.is_ascii_digit())
        || (word.len() > 1 && word.starts_with('0'))
    {
        return Err(E::InvalidInput("noncanonical unsigned integer"));
    }
    word.parse()
        .map_err(|_| E::InvalidInput("integer overflow"))
}
fn index(word: &str) -> Result<usize, E> {
    usize::try_from(integer(word)?).map_err(|_| E::InvalidInput("index overflow"))
}
fn word64(word: &str) -> Result<u64, E> {
    if word.len() != 16
        || !word
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err(E::InvalidInput("noncanonical profile word"));
    }
    u64::from_str_radix(word, 16).map_err(|_| E::InvalidInput("profile word"))
}

/// Exact comparison of ticks/SCALE with the binary64 real represented by bound.
fn admitted(ticks: u64, bound: f64) -> bool {
    if ticks > MAX_TICKS || !bound.is_finite() || bound < 0.0 {
        return false;
    }
    if ticks == 0 || bound >= 4.0 {
        return true;
    }
    if bound == 0.0 {
        return false;
    }
    let bits = bound.to_bits();
    let exponent = ((bits >> 52) & 0x7ff) as i32;
    let fraction = bits & ((1_u64 << 52) - 1);
    let (mantissa, power) = if exponent == 0 {
        (fraction, -1074)
    } else {
        (fraction | (1_u64 << 52), exponent - 1075)
    };
    let shift = (-power) as u32;
    if shift >= 128 {
        return false;
    }
    let left = u128::from(ticks).checked_mul(1_u128 << shift);
    left.is_some_and(|value| value <= u128::from(SCALE) * u128::from(mantissa))
}

fn negative_ticks(ticks: u64, bound: f64) -> Result<[f64; 2], E> {
    if !admitted(ticks, bound) {
        return Err(E::InvalidInput("tick value outside admitted domain"));
    }
    if ticks == 0 {
        return Ok([0.0, 0.0]);
    }
    // Both integer operands are exactly representable; only this division rounds.
    let value = -(ticks as f64 / SCALE as f64);
    Ok([value.next_down().max(-bound), value.next_up().min(0.0)])
}

pub(super) fn parse(
    bytes: &[u8],
    control: &WorkControlV1,
    completed: &mut u64,
) -> Result<Graph, E> {
    if bytes.is_empty()
        || bytes.len() > 2_097_152
        || !bytes.ends_with(b"\n")
        || bytes
            .iter()
            .any(|b| !b.is_ascii() || *b == b'\r' || *b == b' ')
    {
        return Err(E::InvalidInput("input framing or byte bound"));
    }
    let text = std::str::from_utf8(bytes).map_err(|_| E::InvalidInput("input encoding"))?;
    let mut reader = Reader {
        lines: text.lines(),
        control,
        completed,
    };
    reader.row("HEPTA_STOCHASTIC_FINITE_NDU_V1", /*count*/ 1)?;
    let bind = reader.row("BIND", /*count*/ 5)?;
    let mut bindings = [Digest32::ZERO; 4];
    for (out, value) in bindings.iter_mut().zip(&bind[1..]) {
        *out = value
            .parse()
            .map_err(|_| E::InvalidInput("binding digest"))?;
    }
    let row = reader.row("PROFILE", /*count*/ 7)?;
    let mut words = [0_u64; 6];
    for (out, value) in words.iter_mut().zip(&row[1..]) {
        *out = word64(value)?;
    }
    let p = words.map(f64::from_bits);
    let profile = MomentNduProfileV1::new_monotone_range_v2(MomentNduParametersV1 {
        delta: p[0],
        rho: p[1],
        lambda: p[2],
        beta: p[3],
        bound: p[4],
        reward_bound: p[5],
    })
    .map_err(E::Backup)?;
    if p[4] > 4.0 {
        return Err(E::InvalidInput("scalar enclosure domain"));
    }
    let row = reader.row("GRAPH", /*count*/ 7)?;
    let (layers, n, action_count, outcome_count, initial) = (
        index(row[1])?,
        index(row[2])?,
        index(row[3])?,
        index(row[4])?,
        index(row[5])?,
    );
    if !(1..=40).contains(&layers)
        || !(1..=4096).contains(&n)
        || action_count > 4096
        || outcome_count > 16_384
        || initial >= n
        || integer(row[6])? != SCALE
    {
        return Err(E::InvalidInput("graph bounds"));
    }
    let mut nodes = Vec::with_capacity(n);
    let mut sizes = vec![0_usize; layers];
    let mut previous_layer = 0;
    let mut seen_actions = 0;
    let mut seen_outcomes = 0;
    for id in 0..n {
        let row = reader.row("NODE", /*count*/ 4)?;
        let (actual_id, layer, count) = (index(row[1])?, index(row[2])?, index(row[3])?);
        if actual_id != id || layer >= layers || layer < previous_layer || count > 16 {
            return Err(E::InvalidInput("node order or action bound"));
        }
        sizes[layer] += 1;
        if sizes[layer] > 128 {
            return Err(E::InvalidInput("layer state bound"));
        }
        previous_layer = layer;
        if layer + 1 == layers {
            if count != 0 {
                return Err(E::InvalidInput("terminal with actions"));
            }
            let row = reader.row("TERMINAL", /*count*/ 3)?;
            if index(row[1])? != id {
                return Err(E::InvalidInput("terminal identity"));
            }
            let loss = if row[2] == "0" {
                0
            } else {
                let digits = row[2]
                    .strip_prefix('-')
                    .ok_or(E::InvalidInput("positive terminal"))?;
                let loss = integer(digits)?;
                if loss == 0 {
                    return Err(E::InvalidInput("negative zero terminal"));
                }
                loss
            };
            nodes.push(Node::Terminal {
                layer,
                value: negative_ticks(loss, p[4])?,
            });
        } else {
            if count == 0 {
                return Err(E::InvalidInput("nonterminal without action"));
            }
            seen_actions += count;
            if seen_actions > action_count {
                return Err(E::InvalidInput("action count exceeded"));
            }
            let mut actions = Vec::with_capacity(count);
            for order in 0..count {
                let row = reader.row("ACTION", /*count*/ 5)?;
                if index(row[1])? != id || index(row[2])? != order {
                    return Err(E::InvalidInput("action order"));
                }
                let reward = negative_ticks(integer(row[3])?, p[5])?;
                let atoms = index(row[4])?;
                if !(1..=128).contains(&atoms) {
                    return Err(E::InvalidInput("action atom bound"));
                }
                seen_outcomes += atoms;
                if seen_outcomes > outcome_count {
                    return Err(E::InvalidInput("outcome count exceeded"));
                }
                let mut outcomes = Vec::with_capacity(atoms);
                let mut total = 0_u64;
                for ordinal in 0..atoms {
                    let row = reader.row("OUTCOME", /*count*/ 6)?;
                    if index(row[1])? != id || index(row[2])? != order || index(row[3])? != ordinal
                    {
                        return Err(E::InvalidInput("outcome order"));
                    }
                    let weight = u32::try_from(integer(row[4])?)
                        .map_err(|_| E::InvalidInput("count overflow"))?;
                    total += u64::from(weight);
                    if total > 1_000_000_000 {
                        return Err(E::InvalidInput("total count bound"));
                    }
                    outcomes.push(Outcome {
                        count: weight,
                        next: index(row[5])?,
                    });
                }
                if total == 0 {
                    return Err(E::InvalidInput("zero total count"));
                }
                actions.push(Action { reward, outcomes });
            }
            nodes.push(Node::Decision { layer, actions });
        }
    }
    if reader.lines.next().is_some()
        || seen_actions != action_count
        || seen_outcomes != outcome_count
        || sizes.contains(&0)
        || nodes[initial].layer() != 0
    {
        return Err(E::InvalidInput("record count or initial layer"));
    }
    for node in &nodes {
        tick(control, completed)?;
        if let Node::Decision { layer, actions } = node {
            for action in actions {
                tick(control, completed)?;
                for outcome in &action.outcomes {
                    tick(control, completed)?;
                    if outcome.next >= n || nodes[outcome.next].layer() != layer + 1 {
                        return Err(E::InvalidInput("every outcome must enter the next layer"));
                    }
                }
            }
        }
    }
    Ok(Graph {
        profile,
        words,
        bindings,
        nodes,
        layers,
        actions: action_count,
        outcomes: outcome_count,
        initial,
    })
}
