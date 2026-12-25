//! Fixed schedule and endpoint; development never enters a proposal or selection.
use crate::batch::Arm;
use crate::batch::{self};
use crate::candidates;
use crate::coordinates;
use crate::data::Data;
use crate::data::Result;
use crate::data::{self};
use crate::direct;
use crate::network::Network;
use crate::records::Ledger;
use crate::records::{self};
use std::fs;
use std::path::Path;
use std::time::Instant;

pub fn run(
    arm: Arm,
    initializer: &Path,
    fit_path: &Path,
    development_path: &Path,
    preflight: &Path,
    ledger: &mut Ledger,
) -> Result<(String, bool)> {
    records::require_preflight(preflight, initializer)?;
    let anchor = data::read_initializer(initializer)?;
    let mut parameters = anchor;
    let initial_effective = coordinates::extract(&anchor)?;
    let fit = Data::load(fit_path, 5999)?;
    let directory = ledger.directory.clone();
    data::write_parameters(&directory.join("INITIAL.f64le"), &anchor)?;
    records::save_json(
        &directory.join("INITIAL_EFFECTIVE.json"),
        &batch::effective_json(&initial_effective),
    )?;
    let training_started = Instant::now();
    for round in 0..batch::ROUNDS {
        let round_started = Instant::now();
        let round_directory = directory.join(format!("round_{round:02}"));
        fs::create_dir(&round_directory)?;
        let samples = batch::load_batch(&fit, round)?;
        let sample_records = samples
            .iter()
            .map(|sample| {
                records::object(&[
                    ("sample", sample.index.to_string()),
                    ("label", sample.label.to_string()),
                ])
            })
            .collect::<Vec<_>>();
        records::save_json(
            &round_directory.join("SAMPLES.json"),
            &format!("[{}]", sample_records.join(",")),
        )?;
        let before = coordinates::extract(&parameters)?;
        let net = Network::from_research_initializer(parameters)?;
        let baseline_started = Instant::now();
        let baseline = batch::baseline(&net, &samples, arm, &round_directory, ledger)?;
        let baseline_seconds = baseline_started.elapsed().as_secs_f64();
        let proposal_started = Instant::now();
        let proposal = if arm == Arm::DirectSearch {
            let direct_directory = round_directory.join("direct");
            fs::create_dir(&direct_directory)?;
            let labels = samples
                .iter()
                .map(|sample| sample.label)
                .collect::<Vec<_>>();
            ledger.work.direct_attempts += 1;
            ledger.begin("direct_proposal")?;
            // Err is fatal. Only a returned usable=false continues this schedule.
            let proposal =
                direct::propose(&net, &before, &labels, &baseline.primals, &direct_directory)?;
            ledger.work.direct_returns += 1;
            if !proposal.usable {
                ledger.work.direct_unusable += 1;
            }
            ledger.end()?;
            records::save_json(
                &round_directory.join("DIRECT_WORK.json"),
                &proposal.counters_json,
            )?;
            proposal
        } else {
            let gradient = baseline
                .effective_gradient
                .ok_or("BP baseline has no effective gradient")?;
            direct::Proposal {
                direction: gradient.map(|row| row.map(|value| -batch::STEP * value)),
                usable: true,
                reason: "mean CE effective gradient".to_owned(),
                counters_json: "null".to_owned(),
            }
        };
        let proposal_seconds = proposal_started.elapsed().as_secs_f64();
        let selection_started = Instant::now();
        let selection = if proposal.usable {
            let (direction, factor) = coordinates::cap_direction(&proposal.direction)?;
            records::save_json(
                &round_directory.join("DIRECTION.json"),
                &records::object(&[
                    ("usable", "true".to_owned()),
                    ("current_effective", batch::effective_json(&before)),
                    ("uncapped", batch::effective_json(&proposal.direction)),
                    ("capped", batch::effective_json(&direction)),
                    ("cap_factor", records::number(factor)),
                    ("reason", records::quote(&proposal.reason)),
                ]),
            )?;
            if arm == Arm::PlainBp {
                candidates::plain(&parameters, &anchor, &direction, &round_directory, ledger)?
            } else {
                candidates::search(
                    &parameters,
                    &anchor,
                    &direction,
                    &samples,
                    &baseline.metric,
                    &round_directory,
                    ledger,
                )?
            }
        } else {
            records::save_json(
                &round_directory.join("DIRECTION.json"),
                &records::object(&[
                    ("usable", "false".to_owned()),
                    ("current_effective", batch::effective_json(&before)),
                    ("uncapped", "null".to_owned()),
                    ("capped", "null".to_owned()),
                    ("reason", records::quote(&proposal.reason)),
                ]),
            )?;
            candidates::unusable(&parameters, &proposal.reason, &round_directory)?
        };
        let selection_seconds = selection_started.elapsed().as_secs_f64();
        parameters = selection.parameters;
        if !coordinates::frozen_equal(&anchor, &parameters) {
            return Err("checkpoint changed frozen134".into());
        }
        let after = coordinates::extract(&parameters)?;
        data::write_parameters(
            &directory.join(format!("UPDATE_{round:02}.f64le")),
            &parameters,
        )?;
        records::save_json(&round_directory.join("SELECTION.json"), &selection.json)?;
        records::save_json(
            &round_directory.join("ROUND.json"),
            &records::object(&[
                ("round", round.to_string()),
                ("baseline", baseline.metric.json()),
                ("before_effective", batch::effective_json(&before)),
                ("after_effective", batch::effective_json(&after)),
                ("raw_parameters_changed", selection.changed.to_string()),
                ("frozen134", "true".to_owned()),
                (
                    "baseline_with_optional_vjp_seconds",
                    records::number(baseline_seconds),
                ),
                (
                    "proposal_excluding_base_primals_seconds",
                    records::number(proposal_seconds),
                ),
                (
                    "selection_and_direction_record_seconds",
                    records::number(selection_seconds),
                ),
                (
                    "round_seconds_before_record_write",
                    records::number(round_started.elapsed().as_secs_f64()),
                ),
            ]),
        )?;
        ledger.work.completed_rounds += 1;
        ledger.work.selected_updates += usize::from(selection.changed);
        ledger.snapshot()?;
    }
    let training_seconds = training_started.elapsed().as_secs_f64();
    data::write_parameters(&directory.join("FINAL.f64le"), &parameters)?;
    records::save_json(
        &directory.join("FINAL_EFFECTIVE.json"),
        &batch::effective_json(&coordinates::extract(&parameters)?),
    )?;
    let final_net = Network::from_research_initializer(parameters)?;
    let final_fit = records::evaluate(
        &final_net,
        &fit,
        &batch::fit_panel(),
        &directory.join("FINAL_FIT.csv"),
        ledger,
    )?;
    // Development is first read here, after the final checkpoint has been saved.
    let development = Data::load(development_path, 1495)?;
    let final_development = records::evaluate(
        &final_net,
        &development,
        &(0..development.count).collect::<Vec<_>>(),
        &directory.join("FINAL_DEVELOPMENT.csv"),
        ledger,
    )?;
    let changed = parameters
        .iter()
        .zip(anchor)
        .filter(|(x, y)| x.to_bits() != y.to_bits())
        .count();
    Ok((
        records::object(&[
            ("arm", records::quote(arm.name())),
            ("rounds", batch::ROUNDS.to_string()),
            (
                "training_seconds_including_round_artifacts",
                records::number(training_seconds),
            ),
            ("final_fit", final_fit.json()),
            ("final_development", final_development.json()),
            ("changed_raw_parameters", changed.to_string()),
            ("frozen134", "true".to_owned()),
            (
                "development_scope",
                records::quote("Exposed development, fixed24-round endpoint only"),
            ),
        ]),
        true,
    ))
}
