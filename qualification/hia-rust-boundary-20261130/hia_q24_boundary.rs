//! Frozen research caller for the original CellHead codec and evaluation owner.
use std::error::Error;
use std::fs;
use std::hint::black_box;
use std::io::Write;
use std::path::Path;
use std::time::Instant;

use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::json;

type Result<T> = std::result::Result<T, Box<dyn Error>>;

#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "snake_case")]
enum Mode {
    Normal,
    EncoderMismatch,
    GenerationMismatch,
    CellMismatch,
    FeatureWidthMismatch,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Case {
    id: String,
    features_q24: Vec<i64>,
    mode: Mode,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    schema: String,
    warm_repetitions: usize,
    cases: Vec<Case>,
}

struct IdentityFeatures;
impl SharedEncoderDriver for IdentityFeatures {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> std::result::Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn main() -> Result<()> {
    let start = Instant::now();
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 4 {
        return Err("usage: hia_q24_boundary ARTIFACT REQUESTS NEW_RESULT".into());
    }
    let raw = fs::read(&args[1])?;
    let artifact_sha = Digest32::of_bytes(&raw).to_string();
    let cold = Instant::now();
    let decoded = CellHeadArtifactV1::from_bytes(&raw);
    let cold_decode_ns = cold.elapsed().as_nanos().to_string();
    let input_raw = fs::read(&args[2])?;
    let input: Input = serde_json::from_slice(&input_raw)?;
    if input.schema != "hepta.research.rust-hia-cases.v1"
        || input.cases.is_empty()
        || input.cases.len() > 64
        || input.warm_repetitions != 5
    {
        return Err("invalid frozen request envelope".into());
    }
    let result = match decoded {
        Err(error) => json!({
            "status": "artifact_refused", "error": format!("{error:?}"),
            "artifact_sha256": artifact_sha, "cold_decode_ns": cold_decode_ns,
            "cases": [], "authority": "DENY_ALL"
        }),
        Ok(artifact) => {
            if artifact.to_bytes()? != raw {
                return Err("canonical readback changed artifact bytes".into());
            }
            let head = artifact.into_head();
            let mut records = Vec::new();
            for case in input.cases {
                let mut encoder = head.encoder_digest();
                let mut generation = head.generation();
                let mut cell = head.cell_id().clone();
                let mut features = case.features_q24;
                match case.mode {
                    Mode::Normal => {}
                    Mode::EncoderMismatch => {
                        encoder = Digest32::of_bytes(b"wrong-boundary-encoder")
                    }
                    Mode::GenerationMismatch => generation = generation.next()?,
                    Mode::CellMismatch => cell = StableId::new("wrong-boundary-cell")?,
                    Mode::FeatureWidthMismatch => {
                        features.pop();
                    }
                }
                let mut owner = SharedEncoderOwnerV1::new(encoder, generation, IdentityFeatures)?;
                let request = SharedEncoderRequestV1 {
                    request_id: StableId::new(case.id.clone())?,
                    generation,
                    encoder_digest: encoder,
                    input_digest: canonical_shared_encoder_input_digest_v1(&features),
                    input_features_q24: features,
                };
                let tick = Instant::now();
                let encoded = owner.encode_for_cells(&request, &[cell]);
                let encode_ns = tick.elapsed().as_nanos().to_string();
                let record = match encoded {
                    Err(error) => json!({
                        "id":case.id, "status":"encoder_refused", "error":format!("{error:?}"),
                        "encode_ns":encode_ns
                    }),
                    Ok(batch) => {
                        let tick = Instant::now();
                        let evaluated = head.evaluate(&batch);
                        let first_evaluate_ns = tick.elapsed().as_nanos().to_string();
                        match evaluated {
                            Err(error) => json!({
                                "id":case.id, "status":"head_refused", "error":format!("{error:?}"),
                                "encode_ns":encode_ns, "first_evaluate_ns":first_evaluate_ns
                            }),
                            Ok(output) => {
                                let tick = Instant::now();
                                for _ in 0..input.warm_repetitions {
                                    let again = black_box(&head).evaluate(black_box(&batch))?;
                                    if again != output {
                                        return Err("warm result differs from first result".into());
                                    }
                                    black_box(again);
                                }
                                let warm_ns = tick.elapsed().as_nanos().to_string();
                                let mut values = output.action_logits_q24.to_vec();
                                values.extend([output.value_q24, output.uncertainty_q24]);
                                json!({
                                    "id":case.id, "status":"returned", "values":values,
                                    "action_digest":output.action_digest.to_string(),
                                    "abstain":output.abstain,
                                    "input_digest":batch.input_digest().to_string(),
                                    "feature_digest":batch.feature_digest().to_string(),
                                    "encode_ns":encode_ns, "first_evaluate_ns":first_evaluate_ns,
                                    "warm_evaluate_ns":warm_ns, "warm_repetitions":input.warm_repetitions
                                })
                            }
                        }
                    }
                };
                records.push(record);
            }
            json!({
                "status":"completed", "artifact_sha256":artifact_sha,
                "head_digest":head.head_digest().to_string(), "cold_decode_ns":cold_decode_ns,
                "cases":records, "authority":"DENY_ALL"
            })
        }
    };
    let report = json!({
        "schema":"hepta.research.rust-hia-native-result.v1",
        "request_sha256":Digest32::of_bytes(&input_raw).to_string(), "result":result,
        "wall_before_result_write_ns":start.elapsed().as_nanos().to_string(),
        "identity_feature_fixture":true, "model_training":false, "runtime_adoption":false
    });
    let mut file = fs::File::create_new(Path::new(&args[3]))?;
    file.write_all(&serde_json::to_vec_pretty(&report)?)?;
    file.sync_all()?;
    println!("{}", serde_json::to_string(&report)?);
    Ok(())
}
