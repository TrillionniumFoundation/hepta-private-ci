//! Conservative coupled-gain certificates for a fixed disclosed policy DAG.
//! This verifier neither edits model weights nor calibrates an environment law.
use std::env;
use std::fs;
use std::io::Read;
use std::io::Write;

macro_rules! check {
    ($condition:expr, $message:expr) => {
        if !$condition {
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
        check!(end <= self.bytes.len(), "truncated input");
        let result = self.bytes[self.at..end].try_into().unwrap();
        self.at = end;
        Ok(result)
    }

    fn u32(&mut self) -> Result<usize, String> {
        Ok(u32::from_le_bytes(self.take()?) as usize)
    }

    fn f64(&mut self) -> Result<f64, String> {
        let value = f64::from_le_bytes(self.take()?);
        check!(value.is_finite(), "nonfinite input");
        Ok(value)
    }
}

struct Node {
    tick: usize,
    mask: u8,
    interval: [f64; 2],
    scores: [f64; 6],
    edges: [Vec<(f64, usize)>; 3],
}

struct World {
    nodes: Vec<Node>,
    order: Vec<usize>,
    offset: usize,
}

fn read_bounded(path: &str, limit: usize) -> Result<Vec<u8>, String> {
    let mut bytes = Vec::new();
    fs::File::open(path)
        .map_err(|e| e.to_string())?
        .take((limit + 1) as u64)
        .read_to_end(&mut bytes)
        .map_err(|e| e.to_string())?;
    check!(bytes.len() <= limit, "file exceeds byte budget");
    Ok(bytes)
}

fn action(scores: &[f64; 6], mask: u8) -> usize {
    let mut best = 0;
    for index in 1..6 {
        if mask & (1 << index) != 0 && scores[index] > scores[best] {
            best = index;
        }
    }
    best
}

fn row_lower(edges: &[(f64, usize)], lower: &[f64], radius: f64) -> f64 {
    let mut mass_upper = 0.0_f64;
    let mut weighted_lower = 0.0_f64;
    let mut minimum = f64::INFINITY;
    let mut maximum = 0.0_f64;
    for &(mass, successor) in edges {
        let value = lower[successor];
        minimum = minimum.min(value);
        maximum = maximum.max(value);
        mass_upper = (mass_upper + mass).next_up();
        let product_lower = (mass * value).next_down().max(0.0);
        weighted_lower = (weighted_lower + product_lower).next_down().max(0.0);
    }
    let center_lower = (weighted_lower / mass_upper).next_down().max(0.0);
    let span_upper = (maximum - minimum).next_up();
    let penalty_upper = if radius == 0.0 {
        0.0
    } else {
        (radius * span_upper).next_up()
    };
    (center_lower - penalty_upper)
        .next_down()
        .max(minimum)
        .max(0.0)
}

fn checked_terminal_lower(node: &Node, record: &[u8], radius: f64) -> Result<f64, String> {
    let mut reader = Reader {
        bytes: record,
        at: 0,
    };
    let lo = reader.f64()?;
    let hi = reader.f64()?;
    let mut scores = [0.0; 6];
    for value in &mut scores {
        *value = reader.f64()?;
    }
    let flag = reader.take::<1>()?[0];
    let expected_lo = if radius == 0.0 {
        node.interval[0]
    } else {
        (node.interval[0] - radius).next_down()
    }
    .max(0.0);
    let expected_hi = if radius == 0.0 {
        node.interval[1]
    } else {
        (node.interval[1] + radius).next_up()
    }
    .min(1.0);
    check!(
        lo.to_bits() == expected_lo.to_bits() && hi.to_bits() == expected_hi.to_bits(),
        "posterior envelope is not the declared outward expansion"
    );
    let swap = (lo > 0.5 && node.scores[4] > node.scores[5])
        || (hi < 0.5 && node.scores[5] > node.scores[4]);
    check!(flag == u8::from(swap), "incorrect permutation flag");
    let mut expected = node.scores;
    if swap {
        expected.swap(4, 5);
    }
    check!(
        scores
            .iter()
            .zip(expected)
            .all(|(a, b)| a.to_bits() == b.to_bits()),
        "protected score word changed"
    );
    let old = action(&node.scores, node.mask);
    let new = action(&scores, node.mask);
    check!(
        if old < 4 { new == old } else { new >= 4 },
        "stopping or continuation changed"
    );
    if old == new {
        return Ok(0.0);
    }
    let margin_lower = if new == 5 {
        ((4.0 * lo).next_down() - 2.0).next_down()
    } else {
        (2.0 - (4.0 * hi).next_up()).next_down()
    };
    let certified = (margin_lower - 8.881_784_197_001_252e-16).next_down();
    check!(
        certified > 0.0,
        "terminal rounding margin unresolved; certificate refused"
    );
    Ok(certified)
}

fn run() -> Result<(), String> {
    let args: Vec<String> = env::args().collect();
    check!(
        args.len() == 4,
        "usage: native_gain GRAPH SIGN_OUTPUT CERTIFICATE_OUTPUT"
    );
    let graph_bytes = read_bounded(&args[1], 64 * 1024 * 1024)?;
    let sign_bytes = read_bounded(&args[2], 256 * 1024 * 1024)?;
    let mut reader = Reader {
        bytes: &graph_bytes,
        at: 0,
    };
    check!(&reader.take::<8>()? == b"RGGRAPH2", "invalid graph magic");
    let count = reader.u32()?;
    let total = reader.u32()?;
    let alpha_count = reader.u32()?;
    check!(
        (1..=1024).contains(&count) && (1..=300_000).contains(&total),
        "graph count budget"
    );
    check!((1..=16).contains(&alpha_count), "transition radius budget");
    let mut alphas = Vec::new();
    for _ in 0..alpha_count {
        let value = reader.f64()?;
        check!((0.0..=1.0).contains(&value), "invalid transition TV radius");
        alphas.push(value);
    }
    let mut worlds = Vec::new();
    let mut offset = 0;
    for _ in 0..count {
        let n = reader.u32()?;
        let root = reader.u32()?;
        check!(
            n > 0 && n <= 8192 && root < n && offset + n <= total,
            "world dimensions"
        );
        let mut nodes = Vec::with_capacity(n);
        for _ in 0..n {
            let tick = reader.u32()?;
            let mask = reader.take::<1>()?[0];
            check!(
                mask & 0b11_0001 == 0b11_0001 && mask & !0b11_1111 == 0,
                "STOP and both terminal actions must be legal"
            );
            let interval = [reader.f64()?, reader.f64()?];
            check!(
                0.0 <= interval[0] && interval[0] <= interval[1] && interval[1] <= 1.0,
                "invalid source posterior interval"
            );
            let mut scores = [0.0; 6];
            for value in &mut scores {
                *value = reader.f64()?;
            }
            check!(
                scores[0] == 0.0 && scores[4] == -scores[5],
                "terminal score contract"
            );
            let mut edges: [Vec<(f64, usize)>; 3] = std::array::from_fn(|_| Vec::new());
            for (index, row) in edges.iter_mut().enumerate() {
                let arity = reader.take::<1>()?[0] as usize;
                check!(arity <= 3, "successor support budget");
                check!(
                    mask & (1 << (index + 1)) == 0 || arity > 0,
                    "legal continuation without successors"
                );
                let mut positive = false;
                for _ in 0..arity {
                    let mass = reader.f64()?;
                    let successor = reader.u32()?;
                    check!(
                        (0.0..=1.0).contains(&mass) && successor < n,
                        "invalid successor"
                    );
                    positive |= mass > 0.0;
                    row.push((mass, successor));
                }
                check!(arity == 0 || positive, "zero total transition mass");
            }
            nodes.push(Node {
                tick,
                mask,
                interval,
                scores,
                edges,
            });
        }
        for node in &nodes {
            for row in &node.edges {
                for &(_, successor) in row {
                    check!(
                        nodes[successor].tick > node.tick,
                        "edge is not a strict DAG transition"
                    );
                }
            }
        }
        let mut order: Vec<usize> = (0..n).collect();
        order.sort_by_key(|&index| std::cmp::Reverse((nodes[index].tick, index)));
        worlds.push(World {
            nodes,
            order,
            offset,
        });
        offset += n;
    }
    check!(
        offset == total && reader.at == graph_bytes.len(),
        "graph length mismatch"
    );
    let mut sign = Reader {
        bytes: &sign_bytes,
        at: 0,
    };
    check!(
        &sign.take::<8>()? == b"RSGOUT01",
        "invalid sign-output magic"
    );
    check!(sign.u32()? == total, "sign-output node count mismatch");
    let radius_count = sign.u32()?;
    check!((1..=16).contains(&radius_count), "posterior radius count");
    let mut radii = Vec::new();
    for _ in 0..radius_count {
        let value = sign.f64()?;
        check!((0.0..=0.5).contains(&value), "invalid posterior radius");
        radii.push(value);
    }
    let records_at = sign.at;
    check!(
        records_at + radius_count * total * 65 == sign_bytes.len(),
        "sign-output length mismatch"
    );
    let output_size = 24 + 8 * (radius_count + alpha_count + radius_count * alpha_count * total);
    check!(
        output_size <= 256 * 1024 * 1024,
        "certificate output budget"
    );
    let mut output = Vec::with_capacity(output_size);
    output.extend_from_slice(b"RGBOUND2");
    for count in [count, total, radius_count, alpha_count] {
        output.extend_from_slice(&(count as u32).to_le_bytes());
    }
    for radius in radii.iter().chain(alphas.iter()) {
        output.extend_from_slice(&radius.to_le_bytes());
    }
    for (ridx, radius) in radii.iter().enumerate() {
        for alpha in &alphas {
            for world in &worlds {
                let mut lower = vec![0.0; world.nodes.len()];
                for &index in &world.order {
                    let node = &world.nodes[index];
                    let at = records_at + 65 * (ridx * total + world.offset + index);
                    let terminal = checked_terminal_lower(node, &sign_bytes[at..at + 65], *radius)?;
                    let old = action(&node.scores, node.mask);
                    lower[index] = if (1..=3).contains(&old) {
                        row_lower(&node.edges[old - 1], &lower, *alpha)
                    } else {
                        terminal
                    };
                    check!(
                        lower[index].is_finite() && lower[index] >= 0.0,
                        "invalid gain bound"
                    );
                }
                for value in lower {
                    output.extend_from_slice(&value.to_le_bytes());
                }
            }
        }
    }
    check!(
        output.len() == output_size,
        "internal certificate shape mismatch"
    );
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&args[3])
        .map_err(|e| e.to_string())?;
    file.write_all(&output)
        .and_then(|()| file.sync_all())
        .map_err(|e| e.to_string())?;
    println!(
        "worlds={count} states={total} radius_pairs={} all_bounds={}",
        radius_count * alpha_count,
        radius_count * alpha_count * total
    );
    Ok(())
}

fn main() {
    if let Err(error) = run() {
        eprintln!("{error}");
        std::process::exit(2);
    }
}
