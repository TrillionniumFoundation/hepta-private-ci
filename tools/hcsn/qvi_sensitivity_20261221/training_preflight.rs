//! Once-only real-fit-sample CE gradient gate before any pilot training.
use crate::hcsn_qvi::{Model, PARAMETERS, TraceMode};
use crate::tangent::Linearization;
use crate::training_common::{cross_entropy, load_data, scaled_error};
use crate::{BODY, FIT_EXAMPLES, Result};
use std::io::{BufWriter, Write};
use std::path::Path;
use std::time::Instant;

pub(super) fn preflight(
    fixtures: &Path,
    fit_path: &Path,
    output_dir: &Path,
) -> Result<(String, bool)> {
    let started = Instant::now();
    let model = Model::decode(&std::fs::read(fixtures.join("trained_raw.hcsnq"))?)?;
    let data = load_data(fit_path, FIT_EXAMPLES)?;
    let sample = 17;
    let input = &data.inputs[sample];
    let label = data.labels[sample];
    let linear = Linearization::new(&model, input)?;
    let (loss, cotangent) = cross_entropy(&linear.primal.logits, label);
    let gradient = linear.vjp(&cotangent)?;
    let mut records = BufWriter::new(std::fs::File::create(output_dir.join("rawchecks.csv"))?);
    writeln!(
        records,
        "sample,label,parameter,block,fd_step,analytic,finite_difference,absolute,scaled,passed"
    )?;
    let mut maximum_scaled = 0.0_f64;
    let mut maximum_absolute = 0.0_f64;
    let mut failed = 0;
    let mut comparisons = 0;
    let mut fd_forwards = 0;
    for coordinate in 0..PARAMETERS {
        for step in [1e-5, 1e-6] {
            let mut upper = *model.parameters();
            let mut lower = upper;
            upper[coordinate] += step;
            lower[coordinate] -= step;
            let upper_loss = cross_entropy(
                &Model::from_parameters(upper)?
                    .forward(input, TraceMode::Omit)?
                    .logits,
                label,
            )
            .0;
            let lower_loss = cross_entropy(
                &Model::from_parameters(lower)?
                    .forward(input, TraceMode::Omit)?
                    .logits,
                label,
            )
            .0;
            fd_forwards += 2;
            let actual = gradient.parameters[coordinate];
            let expected = (upper_loss - lower_loss) / (2.0 * step);
            let absolute = (actual - expected).abs();
            let scaled = scaled_error(actual, expected);
            let passed = scaled.is_finite() && scaled <= 5e-6;
            failed += usize::from(!passed);
            comparisons += 1;
            maximum_scaled = maximum_scaled.max(scaled);
            maximum_absolute = maximum_absolute.max(absolute);
            let block = if coordinate < BODY { "body" } else { "head" };
            writeln!(
                records,
                "{sample},{label},{coordinate},{block},{step},{actual:e},{expected:e},{absolute:e},{scaled:e},{passed}"
            )?;
        }
    }
    records.flush()?;
    let passed = failed == 0 && comparisons == 332 && fd_forwards == 664;
    let seconds = started.elapsed().as_secs_f64();
    let summary = format!(
        concat!(
            "{{\"schema\":\"hcsn.qvi.real-sample-ce-preflight.v1\",\"sample_source\":\"original-fit\",\"sample_index\":{},\"label\":{},",
            "\"initial_ce\":{},\"body_coordinates\":76,\"head_coordinates\":90,\"comparisons\":{},\"failed\":{},",
            "\"retained_forward_examples\":1,\"omitted_fd_forward_examples\":{},\"vjp_examples\":1,",
            "\"max_absolute_error\":{},\"max_scaled_error\":{},\"scaled_error_limit\":0.000005,",
            "\"seconds_before_summary_serialization\":{},\"passed\":{}}}"
        ),
        sample,
        label,
        loss,
        comparisons,
        failed,
        fd_forwards,
        maximum_absolute,
        maximum_scaled,
        seconds,
        passed
    );
    std::fs::write(output_dir.join("PREFLIGHT_RESULTS.json"), &summary)?;
    println!("HCSN_CE_PREFLIGHT {summary}");
    Ok((summary, passed))
}
