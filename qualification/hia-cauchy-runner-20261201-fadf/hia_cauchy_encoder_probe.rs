//! Research probe for the unchanged canonical decoder, Driver and shared owner.
use std::error::Error;
use std::fs;
use std::hint::black_box;
use std::io::Write;
use std::time::Instant;

use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::json;

#[path = "digits_kernel_router/encoder.rs"]
mod kernel;

type Result<T> = std::result::Result<T, Box<dyn Error>>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Case {
    id: String,
    mode: String,
    features_q24: Vec<i64>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    schema: String,
    warmup: usize,
    repetitions: usize,
    cases: Vec<Case>,
}

fn main() -> Result<()> {
    let started = Instant::now();
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 4 {
        return Err("usage: hia_cauchy_encoder_probe ENCODER REQUESTS NEW_RESULT".into());
    }
    let raw = fs::read(&args[1])?;
    let input_raw = fs::read(&args[2])?;
    if raw.len() > kernel::MAX_ENCODER_BYTES || input_raw.len() > 1_048_576 {
        return Err("research input byte bound".into());
    }
    let input: Input = serde_json::from_slice(&input_raw)?;
    if input.schema != "hepta.research.cauchy-owner-probe.v1"
        || input.cases.is_empty()
        || input.cases.len() > 64
        || input.cases.iter().any(|case| case.features_q24.len() != 64)
        || !matches!((input.warmup, input.repetitions), (0, 1) | (1, 5))
    {
        return Err("frozen probe envelope".into());
    }
    let artifact_sha256 = Digest32::of_bytes(&raw).to_string();
    let decoded = kernel::Encoder::from_bytes(&raw);
    let result = match decoded {
        Err(error) => json!({
            "status": "artifact_refused", "error": format!("{error:?}"),
            "artifact_sha256": artifact_sha256, "records": []
        }),
        Ok((encoder, decode_cost)) => {
            if encoder.bytes() != raw {
                return Err("canonical encoder readback differs".into());
            }
            let generation = Generation::new(2)?;
            let encoder_digest = encoder.digest();
            let training_digest = encoder.training_input_digest();
            let scale = encoder.scale_squared_q48();
            let mut requests = Vec::new();
            for case in &input.cases {
                let mut features = case.features_q24.clone();
                let mut request_generation = generation;
                let mut request_encoder = encoder_digest;
                match case.mode.as_str() {
                    "normal" | "wrong_input_digest" => {}
                    "wrong_encoder" => request_encoder = Digest32::of_bytes(b"wrong-encoder"),
                    "wrong_generation" => request_generation = generation.next()?,
                    "nongrid" => features[0] = 1,
                    "negative" => features[0] = -(1 << 20),
                    "above_q" => features[0] = kernel::Q + (1 << 20),
                    "short_width" => {
                        features.pop();
                    }
                    "empty_input" => features.clear(),
                    _ => return Err("unknown frozen owner control".into()),
                }
                let mut input_digest = canonical_shared_encoder_input_digest_v1(&features);
                if case.mode == "wrong_input_digest" {
                    input_digest = Digest32::of_bytes(b"wrong-input");
                }
                requests.push(SharedEncoderRequestV1 {
                    request_id: StableId::new(case.id.clone())?,
                    generation: request_generation,
                    encoder_digest: request_encoder,
                    input_digest,
                    input_features_q24: features,
                });
            }
            let cells = [StableId::new("cauchy-probe")?];
            let mut owner = SharedEncoderOwnerV1::new(
                encoder_digest,
                generation,
                kernel::Driver::new(encoder),
            )?;
            let mut warmup_cost = kernel::Cost::default();
            let mut records = Vec::new();
            for iteration in 0..input.warmup + input.repetitions {
                if iteration == input.warmup && input.warmup > 0 {
                    let driver = owner.into_driver();
                    warmup_cost = driver.cost();
                    owner = SharedEncoderOwnerV1::new(encoder_digest, generation, driver)?;
                }
                for (case, request) in input.cases.iter().zip(&requests) {
                    let tick = Instant::now();
                    let encoded = owner.encode_for_cells(black_box(request), black_box(&cells));
                    let owner_ns = tick.elapsed().as_nanos().to_string();
                    let mut record = match encoded {
                        Err(error) => json!({"status": "refused", "error": format!("{error:?}")}),
                        Ok(batch) => json!({
                            "status": "encoded", "encoder_digest": batch.encoder_digest().to_string(),
                            "generation": batch.generation().get(),
                            "input_digest": batch.input_digest().to_string(),
                            "feature_digest": batch.feature_digest().to_string(),
                            "features_q24": batch.feature_vector_q24()
                        }),
                    };
                    record["id"] = json!(case.id);
                    record["mode"] = json!(case.mode);
                    record["iteration"] = json!(iteration);
                    record["warmup"] = json!(iteration < input.warmup);
                    record["owner_ns"] = json!(owner_ns);
                    records.push(record);
                }
            }
            let total = owner.into_driver().cost();
            let measured = kernel::Cost {
                distance_terms: total.distance_terms - warmup_cost.distance_terms,
                integer_divisions: total.integer_divisions - warmup_cost.integer_divisions,
                forward_calls: total.forward_calls - warmup_cost.forward_calls,
                elapsed_nanos: total.elapsed_nanos - warmup_cost.elapsed_nanos,
            };
            json!({
                "status": "completed", "artifact_sha256": artifact_sha256,
                "encoder_digest": encoder_digest.to_string(), "generation": generation.get(),
                "training_input_digest": training_digest.to_string(), "scale_squared_q48": scale,
                "center_word_bytes": kernel::CENTER_WORD_BYTES, "decode_cost": decode_cost,
                "warmup": input.warmup, "repetitions": input.repetitions,
                "driver_cost_total": total, "driver_cost_warmup": warmup_cost,
                "driver_cost_measured": measured, "records": records
            })
        }
    };
    let result = json!({
        "schema": "hepta.research.cauchy-owner-observation.v1",
        "request_sha256": Digest32::of_bytes(&input_raw).to_string(),
        "elapsed_before_write_ns": started.elapsed().as_nanos().to_string(),
        "result": result, "authority": "DENY_ALL"
    });
    let mut output = fs::File::create_new(&args[3])?;
    output.write_all(&serde_json::to_vec_pretty(&result)?)?;
    output.sync_all()?;
    Ok(())
}
