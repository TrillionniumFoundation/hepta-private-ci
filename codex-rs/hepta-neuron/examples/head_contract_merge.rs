//! Bounded stdin JSON -> native checked moments. Research CLI, no training authority.
use std::io::Read;

use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_neuron::HeadTrainingRowV1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Contract {
    encoder_digest: String,
    feature_schema_digest: String,
    normalization_digest: String,
    target_units_digest: String,
    objective_digest: String,
    prior_digest: String,
    generation: u64,
    feature_width: usize,
    action_ids: Vec<String>,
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
struct Shard {
    contract: Contract,
    rows: Vec<Row>,
    source_indices: Option<Vec<usize>>,
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut input = Vec::new();
    std::io::stdin().take(16_777_217).read_to_end(&mut input)?;
    if input.len() > 16_777_216 {
        return Err("input exceeds 16 MiB".into());
    }
    let shards: Vec<Shard> = serde_json::from_slice(&input)?;
    if shards.is_empty() || shards.len() > 256 {
        return Err("expected 1..256 shards".into());
    }
    let mut result: Option<HeadStatisticsV1> = None;
    for shard in shards {
        let raw = shard.contract;
        let contract = HeadLearningContractV1 {
            encoder_digest: raw.encoder_digest.parse()?,
            feature_schema_digest: raw.feature_schema_digest.parse()?,
            normalization_digest: raw.normalization_digest.parse()?,
            target_units_digest: raw.target_units_digest.parse()?,
            objective_digest: raw.objective_digest.parse()?,
            prior_digest: raw.prior_digest.parse()?,
            generation: Generation::new(raw.generation)?,
            feature_width: raw.feature_width,
            action_ids: raw
                .action_ids
                .into_iter()
                .map(StableId::new)
                .collect::<Result<_, _>>()?,
        };
        let rows = shard
            .rows
            .into_iter()
            .map(|row| {
                Ok(HeadTrainingRowV1 {
                    sample_id: row.sample_id.parse()?,
                    features_q24: row.features_q24,
                    targets_q24: row.targets_q24,
                })
            })
            .collect::<Result<Vec<_>, codex_hepta_types::DigestParseError>>()?;
        let next = HeadStatisticsV1::from_rows(contract, &rows)?;
        result = Some(match result {
            None if shard.source_indices.is_none() => next,
            None => return Err("first shard cannot declare a permutation".into()),
            Some(current) => match shard.source_indices {
                Some(indices) => current.merge_permuted(&next, &indices)?,
                None => current.merge_exact(&next)?,
            },
        });
    }
    let result = result.ok_or("no statistics")?;
    println!(
        "{}",
        serde_json::json!({
            "profile": "hepta.head-learning.moments.q48.v1",
            "contract_digest": result.contract().digest()?.to_string(),
            "sample_count": result.sample_count(),
            "gram_q48_decimal": result.gram_q48().iter().map(ToString::to_string).collect::<Vec<_>>(),
            "rhs_q48_decimal": result.rhs_q48().iter().map(ToString::to_string).collect::<Vec<_>>(),
        })
    );
    Ok(())
}
