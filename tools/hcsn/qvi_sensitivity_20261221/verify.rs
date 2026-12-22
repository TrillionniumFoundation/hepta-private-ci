//! Finite differences use the unchanged primal, not the tangent implementation.
#[path = "../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs"]
mod hcsn_qvi;
mod tangent;
use hcsn_qvi::{Model, Output, PARAMETERS, TraceMode};
use std::io::Write;
use tangent::{DirectionalOutput, Linearization};
fn flatten(o: &Output) -> Vec<f64> {
    o.state
        .boundary
        .iter()
        .chain(o.state.active.iter().flatten())
        .chain(o.state.age.iter().flatten())
        .chain(o.state.escape.iter())
        .chain(o.features.iter())
        .chain(o.logits.iter())
        .chain(o.event_count.iter())
        .copied()
        .collect()
}
fn flatten_direction(o: &DirectionalOutput) -> Vec<f64> {
    o.state
        .boundary
        .iter()
        .chain(o.state.active.iter().flatten())
        .chain(o.state.age.iter().flatten())
        .chain(o.state.escape.iter())
        .chain(o.features.iter())
        .chain(o.logits.iter())
        .chain(o.event_count.iter())
        .copied()
        .collect()
}
fn difference(
    m: &Model,
    x: &[[f64; 5]],
    dp: &[f64; PARAMETERS],
    dx: &[[f64; 5]],
    h: f64,
) -> Vec<f64> {
    let shifted = |s: f64| {
        let p = std::array::from_fn(|i| m.parameters()[i] + s * h * dp[i]);
        let y: Vec<_> = x
            .iter()
            .zip(dx)
            .map(|(a, b)| std::array::from_fn(|i| a[i] + s * h * b[i]))
            .collect();
        flatten(
            &Model::from_parameters(p)
                .unwrap()
                .forward(&y, TraceMode::Omit)
                .unwrap(),
        )
    };
    shifted(1.0)
        .iter()
        .zip(shifted(-1.0))
        .map(|(a, b)| (a - b) / (2.0 * h))
        .collect()
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().collect();
    let root = std::path::Path::new(args.get(1).ok_or("fixture directory required")?);
    let mut records = std::fs::File::create(args.get(2).ok_or("records path required")?)?;
    writeln!(
        records,
        "model,direction,step,max_absolute,max_scaled,max_mass_tangent"
    )?;
    let started = std::time::Instant::now();
    let inputs: Vec<[f64; 5]> = (0..80)
        .map(|t| std::array::from_fn(|j| ((t / 10 * 5 + j + 1) as f64 * 0.37).sin()))
        .collect();
    let zeros = vec![[0.0; 5]; inputs.len()];
    let mut maximum = 0.0_f64;
    let mut max_mass = 0.0_f64;
    let mut comparisons = 0;
    let mut scalar_checks = 0;
    let mut failed = 0;
    for name in [
        "teacher",
        "trained_raw",
        "trained_anchored_folded",
        "initial_knot",
    ] {
        let file = if name == "initial_knot" {
            "teacher"
        } else {
            name
        };
        let mut model = Model::decode(&std::fs::read(root.join(format!("{file}.hcsnq")))?)?;
        if name == "initial_knot" {
            let mut p = *model.parameters();
            let s = (-0.225 - hcsn_qvi::LOW) / hcsn_qvi::SPAN;
            p[68] = (s / (1.0 - s)).ln();
            model = Model::from_parameters(p)?;
        }
        let linear = Linearization::new(&model, &inputs)?;
        assert_eq!(
            flatten(&linear.primal),
            flatten(&model.forward(&inputs, TraceMode::Omit)?)
        );
        for coordinate in 0..PARAMETERS + 16 {
            let mut dp = [0.0; PARAMETERS];
            let mut dx = zeros.clone();
            if coordinate < PARAMETERS {
                dp[coordinate] = 1.0;
            } else if coordinate < PARAMETERS + 15 {
                let i = coordinate - PARAMETERS;
                dx[[0, 40, 79][i / 5]][i % 5] = 1.0;
            } else {
                for (i, v) in dp.iter_mut().enumerate() {
                    *v = ((i + 1) as f64 * 0.31).sin();
                }
                for (t, row) in dx.iter_mut().enumerate() {
                    for (j, v) in row.iter_mut().enumerate() {
                        *v = ((t * 5 + j + 1) as f64 * 0.23).cos();
                    }
                }
            }
            let tangent = linear.jvp(&dp, &dx)?;
            let actual = flatten_direction(&tangent);
            max_mass = max_mass.max(tangent.maximum_mass_tangent);
            for h in [1e-5, 1e-6] {
                let expected = difference(&model, &inputs, &dp, &dx, h);
                let mut absolute = 0.0_f64;
                let mut scaled = 0.0_f64;
                for (a, b) in actual.iter().zip(expected) {
                    let e = (a - b).abs();
                    absolute = absolute.max(e);
                    scaled = scaled.max(e / (1.0 + a.abs() + b.abs()));
                    scalar_checks += 1;
                }
                maximum = maximum.max(scaled);
                comparisons += 1;
                failed += usize::from(!scaled.is_finite() || scaled > 5e-6);
                writeln!(
                    records,
                    "{name},{coordinate},{h},{absolute:e},{scaled:e},{:e}",
                    tangent.maximum_mass_tangent
                )?;
            }
        }
        let mut bad = [0.0; PARAMETERS];
        bad[0] = f64::NAN;
        assert!(linear.jvp(&bad, &zeros).is_err());
        assert!(linear.jvp(&[0.0; PARAMETERS], &[]).is_err());
    }
    let mut knot_error = 0.0_f64;
    for boundary in [-0.225_f64, -0.275, -0.225 - 1e-10, -0.225 + 1e-10] {
        let d = tangent::deposit_derivative(boundary)?;
        let plus = hcsn_qvi::deposit(boundary + 1e-6)?;
        let minus = hcsn_qvi::deposit(boundary - 1e-6)?;
        for j in 0..hcsn_qvi::ACTIVE {
            knot_error = knot_error.max((d[j] - (plus[j] - minus[j]) / 2e-6).abs());
        }
        assert!(d.iter().sum::<f64>().abs() < 1e-13);
    }
    let passed = failed == 0 && max_mass < 1e-10 && knot_error < 2e-8;
    println!(
        "{{\"schema\":\"hcsn.qvi.native-jvp.verification.v1\",\"models\":4,\"parameter_coordinates\":166,\"input_directions_per_model\":15,\"joint_directions_per_model\":1,\"comparisons\":{comparisons},\"scalar_checks\":{scalar_checks},\"failed\":{failed},\"max_scaled_error\":{maximum:e},\"max_mass_tangent\":{max_mass:e},\"max_knot_error\":{knot_error:e},\"wall_seconds\":{},\"passed\":{passed}}}",
        started.elapsed().as_secs_f64()
    );
    if !passed {
        std::process::exit(1);
    }
    Ok(())
}
