//! Statistics-only research input: checked canonical SDD declarations -> candidate.
//! Provenance is a caller claim; this process receives no rows or generator seed.
use std::collections::BTreeSet;
use std::io::Read;

use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::HeadRidgeConfigV1;
use codex_hepta_neuron::HeadSddMomentsV1;
use codex_hepta_neuron::compile_head_sdd_ridge_v1;
use codex_hepta_neuron::head_ridge_objective_digest_v1;
use codex_hepta_neuron::head_ridge_prior_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::json;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Provenance {
    common_sha256: String,
    packet_sha256: Vec<String>,
    canonical_candidate_sha256: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Contract {
    encoder_digest: String,
    feature_schema_digest: String,
    normalization_digest: String,
    target_units_digest: String,
    generation: u64,
    feature_width: usize,
    action_ids: Vec<String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Prior {
    cell_id: String,
    head_digest: String,
    weights_q24: Vec<i64>,
    bias_q24: Vec<i64>,
    abstain_threshold_q24: i64,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Config {
    regularization_q24: u32,
    maximum_delta_squared_q48_decimal: String,
    maximum_per_action_error_q24: u64,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Shard {
    sample_ids: Vec<String>,
    gram_q48_decimal: Vec<String>,
    rhs_q48_decimal: Vec<String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    profile: String,
    provenance: Provenance,
    contract: Contract,
    prior: Prior,
    config: Config,
    shards: Vec<Shard>,
}

fn parse_moments(values: &[String]) -> Result<Vec<i128>, Box<dyn std::error::Error>> {
    values
        .iter()
        .map(|value| {
            let number = value.parse::<i128>()?;
            if number.to_string() != *value {
                return Err("noncanonical moment decimal".into());
            }
            Ok(number)
        })
        .collect()
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut input = Vec::new();
    std::io::stdin().take(16_777_217).read_to_end(&mut input)?;
    if input.len() > 16_777_216 {
        return Err("input exceeds 16 MiB".into());
    }
    let request: Request = serde_json::from_slice(&input)?;
    if request.profile != "hepta.head-sdd.import.research.v1"
        || !(1..=256).contains(&request.shards.len())
        || request.provenance.packet_sha256.len() != request.shards.len()
    {
        return Err("unsupported profile or shard count".into());
    }
    let packet_ids = request
        .provenance
        .packet_sha256
        .iter()
        .map(|v| v.parse::<Digest32>())
        .collect::<Result<Vec<_>, _>>()?;
    let common = request.provenance.common_sha256.parse::<Digest32>()?;
    let canonical_candidate = request
        .provenance
        .canonical_candidate_sha256
        .parse::<Digest32>()?;
    if common.is_zero()
        || canonical_candidate.is_zero()
        || packet_ids.iter().any(|id| id.is_zero())
        || packet_ids.iter().collect::<BTreeSet<_>>().len() != packet_ids.len()
    {
        return Err("nonzero distinct provenance claims required".into());
    }
    let raw = request.contract;
    let generation = Generation::new(raw.generation)?;
    let encoder_digest = raw.encoder_digest.parse()?;
    let actions = raw
        .action_ids
        .into_iter()
        .map(StableId::new)
        .collect::<Result<Vec<_>, _>>()?;
    let prior = CellHeadV1::new(
        StableId::new(request.prior.cell_id)?,
        generation,
        encoder_digest,
        request.prior.head_digest.parse()?,
        raw.feature_width,
        actions.len(),
        request.prior.weights_q24,
        request.prior.bias_q24,
        request.prior.abstain_threshold_q24,
    )?;
    let config = HeadRidgeConfigV1 {
        regularization_q24: request.config.regularization_q24,
        maximum_delta_squared_q48: request.config.maximum_delta_squared_q48_decimal.parse()?,
        maximum_per_action_error_q24: request.config.maximum_per_action_error_q24,
    };
    let contract = HeadLearningContractV1 {
        encoder_digest,
        feature_schema_digest: raw.feature_schema_digest.parse()?,
        normalization_digest: raw.normalization_digest.parse()?,
        target_units_digest: raw.target_units_digest.parse()?,
        objective_digest: head_ridge_objective_digest_v1(config.regularization_q24),
        prior_digest: head_ridge_prior_digest_v1(&prior, &actions)?,
        generation,
        feature_width: raw.feature_width,
        action_ids: actions,
    };
    let mut merged: Option<HeadSddMomentsV1> = None;
    let mut shard_results = Vec::new();
    for shard in request.shards {
        let moments = HeadSddMomentsV1::from_declared_moments(
            contract.clone(),
            shard
                .sample_ids
                .into_iter()
                .map(|value| value.parse())
                .collect::<Result<_, _>>()?,
            parse_moments(&shard.gram_q48_decimal)?,
            parse_moments(&shard.rhs_q48_decimal)?,
        )?;
        shard_results.push(json!({"sample_count":moments.sample_count(), "moments_digest":moments.digest().to_string(),
            "minimum_diagonal_margin_q48_decimal":moments.minimum_diagonal_margin_q48().to_string()}));
        merged = Some(match merged {
            None => moments,
            Some(current) => current.merge_exact(&moments)?,
        });
    }
    let moments = merged.ok_or("no moments")?;
    let solution = compile_head_sdd_ridge_v1(&moments, &prior, &config)?;
    let candidate = &solution.candidate;
    println!(
        "{}",
        json!({
            "profile":"hepta.head-sdd.import-result.research.v1",
            "request_sha256":Digest32::of_bytes(&input).to_string(),
            "provenance":{"common_sha256":request.provenance.common_sha256,
                "packet_sha256":request.provenance.packet_sha256,
                "canonical_candidate_sha256":request.provenance.canonical_candidate_sha256},
            "shards":shard_results,
            "contract_digest":moments.contract().digest()?.to_string(),
            "objective_digest":moments.contract().objective_digest.to_string(),
            "prior_digest":moments.contract().prior_digest.to_string(),
            "statistics_digest":solution.statistics_digest.to_string(),
            "source_head_digest":solution.source_head_digest.to_string(),
            "sample_count":moments.sample_count(),
            "gram_q48_decimal":moments.gram_q48().iter().map(ToString::to_string).collect::<Vec<_>>(),
            "rhs_q48_decimal":moments.rhs_q48().iter().map(ToString::to_string).collect::<Vec<_>>(),
            "minimum_diagonal_margin_q48_decimal":moments.minimum_diagonal_margin_q48().to_string(),
            "maximum_normal_residual_q72_decimal":solution.maximum_normal_residual_q72.to_string(),
            "per_action_error_upper_q24_decimal":solution.per_action_error_upper_q24.to_string(),
            "delta_squared_q48_decimal":solution.delta_squared_q48.to_string(),
            "candidate":{"cell_id":candidate.cell_id().as_str(), "generation":candidate.generation().get(),
                "encoder_digest":candidate.encoder_digest().to_string(), "head_digest":candidate.head_digest().to_string(),
                "input_width":candidate.input_width(), "action_width":candidate.action_width(),
                "weights_q24":candidate.weights_q24(), "bias_q24":candidate.bias_q24(),
                "abstain_threshold_q24":candidate.abstain_threshold_q24()},
            "head_installed":false, "action_execution_allowed":false,
            "scope":"Checked convex quadratic declaration; no row witness, source truth, privacy, or installation claim",
        })
    );
    Ok(())
}
