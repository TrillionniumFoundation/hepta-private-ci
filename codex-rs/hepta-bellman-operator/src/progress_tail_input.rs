//! Bounded new macro format. No change to the old finite-DAG parser.
use super::Action;
use super::ErrorKind;
use super::Graph;
use super::Node;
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
    fn row(&mut self, tag: &str, count: usize) -> Result<Vec<&'a str>, ErrorKind> {
        tick(self.control, self.completed)?;
        let line = self
            .lines
            .next()
            .ok_or(ErrorKind::InvalidInput("missing record"))?;
        if line.len() > 512 {
            return Err(ErrorKind::InvalidInput("line bound"));
        }
        let fields: Vec<_> = line.split('\t').collect();
        if fields.len() != count || fields[0] != tag {
            return Err(ErrorKind::InvalidInput("record shape"));
        }
        Ok(fields)
    }
}

fn integer(word: &str) -> Result<u64, ErrorKind> {
    if word.is_empty()
        || !word.bytes().all(|b| b.is_ascii_digit())
        || (word.len() > 1 && word.starts_with('0'))
    {
        return Err(ErrorKind::InvalidInput("noncanonical unsigned integer"));
    }
    word.parse()
        .map_err(|_| ErrorKind::InvalidInput("integer overflow"))
}
fn index(word: &str) -> Result<usize, ErrorKind> {
    usize::try_from(integer(word)?).map_err(|_| ErrorKind::InvalidInput("index overflow"))
}
fn lower_hex(word: &str, length: usize) -> bool {
    word.len() == length
        && word
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}
fn word64(word: &str) -> Result<u64, ErrorKind> {
    if !lower_hex(word, /*length*/ 16) {
        return Err(ErrorKind::InvalidInput("noncanonical profile word"));
    }
    u64::from_str_radix(word, 16).map_err(|_| ErrorKind::InvalidInput("profile word"))
}

/// Integer operands and exact dyadic comparison precede any F64 conversion.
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

fn negative_ticks(ticks: u64, bound: f64) -> Result<[f64; 2], ErrorKind> {
    if !admitted(ticks, bound) {
        return Err(ErrorKind::InvalidInput("tick outside exact domain"));
    }
    if ticks == 0 {
        return Ok([0.0, 0.0]);
    }
    let value = -(ticks as f64 / SCALE as f64);
    Ok([value.next_down().max(-bound), value.next_up().min(0.0)])
}
fn terminal_word(word: &str, bound: f64) -> Result<[f64; 2], ErrorKind> {
    if word == "0" {
        return Ok([0.0, 0.0]);
    }
    let digits = word
        .strip_prefix('-')
        .ok_or(ErrorKind::InvalidInput("positive terminal"))?;
    let loss = integer(digits)?;
    if loss == 0 {
        return Err(ErrorKind::InvalidInput("negative zero terminal"));
    }
    negative_ticks(loss, bound)
}

pub(super) fn parse(
    bytes: &[u8],
    control: &WorkControlV1,
    completed: &mut u64,
) -> Result<Graph, ErrorKind> {
    if bytes.is_empty()
        || bytes.len() > 2_097_152
        || !bytes.ends_with(b"\n")
        || bytes
            .iter()
            .any(|b| !b.is_ascii() || *b == b'\r' || *b == b' ')
    {
        return Err(ErrorKind::InvalidInput("input framing or bound"));
    }
    let text = std::str::from_utf8(bytes).map_err(|_| ErrorKind::InvalidInput("input encoding"))?;
    let mut reader = Reader {
        lines: text.lines(),
        control,
        completed,
    };
    reader.row("HEPTA_PROGRESS_TAIL_NDU_V1", /*count*/ 1)?;
    let bind = reader.row("BIND", /*count*/ 5)?;
    let mut bindings = [Digest32::ZERO; 4];
    for (out, value) in bindings.iter_mut().zip(&bind[1..]) {
        if !lower_hex(value, /*length*/ 64) {
            return Err(ErrorKind::InvalidInput("noncanonical binding"));
        }
        *out = value
            .parse()
            .map_err(|_| ErrorKind::InvalidInput("binding digest"))?;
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
    .map_err(ErrorKind::Backup)?;
    if p[0] != 1.0 || p[4] > 4.0 {
        return Err(ErrorKind::InvalidInput("macro delta or enclosure domain"));
    }
    let row = reader.row("GRAPH", /*count*/ 6)?;
    let (layers, n, edges, initial) = (
        index(row[1])?,
        index(row[2])?,
        index(row[3])?,
        index(row[4])?,
    );
    if !(1..=40).contains(&layers)
        || !(1..=4096).contains(&n)
        || edges > 16_384
        || initial >= n
        || integer(row[5])? != SCALE
    {
        return Err(ErrorKind::InvalidInput("graph bounds"));
    }
    let mut nodes = Vec::with_capacity(n);
    let mut sizes = vec![0_usize; layers];
    let mut previous_layer = 0;
    let mut seen_edges = 0;
    for id in 0..n {
        let row = reader.row("NODE", /*count*/ 4)?;
        let (actual_id, layer, count) = (index(row[1])?, index(row[2])?, index(row[3])?);
        if actual_id != id || layer >= layers || layer < previous_layer || count > 15 {
            return Err(ErrorKind::InvalidInput(
                "node order or service action bound",
            ));
        }
        sizes[layer] += 1;
        if sizes[layer] > 128 {
            return Err(ErrorKind::InvalidInput("layer width"));
        }
        previous_layer = layer;
        if layer + 1 == layers {
            if count != 0 {
                return Err(ErrorKind::InvalidInput("terminal with actions"));
            }
            let row = reader.row("TERMINAL", /*count*/ 3)?;
            if index(row[1])? != id {
                return Err(ErrorKind::InvalidInput("terminal identity"));
            }
            nodes.push(Node::Terminal {
                layer,
                value: terminal_word(row[2], p[4])?,
            });
        } else {
            seen_edges += count + 1;
            if seen_edges > edges {
                return Err(ErrorKind::InvalidInput("edge and macro count exceeded"));
            }
            let row = reader.row("TAIL", /*count*/ 4)?;
            if index(row[1])? != id {
                return Err(ErrorKind::InvalidInput("tail identity"));
            }
            let terminal = terminal_word(row[2], p[4])?;
            let wait_reward = negative_ticks(integer(row[3])?, p[5])?;
            let mut actions = Vec::with_capacity(count);
            for order in 0..count {
                let row = reader.row("ACTION", /*count*/ 5)?;
                if index(row[1])? != id || index(row[2])? != order {
                    return Err(ErrorKind::InvalidInput("action order"));
                }
                actions.push(Action {
                    reward: negative_ticks(integer(row[3])?, p[5])?,
                    next: index(row[4])?,
                });
            }
            nodes.push(Node::Decision {
                layer,
                actions,
                terminal,
                wait_reward,
            });
        }
    }
    if reader.lines.next().is_some()
        || seen_edges != edges
        || sizes.contains(&0)
        || nodes[initial].layer() != 0
    {
        return Err(ErrorKind::InvalidInput("record count or initial layer"));
    }
    for node in &nodes {
        tick(control, completed)?;
        if let Node::Decision { layer, actions, .. } = node {
            for action in actions {
                tick(control, completed)?;
                if action.next >= n || nodes[action.next].layer() != layer + 1 {
                    return Err(ErrorKind::InvalidInput(
                        "service edge must enter next layer",
                    ));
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
        edges,
        initial,
    })
}
