//! Recreate projections from PFT payloads, validating every tensor before use.
use super::{digest, record::Package};
pub const Q: i64 = 1 << 24;
pub const EVENTS: [[i64; 32]; 4] = [
    [
        16777216, 0, 0, 0, 16777216, 0, 0, 0, -16777216, -6291456, -3670016, -3145728, 5242880,
        15204352, 4194304, 8912896, 16777216, 16777216, 16777216, 16777216, 9961472, -8388608,
        -2621440, 2621440, 2097152, 8912896, 4194304, 5242880, 9437184, 13107200, 9961472, 6291456,
    ],
    [
        0, -13631488, 5767168, 0, 0, 16777216, 16777216, 0, 0, -8912896, -15728640, 1572864,
        14155776, 8388608, 9437184, 7340032, 16777216, 16777216, 0, 16777216, 12582912, 8912896,
        13107200, 10485760, 13631488, 12058624, 14155776, 13631488, 6291456, 4718592, 2621440,
        2621440,
    ],
    [
        -16777216, 4194304, 8388608, -3145728, 16777216, 16777216, 16777216, 16777216, 8388608,
        -2097152, -11010048, 7340032, 5767168, 7340032, 15204352, 7864320, 16777216, 0, 0, 0,
        -6291456, 0, 9961472, 11534336, 14680064, 6291456, 5242880, 9961472, 13631488, 5767168,
        11010048, 3670016,
    ],
    [
        8388608, -11010048, 12058624, 0, 16777216, 16777216, 16777216, 0, -4194304, 7340032,
        6291456, 2621440, 1572864, 1572864, 11010048, 11010048, 16777216, 0, 16777216, 16777216,
        -7340032, 524288, 8912896, 14680064, 15728640, 16252928, 13631488, 7340032, 4194304,
        11534336, 13107200, 7864320,
    ],
];
pub const REST: [i64; 2] = [4596297, 11996549];
fn project(w: &[f32], b: &[f32], x: &[f32]) -> Vec<f32> {
    let d = x.len();
    assert_eq!(w.len() % d, 0);
    assert!(b.is_empty() || b.len() == w.len() / d);
    w.chunks_exact(d)
        .enumerate()
        .map(|(i, row)| {
            let mut dot = 0_f32;
            for (p, v) in row.iter().zip(x) {
                dot += p * v;
            }
            dot + if b.is_empty() { 0.0 } else { b[i] }
        })
        .collect()
}

// Independent coefficient path using F64 transcendental operations. Preserve Q24 rounding.
fn step(drive: f32, clock: f32, pair: &mut [i64; 2]) {
    let x = 0.825 - f64::from(drive);
    let y = x.max(0.0);
    let z = (-y).exp();
    let gap = -(-y).exp_m1();
    let call = gap * gap * ((469. / 2474.) * (2. + z) + (2944. / 11133.) * (3. + 2. * z + z * z))
        + (640. / 3711.) * (y * (-4. * y).exp() - gap);
    let put = (1. + 3. * y) * (-3. * y).exp();
    let hit = if x >= 0. {
        (0.625 + 0.5 * y) * z * z
    } else {
        1. - 0.375 * (2. * x).exp()
    };
    let dt = 0.05 + 0.95 / (1. + (-f64::from(clock).clamp(-50., 50.)).exp());
    let rate = 0.5 + hit;
    let eq = 0.5 / rate;
    let (db, da) = ((-0.75 * dt).exp(), (-rate * dt).exp());
    let r = (rate - 0.75).abs() * dt;
    let blend = if r > 0. { -(-r).exp_m1() / r } else { 1. };
    let g = 0.1875 * hit * dt * db.max(da) * blend;
    let steady = (3. * call.clamp(0., 1.) + 9. * put + 4. * eq * hit) / 16.;
    let [db, g, rb, da, ra] = [db, g, (1. - db) * steady - g * eq, da, (1. - da) * eq].map(|v| {
        assert!(v.is_finite() && v >= 0.);
        (v * Q as f64).floor() as i64
    });
    assert!(db + g + rb <= Q && da + ra <= Q && (db + g).max(da) <= Q * 122 / 125);
    let [b, a] = *pair;
    *pair = [(db * b + g * a + Q / 2) / Q + rb, (da * a + Q / 2) / Q + ra];
    assert!(pair.iter().all(|v| (0..=Q).contains(v)));
}

pub fn floats(x: &[f32]) -> Vec<u8> {
    x.iter().flat_map(|v| v.to_le_bytes()).collect()
}
pub struct Dense<'a> {
    pkg: &'a Package,
    book: Vec<f32>,
    pub head: Vec<f32>,
}
impl<'a> Dense<'a> {
    pub fn load(pkg: &'a Package) -> Self {
        let (book, head) = pkg.load();
        let result = Self { pkg, book, head };
        result.require(1 + 8 * pkg.layers, &result.head);
        assert!(pkg.tensors.as_array().unwrap().len() == 2 + 8 * pkg.layers);
        result
    }
    fn require(&self, index: usize, x: &[f32]) {
        let t = &self.pkg.tensors[index];
        assert!(
            t[2] == x.len() && t[3].as_str() == Some(digest(&floats(x)).to_string().as_str()),
            "tensor pin"
        );
    }
    pub fn advance(&self, event: &[i64; 32], pairs: &mut [[i64; 2]]) -> (Vec<f32>, [f32; 28]) {
        let d = self.pkg.width;
        let layers = self.pkg.layers;
        assert_eq!(pairs.len(), layers * d);
        let basis = |r: usize, c: usize| {
            self.book[if c == 0 {
                4 * d
            } else {
                ((2 * r + 1) * c) % (4 * d)
            }]
        };
        let phase = |r: usize| {
            if (r * 73 + r * r * 17) % 199 < 99 {
                1_f32
            } else {
                -1_f32
            }
        };
        let scale = ((d as f64).sqrt() / 4.) as f32;
        let mut input = Vec::with_capacity(d * 32);
        for i in 0..d {
            for j in 0..32 {
                input.push(basis(i, j) * phase(i) * scale);
            }
        }
        self.require(0, &input);
        let mut h = project(&input, &[], &event.map(|v| v as f32 / Q as f32));
        let gain = 0.25 / (layers as f32).sqrt();
        let b0 = REST[0] as f32 / Q as f32;
        for layer in 0..layers {
            let affine = |site: usize, x: &[f32]| {
                let k = 4 * layer + site + 1;
                let mult = [0.25_f32, 0.125, 0.25, 1.][site];
                let mut mat = Vec::with_capacity(d * d);
                let mut bias = Vec::with_capacity(d);
                for i in 0..d {
                    let r = (i + d - (17 * k + 1) % d) % d;
                    let left = phase((i + d - 13 * k % d) % d);
                    for j in 0..d {
                        let c = (j + d - (31 * k + 3) % d) % d;
                        let v = if site == 3 { basis(c, r) } else { basis(r, c) };
                        mat.push(v * left * phase((j + 7 * k) % d) * mult);
                    }
                    let t = (((i + 37 * layer) % d) as f64 + 0.5) / (d as f64);
                    bias.push(match site {
                        1 => -2.5 + 4. * t,
                        2 => 0.25 - 0.5 * t,
                        _ => 0.,
                    } as f32);
                }
                self.require(2 * k - 1, &mat);
                self.require(2 * k, &bias);
                project(&mat, &bias, x)
            };
            let drive = affine(0, &h);
            let clock = affine(1, &h);
            let gate = affine(2, &h);
            let mut mix = vec![0_f32; d];
            for i in 0..d {
                let p = &mut pairs[layer * d + i];
                step(drive[i], clock[i], p);
                mix[i] = (p[0] as f32 * (6. / Q as f32) - 6. * b0)
                    / (1. + (-gate[i].clamp(-50., 50.)).exp());
            }
            let next = affine(3, &mix);
            for i in 0..d {
                h[i] += gain * next[i];
            }
        }
        h.push(1.);
        let scores: [f32; 28] = project(&self.head, &[], &h).try_into().unwrap();
        h.pop();
        assert!(scores.iter().all(|x| x.is_finite()));
        (h, scores)
    }
}
