//! Bounded finite candidate search; all selection occurs on training/validation.
use super::head;
use super::schema::*;
use super::transport;
use codex_hepta_types::Digest32;
use std::cmp::Ordering;
use std::time::Instant;

fn choose(candidates: &[Candidate], indices: &[usize]) -> Result<usize> {
    let eligible = indices.iter().any(|i| candidates[*i].eligible());
    indices
        .iter()
        .copied()
        .filter(|i| !eligible || candidates[*i].eligible())
        .min_by(|a, b| {
            let (a, b) = (&candidates[*a], &candidates[*b]);
            let bytes = if eligible {
                a.validation_mean_bytes.total_cmp(&b.validation_mean_bytes)
            } else {
                Ordering::Equal
            };
            bytes
                .then(a.worst().total_cmp(&b.worst()))
                .then(a.id.cmp(&b.id))
        })
        .ok_or_else(|| "no native candidate".into())
}

pub fn fit(request: FitRequest, input_sha: Digest32) -> Result<Model> {
    fit_with_observer(request, input_sha, transport::observe)
}

pub fn fit_with_observer<F>(
    request: FitRequest,
    input_sha: Digest32,
    mut observe: F,
) -> Result<Model>
where
    F: FnMut(&Episode, [u8; 2], u8, u8) -> Result<transport::WireObservation>,
{
    request.validate()?;
    let begin = Instant::now();
    let mut candidates = Vec::new();
    let mut training_wire = WireCost::default();
    let mut validation_wire = WireCost::default();
    for code in 0..4 {
        for first in 0..7 {
            for second in first + 1..7 {
                let pair = [first, second];
                let mut rows = [Vec::new(), Vec::new()];
                for dataset in &request.training {
                    for (row, target) in dataset.source.episodes.iter().zip(&dataset.targets_q24) {
                        let observed = observe(row, pair, code, /*fault*/ 0)?;
                        training_wire.accumulate(&observed.cost);
                        rows[usize::from(row.query == 1)].push((
                            row.episode_id.clone(),
                            observed.values,
                            *target,
                        ));
                    }
                }
                let (minus, minus_cost) = head::fit(
                    &request.task,
                    pair,
                    code,
                    /*query*/ -1,
                    &rows[0],
                    input_sha,
                )?;
                let (plus, plus_cost) = head::fit(
                    &request.task,
                    pair,
                    code,
                    /*query*/ 1,
                    &rows[1],
                    input_sha,
                )?;
                let heads = [
                    head::decode(&minus, &request.task, pair, code, /*query*/ -1)?,
                    head::decode(&plus, &request.task, pair, code, /*query*/ 1)?,
                ];
                let mut validation_mse = [0.0; 4];
                let mut bytes = 0_u64;
                let mut episode_views = 0_u64;
                for (law, dataset) in request.validation.iter().enumerate() {
                    for fault in 0..2 {
                        let mut squared = 0_u128;
                        for (row, target) in
                            dataset.source.episodes.iter().zip(&dataset.targets_q24)
                        {
                            let observed = observe(row, pair, code, fault)?;
                            bytes += observed.cost.bytes;
                            episode_views += 1;
                            validation_wire.accumulate(&observed.cost);
                            let prediction = head::predict(
                                &heads[usize::from(row.query == 1)],
                                &row.episode_id,
                                observed.values,
                            )?;
                            let difference =
                                (i128::from(prediction) - i128::from(*target)).unsigned_abs();
                            squared += difference * difference;
                        }
                        validation_mse[2 * law + usize::from(fault)] = squared as f64
                            / dataset.source.episodes.len() as f64
                            / (Q as f64 * Q as f64);
                    }
                }
                candidates.push(Candidate {
                    id: format!("hold:{code}:{first}-{second}:sum-ridge-0.01"),
                    policy: code,
                    pair,
                    heads: [minus, plus],
                    fit_costs: [minus_cost, plus_cost],
                    validation_mse,
                    validation_mean_bytes: bytes as f64 / episode_views as f64,
                });
            }
        }
    }
    let all = (0..candidates.len()).collect::<Vec<_>>();
    let selected = choose(&candidates, &all)?;
    let mut per_policy = [0; 4];
    for code in 0..4 {
        let indices = all
            .iter()
            .copied()
            .filter(|i| candidates[*i].policy == code)
            .collect::<Vec<_>>();
        per_policy[usize::from(code)] = choose(&candidates, &indices)?;
    }
    Ok(Model {
        schema: MODEL_SCHEMA.into(),
        task: request.task,
        fit_request_sha256: input_sha.to_string(),
        native_fit_calls: candidates.len() * 2,
        candidates,
        selected,
        per_policy,
        training_wire,
        validation_wire,
        complete_fit_elapsed_nanos: begin.elapsed().as_nanos(),
        uncertainty_and_abstention_frozen: true,
        authority_deny_all: true,
    })
}

pub fn predict(model: &Model, source: &Source) -> Result<Vec<PredictionView>> {
    source.validate(&model.task, &mut std::collections::BTreeSet::new())?;
    if model.schema != MODEL_SCHEMA
        || model.candidates.len() != 84
        || model.selected >= 84
        || model.per_policy.iter().any(|i| *i >= 84)
        || !model.authority_deny_all
        || !model.uncertainty_and_abstention_frozen
    {
        return Err("model schema or candidate bound".into());
    }
    let mut indices = model.per_policy.to_vec();
    indices.push(model.selected);
    indices.sort_unstable();
    indices.dedup();
    let mut result = Vec::new();
    for index in indices {
        let candidate = &model.candidates[index];
        let heads = [
            head::decode(
                &candidate.heads[0],
                &model.task,
                candidate.pair,
                candidate.policy,
                /*query*/ -1,
            )?,
            head::decode(
                &candidate.heads[1],
                &model.task,
                candidate.pair,
                candidate.policy,
                /*query*/ 1,
            )?,
        ];
        for slot in 0..2 {
            if candidate.fit_costs[slot].head_digest != heads[slot].head_digest().to_string() {
                return Err("native artifact/receipt identity".into());
            }
        }
        for fault in 0..3 {
            let mut view = PredictionView {
                candidate_index: index,
                candidate_id: candidate.id.clone(),
                roles: Vec::new(),
                policy: candidate.policy,
                pair: candidate.pair,
                fault,
                prediction_q24: Vec::new(),
                receiver_q24: Vec::new(),
                wire: WireCost::default(),
                first_episode_packets: Vec::new(),
            };
            if index == model.selected {
                view.roles.push("main".into());
            }
            for (policy, selected) in model.per_policy.iter().enumerate() {
                if *selected == index {
                    view.roles.push(format!("policy-{policy}"));
                }
            }
            for (row_index, row) in source.episodes.iter().enumerate() {
                let observed = transport::observe(row, candidate.pair, candidate.policy, fault)?;
                view.wire.accumulate(&observed.cost);
                view.prediction_q24.push(head::predict(
                    &heads[usize::from(row.query == 1)],
                    &row.episode_id,
                    observed.values,
                )?);
                view.receiver_q24.push(observed.values);
                if row_index == 0 {
                    view.first_episode_packets = observed.packets;
                }
            }
            result.push(view);
        }
    }
    Ok(result)
}
