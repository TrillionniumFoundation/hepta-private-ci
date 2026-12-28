//! Load exactly the retained source endpoint and publish its original prediction.
use std::path::Path;

use codex_hepta_neuron::MemoryCellArtifactV1;
use codex_hepta_neuron::MemoryCellModelPortV1;
use codex_hepta_neuron::MAX_MEMORY_CELL_ARTIFACT_BYTES;
use codex_hepta_types::Digest32;
use serde_json::json;
use serde_json::Value;

use crate::encode;
use crate::files::read_bounded;
use crate::files::MAX_MANIFEST_BYTES;
use crate::journal::Api;
use crate::journal::Journal;
use crate::shared_wire::Config;
use crate::wire::digest;
use crate::wire::Request;

pub struct Loaded {
    pub artifact: MemoryCellArtifactV1,
    pub port: MemoryCellModelPortV1,
    pub query: Vec<i16>,
}

pub fn model_identity(artifact: &[u8], manifest: &[u8], selected: &[u8]) -> String {
    let artifact = Digest32::of_bytes(artifact);
    let manifest = Digest32::of_bytes(manifest);
    let selected = Digest32::of_bytes(selected);
    let text = format!(
        "{{\"artifact\":\"{artifact}\",\"manifest\":\"{manifest}\",\"schema\":\"hepta.editable-feedback.model.v1\",\"selected\":\"{selected}\"}}"
    );
    Digest32::of_bytes(text.as_bytes()).to_string()
}

pub fn load(request: &Request, journal: &mut Journal) -> Result<Loaded, String> {
    let artifact_bytes = read_bounded(
        Path::new(&request.source.artifact_path),
        MAX_MEMORY_CELL_ARTIFACT_BYTES,
    )?;
    let manifest_bytes =
        read_bounded(Path::new(&request.source.manifest_path), MAX_MANIFEST_BYTES)?;
    let selected_bytes = read_bounded(Path::new(&request.source_selected_path), 16_384)?;
    let decoded: Config = serde_json::from_slice(&selected_bytes)
        .map_err(|error| format!("original_selected_decode:{error}"))?;
    if decoded != request.source.selected
        || model_identity(&artifact_bytes, &manifest_bytes, &selected_bytes)
            != request.source_model_identity
    {
        return Err("original_model_byte_identity".to_owned());
    }
    let artifact_attachment = journal.attach(
        "source.artifact.bin",
        &artifact_bytes,
        MAX_MEMORY_CELL_ARTIFACT_BYTES,
    )?;
    let manifest_attachment =
        journal.attach("source.manifest.json", &manifest_bytes, MAX_MANIFEST_BYTES)?;
    journal.attach("source.selected.json", &selected_bytes, 16_384)?;
    let (_, artifact) = journal.call(
        Api::ArtifactFromBytes,
        json!({"role": "source", "attachment": artifact_attachment}),
        || MemoryCellArtifactV1::from_bytes(&artifact_bytes),
        encode::artifact,
    )?;
    let artifact = artifact.map_err(|error| format!("source_artifact:{error}"))?;
    let source_words = artifact_bytes[24..]
        .chunks_exact(2)
        .map(|pair| i16::from_le_bytes([pair[0], pair[1]]))
        .collect::<Vec<_>>();
    if source_words
        != [
            0, 4096, 0, 0, 0, 0, 0, 0, 0, 4090, -4096, 2048, -2048, 0, 0, 0, 0,
        ]
        || artifact.input_dimension() != 8
        || artifact.hidden_width() != 1
        || artifact.output_bits() != 4
        || artifact.output_width() != 5
        || request.source_recipe_digest(artifact.digest())?
            != digest(&request.candidate_source_recipe)?
    {
        return Err("source_shape_or_source_recipe_digest".to_owned());
    }
    let selected = request.source.selected.native()?;
    let (_, port) = journal.call(
        Api::PortFromBytes,
        json!({"artifact": artifact_attachment, "manifest": manifest_attachment,
               "selected": request.source.selected}),
        || MemoryCellModelPortV1::from_bytes(&artifact_bytes, &manifest_bytes, &selected),
        |port| json!({"source_set_digest": port.source_set_digest().to_string()}),
    )?;
    let port = port.map_err(|error| format!("source_port:{error}"))?;
    Ok(Loaded {
        artifact,
        port,
        query: request.source.query_q12()?,
    })
}

pub struct Observed {
    pub targets: Vec<i64>,
    pub source_binding: Digest32,
    pub prediction: Value,
}

pub fn predict_then_present(
    loaded: &Loaded,
    request: &Request,
    journal: &mut Journal,
) -> Result<Observed, String> {
    let (call_id, prior) = journal.call(
        Api::RawPredictQ12,
        json!({"role": "prelabel", "model_identity": request.source_model_identity,
            "weights_digest": loaded.artifact.digest().to_string(), "input_q12": loaded.query}),
        || loaded.port.predict_q12(&loaded.query),
        |value| json!({"value": value.value, "logits_q24": value.logits_q24}),
    )?;
    let prior = prior.map_err(|error| format!("prelabel_prediction:{error}"))?;
    if prior.logits_q24.len() != 4 {
        return Err("actual_prelabel_width".to_owned());
    }
    let prediction = json!({"schema": "hepta.memory-ridge.prelabel-prediction.v1",
        "model_identity": request.source_model_identity, "expected_frontier": request.expected_frontier,
        "raw_predict_call_id": call_id, "input_q12": loaded.query,
        "weights_digest": loaded.artifact.digest().to_string(),
        "generation": request.source.selected.generation,
        "value": prior.value, "logits_q24": prior.logits_q24});
    let raw =
        serde_json::to_vec(&prediction).map_err(|error| format!("prelabel_encode:{error}"))?;
    let attachment = journal.attach("PRELABEL.json", &raw, 65_536)?;
    journal.record(
        "prediction_retained",
        json!({"call_id": call_id, "attachment": attachment,
        "before_synthetic_label": true}),
    )?;
    let mut targets = prior.logits_q24;
    targets[0] = crate::wire::Q;
    journal.record(
        "synthetic_label_presented",
        json!({
        "profile": "public-synthetic-head0-and-actual-other-prior-logits",
        "prelabel_attachment": attachment, "target_logits_q24": targets, "weight": 1,
        "blind_evaluation": false, "independent_user_outcome": false}),
    )?;
    let mut binding = b"hepta.memory-ridge.producer-observed-source.v2\0".to_vec();
    binding.extend_from_slice(digest(&request.candidate_source_recipe)?.as_array());
    binding.extend_from_slice(Digest32::of_bytes(&raw).as_array());
    binding.extend_from_slice(digest(&request.observation_id)?.as_array());
    for target in &targets {
        binding.extend_from_slice(&target.to_le_bytes());
    }
    binding.extend_from_slice(&1_u16.to_le_bytes());
    Ok(Observed {
        targets,
        source_binding: Digest32::of_bytes(&binding),
        prediction,
    })
}
