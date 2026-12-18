//! Bounded research JSON -> row-checked moments -> immutable native ridge candidate.
//! The explicit synthetic identity driver only checks the existing consumer path.
//! This does not add a moments-import API, install a head, or grant action authority.

use std::collections::BTreeSet;
use std::io::Read;

use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::HeadRidgeConfigV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_neuron::HeadTrainingRowV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::compile_head_ridge_v1;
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
struct ExpectedStatistics {
    sample_count: usize,
    statistics_digest: String,
    gram_q48_decimal: Vec<String>,
    rhs_q48_decimal: Vec<String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Row {
    sample_id: String,
    features_q24: Vec<i64>,
    targets_q24: Vec<i64>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Probe {
    request_id: String,
    features_q24: Vec<i64>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    profile: String,
    provenance: Provenance,
    contract: Contract,
    prior: Prior,
    config: Config,
    expected_statistics: ExpectedStatistics,
    canonical_rows: Vec<Row>,
    synthetic_identity_probes: Vec<Probe>,
}

struct SyntheticIdentityDriver;

impl SharedEncoderDriver for SyntheticIdentityDriver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn parse_moments(values: &[String]) -> Result<Vec<i128>, Box<dyn std::error::Error>> {
    values
        .iter()
        .map(|value| {
            let word = value.parse::<i128>()?;
            if word.to_string() != *value {
                return Err("moment requires canonical decimal encoding".into());
            }
            Ok(word)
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
    if request.profile != "hepta.head-ridge.canonical-row-witness.research.v1"
        || !(1..=256).contains(&request.provenance.packet_sha256.len())
        || request.synthetic_identity_probes.len() > 16
    {
        return Err("unsupported research profile or bounded request shape".into());
    }
    let provenance: Vec<Digest32> = std::iter::once(&request.provenance.common_sha256)
        .chain(&request.provenance.packet_sha256)
        .chain([&request.provenance.canonical_candidate_sha256])
        .map(|value| value.parse())
        .collect::<Result<_, _>>()?;
    if provenance.iter().any(|digest| digest.is_zero())
        || provenance[1..provenance.len() - 1]
            .iter()
            .collect::<BTreeSet<_>>()
            .len()
            != request.provenance.packet_sha256.len()
    {
        return Err("nonzero source identities and distinct packets required".into());
    }
    let raw = request.contract;
    let generation = Generation::new(raw.generation)?;
    let encoder_digest = raw.encoder_digest.parse()?;
    let action_ids = raw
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
        action_ids.len(),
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
        prior_digest: head_ridge_prior_digest_v1(&prior, &action_ids)?,
        generation,
        feature_width: raw.feature_width,
        action_ids,
    };
    let rows = request
        .canonical_rows
        .into_iter()
        .map(|row| {
            Ok(HeadTrainingRowV1 {
                sample_id: row.sample_id.parse()?,
                features_q24: row.features_q24,
                targets_q24: row.targets_q24,
            })
        })
        .collect::<Result<Vec<_>, codex_hepta_types::DigestParseError>>()?;
    // Preserve the library invariant: imported moments are never a constructor.
    let statistics = HeadStatisticsV1::from_rows(contract, &rows)?;
    let expected = request.expected_statistics;
    if statistics.sample_count() != expected.sample_count
        || statistics.gram_q48() != parse_moments(&expected.gram_q48_decimal)?
        || statistics.rhs_q48() != parse_moments(&expected.rhs_q48_decimal)?
        || statistics.digest()? != expected.statistics_digest.parse::<Digest32>()?
    {
        return Err("row witness does not equal the bound canonical statistics".into());
    }
    let solution = compile_head_ridge_v1(&statistics, &prior, &config)?;
    let candidate = &solution.candidate;
    let mut owner = SharedEncoderOwnerV1::new(encoder_digest, generation, SyntheticIdentityDriver)?;
    let mut probes = Vec::new();
    for probe in request.synthetic_identity_probes {
        let request = SharedEncoderRequestV1 {
            request_id: StableId::new(probe.request_id)?,
            generation,
            encoder_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&probe.features_q24),
            input_features_q24: probe.features_q24,
        };
        let batch = owner.encode_for_cells(&request, &[prior.cell_id().clone()])?;
        let output = match candidate.evaluate(&batch) {
            Ok(value) => json!({
                "status": "evaluated", "action_digest": value.action_digest.to_string(),
                "action_logits_q24": value.action_logits_q24.as_ref(),
                "value_q24": value.value_q24, "uncertainty_q24": value.uncertainty_q24,
                "abstain": value.abstain,
            }),
            Err(error) => json!({"status": "rejected", "error": error.to_string()}),
        };
        probes.push(json!({"request_id": request.request_id.as_str(), "output": output}));
    }
    println!(
        "{}",
        json!({
            "profile": "hepta.head-ridge.row-witness-native-result.v1",
            "request_sha256": Digest32::of_bytes(&input).to_string(),
            "provenance": {
                "common_sha256": request.provenance.common_sha256,
                "packet_sha256": request.provenance.packet_sha256,
                "canonical_candidate_sha256": request.provenance.canonical_candidate_sha256,
            },
            "contract_digest": statistics.contract().digest()?.to_string(),
            "objective_digest": statistics.contract().objective_digest.to_string(),
            "prior_digest": statistics.contract().prior_digest.to_string(),
            "statistics_digest": solution.statistics_digest.to_string(),
            "source_head_digest": solution.source_head_digest.to_string(),
            "sample_count": statistics.sample_count(),
            "gram_q48_decimal": statistics.gram_q48().iter().map(ToString::to_string).collect::<Vec<_>>(),
            "rhs_q48_decimal": statistics.rhs_q48().iter().map(ToString::to_string).collect::<Vec<_>>(),
            "maximum_normal_residual_q72_decimal": solution.maximum_normal_residual_q72.to_string(),
            "per_action_error_upper_q24_decimal": solution.per_action_error_upper_q24.to_string(),
            "delta_squared_q48_decimal": solution.delta_squared_q48.to_string(),
            "candidate": {
                "cell_id": candidate.cell_id().as_str(), "generation": candidate.generation().get(),
                "encoder_digest": candidate.encoder_digest().to_string(),
                "head_digest": candidate.head_digest().to_string(),
                "input_width": candidate.input_width(), "action_width": candidate.action_width(),
                "weights_q24": candidate.weights_q24(), "bias_q24": candidate.bias_q24(),
                "abstain_threshold_q24": candidate.abstain_threshold_q24(),
            },
            "synthetic_identity_probes": probes,
            "scope": "Canonical row-witness conformance; synthetic identity encoder; immutable candidate only",
            "head_installed": false,
            "action_execution_allowed": false,
        })
    );
    Ok(())
}
