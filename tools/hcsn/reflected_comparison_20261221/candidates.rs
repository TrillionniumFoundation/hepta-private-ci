//! Shared signed free-forward search and explicitly separate plain update.
use crate::batch::Sample;
use crate::batch::{self};
use crate::coordinates::Effective;
use crate::coordinates::TAUS;
use crate::coordinates::{self};
use crate::data::Result;
use crate::data::{self};
use crate::network::Network;
use crate::records::Ledger;
use crate::records::Metric;
use crate::records::{self};
use std::fs;
use std::path::Path;
use std::time::Instant;

pub struct Selection {
    pub parameters: [f64; 166],
    pub changed: bool,
    pub json: String,
}
fn requested(current: &Effective, direction: &Effective, tau: f64) -> Effective {
    let mut result = *current;
    for upper in 0..4 {
        for column in 0..8 {
            if tau != 0.0 && direction[upper][column] != 0.0 {
                result[upper][column] += tau * direction[upper][column];
            }
        }
    }
    result
}
fn changed(before: &[f64; 166], after: &[f64; 166]) -> bool {
    before
        .iter()
        .zip(after)
        .any(|(x, y)| x.to_bits() != y.to_bits())
}
pub fn search(
    current: &[f64; 166],
    anchor: &[f64; 166],
    direction: &Effective,
    samples: &[Sample],
    baseline: &Metric,
    directory: &Path,
    ledger: &mut Ledger,
) -> Result<Selection> {
    let effective = coordinates::extract(current)?;
    let mut selected = *current;
    let mut best: Option<(usize, f64)> = None;
    let mut all_records = Vec::new();
    for (index, tau) in TAUS.iter().copied().enumerate() {
        let started = Instant::now();
        let candidate_directory = directory.join(format!("candidate_{index}"));
        fs::create_dir(&candidate_directory)?;
        let target = requested(&effective, direction, tau);
        let mut fields = vec![
            ("index", index.to_string()),
            ("tau", records::number(tau)),
            ("requested_effective", batch::effective_json(&target)),
            ("baseline", baseline.json()),
        ];
        records::save_json(
            &candidate_directory.join("CANDIDATE.json"),
            &records::object(&[
                ("status", records::quote("started")),
                ("request", records::object(&fields)),
            ]),
        )?;
        ledger.work.candidate_attempts += 1;
        ledger.begin("candidate_install")?;
        let candidate = match coordinates::install(current, &target) {
            Ok(value) => value,
            Err(error) => {
                ledger.work.candidate_rejected += 1;
                ledger.end()?;
                fields.extend([
                    ("status", records::quote("illegal_installation")),
                    ("reason", records::quote(&error.to_string())),
                    ("installed_effective", "null".to_owned()),
                    ("evaluated", "false".to_owned()),
                    ("acceptable", "false".to_owned()),
                    (
                        "seconds_before_record_write",
                        records::number(started.elapsed().as_secs_f64()),
                    ),
                ]);
                let record = records::object(&fields);
                records::save_json(&candidate_directory.join("CANDIDATE.json"), &record)?;
                all_records.push(record);
                continue;
            }
        };
        ledger.end()?;
        if !coordinates::frozen_equal(anchor, &candidate) {
            return Err("candidate changed frozen134".into());
        }
        let realized = coordinates::extract(&candidate)?;
        data::write_parameters(&candidate_directory.join("PARAMETERS.f64le"), &candidate)?;
        fields.extend([
            ("installed_effective", batch::effective_json(&realized)),
            ("frozen134", "true".to_owned()),
        ]);
        records::save_json(
            &candidate_directory.join("CANDIDATE.json"),
            &records::object(&[
                ("status", records::quote("evaluating")),
                ("request", records::object(&fields)),
            ]),
        )?;
        let net = Network::from_research_initializer(candidate)?;
        let metric = batch::evaluate_samples(
            &net,
            samples,
            &candidate_directory.join("PREDICTIONS.csv"),
            ledger,
        )?;
        ledger.work.candidate_evaluated += 1;
        let acceptable =
            metric.mean() < baseline.mean() - 1e-10 && metric.correct >= baseline.correct;
        if !acceptable {
            ledger.work.candidate_rejected += 1;
        }
        if acceptable && best.is_none_or(|(_, loss)| metric.mean() < loss) {
            selected = candidate;
            best = Some((index, metric.mean()));
        }
        fields.extend([
            ("status", records::quote("evaluated")),
            ("evaluated", "true".to_owned()),
            ("acceptable", acceptable.to_string()),
            ("fit_batch", metric.json()),
            (
                "seconds_before_record_write",
                records::number(started.elapsed().as_secs_f64()),
            ),
        ]);
        let record = records::object(&fields);
        records::save_json(&candidate_directory.join("CANDIDATE.json"), &record)?;
        all_records.push(record);
        ledger.snapshot()?;
    }
    let json = records::object(&[
        ("mode", records::quote("shared_eight_candidate_search")),
        (
            "selected_index",
            best.map(|(index, _)| index.to_string())
                .unwrap_or_else(|| "null".to_owned()),
        ),
        (
            "selected_tau",
            best.map(|(index, _)| records::number(TAUS[index]))
                .unwrap_or_else(|| "null".to_owned()),
        ),
        ("candidates", format!("[{}]", all_records.join(","))),
    ]);
    Ok(Selection {
        changed: changed(current, &selected),
        parameters: selected,
        json,
    })
}
pub fn unusable(current: &[f64; 166], reason: &str, directory: &Path) -> Result<Selection> {
    let mut all_records = Vec::new();
    for (index, tau) in TAUS.iter().copied().enumerate() {
        let candidate_directory = directory.join(format!("candidate_{index}"));
        fs::create_dir(&candidate_directory)?;
        let record = records::object(&[
            ("index", index.to_string()),
            ("tau", records::number(tau)),
            ("status", records::quote("not_attempted_unusable_direction")),
            ("reason", records::quote(reason)),
            ("evaluated", "false".to_owned()),
            ("acceptable", "false".to_owned()),
            ("requested_effective", "null".to_owned()),
            ("installed_effective", "null".to_owned()),
        ]);
        records::save_json(&candidate_directory.join("CANDIDATE.json"), &record)?;
        all_records.push(record);
    }
    Ok(Selection {
        parameters: *current,
        changed: false,
        json: records::object(&[
            (
                "mode",
                records::quote("unusable_direction_no_search_attempts"),
            ),
            ("selected_index", "null".to_owned()),
            ("selected_tau", "null".to_owned()),
            ("candidates", format!("[{}]", all_records.join(","))),
        ]),
    })
}
pub fn plain(
    current: &[f64; 166],
    anchor: &[f64; 166],
    direction: &Effective,
    directory: &Path,
    ledger: &mut Ledger,
) -> Result<Selection> {
    let target = requested(&coordinates::extract(current)?, direction, 1.0);
    let mut fields = vec![
        ("mode", records::quote("plain_capped_effective_bp")),
        ("tau", "1.0".to_owned()),
        ("requested_effective", batch::effective_json(&target)),
        ("candidate_forward_evaluations", "0".to_owned()),
        ("batch_improvement_gate", "false".to_owned()),
    ];
    ledger.work.plain_update_attempts += 1;
    ledger.begin("plain_update_install")?;
    let selected = match coordinates::install(current, &target) {
        Ok(value) => {
            if !coordinates::frozen_equal(anchor, &value) {
                return Err("plain update changed frozen134".into());
            }
            fields.extend([
                ("status", records::quote("applied_legal_update")),
                (
                    "installed_effective",
                    batch::effective_json(&coordinates::extract(&value)?),
                ),
                ("frozen134", "true".to_owned()),
            ]);
            ledger.work.plain_update_applied += 1;
            value
        }
        Err(error) => {
            fields.extend([
                ("status", records::quote("illegal_installation")),
                ("reason", records::quote(&error.to_string())),
                ("installed_effective", "null".to_owned()),
            ]);
            *current
        }
    };
    ledger.end()?;
    let json = records::object(&fields);
    records::save_json(&directory.join("PLAIN_UPDATE.json"), &json)?;
    Ok(Selection {
        changed: changed(current, &selected),
        parameters: selected,
        json,
    })
}
