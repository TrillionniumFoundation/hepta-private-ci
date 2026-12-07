mod cell_head_ridge {
    #[derive(Debug, PartialEq)]
    pub enum CellHeadRidgeError {
        Numerical,
        Condition,
        Shape,
        Identity,
        Capacity,
    }
}
mod certificate;
mod native_baseline;
mod ridge;
use cell_head_ridge::CellHeadRidgeError as Error;
use ridge::{Prior, Q, Row, Stats, Stream};
use std::hint::black_box;
use std::time::Instant;

fn fixture(p: usize, n: usize, seed: u64) -> Vec<Row> {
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
            if p == 4 {
                let i = i as i64;
                x[0] = (i % 5 - 2) * Q / 4;
                x[1] = ((3 * i) % 7 - 3) * Q / 4;
                x[2] = ((i * i) % 11 - 5) * Q / 8;
            } else {
                for value in &mut x[..p - 1] {
                    *value = ((next() % 257) as i64 - 128) * Q / 128;
                }
            }
            x[p - 1] = Q;
            let first = if p == 4 {
                ((5 * i + 1) % 7 < 3) as i64
            } else {
                (next() & 1) as i64
            };
            Row {
                id: i as u64,
                source: (i / 4) as u64,
                contract: 1,
                x,
                y: vec![first * Q, (1 - first) * Q],
            }
        })
        .collect()
}

fn difference(left: &[f64], right: &[f64]) -> f64 {
    assert_eq!(left.len(), right.len());
    left.iter()
        .zip(right)
        .map(|(a, b)| (a - b).abs())
        .fold(0.0, f64::max)
}

fn q24_differences(left: &[f64], right: &[f64]) -> usize {
    left.iter()
        .zip(right)
        .filter(|(a, b)| (*a * Q as f64).round() as i64 != (*b * Q as f64).round() as i64)
        .count()
}

fn compare(p: usize, n: usize) {
    let mut checks = 0;
    let mut largest: f64 = 0.0;
    let mut largest_condition: f64 = 0.0;
    let mut largest_residual: f64 = 0.0;
    let mut q24 = 0;
    let mut fallback_count = 0;
    for seed in [7, 19, 41, 73, 109, 151, 197] {
        for reverse in [false, true] {
            let mut rows = fixture(p, n, seed);
            if reverse {
                rows.reverse();
            }
            let mut stream = Stream::new(Prior::fixture(p)).unwrap();
            for row in rows {
                stream.append(row).unwrap();
                let native = stream.stats.native().unwrap();
                let (candidate, fallback) = checked_fast(&stream);
                fallback_count += usize::from(fallback);
                largest = largest.max(difference(&native.coefficients, &candidate.coefficients));
                largest_condition = largest_condition.max(candidate.condition_estimate);
                largest_residual = largest_residual.max(candidate.maximum_relative_residual);
                q24 += q24_differences(&native.coefficients, &candidate.coefficients);
                checks += 1;
            }
        }
    }
    println!(
        "{{\"kind\":\"prefix-equivalence\",\"p\":{p},\"n\":{n},\"checks\":{checks},\"max_weight_error\":{largest:e},\"q24_mismatches\":{q24},\"max_condition\":{largest_condition:e},\"max_relative_residual\":{largest_residual:e}}}"
    );
    assert!(largest <= 1e-8 && q24 == 0);
    println!(
        "{{\"kind\":\"fallback-count\",\"p\":{p},\"prefixes\":{checks},\"fallbacks\":{fallback_count}}}"
    );
}

fn controls() {
    let rows = fixture(4, 16, 7);
    let mut stream = Stream::new(Prior::fixture(4)).unwrap();
    stream.append(rows[0].clone()).unwrap();
    let before = stream.qr.coefficients();
    assert_eq!(stream.append(rows[0].clone()), Err(Error::Identity));
    let mut changed = rows[1].clone();
    changed.contract = 2;
    assert_eq!(stream.append(changed), Err(Error::Identity));
    let mut changed = rows[1].clone();
    changed.x.pop();
    assert_eq!(stream.append(changed), Err(Error::Shape));
    let mut changed = rows[1].clone();
    changed.x[0] = 8 * Q + 1;
    assert_eq!(stream.append(changed), Err(Error::Shape));
    assert_eq!(stream.qr.coefficients(), before);
    for row in rows.iter().skip(1) {
        stream.append(row.clone()).unwrap();
    }
    let mut withdrawal_error: f64 = 0.0;
    let mut withdrawal_q24 = 0;
    for mask in 0..16 {
        let mut retained = stream.clone();
        for source in 0..4 {
            if mask & (1 << source) != 0 {
                assert_eq!(retained.withdraw_source(source).unwrap(), 4);
            }
        }
        let mut cold = Stream::new(Prior::fixture(4)).unwrap();
        for row in rows.iter().rev().filter(|r| mask & (1 << r.source) == 0) {
            cold.append(row.clone()).unwrap();
        }
        let (actual, _) = checked_fast(&retained);
        let rebuilt = cold.stats.native().unwrap();
        withdrawal_error =
            withdrawal_error.max(difference(&actual.coefficients, &rebuilt.coefficients));
        withdrawal_q24 += q24_differences(&actual.coefficients, &rebuilt.coefficients);
    }
    assert!(withdrawal_error <= 1e-8 && withdrawal_q24 == 0);
    let mut narrow = Prior::fixture(4);
    narrow.lambda = Q / 32768;
    let mut bad = Stream::new(narrow).unwrap();
    for id in 0..16 {
        bad.append(Row {
            id,
            source: 0,
            contract: 1,
            x: vec![Q; 4],
            y: vec![Q, 0],
        })
        .unwrap();
    }
    let native_refusal = bad.stats.native().err().expect("native must refuse");
    let qr_refusal = bad.qr.checked(&bad.stats).err().expect("QR must refuse");
    assert_eq!(native_refusal, Error::Condition);
    assert_eq!(qr_refusal, Error::Condition);
    let mut full = Stream::new(Prior::fixture(15)).unwrap();
    for row in fixture(15, 256, 7) {
        full.append(row).unwrap();
    }
    let mut beyond = fixture(15, 1, 19).remove(0);
    beyond.id = 256;
    assert_eq!(full.append(beyond), Err(Error::Capacity));
    println!(
        "{{\"kind\":\"controls\",\"duplicate_contract_shape_bound_capacity_refused\":true,\"rejected_append_unchanged\":true,\"withdrawal_subsets\":16,\"withdrawal_max_error\":{withdrawal_error:e},\"withdrawal_q24_mismatches\":{withdrawal_q24},\"native_ill_conditioned_refusal\":\"{native_refusal:?}\",\"qr_ill_conditioned_refusal\":\"{qr_refusal:?}\"}}"
    );
    let (exact, _) = checked_fast(&stream);
    println!(
        "{{\"kind\":\"exact-fixture-weights\",\"action_major\":{:?}}}",
        exact.coefficients
    );
}

fn checked_fast(stream: &Stream) -> (native_baseline::RidgeSolution, bool) {
    let weights = stream.qr.coefficients();
    match certificate::certify(&stream.stats, &weights).unwrap() {
        Some(certified) => (certified.solution, false),
        None => (stream.qr.checked(&stream.stats).unwrap(), true),
    }
}

fn certificate_controls() {
    let mut stream = Stream::new(Prior::fixture(4)).unwrap();
    for row in fixture(4, 16, 7) {
        stream.append(row).unwrap();
    }
    let original = stream.qr.coefficients();
    assert!(
        certificate::certify(&stream.stats, &original)
            .unwrap()
            .is_some()
    );
    let mut changed = original.clone();
    changed[0] += 0.001;
    assert!(matches!(
        certificate::certify(&stream.stats, &changed),
        Err(Error::Numerical)
    ));
    for bad in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY, f64::MAX] {
        changed = original.clone();
        changed[0] = bad;
        assert!(matches!(
            certificate::certify(&stream.stats, &changed),
            Err(Error::Numerical)
        ));
    }
    let mut prior = Prior::fixture(4);
    prior.lambda = 0;
    assert!(matches!(Stats::new(&prior), Err(Error::Shape)));
    prior.lambda = Q / 8;
    prior.w0.fill(0);
    let mut zero = Stream::new(prior).unwrap();
    for mut row in fixture(4, 16, 7) {
        row.y.fill(0);
        zero.append(row).unwrap();
    }
    let cert = certificate::certify(&zero.stats, &zero.qr.coefficients())
        .unwrap()
        .unwrap();
    assert_eq!(cert.relative_bounds, vec![0.0, 0.0]);
    let mut weak = Prior::fixture(4);
    weak.lambda = Q / 32768;
    let mut bad = Stream::new(weak).unwrap();
    for id in 0..16 {
        bad.append(Row {
            id,
            source: 0,
            contract: 1,
            x: vec![Q; 4],
            y: vec![Q, 0],
        })
        .unwrap();
    }
    assert!(
        certificate::certify(&bad.stats, &bad.qr.coefficients())
            .unwrap()
            .is_none()
    );
    assert_eq!(bad.qr.checked(&bad.stats).err(), Some(Error::Condition));
    println!(
        "{{\"kind\":\"certificate-controls\",\"corrupted_weights_refused\":true,\"nonfinite_refused\":true,\"nonpositive_prior_refused\":true,\"zero_column_exact\":true,\"condition_fallback_refuses\":true}}"
    );
}

fn write_traces() {
    for (p, n) in [
        (4, 16),
        (15, 1),
        (15, 16),
        (15, 256),
        (65, 1),
        (65, 16),
        (65, 256),
    ] {
        let mut stream = Stream::new(Prior::fixture(p)).unwrap();
        for row in fixture(p, n, 7) {
            stream.append(row).unwrap();
        }
        let w = stream.qr.coefficients();
        let cert = certificate::certify(&stream.stats, &w).unwrap().unwrap();
        let content = certificate::trace(&stream.stats, &w, &cert);
        std::fs::write(format!("trace-p{p}-n{n}.json"), content).unwrap();
    }
}

fn primitive_traces() {
    let mut output = String::new();
    for integer in [
        0i128,
        1,
        -1,
        (1i128 << 62) + 1,
        -(1i128 << 62) - 1,
        (1i128 << 69) - 7,
    ] {
        for factor in [
            0.0,
            1.0,
            -1.0,
            f64::from_bits(1),
            -f64::from_bits(1),
            1.0 / 3.0,
        ] {
            let interval = certificate::Interval::q48(integer).mul_point(factor);
            output.push_str(&format!("{{\"op\":\"q48-mul\",\"integer\":\"{integer}\",\"factor_bits\":\"{:016x}\",\"lo_bits\":\"{:016x}\",\"hi_bits\":\"{:016x}\"}}\n", factor.to_bits(), interval.lo.to_bits(), interval.hi.to_bits()));
        }
    }
    std::fs::write("primitive-trace.jsonl", output).unwrap();
}

fn run_mode(prior: &Prior, rows: &[Row], mode: usize) -> (f64, usize) {
    let mut sum = 0.0;
    let mut fallbacks = 0;
    if mode == 0 {
        let mut stats = Stats::new(prior).unwrap();
        for row in rows {
            stats.add(row).unwrap();
            sum += black_box(stats.native().unwrap().coefficients)[0];
        }
    } else {
        let mut stream = Stream::new(prior.clone()).unwrap();
        for row in rows {
            stream.append(row.clone()).unwrap();
            let solution = if mode == 1 {
                stream.qr.checked(&stream.stats).unwrap()
            } else {
                let (solution, fallback) = checked_fast(&stream);
                fallbacks += usize::from(fallback);
                solution
            };
            sum += black_box(solution.coefficients)[0];
        }
    }
    (black_box(sum), fallbacks)
}

fn benchmark(p: usize, n: usize) {
    let prior = Prior::fixture(p);
    let rows = fixture(p, n, 7);
    let mut samples = vec![Vec::new(); 3];
    let mut checksum = [0.0; 3];
    let mut fallback_counts = [0; 3];
    for round in 0..9 {
        for position in 0..3 {
            let mode = (round + position) % 3;
            let start = Instant::now();
            let (sum, fallback) = run_mode(&prior, black_box(&rows), mode);
            checksum[mode] = sum;
            fallback_counts[mode] += fallback;
            let elapsed = start.elapsed().as_secs_f64();
            if round >= 2 {
                samples[mode].push(elapsed);
            }
        }
    }
    for mode in 0..3 {
        assert!((checksum[mode] - checksum[0]).abs() < 1e-8);
        println!(
            "{{\"kind\":\"timing\",\"p\":{p},\"n\":{n},\"mode\":{mode},\"seconds\":{:?},\"checksum\":{},\"fallbacks\":{}}}",
            samples[mode], checksum[mode], fallback_counts[mode]
        );
    }
}

fn main() {
    controls();
    certificate_controls();
    write_traces();
    primitive_traces();
    for (p, n) in [(4, 16), (15, 256), (65, 256)] {
        compare(p, n);
        benchmark(p, n);
    }
    println!(
        "{{\"kind\":\"completed\",\"task_quality_evaluated\":false,\"native_integration\":false,\"production_pouw\":false}}"
    );
}
