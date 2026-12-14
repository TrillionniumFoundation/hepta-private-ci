//! Fixed cumulative checkpoint selection; all rejected work remains costed.

use std::fs;
use std::path::Path;
use std::time::Instant;

use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;

use super::fixture::*;
use super::solver::KrylovState;
use super::solver::Preconditioner;

pub(crate) fn require_delta(parent: &CellHeadV1, candidate: &CellHeadV1) -> Result<()> {
    let maximum = parent
        .weights_q24()
        .iter()
        .zip(candidate.weights_q24())
        .chain(parent.bias_q24().iter().zip(candidate.bias_q24()))
        .map(|(a, b)| (i128::from(*a) - i128::from(*b)).abs())
        .max()
        .unwrap_or(/*default*/ 0);
    if maximum > i128::from(16 * Q) {
        return Err("candidate exceeds the common parent-delta limit".into());
    }
    Ok(())
}

pub(crate) fn dev_eligible(score: &Value) -> Result<bool> {
    let correct = score["correct"].as_u64().ok_or("missing correct count")?;
    let rows = score["rows"].as_u64().ok_or("missing row count")?;
    Ok(rows > 0 && correct * 10 >= rows * 9)
}

pub(crate) fn fit_krylov(
    parent: &CellHeadV1,
    train: &[CellHeadFitSampleV1],
    dev: &[Row],
    source: Digest32,
    method: Preconditioner,
    directory: &Path,
    times: &mut Times,
) -> Result<(CellHeadArtifactV1, Value)> {
    let started = Instant::now();
    let (h, b) = gram(parent, train);
    add(times, "krylov_gram_and_rhs", started);
    let started = Instant::now();
    let initial = KrylovState::new(&h, &b, coefficients(parent), P, method);
    add(times, "krylov_initialize_from_parent", started);
    let mut state = initial?;
    let mut attempts = Vec::new();
    for checkpoint in [16, 32, 65, 130] {
        let started = Instant::now();
        let advanced = state.advance_to(checkpoint);
        add(times, "krylov_all_steps", started);
        if let Err(error) = advanced {
            attempts.push(json!({"checkpoint":checkpoint,"status":"numerical_failure",
                "error":error.to_string(),"rhs_iterations":state.rhs_steps(),"cumulative_stage_nanos":times}));
            fs::write(
                directory.join("attempts.json"),
                serde_json::to_vec_pretty(&attempts)?,
            )?;
            return Err(error);
        }
        let started = Instant::now();
        let result = (|| -> Result<(CellHeadArtifactV1, Value)> {
            // This uses a fresh H*theta, not the recursively updated r.
            let normalized = residual(&h, &b, state.theta());
            let true_product = multiply(&h, state.theta());
            let recurrence_gap = state
                .recursive_residual()
                .iter()
                .zip(b.iter().zip(&true_product))
                .map(|(recursive, (target, predicted))| (recursive - (target - predicted)).abs())
                .fold(/*init*/ 0.0, f64::max);
            if !normalized.is_finite() || !recurrence_gap.is_finite() {
                return Err("nonfinite true Krylov checkpoint residual".into());
            }
            let artifact = frozen(parent, state.theta())?;
            require_delta(parent, artifact.head())?;
            add(times, "checkpoint_true_residual_and_freeze", started);
            let loaded = cold(
                &artifact,
                &directory.join(format!("checkpoint-{checkpoint}.json")),
                times,
            )?;
            let checking = Instant::now();
            let q24 = residual(&h, &b, &coefficients(&loaded));
            add(times, "checkpoint_decoded_q24_residual", checking);
            let score = evaluate("checkpoint_dev", &loaded, dev, source, times)?;
            let eligible =
                normalized <= 1e-7 && q24.is_finite() && q24 <= 1e-7 && dev_eligible(&score)?;
            let attempt = json!({"checkpoint":checkpoint,"status":"evaluated","eligible":eligible,
                "true_pre_freeze_normalized_residual":normalized,"decoded_q24_normalized_residual":q24,
                "recursive_residual_gap_max_abs":recurrence_gap,"rhs_iterations":state.rhs_steps(),
                "dev":score,"head_digest":loaded.head_digest().to_string()});
            Ok((artifact, attempt))
        })();
        add(times, "checkpoint_inclusive", started);
        match result {
            Ok((artifact, mut attempt)) => {
                attempt["cumulative_stage_nanos"] = json!(times);
                let eligible = attempt["eligible"] == true;
                attempts.push(attempt);
                let journaling = Instant::now();
                fs::write(
                    directory.join("attempts.json"),
                    serde_json::to_vec_pretty(&attempts)?,
                )?;
                add(times, "checkpoint_attempt_journaling", journaling);
                if eligible {
                    return Ok((
                        artifact,
                        json!({"selected_checkpoint":checkpoint,
                        "independent_rhs":K,"recurrence":"standard CG/diagonal-PCG; no restart",
                        "attempts":attempts,"rhs_iterations":state.rhs_steps()}),
                    ));
                }
            }
            Err(error) => {
                attempts.push(json!({"checkpoint":checkpoint,"status":"checkpoint_failure",
                    "error":error.to_string(),"rhs_iterations":state.rhs_steps(),"cumulative_stage_nanos":times}));
                fs::write(
                    directory.join("attempts.json"),
                    serde_json::to_vec_pretty(&attempts)?,
                )?;
                return Err(error);
            }
        }
    }
    Err("fixed Krylov budget exhausted without a qualified checkpoint".into())
}
