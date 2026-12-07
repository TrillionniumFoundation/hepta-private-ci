//! Decode an existing canonical CellHead artifact and evaluate bounded features.
//! Research only: never trains, publishes, adopts, or constructs from input weights.

use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::MAX_CELL_HEAD_ARTIFACT_BYTES_V1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use serde_json::json;
use std::collections::BTreeSet;
use std::fs;
use std::io::Read;
use std::io::Write;
use std::path::Path;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const MAX_INPUT_BYTES: u64 = 32 * 1024 * 1024;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Row {
    id: String,
    features_q24: Vec<i64>,
    action: Option<usize>,
}

// Existing mapping inputs also contain parent parameters. Deliberately ignore
// those fields: all parameters and identities come from artifact.from_bytes.
#[derive(Deserialize)]
struct Input {
    profile: String,
    encoder_context: String,
    input_width: usize,
    action_width: usize,
    train: Vec<Row>,
    validation: Vec<Row>,
}

#[derive(Serialize)]
struct OutputRow {
    row_id: String,
    action_logits_q24: Vec<i64>,
    value_q24: i64,
    uncertainty_q24: i64,
    abstain: bool,
}

struct PrecomputedEncoder;

impl SharedEncoderDriver for PrecomputedEncoder {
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

fn bounded_read(path: &Path, maximum_bytes: u64) -> Result<Vec<u8>> {
    let file = fs::File::open(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.len() > maximum_bytes {
        return Err("input byte bound".into());
    }
    let mut bytes = Vec::new();
    file.take(maximum_bytes + 1).read_to_end(&mut bytes)?;
    if u64::try_from(bytes.len())? > maximum_bytes {
        return Err("input changed byte bound".into());
    }
    Ok(bytes)
}

fn predict(head: &CellHeadV1, rows: &[Row]) -> Result<Vec<OutputRow>> {
    if !(1..=256).contains(&rows.len()) {
        return Err("row count bound".into());
    }
    let mut ids = BTreeSet::new();
    let mut owner =
        SharedEncoderOwnerV1::new(head.encoder_digest(), head.generation(), PrecomputedEncoder)?;
    rows.iter()
        .map(|row| {
            if row.id.is_empty()
                || row.id.len() > 128
                || !ids.insert(row.id.clone())
                || row.action.is_some()
                || row.features_q24.len() != head.input_width()
            {
                return Err("row identity/shape/label boundary".into());
            }
            let batch = owner.encode_for_cells(
                &SharedEncoderRequestV1 {
                    request_id: StableId::new(format!("readback:{}", row.id))?,
                    generation: head.generation(),
                    encoder_digest: head.encoder_digest(),
                    input_digest: canonical_shared_encoder_input_digest_v1(&row.features_q24),
                    input_features_q24: row.features_q24.clone(),
                },
                std::slice::from_ref(head.cell_id()),
            )?;
            let output = head.evaluate(&batch)?;
            Ok(OutputRow {
                row_id: row.id.clone(),
                action_logits_q24: output.action_logits_q24.to_vec(),
                value_q24: output.value_q24,
                uncertainty_q24: output.uncertainty_q24,
                abstain: output.abstain,
            })
        })
        .collect()
}

fn write_new(path: &Path, bytes: &[u8]) -> Result<()> {
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    Ok(())
}

fn run(artifact_path: &Path, input_path: &Path, output_path: &Path) -> Result<()> {
    let original = bounded_read(
        artifact_path,
        u64::try_from(MAX_CELL_HEAD_ARTIFACT_BYTES_V1)?,
    )?;
    let artifact = CellHeadArtifactV1::from_bytes(&original)?;
    let canonical = artifact.to_bytes()?;
    if original != canonical {
        return Err("artifact roundtrip mismatch".into());
    }
    let input: Input = serde_json::from_slice(&bounded_read(input_path, MAX_INPUT_BYTES)?)?;
    let head = artifact.head();
    if input.profile != "native-feature-map-only-v1"
        || input.input_width != head.input_width()
        || input.action_width != head.action_width()
        || Digest32::of_bytes(input.encoder_context.as_bytes()) != head.encoder_digest()
    {
        return Err("input/artifact binding mismatch".into());
    }
    let train = predict(head, &input.train)?;
    let validation = predict(head, &input.validation)?;
    fs::create_dir(output_path)?;
    write_new(&output_path.join("ROUNDTRIP.json"), &canonical)?;
    let result = json!({
        "profile":"native-existing-artifact-readback-v1", "decoded_from_bytes":true,
        "canonical_roundtrip_equal":true, "fit_count":0, "backward_calls":0,
        "input_parent_parameters_used":false, "generation":head.generation().get(),
        "head_digest":head.head_digest().as_array(), "train":train, "validation":validation,
        "adoption":false, "model_update_lineage_verified":false,
    });
    write_new(
        &output_path.join("READBACK.json"),
        &serde_json::to_vec_pretty(&result)?,
    )?;
    println!("{}", serde_json::to_string(&result)?);
    Ok(())
}

fn main() {
    let args: Vec<_> = std::env::args_os().collect();
    if args.len() != 4 {
        eprintln!("usage: native_head_readback ARTIFACT.json INPUT.json NEW_OUTPUT_DIR");
        std::process::exit(/*code*/ 2);
    }
    if let Err(error) = run(
        Path::new(&args[1]),
        Path::new(&args[2]),
        Path::new(&args[3]),
    ) {
        eprintln!("native artifact readback refused: {error}");
        std::process::exit(/*code*/ 1);
    }
}
