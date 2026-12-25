//! Causal 16/8/4 admission and hard-budget revision controller.
#![forbid(unsafe_code)]

#[path = "entropy.rs"]
mod fixed;
#[allow(dead_code)]
#[path = "../../v7/runtime/batch_tiles.rs"]
mod tiles;

use std::array;
use std::str::SplitWhitespace;

pub type Fallible<T> = Result<T, &'static str>;
type Law = [f64; 16];
type Core = [f64; 8];
const FEATURES: usize = 20;
pub const SPEND: usize = 4 * 193 + 4;
pub const PHASES: [u8; 4] = *b"BMLD";

#[derive(Clone, Default)]
struct Ridge {
    center: [f64; FEATURES],
    scale: [f64; FEATURES],
    bias: Law,
    weight: [Law; FEATURES],
}

#[derive(Clone, Default)]
pub struct State {
    pub receipt: String,
    pub count: usize,
    pre: bool,
    q64: bool,
    eps: f64,
    id: [String; 16],
    ridge: Ridge,
    early: [Law; 16],
    summary: [Core; 16],
    mid: [usize; 8],
    late: [usize; 4],
    masks: [u8; 16],
    spent: usize,
}

fn word<'a>(t: &mut SplitWhitespace<'a>) -> Fallible<&'a str> {
    t.next().ok_or("short")
}

fn number(t: &mut SplitWhitespace<'_>) -> Fallible<f64> {
    let x = word(t)?.parse::<f64>().map_err(|_| "float")?;
    if x.is_finite() {
        Ok(x)
    } else {
        Err("nonfinite")
    }
}

fn values<const N: usize>(t: &mut SplitWhitespace<'_>) -> Fallible<[f64; N]> {
    let mut x = [0.; N];
    for v in &mut x {
        *v = number(t)?;
    }
    Ok(x)
}

pub fn digest(s: &str) -> Fallible<&str> {
    if s.len() == 64
        && s.bytes()
            .all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c))
    {
        Ok(s)
    } else {
        Err("digest")
    }
}

fn law(t: &mut SplitWhitespace<'_>) -> Fallible<Law> {
    let p = values(t)?;
    if p.iter().any(|&x| !(0.0..=1.0).contains(&x)) || (p.iter().sum::<f64>() - 1.).abs() > 1e-8 {
        return Err("posterior");
    }
    Ok(p)
}

fn features(p: &Law, h: [f64; 4]) -> Core {
    let mut top = 0f64;
    let mut second = 0f64;
    let mut entropy = 0.;
    let mut sq = 0.;
    for &x in p {
        if x > top {
            second = top;
            top = x;
        } else {
            second = second.max(x);
        }
        entropy -= x * x.max(1e-30).ln();
        sq += x * x;
    }
    [entropy, top, second, sq, h[0], h[1], h[2], h[3]]
}

impl Ridge {
    fn parse(t: &mut SplitWhitespace<'_>) -> Fallible<Self> {
        let center = values(t)?;
        let scale = values(t)?;
        if scale.iter().any(|&v| v <= 0.) {
            return Err("scale");
        }
        let bias = values(t)?;
        let mut weight = [[0.; 16]; FEATURES];
        for w in &mut weight {
            *w = values(t)?;
        }
        Ok(Self {
            center,
            scale,
            bias,
            weight,
        })
    }

    fn predict(&self, a: Core, b: Core, dot: f64, d: [f64; 3]) -> Fallible<Law> {
        let x = a.into_iter().chain(b).chain([dot]).chain(d);
        let mut g = self.bias;
        for (i, v) in x.enumerate() {
            let h = (v - self.center[i]) / self.scale[i];
            for (r, w) in g.iter_mut().zip(self.weight[i]) {
                *r += h * w;
            }
        }
        if g.iter().any(|v| !v.is_finite()) {
            Err("gain")
        } else {
            Ok(g)
        }
    }
}

#[derive(Debug, PartialEq)]
struct Choice<const K: usize> {
    selected: [usize; K],
    gap: f64,
    ambiguous: usize,
}

/// Strict winners survive. Fill the cutoff band in stable public-key order.
fn select<const K: usize, T: Copy + PartialOrd + std::ops::Sub<Output = T>>(
    score: &[T; 16],
    pool: &[usize],
    bound: T,
    convert: impl Fn(T) -> f64,
) -> Choice<K> {
    let mut ranks = pool.to_vec();
    ranks.sort_by(|&a, &b| {
        score[b]
            .partial_cmp(&score[a])
            .expect("finite scores")
            .then(a.cmp(&b))
    });
    let (upper, lower) = (score[ranks[K - 1]], score[ranks[K]]);
    let mut chosen = [false; 16];
    let mut count = 0;
    let mut band = Vec::new();
    for &i in pool {
        if score[i] - lower > bound {
            chosen[i] = true;
            count += 1;
        } else if upper - score[i] <= bound {
            band.push(i);
        }
    }
    band.sort_unstable();
    for &i in band.iter().take(K - count) {
        chosen[i] = true;
    }
    let mut it = (0..16).filter(|&i| chosen[i]);
    Choice {
        selected: array::from_fn(|_| it.next().expect("top K present")),
        gap: convert(upper - lower),
        ambiguous: band.len(),
    }
}

fn choose4(p: &[Law; 16], pool: &[usize; 8], eps: f64, q64: bool) -> Choice<4> {
    if q64 {
        let mut score = [0i128; 16];
        for &i in pool {
            score[i] = fixed::entropy(&p[i]);
        }
        let unit = (1u128 << 64) as f64;
        let bound = ((eps * unit).ceil() as i128 + 32) * 2;
        select(&score, pool, bound, |x| x as f64 / unit)
    } else {
        let score = array::from_fn(|i| features(&p[i], [0.; 4])[0]);
        select(&score, pool, 2. * eps, |x| x)
    }
}
fn indices<const K: usize>(stage: &str, c: Choice<K>) -> String {
    let ids = c.selected.map(|i| i.to_string()).join(" ");
    format!("{stage} {ids} {:.17e} {}", c.gap, c.ambiguous)
}

impl State {
    fn begin(&mut self, t: &mut SplitWhitespace<'_>) -> Fallible<String> {
        (self.pre, self.q64) = match word(t)? {
            "pre" => (true, false),
            "post" => (false, false),
            "preq" => (true, true),
            "postq" => (false, true),
            _ => return Err("policy"),
        };
        self.eps = number(t)?;
        if !(0.0..=3.0).contains(&self.eps) {
            return Err("radius");
        }
        digest(word(t)?)?; // bind the generator and acoustic model profile
        self.ridge = Ridge::parse(t)?;
        for i in 0..16 {
            let id = digest(word(t)?)?;
            if i > 0 && id <= self.id[i - 1].as_str() {
                return Err("id_order");
            }
            self.id[i] = id.to_string();
            self.early[i] = law(t)?;
            self.summary[i] = features(&self.early[i], values(t)?);
        }
        let score = array::from_fn(|i| 1. - self.summary[i][1]);
        let c = select(
            &score,
            &array::from_fn::<_, 16, _>(|i| i),
            2. * self.eps,
            |x| x,
        );
        self.mid = c.selected;
        if self.pre {
            self.late = choose4(&self.early, &self.mid, self.eps, self.q64).selected;
        }
        Ok(indices("MID", c))
    }
    fn middle(&mut self, t: &mut SplitWhitespace<'_>) -> Fallible<String> {
        let mut incoming = [[0.; 16]; 16];
        for i in self.mid {
            if word(t)? != self.id[i] {
                return Err("unissued");
            }
            incoming[i] = law(t)?;
        }
        let p = if self.pre { &self.early } else { &incoming };
        let c = choose4(p, &self.mid, self.eps, self.q64);
        if self.pre && c.selected != self.late {
            return Err("precommit");
        }
        self.late = c.selected;
        Ok(indices("LATE", c))
    }
    fn late(&mut self, t: &mut SplitWhitespace<'_>) -> Fallible<String> {
        let mut g = [[0.; 16]; 4];
        for (row, i) in g.iter_mut().zip(self.late) {
            if word(t)? != self.id[i] {
                return Err("unissued");
            }
            let p = law(t)?;
            let post = features(&p, values(t)?);
            let dot = p.iter().zip(self.early[i]).map(|(x, y)| x * y).sum();
            *row = self.ridge.predict(self.summary[i], post, dot, values(t)?)?;
        }
        let joint = tiles::allocate_f64(&g, SPEND - 4, 1).map_err(|_| "budget")?;
        for i in self.mid {
            self.masks[i] = 1;
        }
        for (i, m) in self.late.into_iter().zip(joint.masks) {
            self.masks[i] = m;
        }
        self.spent = self.masks.iter().map(|&m| tiles::cost(m)).sum();
        if self.spent != joint.tiles + 4 || self.spent > SPEND {
            return Err("budget");
        }
        let masks = self.masks.map(|m| m.to_string()).join(" ");
        Ok(format!("EMIT {} {masks}", self.spent))
    }

    fn delivered(&self, t: &mut SplitWhitespace<'_>) -> Fallible<String> {
        for i in 0..16 {
            if word(t)? != self.id[i]
                || word(t)? != self.masks[i].to_string()
                || word(t)? != (512 * tiles::cost(self.masks[i])).to_string()
            {
                return Err("receipt");
            }
            for _ in 0..4 {
                digest(word(t)?)?;
            }
        }
        Ok(format!("DONE {}", 512 * self.spent))
    }

    /// Caller mutates an unpublished copy. Only a durable journal can publish it.
    pub fn step(&mut self, session: &str, request: &str) -> Fallible<String> {
        let mut t = request.split_whitespace();
        let op = word(&mut t)?.as_bytes();
        if self.count >= 4 || op != [PHASES[self.count]] {
            return Err("stage");
        }
        if word(&mut t)? != session {
            return Err("session");
        }
        let prev = word(&mut t)?;
        if prev
            != if self.count == 0 {
                "-"
            } else {
                self.receipt.as_str()
            }
        {
            return Err("parent");
        }
        let out = match op {
            b"B" => self.begin(&mut t)?,
            b"M" => self.middle(&mut t)?,
            b"L" => self.late(&mut t)?,
            b"D" => self.delivered(&mut t)?,
            _ => return Err("stage"),
        };
        if t.next().is_some() {
            return Err("trailing");
        }
        self.count += 1;
        Ok(out)
    }
}
