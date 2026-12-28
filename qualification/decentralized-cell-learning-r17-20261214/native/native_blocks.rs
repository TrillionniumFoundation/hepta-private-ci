//! Numerical qualification consumer of existing owners; no effect authority.
use std::collections::BTreeSet;
use std::error::Error;
use std::io::Write;
use std::path::Path;
use std::time::Instant;

use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;

type Result<T> = std::result::Result<T, Box<dyn Error>>;

struct RecordedFeatures;

impl SharedEncoderDriver for RecordedFeatures {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> std::result::Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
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

fn text<'a>(value: &'a Value, key: &str) -> Result<&'a str> {
    value[key]
        .as_str()
        .ok_or_else(|| format!("missing text {key}").into())
}

fn integers(value: &Value) -> Result<Vec<i64>> {
    value
        .as_array()
        .ok_or("expected integer array")?
        .iter()
        .map(|x| x.as_i64().ok_or_else(|| "expected exact i64".into()))
        .collect()
}

fn run(profile: &Path, output: &Path) -> Result<()> {
    if profile.metadata()?.len() > 16 * 1024 * 1024 {
        return Err("profile exceeds 16 MiB".into());
    }
    let raw = std::fs::read(profile)?;
    let value: Value = serde_json::from_slice(&raw)?;
    if text(&value, "profile")? != "hepta.native.block-argmax.v1" {
        return Err("wrong profile".into());
    }
    let actions = value["action_ids"]
        .as_array()
        .ok_or("action IDs")?
        .iter()
        .map(|x| Ok(StableId::new(x.as_str().ok_or("action ID string")?)?))
        .collect::<Result<Vec<_>>>()?;
    if !(1..=256).contains(&actions.len())
        || actions.iter().collect::<BTreeSet<_>>().len() != actions.len()
    {
        return Err("action IDs must be bounded and unique".into());
    }
    let weights = value["weights_q24"]
        .as_array()
        .ok_or("weights")?
        .iter()
        .map(integers)
        .collect::<Result<Vec<_>>>()?;
    let bias = integers(&value["bias_q24"])?;
    let width = weights.first().ok_or("no weights")?.len();
    if !(1..=64).contains(&width)
        || weights.len() != actions.len()
        || bias.len() != actions.len()
        || weights.iter().any(|row| row.len() != width)
    {
        return Err("global snapshot shape".into());
    }
    let coefficient_bytes: Vec<_> = weights
        .iter()
        .flatten()
        .chain(&bias)
        .flat_map(|x| x.to_be_bytes())
        .collect();
    let snapshot = Digest32::of_bytes(&coefficient_bytes);
    if snapshot.to_string() != text(&value, "snapshot_sha256")? {
        return Err("snapshot coefficient digest mismatch".into());
    }
    let encoder: Digest32 = text(&value, "encoder_digest")?.parse()?;
    let generation = Generation::new(value["generation"].as_u64().ok_or("generation")?)?;
    let mut heads = Vec::new();
    let mut contracts = Vec::new();
    for (block, ids) in actions.chunks(16).enumerate() {
        let start = 16 * block;
        let cell = StableId::new(format!("r17-native-block-{block}"))?;
        let mut block_weights = weights[start..start + ids.len()].concat();
        block_weights.resize((ids.len() + 2) * width, 0);
        let mut block_bias = bias[start..start + ids.len()].to_vec();
        block_bias.extend([0, 0]);
        let digest = canonical_cell_head_digest_v1(
            &cell,
            generation,
            encoder,
            width,
            ids.len(),
            &block_weights,
            &block_bias,
            /*abstain_threshold_q24*/ 0,
        );
        let head = CellHeadV1::new(
            cell,
            generation,
            encoder,
            digest,
            width,
            ids.len(),
            block_weights,
            block_bias,
            /*abstain_threshold_q24*/ 0,
        )?;
        let contract = HeadLearningContractV1 {
            encoder_digest: encoder,
            feature_schema_digest: text(&value, "feature_schema_digest")?.parse()?,
            normalization_digest: text(&value, "normalization_digest")?.parse()?,
            target_units_digest: text(&value, "target_units_digest")?.parse()?,
            objective_digest: text(&value, "objective_digest")?.parse()?,
            prior_digest: text(&value, "prior_digest")?.parse()?,
            generation,
            feature_width: width,
            action_ids: ids.to_vec(),
        };
        contract.require_head(&head)?;
        contracts.push(contract.digest()?.to_string());
        heads.push(head);
    }
    let cases = value["cases"].as_array().ok_or("cases")?;
    if cases.is_empty() || cases.len() > 256 {
        return Err("cases must contain 1..256 entries".into());
    }
    let mut report = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output)?;
    let mut owner = SharedEncoderOwnerV1::new(encoder, generation, RecordedFeatures)?;
    let roster = heads
        .iter()
        .map(|head| head.cell_id().clone())
        .collect::<Vec<_>>();
    let mut seen = BTreeSet::new();
    let mut passed = 0;
    let mut refused = 0;
    let started = Instant::now();
    for case in cases {
        let request_id = StableId::new(text(case, "request_id")?)?;
        if !seen.insert(request_id.clone()) {
            return Err("duplicate request ID".into());
        }
        let features = integers(&case["features_q24"])?;
        let batch = owner.encode_for_cells(
            &SharedEncoderRequestV1 {
                request_id: request_id.clone(),
                generation,
                encoder_digest: encoder,
                input_digest: canonical_shared_encoder_input_digest_v1(&features),
                input_features_q24: features,
            },
            &roster,
        )?;
        let mut logits = Vec::new();
        let mut blocks = Vec::new();
        let mut failures = Vec::new();
        for head in &heads {
            match head.evaluate(&batch) {
                Ok(result) => {
                    if result.action_logits_q24.len() != head.action_width() || result.abstain {
                        failures.push("UnexpectedAbstentionOrWidth".to_string());
                    }
                    logits.extend_from_slice(&result.action_logits_q24);
                    blocks.push(json!({"cell_id":result.cell_id.to_string(),
                        "head_digest":result.head_digest.to_string(),
                        "action_digest":result.action_digest.to_string(),
                        "logits_q24":result.action_logits_q24.as_ref(),
                        "value_q24":result.value_q24,"uncertainty_q24":result.uncertainty_q24,
                        "abstain":result.abstain}));
                }
                Err(error) => {
                    failures.push(error.to_string());
                    blocks.push(json!({"cell_id":head.cell_id().to_string(),
                        "head_digest":head.head_digest().to_string(),"error":error.to_string()}));
                }
            }
        }
        let expected_error = case.get("expected_error").and_then(Value::as_str);
        let row = if failures.is_empty() {
            if expected_error.is_some() || logits != integers(&case["expected_logits_q24"])? {
                return Err(format!("score mismatch at {request_id}").into());
            }
            let mut winner = 0;
            for index in 1..logits.len() {
                if logits[index] > logits[winner] {
                    winner = index;
                }
            }
            passed += 1;
            json!({"request_id":request_id.to_string(),"status":"exact",
                "feature_digest":batch.feature_digest().to_string(),
                "input_digest":batch.input_digest().to_string(),"blocks":blocks,
                "global_logits_q24":logits,"global_winner_index":winner,
                "global_winner_id":actions[winner].to_string()})
        } else {
            if expected_error.is_none()
                || failures.iter().any(|x| Some(x.as_str()) != expected_error)
            {
                return Err(
                    format!("unexpected native errors at {request_id}: {failures:?}").into(),
                );
            }
            refused += 1;
            json!({"request_id":request_id.to_string(),"status":"refused",
                "feature_digest":batch.feature_digest().to_string(),
                "input_digest":batch.input_digest().to_string(),"blocks":blocks,
                "errors":failures,"global_winner_index":null})
        };
        writeln!(report, "{row}")?;
    }
    report.sync_all()?;
    println!(
        "{}",
        json!({"profile_sha256":Digest32::of_bytes(&raw).to_string(),
        "snapshot_sha256":snapshot.to_string(),"actions":actions.len(),"input_width":width,
        "block_widths":heads.iter().map(CellHeadV1::action_width).collect::<Vec<_>>(),
        "head_digests":heads.iter().map(|head| head.head_digest().to_string()).collect::<Vec<_>>(),
        "learning_contract_digests":contracts,"cases":cases.len(),"exact":passed,"refused":refused,
        "native_head_calls":cases.len()*heads.len(),"recorded_feature_reads":cases.len(),
        "new_encoder_forwards":0,"production_authority_claimed":false,
        "wall_ns":u64::try_from(started.elapsed().as_nanos())?})
    );
    Ok(())
}

fn main() -> Result<()> {
    let args = std::env::args().collect::<Vec<_>>();
    if args.len() != 3 {
        return Err("usage: native_blocks profile.json new-report.jsonl".into());
    }
    run(Path::new(&args[1]), Path::new(&args[2]))
}
