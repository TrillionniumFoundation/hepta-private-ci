//! Offline CPU reconstruction of just the hidden keys and ACT rows.
//! Same scalar recurrence and events as causal_execute, four streams batched by layer.
use std::fs::File;
use std::io::{Read, Write};
const Q: i64 = 1 << 24;
const EVENTS: [[i64; 32]; 4] = [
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
const REST: [i64; 2] = [4596297, 11996549];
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

fn tensor(file: &mut File, n: usize) -> Vec<f32> {
    let mut bytes = vec![0u8; 4 * n];
    file.read_exact(&mut bytes).unwrap();
    let result = bytes
        .chunks_exact(4)
        .map(|q| f32::from_le_bytes(q.try_into().unwrap()))
        .collect::<Vec<_>>();
    assert!(result.iter().all(|x| x.is_finite()));
    result
}
fn main() {
    let args = std::env::args_os().collect::<Vec<_>>();
    assert_eq!(args.len(), 5);
    let layers: usize = args[1].to_str().unwrap().parse().unwrap();
    let d: usize = args[2].to_str().unwrap().parse().unwrap();
    assert!(matches!((layers, d), (24, 1024) | (30, 2048) | (38, 2560)));
    let mut file = File::open(&args[3]).unwrap();
    let input = tensor(&mut file, 32 * d);
    let mut h = EVENTS.map(|x| project(&input, &[], &x.map(|v| v as f32 / Q as f32)));
    let b0 = REST[0] as f32 / Q as f32;
    let gain = 0.25 / (layers as f32).sqrt();
    for _ in 0..layers {
        let mut read = |x: &[Vec<f32>; 4]| {
            let matrix = tensor(&mut file, d * d);
            let bias = tensor(&mut file, d);
            std::array::from_fn::<Vec<f32>, 4, _>(|t| project(&matrix, &bias, &x[t]))
        };
        let drive = read(&h);
        let clock = read(&h);
        let gate = read(&h);
        let mut pairs = vec![REST; d];
        let mut mix = std::array::from_fn::<Vec<f32>, 4, _>(|_| vec![0.; d]);
        for t in 0..4 {
            for i in 0..d {
                step(drive[t][i], clock[t][i], &mut pairs[i]);
                mix[t][i] = (pairs[i][0] as f32 * (6. / Q as f32) - 6. * b0)
                    / (1. + (-gate[t][i].clamp(-50., 50.)).exp());
            }
        }
        let next = read(&mix);
        for t in 0..4 {
            for i in 0..d {
                h[t][i] += gain * next[t][i];
            }
        }
    }
    let heads = tensor(&mut file, 28 * (d + 1));
    assert_eq!(file.read(&mut [0]).unwrap(), 0);
    let mut output = File::create_new(&args[4]).unwrap();
    for x in h
        .iter()
        .flatten()
        .chain(heads[20 * (d + 1)..24 * (d + 1)].iter())
    {
        assert!(x.is_finite() && x.abs() <= 8.);
        output.write_all(&x.to_le_bytes()).unwrap();
    }
    output.sync_all().unwrap();
}
