// Copyright 2026 TrillionniumFoundation
// Licensed under the Apache License, Version 2.0.
//
// Fixed, cold-start first-order proposals for an immutable HNPLAN01 P+.
// This program does not read a model, run an ISA, evaluate a policy, or accept
// a parameter edit. Independent exact stored-parameter/value gates are required.
use std::fs::{self, File, OpenOptions};
use std::io::{self, Write};
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::time::Instant;

const N: usize = 147;
const MAX_ROWS: usize = 2048;
const STEPS: usize = 16_384;
const CHECKPOINTS: [usize; 4] = [16, 256, 4096, STEPS];
type Res<T> = Result<T, String>;

#[derive(Clone, Copy)]
enum Algorithm {
    Pgd,
    Fista,
    CyclicCoordinate,
}

impl Algorithm {
    fn parse(s: &str) -> Res<Self> {
        match s {
            "dual_pgd" => Ok(Self::Pgd),
            "dual_fista" => Ok(Self::Fista),
            "dual_cyclic_coordinate" => Ok(Self::CyclicCoordinate),
            _ => Err("unregistered algorithm".into()),
        }
    }
}

#[derive(Default, Clone, Copy)]
struct Work {
    transpose_products: u64,
    forward_products: u64,
    coordinate_update_products: u64,
    multiplier_updates: u64,
    momentum_updates: u64,
    norm_products: u64,
}

impl Work {
    fn json(self) -> String {
        format!(
            r#"{{"transpose_products":{},"forward_products":{},"coordinate_update_products":{},"multiplier_updates":{},"momentum_updates":{},"norm_products":{}}}"#,
            self.transpose_products, self.forward_products, self.coordinate_update_products,
            self.multiplier_updates, self.momentum_updates, self.norm_products
        )
    }
}

struct Problem {
    a: Vec<[f64; N]>,
    b: Vec<f64>,
    row_upper: Vec<f64>,
    frobenius_upper: f64,
}

fn need(ok: bool, message: &str) -> Res<()> {
    if ok { Ok(()) } else { Err(message.into()) }
}

fn projected_step(value: f64, rate: f64, residual: f64) -> Res<f64> {
    need(value.is_finite() && rate.is_finite() && rate >= 0.0 && residual.is_finite(),
         "nonfinite projected-step input")?;
    let increment = rate * residual;
    need(increment.is_finite(), "nonfinite projected-step product")?;
    let unprojected = value + increment;
    need(unprojected.is_finite(), "nonfinite unprojected multiplier")?;
    Ok(unprojected.max(0.0))
}

// Under ordinary correctly rounded F64 operations, next_up after every
// nonnegative multiplication and addition is an upper bound for the exact sum.
// The independent owner will check these words against exact dyadic arithmetic.
fn norm_upper(row: &[f64; N]) -> f64 {
    if row.iter().all(|&v| v == 0.0) {
        return 0.0;
    }
    let mut sum = 0.0;
    for &v in row {
        let product = (v * v).next_up();
        sum = (sum + product).next_up();
    }
    sum
}

impl Problem {
    fn parse(bytes: &[u8]) -> Res<Self> {
        need(bytes.len() >= 16 && &bytes[..8] == b"HNPLAN01", "problem magic")?;
        let n = u32::from_le_bytes(bytes[8..12].try_into().unwrap()) as usize;
        let m = u32::from_le_bytes(bytes[12..16].try_into().unwrap()) as usize;
        need(n == N && (1..=MAX_ROWS).contains(&m), "complete fixed dimension/row cap")?;
        need(bytes.len() == 16 + m * (N + 1) * 8, "complete wire extent")?;
        let mut a = Vec::with_capacity(m);
        let mut b = Vec::with_capacity(m);
        let mut row_upper = Vec::with_capacity(m);
        let mut frobenius_upper = 0.0;
        for raw in bytes[16..].chunks_exact((N + 1) * 8) {
            let rhs = f64::from_le_bytes(raw[..8].try_into().unwrap());
            need(rhs.is_finite() && rhs.abs() <= 256.0, "finite bounded P+ rhs")?;
            let mut row = [0.0; N];
            for (slot, word) in row.iter_mut().zip(raw[8..].chunks_exact(8)) {
                *slot = f64::from_le_bytes(word.try_into().unwrap());
                need(slot.is_finite() && slot.abs() <= 1.0, "finite bounded coefficient")?;
            }
            need(row.iter().filter(|&&v| v != 0.0).count() <= 98, "two H49 blocks per row")?;
            let upper = norm_upper(&row);
            need(upper > 0.0 || rhs <= 0.0, "zero row has a positive P+ rhs")?;
            frobenius_upper = (frobenius_upper + upper).next_up();
            a.push(row);
            b.push(rhs);
            row_upper.push(upper);
        }
        if row_upper.iter().all(|&v| v == 0.0) {
            frobenius_upper = 0.0;
        }
        need(frobenius_upper.is_finite(), "finite Lipschitz upper bound")?;
        Ok(Self { a, b, row_upper, frobenius_upper })
    }

    fn transpose(&self, lambda: &[f64], work: &mut Work) -> Res<[f64; N]> {
        need(lambda.len() == self.a.len(), "complete multiplier extent")?;
        let mut x = [0.0; N];
        // Fixed row order; no sparsity shortcut, reduction reordering or QR.
        for (row, &v) in self.a.iter().zip(lambda) {
            for (slot, &coefficient) in x.iter_mut().zip(row) {
                let product = coefficient * v;
                *slot += product;
            }
        }
        work.transpose_products += (self.a.len() * N) as u64;
        need(x.iter().all(|v| v.is_finite()), "nonfinite transpose result")?;
        Ok(x)
    }

    fn dot(&self, row: usize, x: &[f64; N], work: &mut Work) -> Res<f64> {
        let mut value = 0.0;
        for (&a, &b) in self.a[row].iter().zip(x) {
            let product = a * b;
            value += product;
        }
        work.forward_products += N as u64;
        need(value.is_finite(), "nonfinite forward dot")?;
        Ok(value)
    }
}

struct State {
    lambda: Vec<f64>,
    extrapolated: Vec<f64>,
    x: [f64; N],
    acceleration: f64,
    work: Work,
}

impl State {
    fn zero(p: &Problem) -> Self {
        Self {
            lambda: vec![0.0; p.a.len()],
            extrapolated: vec![0.0; p.a.len()],
            x: [0.0; N],
            acceleration: 1.0,
            work: Work { norm_products: (p.row_upper.iter().filter(|&&v| v > 0.0).count() * N) as u64, ..Work::default() },
        }
    }

    fn step(&mut self, p: &Problem, algorithm: Algorithm) -> Res<()> {
        let rate = if p.frobenius_upper == 0.0 {
            0.0
        } else {
            (1.0 / p.frobenius_upper).next_down()
        };
        need(rate.is_finite() && rate >= 0.0, "finite nonnegative global rate")?;
        match algorithm {
            Algorithm::Pgd | Algorithm::Fista => {
                let accelerated = matches!(algorithm, Algorithm::Fista);
                let input = if accelerated { &self.extrapolated } else { &self.lambda };
                let x = p.transpose(input, &mut self.work)?;
                let mut next = Vec::with_capacity(p.a.len());
                for (i, &v) in input.iter().enumerate() {
                    let residual = p.b[i] - p.dot(i, &x, &mut self.work)?;
                    let value = projected_step(v, rate, residual)?;
                    next.push(value);
                }
                self.work.multiplier_updates += p.a.len() as u64;
                if accelerated {
                    let t = (1.0 + (1.0 + 4.0 * self.acceleration * self.acceleration).sqrt()) / 2.0;
                    let beta = (self.acceleration - 1.0) / t;
                    for ((y, &new), &old) in self.extrapolated.iter_mut().zip(&next).zip(&self.lambda) {
                        *y = new + beta * (new - old);
                        need(y.is_finite(), "nonfinite extrapolated multiplier")?;
                    }
                    self.work.momentum_updates += p.a.len() as u64;
                    self.acceleration = t;
                }
                self.lambda = next;
            }
            Algorithm::CyclicCoordinate => {
                for i in 0..p.a.len() {
                    if p.row_upper[i] == 0.0 {
                        continue;
                    }
                    let residual = p.b[i] - p.dot(i, &self.x, &mut self.work)?;
                    let step = (1.0 / p.row_upper[i]).next_down();
                    need(step.is_finite() && step > 0.0, "finite positive coordinate rate")?;
                    let next = projected_step(self.lambda[i], step, residual)?;
                    let difference = next - self.lambda[i];
                    for (x, &a) in self.x.iter_mut().zip(&p.a[i]) {
                        let product = difference * a;
                        *x += product;
                        need(x.is_finite(), "nonfinite coordinate update")?;
                    }
                    self.lambda[i] = next;
                    self.work.multiplier_updates += 1;
                    self.work.coordinate_update_products += N as u64;
                }
            }
        }
        // Every iteration returns the complete C^T lambda in fixed source-row
        // order, eliminating accumulated coordinate-update drift.
        self.x = p.transpose(&self.lambda, &mut self.work)?;
        need(self.lambda.iter().all(|v| v.is_finite() && *v >= 0.0), "nonnegative finite lambda")?;
        Ok(())
    }
}

fn write_once(path: &Path, bytes: &[u8]) -> io::Result<()> {
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    if fs::read(path)? != bytes {
        return Err(io::Error::other("output readback differs"));
    }
    Ok(())
}

fn words(values: &[f64]) -> Vec<u8> {
    values.iter().flat_map(|v| v.to_bits().to_le_bytes()).collect()
}

fn run() -> Res<()> {
    let args: Vec<_> = std::env::args().collect();
    need(args.len() == 4, "usage: fixed-Pplus-wire algorithm new-output-directory")?;
    let algorithm = Algorithm::parse(&args[2])?;
    let input = Path::new(&args[1]);
    let before = fs::symlink_metadata(input).map_err(|e| e.to_string())?;
    need(before.is_file() && before.nlink() == 1 && before.len() <= (16 + MAX_ROWS * (N + 1) * 8) as u64,
         "bounded ordinary unique-link input")?;
    let raw = fs::read(input).map_err(|e| e.to_string())?;
    let problem = Problem::parse(&raw)?;
    let output = Path::new(&args[3]);
    fs::create_dir(output).map_err(|e| e.to_string())?;
    let started = Instant::now();
    let mut state = State::zero(&problem);
    write_once(&output.join("ROW_NORM_UPPER.f64le"), &words(&problem.row_upper)).map_err(|e| e.to_string())?;
    for iteration in 1..=STEPS {
        state.step(&problem, algorithm)?;
        if CHECKPOINTS.contains(&iteration) {
            let point_name = format!("step_{iteration:05}.POINT.f64le");
            let dual_name = format!("step_{iteration:05}.LAMBDA.f64le");
            write_once(&output.join(&point_name), &words(&state.x)).map_err(|e| e.to_string())?;
            write_once(&output.join(&dual_name), &words(&state.lambda)).map_err(|e| e.to_string())?;
            let report = format!(
                r#"{{"schema":1,"algorithm":"{}","iteration":{},"dimensions":147,"rows":{},"cold_start":true,"QR_warm_start":false,"fixed_step_schedule":[16,256,4096,16384],"frobenius_upper_word":"{:016x}","point":"{}","lambda":"{}","work":{},"wall_nanoseconds_through_checkpoint_vectors":{},"model_quality_or_edit_acceptance_claimed":false}}"#,
                args[2], iteration, problem.a.len(), problem.frobenius_upper.to_bits(),
                point_name, dual_name, state.work.json(), started.elapsed().as_nanos()
            ) + "\n";
            write_once(&output.join(format!("step_{iteration:05}.json")), report.as_bytes()).map_err(|e| e.to_string())?;
        }
    }
    let after = fs::symlink_metadata(input).map_err(|e| e.to_string())?;
    need(before.dev() == after.dev() && before.ino() == after.ino() && before.len() == after.len()
         && before.mtime() == after.mtime() && before.mtime_nsec() == after.mtime_nsec()
         && before.ctime() == after.ctime() && before.ctime_nsec() == after.ctime_nsec()
         && fs::read(input).map_err(|e| e.to_string())? == raw, "input changed")?;
    let done = format!(
        r#"{{"schema":1,"status":"COMPLETE_FIXED_FIRST_ORDER_PROPOSALS_NOT_ACCEPTANCE","algorithm":"{}","iterations":16384,"checkpoints":4,"work":{},"wall_nanoseconds_before_final_receipt":{},"new_NN_DP_QR_calls":0,"true_global_or_policy_optimality_claimed":false}}"#,
        args[2], state.work.json(), started.elapsed().as_nanos()
    ) + "\n";
    write_once(&output.join("RESULT.json"), done.as_bytes()).map_err(|e| e.to_string())?;
    File::open(output).and_then(|f| f.sync_all()).map_err(|e| e.to_string())?;
    print!("{done}");
    Ok(())
}

fn main() {
    if let Err(error) = run() {
        eprintln!("FAILED_FIXED_FIRST_ORDER_PREFIX_RETAINED: {error}");
        std::process::exit(1);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn negative_overflow_cannot_be_hidden_by_projection_to_zero() {
        assert!(projected_step(0.0, 2.0, -f64::MAX).is_err());
        assert!(projected_step(-f64::MAX, 1.0, -f64::MAX).is_err());
        assert!(projected_step(0.0, 1.0, f64::NAN).is_err());
        assert_eq!(projected_step(0.25, 0.5, -1.0).unwrap(), 0.0);
    }
    fn make(rows: &[(f64, Vec<(usize, f64)>)]) -> Problem {
        let mut raw = b"HNPLAN01".to_vec();
        raw.extend((N as u32).to_le_bytes());
        raw.extend((rows.len() as u32).to_le_bytes());
        for (b, pairs) in rows {
            raw.extend(b.to_le_bytes());
            let mut a = [0.0_f64; N];
            for &(j, v) in pairs { a[j] = v; }
            for v in a { raw.extend(v.to_le_bytes()); }
        }
        Problem::parse(&raw).unwrap()
    }
    #[test]
    fn inactive_and_zero_constraints_leave_exact_zero_proposal() {
        let p = make(&[(-1.0, vec![]), (-1.0, vec![(0, 1.0)])]);
        for algorithm in [Algorithm::Pgd, Algorithm::Fista, Algorithm::CyclicCoordinate] {
            let mut s = State::zero(&p);
            for _ in 0..16 { s.step(&p, algorithm).unwrap(); }
            assert!(s.x.iter().all(|&v| v == 0.0));
            assert!(s.lambda.iter().all(|&v| v == 0.0));
        }
    }
    #[test]
    fn diagonal_halfspaces_have_known_minimum_and_all_cold_algorithms_approach_it() {
        let p = make(&[(1.0, vec![(0, 1.0)]), (0.5, vec![(1, -1.0)])]);
        for algorithm in [Algorithm::Pgd, Algorithm::Fista, Algorithm::CyclicCoordinate] {
            let mut s = State::zero(&p);
            for _ in 0..256 { s.step(&p, algorithm).unwrap(); }
            assert!((s.x[0] - 1.0).abs() <= 1e-12);
            assert!((s.x[1] + 0.5).abs() <= 1e-12);
            assert!(s.x[2..].iter().all(|&v| v == 0.0));
        }
    }
    #[test]
    fn row_upper_bound_covers_exact_power_of_two_squares() {
        let mut r = [0.0; N];
        r[0] = 0.5; r[1] = -0.25;
        assert!(norm_upper(&r) >= 0.3125);
        assert!(norm_upper(&r) < 0.312500000001);
        assert_eq!(norm_upper(&[0.0; N]), 0.0);
    }
    #[test]
    fn malformed_and_infeasible_zero_rows_cannot_start_an_optimizer() {
        assert!(Problem::parse(b"HNPLAN01").is_err());
        let mut raw = b"HNPLAN01".to_vec();
        raw.extend((N as u32).to_le_bytes());
        raw.extend(1_u32.to_le_bytes());
        raw.extend(1.0_f64.to_le_bytes());
        raw.extend([0_u8; N * 8]);
        assert!(Problem::parse(&raw).is_err());
    }
}
