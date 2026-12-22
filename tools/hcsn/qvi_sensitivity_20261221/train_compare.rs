//! Preregistered rank-four body-only comparison of three gradient computations.
#[path = "../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs"]
mod hcsn_qvi;
mod reverse;
mod tangent;
mod training_common;
mod training_preflight;
use hcsn_qvi::{Model, PARAMETERS, TraceMode};
use std::io::{BufWriter, Write};
use std::path::Path;
use std::time::Instant;
use tangent::Linearization;
use training_common::{
    Counters, Evaluation, argmax, cross_entropy, evaluate, load_data, projected_model, scaled_error,
};
use training_preflight::preflight;

const BODY: usize = 76;
const K: usize = 4;
const STEPS: usize = 25;
const BATCH: usize = 32;
const TRAIN: usize = 1000;
const FIT_EXAMPLES: usize = 5999;
const EXAMPLES: usize = 1495;
const RATE: f64 = 0.01;
const FD_STEP: f64 = 1e-5;
const CONSISTENCY_LIMIT: f64 = 1e-6;
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
type Basis = [[f64; PARAMETERS]; K];

#[derive(Clone, Copy)]
enum Route {
    Reverse,
    Jvp,
    CentralFd,
}
impl Route {
    fn name(self) -> &'static str {
        match self {
            Self::Reverse => "reverse",
            Self::Jvp => "jvp",
            Self::CentralFd => "central_fd",
        }
    }
}
struct StepRecord {
    gradient: [f64; K],
    before: [f64; K],
    after: [f64; K],
}
struct Run {
    route: Route,
    initial: Evaluation,
    final_eval: Evaluation,
    model: Model,
    z: [f64; K],
    steps: Vec<StepRecord>,
    counters: Counters,
    seconds: [f64; 5],
    gram_error: f64,
    head_changed: usize,
    counters_ok: bool,
}
impl Run {
    fn json(&self) -> String {
        let name = self.route.name();
        format!(
            concat!(
                "{{\"route\":\"{}\",\"initial\":{},\"final\":{},\"final_z\":{:?},\"first_step_gradients\":{:?},",
                "\"basis_gram_max_error\":{},\"head_changed_parameters\":{},\"counters_ok\":{},\"counters\":{},",
                "\"seconds\":{{\"setup\":{},\"initial_evaluation\":{},\"training\":{},\"final_evaluation\":{},\"route_total\":{}}}}}"
            ),
            name,
            self.initial.json(),
            self.final_eval.json(),
            self.z,
            self.steps[0].gradient,
            self.gram_error,
            self.head_changed,
            self.counters_ok,
            self.counters.json(),
            self.seconds[0],
            self.seconds[1],
            self.seconds[2],
            self.seconds[3],
            self.seconds[4]
        )
    }
}

fn run(route: Route, fixtures: &Path, fit_path: &Path, output_dir: &Path) -> Result<Run> {
    let total_started = Instant::now();
    let raw = Model::decode(&std::fs::read(fixtures.join("trained_raw.hcsnq"))?)?;
    let data = load_data(fit_path, FIT_EXAMPLES)?;
    let development = load_data(&fixtures.join("development_inputs.bin"), EXAMPLES)?;
    let basis: Basis = std::array::from_fn(|k| {
        std::array::from_fn(|i| {
            if i >= BODY {
                0.0
            } else if k == 0 {
                1.0 / (BODY as f64).sqrt()
            } else {
                (2.0 / BODY as f64).sqrt()
                    * (std::f64::consts::PI * (i as f64 + 0.5) * k as f64 / BODY as f64).cos()
            }
        })
    });
    let mut gram_error = 0.0_f64;
    for k in 0..K {
        for l in 0..K {
            let inner = (0..BODY).map(|i| basis[k][i] * basis[l][i]).sum::<f64>();
            gram_error = gram_error.max((inner - if k == l { 1.0 } else { 0.0 }).abs());
        }
    }
    if gram_error > 1e-12 {
        return Err("DCT orthogonality check failed".into());
    }
    let name = route.name();
    let mut records = BufWriter::new(std::fs::File::create(
        output_dir.join(format!("{name}_steps.csv")),
    )?);
    writeln!(
        records,
        "route,step,preupdate_batch_ce,preupdate_batch_correct,preupdate_batch_accuracy,g0,g1,g2,g3,before_z0,before_z1,before_z2,before_z3,after_z0,after_z1,after_z2,after_z3,step_seconds"
    )?;
    let zeros = vec![[0.0; 5]; 80];
    let mut counters = Counters::default();
    let mut seconds = [0.0; 5];
    seconds[0] = total_started.elapsed().as_secs_f64();
    let initial_started = Instant::now();
    let initial = evaluate(&raw, &development, &mut counters)?;
    seconds[1] = initial_started.elapsed().as_secs_f64();
    let training_started = Instant::now();
    let mut z = [0.0; K];
    let mut steps = Vec::with_capacity(STEPS);
    for step in 0..STEPS {
        let step_started = Instant::now();
        let before = z;
        let model = projected_model(&raw, &basis, &z)?;
        let shifted: Vec<(Model, Model)> = if matches!(route, Route::CentralFd) {
            (0..K)
                .map(|k| {
                    let mut plus = z;
                    let mut minus = z;
                    plus[k] += FD_STEP;
                    minus[k] -= FD_STEP;
                    Ok((
                        projected_model(&raw, &basis, &plus)?,
                        projected_model(&raw, &basis, &minus)?,
                    ))
                })
                .collect::<Result<_>>()?
        } else {
            Vec::new()
        };
        let mut gradient = [0.0; K];
        let mut batch_loss = 0.0;
        let mut correct = 0;
        for position in 0..BATCH {
            let sample = (37 * (step * BATCH + position) + 17) % TRAIN;
            let input = &data.inputs[sample];
            let label = data.labels[sample];
            match route {
                Route::Reverse | Route::Jvp => {
                    let linear = Linearization::new(&model, input)?;
                    counters.retained += 1;
                    let (loss, cotangent) = cross_entropy(&linear.primal.logits, label);
                    batch_loss += loss;
                    correct += usize::from(argmax(&linear.primal.logits) == label);
                    match route {
                        Route::Reverse => {
                            let full = linear.vjp(&cotangent)?;
                            counters.vjp += 1;
                            for k in 0..K {
                                gradient[k] += (0..BODY)
                                    .map(|i| basis[k][i] * full.parameters[i])
                                    .sum::<f64>();
                            }
                        }
                        Route::Jvp => {
                            for k in 0..K {
                                let directional = linear.jvp(&basis[k], &zeros)?;
                                counters.jvp += 1;
                                gradient[k] += directional
                                    .logits
                                    .iter()
                                    .zip(cotangent)
                                    .map(|(a, b)| a * b)
                                    .sum::<f64>();
                            }
                        }
                        Route::CentralFd => unreachable!("FD has no retained primal trace"),
                    }
                }
                Route::CentralFd => {
                    let baseline = model.forward(input, TraceMode::Omit)?;
                    counters.omitted += 1;
                    batch_loss += cross_entropy(&baseline.logits, label).0;
                    correct += usize::from(argmax(&baseline.logits) == label);
                    for (k, (plus, minus)) in shifted.iter().enumerate() {
                        let upper = plus.forward(input, TraceMode::Omit)?;
                        let lower = minus.forward(input, TraceMode::Omit)?;
                        counters.omitted += 2;
                        counters.fd += 2;
                        gradient[k] += (cross_entropy(&upper.logits, label).0
                            - cross_entropy(&lower.logits, label).0)
                            / (2.0 * FD_STEP);
                    }
                }
            }
        }
        counters.training += BATCH;
        batch_loss /= BATCH as f64;
        for k in 0..K {
            gradient[k] /= BATCH as f64;
            z[k] -= RATE * gradient[k];
        }
        if !batch_loss.is_finite() || gradient.iter().chain(z.iter()).any(|x| !x.is_finite()) {
            return Err("nonfinite training quantity".into());
        }
        counters.updates += 1;
        writeln!(
            records,
            "{name},{step},{batch_loss},{correct},{},{},{},{},{},{},{},{},{},{},{},{},{},{}",
            correct as f64 / BATCH as f64,
            gradient[0],
            gradient[1],
            gradient[2],
            gradient[3],
            before[0],
            before[1],
            before[2],
            before[3],
            z[0],
            z[1],
            z[2],
            z[3],
            step_started.elapsed().as_secs_f64()
        )?;
        steps.push(StepRecord {
            gradient,
            before,
            after: z,
        });
    }
    records.flush()?;
    seconds[2] = training_started.elapsed().as_secs_f64();
    let final_started = Instant::now();
    let model = projected_model(&raw, &basis, &z)?;
    let final_eval = evaluate(&model, &development, &mut counters)?;
    seconds[3] = final_started.elapsed().as_secs_f64();
    let head_changed = (BODY..PARAMETERS)
        .filter(|&i| model.parameters()[i].to_bits() != raw.parameters()[i].to_bits())
        .count();
    std::fs::write(
        output_dir.join(format!("{name}_final.hcsnq")),
        model.encode(),
    )?;
    let mut predictions = BufWriter::new(std::fs::File::create(
        output_dir.join(format!("{name}_final_predictions.csv")),
    )?);
    writeln!(
        predictions,
        "sample,partition,label,prediction,ce,l0,l1,l2,l3,l4,l5,l6,l7,l8,l9"
    )?;
    for (sample, logits) in final_eval.logits.iter().enumerate() {
        let partition = "development_probe";
        let label = development.labels[sample];
        write!(
            predictions,
            "{sample},{partition},{label},{},{}",
            argmax(logits),
            cross_entropy(logits, label).0
        )?;
        for value in logits {
            write!(predictions, ",{value}")?;
        }
        writeln!(predictions)?;
    }
    predictions.flush()?;
    seconds[4] = total_started.elapsed().as_secs_f64();
    let expected = match route {
        Route::Reverse => (800, 2990, 800, 0, 0),
        Route::Jvp => (800, 2990, 0, 3200, 0),
        Route::CentralFd => (0, 10190, 0, 0, 6400),
    };
    let counters_ok = (
        counters.retained,
        counters.omitted,
        counters.vjp,
        counters.jvp,
        counters.fd,
    ) == expected
        && (counters.training, counters.evaluation, counters.updates) == (800, 2990, 25);
    Ok(Run {
        route,
        initial,
        final_eval,
        model,
        z,
        steps,
        counters,
        seconds,
        gram_error,
        head_changed,
        counters_ok,
    })
}

fn main() -> Result<()> {
    let whole_started = Instant::now();
    let args: Vec<_> = std::env::args().collect();
    let fixtures = Path::new(args.get(1).ok_or("fixture directory required")?);
    let fit_path = Path::new(args.get(2).ok_or("original fit-input file required")?);
    let output_dir = Path::new(args.get(3).ok_or("new output directory required")?);
    let protocol_path = Path::new(args.get(4).ok_or("preregistered protocol path required")?);
    let protocol = std::fs::read_to_string(protocol_path)?;
    if !protocol.contains("hcsn.qvi.body-subspace-gradient-pilot.protocol.v2") {
        return Err("wrong protocol schema".into());
    }
    if output_dir.join("TRAINING_RESULTS.json").exists()
        || output_dir.join("PREFLIGHT_RESULTS.json").exists()
    {
        return Err(
            "refusing to repeat a completed preflight or pilot in the same directory".into(),
        );
    }
    std::fs::create_dir_all(output_dir)?;
    std::fs::write(output_dir.join("PROTOCOL_TRAINING.json"), protocol)?;
    let preflight_started = Instant::now();
    let (preflight_json, preflight_passed) = preflight(fixtures, fit_path, output_dir)?;
    let preflight_seconds = preflight_started.elapsed().as_secs_f64();
    if !preflight_passed {
        return Err("CE preflight failed: no training was started".into());
    }
    let mut runs = Vec::new();
    for route in [Route::Reverse, Route::Jvp, Route::CentralFd] {
        let result = run(route, fixtures, fit_path, output_dir)?;
        println!("HCSN_TRAINING_ROUTE {}", result.json());
        runs.push(result);
    }
    let mut comparisons = Vec::new();
    let mut trajectory = BufWriter::new(std::fs::File::create(
        output_dir.join("trajectory_comparisons.csv"),
    )?);
    writeln!(
        trajectory,
        "reference,candidate,step,direction,reference_gradient,candidate_gradient,gradient_absolute,gradient_scaled,reference_pre_z,candidate_pre_z,pre_z_absolute,pre_z_scaled,reference_post_z,candidate_post_z,post_z_absolute,post_z_scaled,passed"
    )?;
    let mut passed = runs
        .iter()
        .all(|r| r.counters_ok && r.head_changed == 0 && r.gram_error <= 1e-12);
    for other in 1..runs.len() {
        let (reference, candidate) = (&runs[0], &runs[other]);
        let mut gradient_scaled = 0.0_f64;
        let mut gradient_absolute = 0.0_f64;
        let mut path_z_absolute = 0.0_f64;
        let mut path_z_scaled = 0.0_f64;
        let mut post_z_scaled = 0.0_f64;
        let mut first_gradient_scaled = 0.0_f64;
        let mut path_passed = true;
        let name = candidate.route.name();
        for (step, (a, b)) in reference.steps.iter().zip(&candidate.steps).enumerate() {
            for k in 0..K {
                let error = (a.gradient[k] - b.gradient[k]).abs();
                let gradient_error = scaled_error(a.gradient[k], b.gradient[k]);
                let before_error = scaled_error(a.before[k], b.before[k]);
                let after_error = scaled_error(a.after[k], b.after[k]);
                gradient_absolute = gradient_absolute.max(error);
                gradient_scaled = gradient_scaled.max(gradient_error);
                path_z_absolute = path_z_absolute.max((a.before[k] - b.before[k]).abs());
                path_z_scaled = path_z_scaled.max(before_error);
                post_z_scaled = post_z_scaled.max(after_error);
                if step == 0 {
                    first_gradient_scaled = first_gradient_scaled.max(gradient_error);
                }
                let row_passed = gradient_error <= CONSISTENCY_LIMIT
                    && before_error <= CONSISTENCY_LIMIT
                    && after_error <= CONSISTENCY_LIMIT;
                passed &= row_passed;
                path_passed &= row_passed;
                writeln!(
                    trajectory,
                    "reverse,{name},{step},{k},{},{},{error},{gradient_error},{},{},{},{before_error},{},{},{},{after_error},{row_passed}",
                    a.gradient[k],
                    b.gradient[k],
                    a.before[k],
                    b.before[k],
                    (a.before[k] - b.before[k]).abs(),
                    a.after[k],
                    b.after[k],
                    (a.after[k] - b.after[k]).abs()
                )?;
            }
        }
        let final_body_absolute = (0..BODY)
            .map(|i| (reference.model.parameters()[i] - candidate.model.parameters()[i]).abs())
            .fold(0.0_f64, f64::max);
        let final_body_scaled = (0..BODY)
            .map(|i| {
                scaled_error(
                    reference.model.parameters()[i],
                    candidate.model.parameters()[i],
                )
            })
            .fold(0.0_f64, f64::max);
        let final_body_passed = (0..BODY).all(|i| {
            let error = scaled_error(
                reference.model.parameters()[i],
                candidate.model.parameters()[i],
            );
            error.is_finite() && error <= CONSISTENCY_LIMIT
        });
        let final_z_absolute = (0..K)
            .map(|k| (reference.z[k] - candidate.z[k]).abs())
            .fold(0.0_f64, f64::max);
        let mut logit_absolute = 0.0_f64;
        let mut prediction_disagreements = 0;
        for (a, b) in reference
            .final_eval
            .logits
            .iter()
            .zip(&candidate.final_eval.logits)
        {
            prediction_disagreements += usize::from(argmax(a) != argmax(b));
            for out in 0..10 {
                logit_absolute = logit_absolute.max((a[out] - b[out]).abs());
            }
        }
        let pair_passed = path_passed
            && gradient_scaled <= CONSISTENCY_LIMIT
            && path_z_scaled <= CONSISTENCY_LIMIT
            && post_z_scaled <= CONSISTENCY_LIMIT
            && final_body_scaled <= CONSISTENCY_LIMIT
            && final_body_passed;
        passed &= pair_passed;
        comparisons.push(format!(concat!("{{\"reference\":\"reverse\",\"candidate\":\"{}\",\"max_path_gradient_scaled_error\":{},",
            "\"max_path_gradient_absolute_error\":{},\"max_preupdate_z_absolute_error\":{},\"final_z_max_absolute_error\":{},",
            "\"final_body_max_absolute_error\":{},\"final_logits_max_absolute_error\":{},\"final_prediction_disagreements\":{},",
            "\"first_step_gradient_max_scaled_error\":{},\"max_preupdate_z_scaled_error\":{},\"max_postupdate_z_scaled_error\":{},",
            "\"final_body_max_scaled_error\":{},\"scaled_consistency_gate\":0.000001,\"passed\":{}}}"),
            name, gradient_scaled, gradient_absolute, path_z_absolute, final_z_absolute, final_body_absolute,
            logit_absolute, prediction_disagreements, first_gradient_scaled, path_z_scaled, post_z_scaled, final_body_scaled, pair_passed));
    }
    trajectory.flush()?;
    let route_json = runs.iter().map(Run::json).collect::<Vec<_>>().join(",\n");
    let comparison_json = comparisons.join(",\n");
    let whole_seconds = whole_started.elapsed().as_secs_f64();
    let summary = format!(
        concat!(
            "{{\"schema\":\"hcsn.qvi.body-subspace-gradient-pilot.results.v2\",",
            "\"data_role\":\"original fit first1000 eligibility; frozen1495 exposed development evaluation; official test unopened\",",
            "\"fit_source_examples\":5999,\"eligible_training_examples\":1000,\"distinct_training_examples_used\":800,\"development_examples\":1495,",
            "\"rank\":4,\"steps\":25,\"batch_size\":32,\"learning_rate\":0.01,\"fd_step\":0.00001,",
            "\"preflight\":{},\"preflight_total_seconds\":{},\"routes\":[{}],\"comparisons\":[{}],",
            "\"whole_process_seconds_before_summary_serialization\":{},\"passed\":{}}}\n"
        ),
        preflight_json, preflight_seconds, route_json, comparison_json, whole_seconds, passed
    );
    std::fs::write(output_dir.join("TRAINING_RESULTS.json"), &summary)?;
    println!("HCSN_TRAINING_SUMMARY {summary}");
    if !passed {
        std::process::exit(1);
    }
    Ok(())
}
