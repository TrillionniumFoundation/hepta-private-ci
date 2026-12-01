//! Offline normalized-law interval policy certificates; source bindings live in the input preparation.
//! This numerical kernel is not an authenticated model editor or production adoption gate.
mod band;
use band::Band;
use std::env;
use std::fs;
use std::io::Read;
use std::io::Write;

macro_rules! require {
    ($ok:expr, $message:expr) => {
        if !$ok {
            return Err($message.into());
        }
    };
}

struct Reader<'a> {
    bytes: &'a [u8],
    at: usize,
}

impl Reader<'_> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N], String> {
        let end = self.at.checked_add(N).ok_or("offset overflow")?;
        require!(end <= self.bytes.len(), "truncated input");
        let value = self.bytes[self.at..end].try_into().unwrap();
        self.at = end;
        Ok(value)
    }

    fn word(&mut self) -> Result<usize, String> {
        Ok(u32::from_le_bytes(self.take()?) as usize)
    }

    fn number(&mut self) -> Result<f64, String> {
        let value = f64::from_le_bytes(self.take()?);
        require!(value.is_finite(), "nonfinite input");
        Ok(value)
    }

    fn six(&mut self) -> Result<[f64; 6], String> {
        let mut result = [0.0; 6];
        for value in &mut result {
            *value = self.number()?;
        }
        Ok(result)
    }
}

struct Edge {
    raw: f64,
    kind: usize,
    mass: Band,
    next: usize,
    fee: f64,
}
struct Node {
    tick: usize,
    mask: usize,
    old: [f64; 6],
    observed: usize,
    last_observed: usize,
    posterior: Band,
    edges: [Vec<Edge>; 3],
}

struct Law {
    a: f64,
    b: f64,
    cmin: f64,
    cmax: f64,
}

fn positive_ratio(n: Band, d: Band) -> Result<Band, String> {
    require!(n.lo >= 0.0 && d.lo > 0.0, "positive ratio required");
    if d.lo == d.hi {
        return n.positive_div(d.lo);
    }
    Band::checked(
        if n.lo == 0.0 {
            0.0
        } else {
            (n.lo / d.hi).next_down()
        },
        if n.hi == 0.0 {
            0.0
        } else {
            (n.hi / d.lo).next_up()
        },
    )
}

fn power(x: f64, n: usize) -> Result<Band, String> {
    let mut result = Band::point(1.0);
    for _ in 0..n {
        result = result.mul(Band::point(x))?;
    }
    Ok(result)
}

impl Law {
    fn factors(&self, ell: usize, m: usize, k: usize, extra: usize) -> Result<Band, String> {
        require!(
            ell <= k && k <= 6 && m <= 3 && extra <= 1,
            "law exponent budget"
        );
        let low = positive_ratio(
            power(self.a, ell)?.mul(power(self.cmin, m)?)?,
            power(self.b, k)?.mul(power(self.cmax, m + extra)?)?,
        )?;
        let high = positive_ratio(
            power(self.b, ell)?.mul(power(self.cmax, m)?)?,
            power(self.a, k)?.mul(power(self.cmin, m + extra)?)?,
        )?;
        Band::checked(low.lo, high.hi)
    }
    fn enclose(
        &self,
        raw: f64,
        error: f64,
        ell: usize,
        m: usize,
        k: usize,
        extra: usize,
        cap: Band,
    ) -> Result<Band, String> {
        let low = (raw - error).next_down().max(0.0);
        let raw_band = Band::checked(low, (raw + error).next_up())?;
        let normalized = raw_band.mul(self.factors(ell, m, k, extra)?)?;
        normalized.intersect(Band::checked(0.0, cap.hi.min(1.0))?)
    }
}

fn read_law(reader: &mut Reader<'_>) -> Result<Law, String> {
    let tables = reader.word()?;
    require!((1..=24).contains(&tables), "transition table budget");
    let tolerance = 2.0_f64.powi(-30);
    let mut a = f64::INFINITY;
    let mut b = f64::NEG_INFINITY;
    for _ in 0..tables * 33 {
        let mut sum = Band::point(0.0);
        for _ in 0..33 {
            let value = reader.number()?;
            require!(value >= 0.0, "negative transition entry");
            sum = sum.add(Band::point(value))?;
        }
        require!(
            sum.lo >= 1.0 - tolerance && sum.hi <= 1.0 + tolerance,
            "transition row outside numerical theorem"
        );
        a = a.min(sum.lo);
        b = b.max(sum.hi);
    }
    let mut cmin = f64::INFINITY;
    let mut cmax = f64::NEG_INFINITY;
    for _ in 0..2 {
        let mut sum = Band::point(0.0);
        for _ in 0..2 {
            let value = reader.number()?;
            require!(
                (1.0 / 128.0..=1.0).contains(&value),
                "decoder outside numerical theorem"
            );
            sum = sum.add(Band::point(value))?;
        }
        require!(
            sum.lo >= 1.0 - tolerance && sum.hi <= 1.0 + tolerance,
            "decoder row mass"
        );
        cmin = cmin.min(sum.lo);
        cmax = cmax.max(sum.hi);
    }
    Ok(Law { a, b, cmin, cmax })
}

fn tighten_row(row: &mut [Edge], failure: f64) -> Result<(), String> {
    if row.len() == 1 {
        require!(
            row[0].kind == 0 && row[0].raw == 1.0,
            "single branch must be deterministic"
        );
        return Ok(());
    }
    require!(
        row.len() == if failure == 0.0 { 2 } else { 3 },
        "completion support count"
    );
    let zero = row
        .iter()
        .position(|e| e.kind == 2)
        .ok_or("missing symbol-zero support")?;
    let one = row
        .iter()
        .position(|e| e.kind == 3)
        .ok_or("missing symbol-one support")?;
    require!(
        row.iter().filter(|e| e.kind == 2).count() == 1
            && row.iter().filter(|e| e.kind == 3).count() == 1
            && row.iter().filter(|e| e.kind == 1).count() == usize::from(failure > 0.0),
        "duplicate or unknown completion support"
    );
    let total = Band::point(1.0).sub(Band::point(failure))?;
    row[zero].mass = row[zero].mass.intersect(total.sub(row[one].mass)?)?;
    row[one].mass = row[one].mass.intersect(total.sub(row[zero].mass)?)?;
    Ok(())
}

fn terminal_value(node: &Node, action: usize) -> Result<Band, String> {
    if action == 0 {
        return Ok(Band::point(0.0));
    }
    let positive = node
        .posterior
        .mul(Band::point(2.0))?
        .sub(Band::point(1.0))?;
    if action == 5 {
        Ok(positive)
    } else {
        Band::point(0.0).sub(positive)
    }
}

fn terminal_difference(node: &Node, old: usize, new: usize) -> Result<Band, String> {
    let sign = |a| {
        if a == 5 {
            1_i32
        } else if a == 4 {
            -1
        } else {
            0
        }
    };
    let coefficient = sign(new) - sign(old);
    let positive = node
        .posterior
        .mul(Band::point(2.0))?
        .sub(Band::point(1.0))?;
    let value = positive.mul(Band::point(f64::from(coefficient.abs())))?;
    if coefficient < 0 {
        Band::point(0.0).sub(value)
    } else {
        Ok(value)
    }
}

fn select(scores: &[f64; 6], mask: usize) -> usize {
    let mut best = 0;
    for index in 1..6 {
        if mask & (1 << index) != 0 && scores[index] > scores[best] {
            best = index;
        }
    }
    best
}

fn q_value(node: &Node, action: usize, values: &[Band]) -> Result<Band, String> {
    if matches!(action, 0 | 4 | 5) {
        return terminal_value(node, action);
    }
    let mut result = Band::point(0.0);
    for edge in &node.edges[action - 1] {
        let term = values[edge.next]
            .sub(Band::point(edge.fee))?
            .mul(edge.mass)?;
        result = result.add(term)?;
    }
    Ok(result)
}

fn weighted_delta(node: &Node, action: usize, delta: &[Band]) -> Result<Band, String> {
    let mut result = Band::point(0.0);
    for edge in &node.edges[action - 1] {
        result = result.add(delta[edge.next].mul(edge.mass)?)?;
    }
    Ok(result)
}

fn put_band(output: &mut Vec<u8>, value: Band) {
    output.extend_from_slice(&value.lo.to_le_bytes());
    output.extend_from_slice(&value.hi.to_le_bytes());
}

fn run() -> Result<(), String> {
    let args: Vec<String> = env::args().collect();
    require!(args.len() == 3, "usage: normalized_delta INPUT OUTPUT");
    require!(
        !std::path::Path::new(&args[2]).exists(),
        "output already exists"
    );
    let unit = std::hint::black_box(1.0_f64);
    let halfway = std::hint::black_box(2.0_f64.powi(-53));
    let three_quarters = std::hint::black_box(3.0 * 2.0_f64.powi(-54));
    require!(
        (unit + halfway).to_bits() == unit.to_bits()
            && (unit + three_quarters).to_bits() == unit.next_up().to_bits(),
        "nearest-even arithmetic required"
    );
    let tiny = std::hint::black_box(f64::from_bits(1));
    let one = std::hint::black_box(1.0_f64);
    let normal = std::hint::black_box(f64::MIN_POSITIVE);
    let half = std::hint::black_box(0.5_f64);
    require!(
        (tiny * one).to_bits() == 1 && (normal * half).to_bits() == (1_u64 << 51),
        "gradual underflow required"
    );
    let metadata = fs::symlink_metadata(&args[1]).map_err(|e| e.to_string())?;
    require!(metadata.is_file(), "input must be a regular file");
    let input_file = fs::File::open(&args[1]).map_err(|e| e.to_string())?;
    require!(
        input_file.metadata().map_err(|e| e.to_string())?.is_file(),
        "input must be a regular file"
    );
    let mut input = Vec::new();
    input_file
        .take(512 * 1024 * 1024 + 1)
        .read_to_end(&mut input)
        .map_err(|e| e.to_string())?;
    require!(input.len() <= 512 * 1024 * 1024, "input byte budget");
    let mut reader = Reader {
        bytes: &input,
        at: 0,
    };
    require!(&reader.take::<8>()? == b"HNDPv001", "invalid input magic");
    let law = read_law(&mut reader)?;
    let count = reader.word()?;
    let arms = reader.word()?;
    require!(
        (1..=256).contains(&count) && (1..=16).contains(&arms),
        "case count budget"
    );
    let mut output = b"HNDOv001".to_vec();
    output.extend_from_slice(&(count as u32).to_le_bytes());
    output.extend_from_slice(&(arms as u32).to_le_bytes());
    for value in [law.a, law.b, law.cmin, law.cmax] {
        output.extend_from_slice(&value.to_le_bytes());
    }
    let mut total = 0_usize;
    let mut accepted = 0_usize;
    let mut summaries = String::new();
    for world in 0..count {
        let n = reader.word()?;
        let root = reader.word()?;
        let failure = reader.number()?;
        require!((0.0..=1.0).contains(&failure), "invalid failure law");
        total = total.checked_add(n).ok_or("state count overflow")?;
        require!(
            (1..=8192).contains(&n) && root < n && total <= 250_000,
            "state count budget"
        );
        let mut nodes = Vec::with_capacity(n);
        for _ in 0..n {
            let tick = reader.word()?;
            let mask = reader.word()?;
            let observed = reader.word()?;
            let last_observed = reader.word()?;
            require!(
                observed <= 3
                    && last_observed <= tick
                    && ((observed == 0 && last_observed == 0)
                        || (observed > 0 && observed <= last_observed)),
                "invalid successful-observation history summary"
            );
            require!(
                tick <= 6 && mask <= 63 && mask & 1 == 1 && (tick < 6 || mask & 14 == 0),
                "invalid state header"
            );
            let old = reader.six()?;
            let posterior = law.enclose(
                reader.number()?,
                2.0_f64.powi(-41),
                last_observed,
                observed,
                6,
                0,
                Band::point(1.0),
            )?;
            let mut edges: [Vec<Edge>; 3] = std::array::from_fn(|_| Vec::new());
            for (a, row) in edges.iter_mut().enumerate() {
                let size = reader.word()?;
                require!(size <= 8, "edge count budget");
                let mut mass_sum = 0.0;
                for _ in 0..size {
                    let kind = reader.word()?;
                    let raw = reader.number()?;
                    let mass = match kind {
                        0 => {
                            require!(raw == 1.0, "deterministic mass must be one");
                            Band::point(1.0)
                        }
                        1 => {
                            require!(
                                raw.to_bits() == failure.to_bits() && failure > 0.0,
                                "failure mass differs"
                            );
                            Band::point(failure)
                        }
                        2 | 3 => {
                            require!(failure < 1.0 && raw > 0.0, "invalid success support");
                            law.enclose(
                                raw,
                                2.0_f64.powi(-39),
                                last_observed,
                                observed,
                                tick + 1,
                                1,
                                Band::point(1.0).sub(Band::point(failure))?,
                            )?
                        }
                        _ => return Err("unknown branch role".into()),
                    };
                    let next = reader.word()?;
                    let fee = reader.number()?;
                    require!(
                        (0.0..=1.0).contains(&raw) && next < n && (0.0..=1e6).contains(&fee),
                        "invalid edge"
                    );
                    mass_sum += raw;
                    row.push(Edge {
                        raw,
                        kind,
                        mass,
                        next,
                        fee,
                    });
                }
                if size > 0 {
                    tighten_row(row, failure)?;
                }
                if mask & (1 << (a + 1)) != 0 {
                    require!(
                        size > 0 && (mass_sum - 1.0).abs() <= 1e-8,
                        "invalid active row mass"
                    );
                }
            }
            nodes.push(Node {
                tick,
                mask,
                old,
                observed,
                last_observed,
                posterior,
                edges,
            });
        }
        for node in &nodes {
            for row in &node.edges {
                for edge in row {
                    let target = &nodes[edge.next];
                    require!(target.tick == node.tick + 1, "invalid one-tick DAG edge");
                    if matches!(edge.kind, 2 | 3) {
                        require!(
                            target.observed == node.observed + 1
                                && target.last_observed == target.tick,
                            "success branch does not append an observation"
                        );
                    } else {
                        require!(
                            target.observed == node.observed
                                && target.last_observed == node.last_observed,
                            "non-success branch changes successful history"
                        );
                    }
                }
            }
        }
        let mut order: Vec<usize> = (0..n).collect();
        order.sort_by_key(|&i| (std::cmp::Reverse(nodes[i].tick), std::cmp::Reverse(i)));
        let old_actions: Vec<usize> = nodes.iter().map(|v| select(&v.old, v.mask)).collect();
        let mut baseline = vec![Band::point(0.0); n];
        for &i in &order {
            baseline[i] = q_value(&nodes[i], old_actions[i], &baseline)?;
        }
        output.extend_from_slice(&(n as u32).to_le_bytes());
        output.extend_from_slice(&(root as u32).to_le_bytes());
        for node in &nodes {
            put_band(&mut output, node.posterior);
            for row in &node.edges {
                output.extend_from_slice(&(row.len() as u32).to_le_bytes());
                for edge in row {
                    put_band(&mut output, edge.mass);
                }
            }
        }
        for value in &baseline {
            put_band(&mut output, *value);
        }
        for arm in 0..arms {
            let mut actions = Vec::with_capacity(n);
            for node in &nodes {
                actions.push(select(&reader.six()?, node.mask));
            }
            let mut candidate = vec![Band::point(0.0); n];
            let mut advantages = vec![Band::point(0.0); n];
            let mut coupled = vec![Band::point(0.0); n];
            let mut independent = vec![Band::point(0.0); n];
            let mut joint = vec![Band::point(0.0); n];
            for &i in &order {
                let node = &nodes[i];
                let action = actions[i];
                candidate[i] = q_value(node, action, &candidate)?;
                independent[i] = candidate[i].sub(baseline[i])?;
                coupled[i] = if action == old_actions[i] {
                    if matches!(action, 0 | 4 | 5) {
                        Band::point(0.0)
                    } else {
                        weighted_delta(node, action, &joint)?
                    }
                } else if matches!(action, 0 | 4 | 5) && matches!(old_actions[i], 0 | 4 | 5) {
                    advantages[i] = terminal_difference(node, old_actions[i], action)?;
                    advantages[i]
                } else {
                    let advantage = q_value(node, action, &baseline)?.sub(baseline[i])?;
                    advantages[i] = advantage;
                    if matches!(action, 0 | 4 | 5) {
                        advantage
                    } else {
                        advantage.add(weighted_delta(node, action, &joint)?)?
                    }
                };
                joint[i] = coupled[i].intersect(independent[i])?;
            }
            let certified = joint.iter().all(|v| v.lo >= 0.0);
            accepted += usize::from(certified);
            for i in 0..n {
                output.push(actions[i] as u8);
                for value in [
                    candidate[i],
                    advantages[i],
                    independent[i],
                    coupled[i],
                    joint[i],
                ] {
                    put_band(&mut output, value);
                }
            }
            summaries.push_str(&format!(
                "{{\"world\":{world},\"arm\":{arm},\"all_state_noninferior\":{certified},\"root_lower\":{},\"root_upper\":{}}}\n",
                joint[root].lo, joint[root].hi
            ));
        }
    }
    require!(reader.at == input.len(), "trailing input bytes");
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&args[2])
        .map_err(|e| e.to_string())?;
    file.write_all(&output).map_err(|e| e.to_string())?;
    file.sync_all().map_err(|e| e.to_string())?;
    print!("{summaries}");
    println!(
        "{{\"status\":\"COMPLETE_NORMALIZED_LAW_OFFLINE_CERTIFICATES\",\"worlds\":{count},\"arms\":{arms},\"states\":{total},\"accepted_world_arms\":{accepted}}}"
    );
    Ok(())
}

fn main() {
    if let Err(error) = run() {
        eprintln!("REFUSED: {error}");
        std::process::exit(2);
    }
}
