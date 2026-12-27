//! Bounded research input: checked PSD declarations -> immutable candidate.
//! Legacy SDD input has no rows; the PSD-sum profile requires a central row oracle.
//! Provenance fields remain caller claims, never source authentication or authority.
use std::collections::BTreeSet;
use std::io::Read;

use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::HeadCharpolyPsdMomentsV1;
use codex_hepta_neuron::HeadCongruenceMomentsV1;
use codex_hepta_neuron::HeadExactPsdMomentsV1;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::HeadPsdIntegerSignV1;
use codex_hepta_neuron::HeadPsdIntegerV1;
use codex_hepta_neuron::HeadPsdMomentSourceV1;
use codex_hepta_neuron::HeadPsdMomentSumV1;
use codex_hepta_neuron::HeadRidgeConfigV1;
use codex_hepta_neuron::HeadSddMomentsV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_neuron::HeadTrainingRowV1;
use codex_hepta_neuron::compile_head_psd_sum_ridge_v1;
use codex_hepta_neuron::compile_head_ridge_v1;
use codex_hepta_neuron::compile_head_sdd_ridge_v1;
use codex_hepta_neuron::head_ridge_objective_digest_v1;
use codex_hepta_neuron::head_ridge_prior_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::Value;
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
    contract_digest: Option<String>,
    source_head_digest: Option<String>,
    transform: Option<Vec<i32>>,
    exact_psd: Option<ExactPsdWitness>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ExactPsdWord {
    sign: String,
    words_le: Vec<u32>,
}

impl ExactPsdWord {
    fn into_integer(self) -> Result<HeadPsdIntegerV1, Box<dyn std::error::Error>> {
        let sign = match self.sign.as_str() {
            "nonnegative" => HeadPsdIntegerSignV1::Nonnegative,
            "negative" => HeadPsdIntegerSignV1::Negative,
            _ => return Err("unknown exact integer sign".into()),
        };
        Ok(HeadPsdIntegerV1::from_le_words(sign, self.words_le)?)
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ExactPsdWitness {
    transform: Vec<ExactPsdWord>,
    diagonal: Vec<ExactPsdWord>,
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
struct Request {
    profile: String,
    provenance: Provenance,
    contract: Contract,
    prior: Prior,
    config: Config,
    shards: Vec<Shard>,
    central_rows: Option<Vec<Row>>,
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
    println!("{}", plan(&input)?);
    Ok(())
}

fn plan(input: &[u8]) -> Result<Value, Box<dyn std::error::Error>> {
    if input.len() > 16_777_216 {
        return Err("input exceeds 16 MiB".into());
    }
    let request: Request = serde_json::from_slice(input)?;
    let exact_profile = request.profile == "hepta.head-exact-psd.row-oracle.research.v1";
    let charpoly_profile = request.profile == "hepta.head-charpoly-psd.row-oracle.research.v1";
    let psd_sum = charpoly_profile
        || exact_profile
        || request.profile == "hepta.head-psd-sum.row-oracle.research.v1";
    if (!psd_sum && request.profile != "hepta.head-sdd.import.research.v1")
        || !(1..=256).contains(&request.shards.len())
        || request.provenance.packet_sha256.len() != request.shards.len()
    {
        return Err("unsupported profile or shard count".into());
    }
    if charpoly_profile {
        // Presence is intentional: explicit null must not erase a forbidden
        // witness field through Option deserialization.
        let fields: Value = serde_json::from_slice(input)?;
        if fields["shards"].as_array().is_some_and(|shards| {
            shards.iter().any(|shard| {
                ["transform", "exact_psd"]
                    .iter()
                    .any(|field| shard.get(*field).is_some())
            })
        }) {
            return Err("charpoly profile does not accept PSD witness fields".into());
        }
    }
    if !exact_profile {
        let fields: Value = serde_json::from_slice(input)?;
        if fields["shards"]
            .as_array()
            .is_some_and(|shards| shards.iter().any(|shard| shard.get("exact_psd").is_some()))
        {
            return Err("exact PSD fields require the explicit exact-PSD profile".into());
        }
    }
    if !psd_sum {
        // Typed deserialization above keeps duplicate-field rejection. Presence
        // is checked separately so even null new fields retain legacy rejection.
        let fields: Value = serde_json::from_slice(input)?;
        if fields.get("central_rows").is_some()
            || fields["shards"].as_array().is_some_and(|shards| {
                shards.iter().any(|shard| {
                    ["contract_digest", "source_head_digest", "transform"]
                        .iter()
                        .any(|field| shard.get(*field).is_some())
                })
            })
        {
            return Err("PSD-sum fields require the explicit row-oracle profile".into());
        }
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
    let raw = &request.contract;
    let generation = Generation::new(raw.generation)?;
    let encoder_digest = raw.encoder_digest.parse()?;
    let actions = raw
        .action_ids
        .iter()
        .cloned()
        .map(StableId::new)
        .collect::<Result<Vec<_>, _>>()?;
    let prior = CellHeadV1::new(
        StableId::new(request.prior.cell_id.clone())?,
        generation,
        encoder_digest,
        request.prior.head_digest.parse()?,
        raw.feature_width,
        actions.len(),
        request.prior.weights_q24.clone(),
        request.prior.bias_q24.clone(),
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
    if psd_sum {
        return plan_psd_sum(input, request, contract, prior, config);
    }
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
    Ok(json!({
        "profile":"hepta.head-sdd.import-result.research.v1",
        "request_sha256":Digest32::of_bytes(input).to_string(),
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
    }))
}

fn plan_psd_sum(
    input: &[u8],
    request: Request,
    contract: HeadLearningContractV1,
    prior: CellHeadV1,
    config: HeadRidgeConfigV1,
) -> Result<Value, Box<dyn std::error::Error>> {
    let contract_digest = contract.digest()?;
    let charpoly_profile = request.profile == "hepta.head-charpoly-psd.row-oracle.research.v1";
    let mut merged: Option<HeadPsdMomentSumV1> = None;
    let mut shard_results = Vec::new();
    for (index, shard) in request.shards.into_iter().enumerate() {
        if shard
            .contract_digest
            .as_deref()
            .ok_or("missing shard contract pin")?
            .parse::<Digest32>()?
            != contract_digest
            || shard
                .source_head_digest
                .as_deref()
                .ok_or("missing shard base pin")?
                .parse::<Digest32>()?
                != prior.head_digest()
        {
            return Err("shard contract or base head differs".into());
        }
        let ids = shard
            .sample_ids
            .iter()
            .map(|value| value.parse())
            .collect::<Result<Vec<_>, _>>()?;
        let gram = parse_moments(&shard.gram_q48_decimal)?;
        let rhs = parse_moments(&shard.rhs_q48_decimal)?;
        let mut charpoly_check = None;
        let (source, admission) = if charpoly_profile {
            let moments =
                HeadCharpolyPsdMomentsV1::from_declared_moments(contract.clone(), ids, gram, rhs)?;
            charpoly_check = Some((moments.rank(), moments.verification_primes()));
            (
                HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Charpoly(&moments)),
                "characteristic_polynomial",
            )
        } else {
            match (shard.transform, shard.exact_psd) {
                (Some(_), Some(_)) => return Err("multiple shard PSD witnesses".into()),
                (None, Some(witness)) => {
                    let moments = HeadExactPsdMomentsV1::from_declared_moments(
                        contract.clone(),
                        ids,
                        gram,
                        rhs,
                        witness
                            .transform
                            .into_iter()
                            .map(ExactPsdWord::into_integer)
                            .collect::<Result<_, _>>()?,
                        witness
                            .diagonal
                            .into_iter()
                            .map(ExactPsdWord::into_integer)
                            .collect::<Result<_, _>>()?,
                    )?;
                    (
                        HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Exact(&moments)),
                        "exact_integer_congruence",
                    )
                }
                (Some(transform), None) => {
                    let moments = HeadCongruenceMomentsV1::from_declared_moments(
                        contract.clone(),
                        ids,
                        gram,
                        rhs,
                        transform,
                    )?;
                    (
                        HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Congruence(
                            &moments,
                        )),
                        "integer_congruence",
                    )
                }
                (None, None) => {
                    let moments =
                        HeadSddMomentsV1::from_declared_moments(contract.clone(), ids, gram, rhs)?;
                    (
                        HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Sdd(&moments)),
                        "sdd",
                    )
                }
            }
        };
        let mut shard_result = json!({
            "packet_sha256_claim":request.provenance.packet_sha256[index], "admission":admission,
            "sample_ids":shard.sample_ids, "sample_count":source.sample_count(),
            "source_digests":source.source_digests().iter().map(ToString::to_string).collect::<Vec<_>>()
        });
        if let Some((rank, primes)) = charpoly_check {
            shard_result["psd_rank"] = json!(rank);
            shard_result["verification_primes"] = json!(primes);
        }
        shard_results.push(shard_result);
        merged = Some(match merged {
            None => source,
            Some(current) => current.merge_exact(&source)?,
        });
    }
    let moments = merged.ok_or("no moments")?;
    let rows = request
        .central_rows
        .ok_or("PSD-sum profile requires central rows")?
        .into_iter()
        .map(|row| {
            Ok(HeadTrainingRowV1 {
                sample_id: row.sample_id.parse()?,
                features_q24: row.features_q24,
                targets_q24: row.targets_q24,
            })
        })
        .collect::<Result<Vec<_>, codex_hepta_types::DigestParseError>>()?;
    let oracle = HeadStatisticsV1::from_rows(contract, &rows)?;
    let oracle_ids = rows
        .iter()
        .map(|row| row.sample_id)
        .collect::<BTreeSet<_>>();
    if moments.sample_ids() != &oracle_ids
        || moments.gram_q48() != oracle.gram_q48()
        || moments.rhs_q48() != oracle.rhs_q48()
    {
        return Err("central row oracle differs in coverage or moments".into());
    }
    let solution = compile_head_psd_sum_ridge_v1(&moments, &prior, &config)?;
    let mut oracle_solution = compile_head_ridge_v1(&oracle, &prior, &config)?;
    let oracle_digest = oracle_solution.statistics_digest;
    oracle_solution.statistics_digest = solution.statistics_digest;
    if solution != oracle_solution {
        return Err("central row oracle differs in the compiled solution".into());
    }
    let candidate = &solution.candidate;
    Ok(json!({
        "profile":if charpoly_profile {
            "hepta.head-charpoly-psd.row-oracle-result.research.v1"
        } else if request.profile == "hepta.head-exact-psd.row-oracle.research.v1" {
            "hepta.head-exact-psd.row-oracle-result.research.v1"
        } else { "hepta.head-psd-sum.row-oracle-result.research.v1" },
        "request_sha256":Digest32::of_bytes(input).to_string(),
        "provenance_claims":{"common_sha256":request.provenance.common_sha256,
            "packet_sha256":request.provenance.packet_sha256,
            "canonical_candidate_sha256":request.provenance.canonical_candidate_sha256},
        "shards":shard_results,
        "contract_digest":contract_digest.to_string(),
        "objective_digest":moments.contract().objective_digest.to_string(),
        "prior_digest":moments.contract().prior_digest.to_string(),
        "statistics_digest":solution.statistics_digest.to_string(),
        "source_head_digest":solution.source_head_digest.to_string(),
        "sample_count":moments.sample_count(),
        "sample_ids":moments.sample_ids().iter().map(ToString::to_string).collect::<Vec<_>>(),
        "source_digests":moments.source_digests().iter().map(ToString::to_string).collect::<Vec<_>>(),
        "gram_q48_decimal":moments.gram_q48().iter().map(ToString::to_string).collect::<Vec<_>>(),
        "rhs_q48_decimal":moments.rhs_q48().iter().map(ToString::to_string).collect::<Vec<_>>(),
        "maximum_normal_residual_q72_decimal":solution.maximum_normal_residual_q72.to_string(),
        "per_action_error_upper_q24_decimal":solution.per_action_error_upper_q24.to_string(),
        "delta_squared_q48_decimal":solution.delta_squared_q48.to_string(),
        "candidate":{"cell_id":candidate.cell_id().as_str(), "generation":candidate.generation().get(),
            "encoder_digest":candidate.encoder_digest().to_string(), "head_digest":candidate.head_digest().to_string(),
            "input_width":candidate.input_width(), "action_width":candidate.action_width(),
            "weights_q24":candidate.weights_q24(), "bias_q24":candidate.bias_q24(),
            "abstain_threshold_q24":candidate.abstain_threshold_q24()},
        "central_row_oracle":{"statistics_digest":oracle_digest.to_string(), "sample_coverage_equal":true,
            "moments_equal":true, "complete_solution_equal":true,
            "solver":"existing native ridge; independent row-to-moment construction"},
        "head_installed":false, "action_execution_allowed":false,
        "scope":"Local declared-PSD conformance plan; no source authentication, independent operator or installation claim"
    }))
}

#[cfg(test)]
#[path = "head_sdd_compile/tests.rs"]
mod tests;
