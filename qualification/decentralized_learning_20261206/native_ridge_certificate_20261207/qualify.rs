mod cell_head_ridge {
    #[derive(Debug, PartialEq)]
    pub enum CellHeadRidgeError {
        Numerical,
        Condition,
        Shape,
        Capacity,
    }
}
mod certificate;
mod fast;
mod interval;
mod moments;
mod native_baseline;
use moments::Moments;
use moments::Row;
use moments::Q;
use std::hint::black_box;
use std::time::Instant;
const LAMBDAS: [f64; 12] = [
    f64::from_bits(1),
    f64::MIN_POSITIVE,
    1.0 / 1099511627776.0,
    1.0 / 16777216.0,
    1e-6,
    0.1,
    0.125,
    1.0 / 3.0,
    1.0,
    8.0,
    std::f64::consts::PI,
    1e6,
];
fn fixture(p: usize, n: usize, seed: u64, fine: bool) -> Vec<Row> {
    let mut state = seed;
    let mut next = || {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        state
    };
    (0..n)
        .map(|i| {
            let mut x = vec![0; p];
            for v in &mut x[..p - 1] {
                *v = if fine {
                    (next() % ((2 * Q + 1) as u64)) as i64 - Q
                } else {
                    ((next() % 257) as i64 - 128) * Q / 128
                };
            }
            x[p - 1] = Q;
            let first = (next() & 1) as i64;
            let _ = i;
            Row {
                x,
                y: vec![first * Q, (1 - first) * Q],
            }
        })
        .collect()
}
fn prior(p: usize) -> Vec<i64> {
    let mut w = vec![0; 2 * p];
    for (j, v) in w.iter_mut().enumerate() {
        *v = ((j * 7 % 17) as i64 - 8) * Q / 32;
    }
    w[p - 1] = Q / 2;
    w[2 * p - 1] = Q / 2;
    w
}
fn make(p: usize, rows: &[Row]) -> Moments {
    let mut m = Moments::new(p, 2).unwrap();
    for r in rows {
        m.append(r).unwrap();
    }
    m
}
fn bits(v: &[f64]) -> Vec<String> {
    v.iter().map(|x| format!("{:016x}", x.to_bits())).collect()
}
fn trace(
    name: &str,
    m: &Moments,
    rows: &[Row],
    lambda: f64,
    prior: &[i64],
    c: &certificate::Certificate,
    w: &[f64],
) {
    let (p, k, g, hq) = m.exact();
    let (mut a, mut h) = m.native_inputs(lambda, prior).unwrap();
    for x in a.iter_mut().chain(&mut h) {
        *x /= c.scale;
    }
    let x: Vec<_> = rows.iter().map(|r| r.x.clone()).collect();
    let y: Vec<_> = rows.iter().map(|r| r.y.clone()).collect();
    let ints = |v: &[i128]| v.iter().map(|x| x.to_string()).collect::<Vec<_>>();
    let metadata = [
        c.scale,
        c.inverse_b_upper,
        c.error_norm_upper,
        c.alpha_upper,
        c.inverse_a_upper,
        c.norm_lower,
        c.norm_upper,
        c.condition_upper,
    ];
    std::fs::write(name,format!(
        "{{\"schema\":\"hepta.native-ridge-general-certificate.trace.v1\",\"p\":{p},\"k\":{k},\"lambda_bits\":\"{:016x}\",\"x\":{x:?},\"y\":{y:?},\"prior_q24\":{prior:?},\"gram_data_q48\":{:?},\"rhs_data_q48\":{:?},\"matrix_bits\":{:?},\"rhs_bits\":{:?},\"weight_bits\":{:?},\"bound_bits\":{:?},\"residual_upper_bits\":{:?},\"denominator_lower_bits\":{:?},\"relative_upper_bits\":{:?}}}\n",
        lambda.to_bits(),ints(g),ints(hq),bits(&a),bits(&h),bits(w),bits(&metadata),
        bits(&c.residual_upper),bits(&c.denominator_lower),bits(&c.relative_upper))).unwrap();
}
fn compare() {
    let (mut total, mut certified, mut fallback, mut refusals, mut traces) = (0, 0, 0, 0, 0);
    let mut max_condition: f64 = 0.0;
    let mut max_residual: f64 = 0.0;
    for p in [4, 15, 65] {
        for n in [1, 16, 256] {
            for seed in [7, 19, 41] {
                for fine in [false, true] {
                    for reverse in [false, true] {
                        let mut rows = fixture(p, n, seed, fine);
                        if reverse {
                            rows.reverse();
                        }
                        let m = make(p, &rows);
                        let w0 = prior(p);
                        for (li, lambda) in LAMBDAS.iter().copied().enumerate() {
                            let (g, h) = m.native_inputs(lambda, &w0).unwrap();
                            let native = native_baseline::solve(g, h, p, 2);
                            let actual = fast::solve(&m, lambda, &w0);
                            total += 1;
                            if actual.certificate.is_some() {
                                certified += 1;
                            } else {
                                fallback += 1;
                            }
                            match (native, actual.result) {
                                (Ok(a), Ok(b)) => {
                                    assert_eq!(
                                        bits(&a.coefficients),
                                        bits(&b.coefficients),
                                        "coefficient bits differ p{p} n{n} seed{seed} fine{fine} reverse{reverse} li{li}"
                                    );
                                    if let Some(c) = actual.certificate {
                                        max_condition = max_condition.max(c.condition_upper);
                                        max_residual =
                                            max_residual.max(b.maximum_relative_residual);
                                        if seed == 7
                                            && !reverse
                                            && ((p == 4 && n == 16 && !fine && li == 5)
                                                || (p == 15 && fine && li == 7)
                                                || (p == 65 && fine && li == 10))
                                        {
                                            trace(
                                                &format!("trace-p{p}-n{n}.json"),
                                                &m,
                                                &rows,
                                                lambda,
                                                &w0,
                                                &c,
                                                &b.coefficients,
                                            );
                                            traces += 1;
                                        }
                                    }
                                }
                                (Err(a), Err(b)) => {
                                    assert_eq!(a, b);
                                    refusals += 1;
                                }
                                (a, b) => panic!(
                                    "qualification result differs p{p} n{n} seed{seed} fine{fine} reverse{reverse} li{li}: native={:?} fast={:?}",
                                    a.err(),
                                    b.err()
                                ),
                            }
                        }
                    }
                }
            }
        }
    }
    assert_eq!(total, 1296);
    assert_eq!(traces, 7);
    println!(
        "{{\"kind\":\"comparison\",\"cases\":{total},\"certified\":{certified},\"fallback\":{fallback},\"matching_refusals\":{refusals},\"coefficient_bit_mismatches\":0,\"traces\":{traces},\"max_condition_upper\":{max_condition:e},\"max_relative_upper\":{max_residual:e}}}"
    );
}
fn controls() {
    use cell_head_ridge::CellHeadRidgeError as E;
    let rows = fixture(4, 16, 7, true);
    let m = make(4, &rows);
    let w0 = prior(4);
    for lambda in [0.0, -0.0, -1.0, f64::NAN, f64::INFINITY, 1e6 + 1.0] {
        assert_eq!(m.native_inputs(lambda, &w0), Err(E::Shape));
    }
    let mut empty = Moments::new(4, 2).unwrap();
    assert_eq!(empty.native_inputs(0.125, &w0), Err(E::Shape));
    let before = empty.exact().2.to_vec();
    let mut bad = rows[0].clone();
    bad.x[0] = 8 * Q + 1;
    assert_eq!(empty.append(&bad), Err(E::Shape));
    assert_eq!(empty.exact().2, before);
    bad = rows[0].clone();
    bad.x.pop();
    assert_eq!(empty.append(&bad), Err(E::Shape));
    for _ in 0..256 {
        empty.append(&rows[0]).unwrap();
    }
    assert_eq!(empty.append(&rows[0]), Err(E::Capacity));
    let out = fast::solve(&m, 0.125, &w0);
    assert!(out.certificate.is_some());
    let c = out.certificate.unwrap();
    let w = out.result.unwrap().coefficients;
    let (mut a, mut h) = m.native_inputs(0.125, &w0).unwrap();
    for v in a.iter_mut().chain(&mut h) {
        *v /= c.scale;
    }
    for invalid in [f64::NAN, f64::INFINITY, f64::MAX] {
        let mut wrong = w.clone();
        wrong[0] = invalid;
        assert!(certificate::certify(&m, 0.125, c.scale, &a, &h, &wrong).is_none());
    }
    let mut wrong = w.clone();
    wrong[0] += 0.001;
    assert!(certificate::certify(&m, 0.125, c.scale, &a, &h, &wrong).is_none());
    assert!(certificate::certify(&m, 0.125, 0.0, &a, &h, &w).is_none());
    assert!(certificate::certify(&m, 0.125, c.scale, &vec![0.0; 16], &h, &w).is_none());
    let mut zero = Moments::new(4, 2).unwrap();
    let mut row = rows[0].clone();
    row.y = vec![0, 0];
    zero.append(&row).unwrap();
    let z = fast::solve(&zero, 0.125, &[0; 8]);
    let zc = z.certificate.unwrap();
    assert_eq!(zc.relative_upper, vec![0.0; 2]);
    assert_eq!(zc.residual_upper, vec![0.0; 2]);
    assert!(z.result.unwrap().coefficients.iter().all(|v| *v == 0.0));
    let (mut large, lp) = (Moments::new(65, 17).unwrap(), vec![8 * Q; 65 * 17]);
    for _ in 0..256 {
        large
            .append(&Row {
                x: vec![8 * Q; 64].into_iter().chain([Q]).collect(),
                y: vec![8 * Q; 17],
            })
            .unwrap();
    }
    let (g, h) = large.native_inputs(1e6, &lp).unwrap();
    let refv = native_baseline::solve(g, h, 65, 17).unwrap();
    let got = fast::solve(&large, 1e6, &lp);
    assert!(got.certificate.is_some());
    assert_eq!(
        bits(&refv.coefficients),
        bits(&got.result.unwrap().coefficients)
    );
    println!(
        "{{\"kind\":\"controls\",\"invalid_lambda\":6,\"private_data_shape_range_capacity\":true,\"nonfinite_and_corrupted_weights\":true,\"wrong_normalized_matrix\":true,\"zero_column\":true,\"p65_k17_n256_max_domain\":true}}"
    );
}
fn timing() {
    for (p, n) in [(4, 16), (15, 256), (65, 256)] {
        let m = make(p, &fixture(p, n, 7, true));
        let w0 = prior(p);
        let lambda = 0.125;
        let mut values = [Vec::new(), Vec::new()];
        // Each measured batch includes 64 materializations and solves; data accumulation is excluded.
        for round in 0..9 {
            for position in 0..2 {
                let mode = (round + position) % 2;
                let started = Instant::now();
                for _ in 0..64 {
                    if mode == 0 {
                        let (g, h) = m.native_inputs(lambda, &w0).unwrap();
                        black_box(native_baseline::solve(g, h, p, 2).unwrap());
                    } else {
                        let out = fast::solve(&m, lambda, &w0);
                        assert!(out.certificate.is_some());
                        black_box(out.result.unwrap());
                    }
                }
                if round >= 2 {
                    values[mode].push(started.elapsed().as_secs_f64());
                }
            }
        }
        for (mode, seconds) in values.into_iter().enumerate() {
            println!(
                "{{\"kind\":\"timing\",\"p\":{p},\"n\":{n},\"repeats_per_batch\":64,\"mode\":{mode},\"seconds\":{seconds:?}}}"
            );
        }
    }
}
fn main() {
    compare();
    controls();
    timing();
}
