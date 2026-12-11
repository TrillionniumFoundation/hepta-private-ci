//! Offline, nominal-law policy-value certificates. No weight or law provenance is inferred.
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

#[derive(Clone, Copy)]
struct Band {
    lo: f64,
    hi: f64,
}

impl Band {
    fn point(value: f64) -> Self {
        Self {
            lo: value,
            hi: value,
        }
    }

    fn checked(lo: f64, hi: f64) -> Result<Self, String> {
        require!(
            lo.is_finite() && hi.is_finite() && lo <= hi,
            "invalid arithmetic interval"
        );
        Ok(Self { lo, hi })
    }

    fn add(self, other: Self) -> Result<Self, String> {
        let lower = if self.lo == 0.0 {
            other.lo
        } else if other.lo == 0.0 {
            self.lo
        } else if self.lo == -other.lo {
            0.0
        } else {
            (self.lo + other.lo).next_down()
        };
        let upper = if self.hi == 0.0 {
            other.hi
        } else if other.hi == 0.0 {
            self.hi
        } else if self.hi == -other.hi {
            0.0
        } else {
            (self.hi + other.hi).next_up()
        };
        Self::checked(lower, upper)
    }

    fn sub(self, other: Self) -> Result<Self, String> {
        self.add(Self {
            lo: -other.hi,
            hi: -other.lo,
        })
    }

    fn scale(self, mass: f64) -> Result<Self, String> {
        require!(mass.is_finite() && mass >= 0.0, "invalid nonnegative mass");
        if mass == 0.0 {
            return Ok(Self::point(0.0));
        }
        if mass == 1.0 {
            return Ok(self);
        }
        let lo = if self.lo == 0.0 {
            0.0
        } else {
            (mass * self.lo).next_down()
        };
        let hi = if self.hi == 0.0 {
            0.0
        } else {
            (mass * self.hi).next_up()
        };
        Self::checked(lo, hi)
    }

    fn intersect(self, other: Self) -> Result<Self, String> {
        Self::checked(self.lo.max(other.lo), self.hi.min(other.hi))
    }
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
    mass: f64,
    next: usize,
    fee: f64,
}
struct Node {
    tick: usize,
    mask: usize,
    old: [f64; 6],
    terminal: [f64; 6],
    edges: [Vec<Edge>; 3],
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
        return Ok(Band::point(node.terminal[action]));
    }
    let mut result = Band::point(0.0);
    for edge in &node.edges[action - 1] {
        let term = values[edge.next]
            .sub(Band::point(edge.fee))?
            .scale(edge.mass)?;
        result = result.add(term)?;
    }
    Ok(result)
}

fn weighted_delta(node: &Node, action: usize, delta: &[Band]) -> Result<Band, String> {
    let mut result = Band::point(0.0);
    for edge in &node.edges[action - 1] {
        result = result.add(delta[edge.next].scale(edge.mass)?)?;
    }
    Ok(result)
}

fn put_band(output: &mut Vec<u8>, value: Band) {
    output.extend_from_slice(&value.lo.to_le_bytes());
    output.extend_from_slice(&value.hi.to_le_bytes());
}

fn run() -> Result<(), String> {
    let args: Vec<String> = env::args().collect();
    require!(args.len() == 3, "usage: general_delta INPUT OUTPUT");
    require!(
        !std::path::Path::new(&args[2]).exists(),
        "output already exists"
    );
    let tiny = std::hint::black_box(f64::from_bits(1));
    let one = std::hint::black_box(1.0_f64);
    let normal = std::hint::black_box(f64::MIN_POSITIVE);
    let half = std::hint::black_box(0.5_f64);
    require!(
        (tiny * one).to_bits() == 1 && (normal * half).to_bits() == (1_u64 << 51),
        "gradual underflow required"
    );
    let mut input = Vec::new();
    fs::File::open(&args[1])
        .map_err(|e| e.to_string())?
        .take(512 * 1024 * 1024 + 1)
        .read_to_end(&mut input)
        .map_err(|e| e.to_string())?;
    require!(input.len() <= 512 * 1024 * 1024, "input byte budget");
    let mut reader = Reader {
        bytes: &input,
        at: 0,
    };
    require!(&reader.take::<8>()? == b"HGDPv001", "invalid input magic");
    let count = reader.word()?;
    let arms = reader.word()?;
    require!(
        (1..=256).contains(&count) && (1..=16).contains(&arms),
        "case count budget"
    );
    let mut output = b"HGDOv001".to_vec();
    output.extend_from_slice(&(count as u32).to_le_bytes());
    output.extend_from_slice(&(arms as u32).to_le_bytes());
    let mut total = 0_usize;
    let mut accepted = 0_usize;
    for world in 0..count {
        let n = reader.word()?;
        let root = reader.word()?;
        total = total.checked_add(n).ok_or("state count overflow")?;
        require!(
            (1..=8192).contains(&n) && root < n && total <= 250_000,
            "state count budget"
        );
        let mut nodes = Vec::with_capacity(n);
        for _ in 0..n {
            let tick = reader.word()?;
            let mask = reader.word()?;
            require!(
                tick <= 1024 && mask <= 63 && mask & 1 == 1,
                "invalid state header"
            );
            let old = reader.six()?;
            let terminal = reader.six()?;
            let mut edges: [Vec<Edge>; 3] = std::array::from_fn(|_| Vec::new());
            for (a, row) in edges.iter_mut().enumerate() {
                let size = reader.word()?;
                require!(size <= 8, "edge count budget");
                let mut mass_sum = 0.0;
                for _ in 0..size {
                    let mass = reader.number()?;
                    let next = reader.word()?;
                    let fee = reader.number()?;
                    require!(
                        (0.0..=1.0).contains(&mass) && next < n && (0.0..=1e6).contains(&fee),
                        "invalid edge"
                    );
                    mass_sum += mass;
                    row.push(Edge { mass, next, fee });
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
                terminal,
                edges,
            });
        }
        for node in &nodes {
            for row in &node.edges {
                for edge in row {
                    require!(nodes[edge.next].tick > node.tick, "non-increasing DAG edge");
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
        for value in &baseline {
            put_band(&mut output, *value);
        }
        for arm in 0..arms {
            let mut actions = Vec::with_capacity(n);
            for node in &nodes {
                actions.push(select(&reader.six()?, node.mask));
            }
            let mut candidate = vec![Band::point(0.0); n];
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
                } else {
                    let advantage = q_value(node, action, &baseline)?.sub(baseline[i])?;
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
                for value in [candidate[i], independent[i], coupled[i], joint[i]] {
                    put_band(&mut output, value);
                }
            }
            println!(
                "{{\"world\":{world},\"arm\":{arm},\"all_state_noninferior\":{certified},\"root_lower\":{},\"root_upper\":{}}}",
                joint[root].lo, joint[root].hi
            );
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
    println!(
        "{{\"status\":\"COMPLETE_NOMINAL_OFFLINE_CERTIFICATES\",\"worlds\":{count},\"arms\":{arms},\"states\":{total},\"accepted_world_arms\":{accepted}}}"
    );
    Ok(())
}

fn main() {
    if let Err(error) = run() {
        eprintln!("REFUSED: {error}");
        std::process::exit(2);
    }
}
