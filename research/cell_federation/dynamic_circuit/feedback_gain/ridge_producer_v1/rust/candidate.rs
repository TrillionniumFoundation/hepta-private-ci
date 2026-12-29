//! Bind only the actual returned artifact to a fresh immutable Model packet.
use codex_hepta_neuron::MemoryCellArtifactV1;
use codex_hepta_neuron::MemoryCellRidgeProposalReceiptV1;
use codex_hepta_neuron::MAX_MEMORY_CELL_ARTIFACT_BYTES;
use codex_hepta_types::Digest32;
use serde_json::json;
use serde_json::Value;

use crate::encode;
use crate::journal::Api;
use crate::journal::Journal;
use crate::source::model_identity;
use crate::wire::Request;

pub fn publish(
    bytes: &[u8],
    receipt: &MemoryCellRidgeProposalReceiptV1,
    request: &Request,
    journal: &mut Journal,
) -> Result<Value, String> {
    let artifact_attachment = journal.attach(
        "candidate.artifact.bin",
        bytes,
        MAX_MEMORY_CELL_ARTIFACT_BYTES,
    )?;
    let (_, candidate) = journal.call(
        Api::ArtifactFromBytes,
        json!({"role": "returned_candidate", "attachment": artifact_attachment}),
        || MemoryCellArtifactV1::from_bytes(bytes),
        encode::artifact,
    )?;
    let candidate = candidate.map_err(|error| format!("returned_candidate_decode:{error}"))?;
    if candidate.digest() != receipt.candidate_digest
        || candidate.input_dimension() != 8
        || candidate.hidden_width() != 1
        || candidate.output_bits() != 4
        || candidate.output_width() != 5
    {
        return Err("actual_candidate_receipt_binding".to_owned());
    }
    let generation = request
        .source
        .selected
        .generation
        .checked_add(1)
        .ok_or("candidate_generation_overflow")?;
    let manifest = json!({"schema": "hepta.memory.native-model.v1",
        "model_id": request.source.selected.model_id, "generation": generation,
        "weights_sha256": candidate.digest().to_string(),
        "encoder_sha256": request.source.selected.encoder_digest,
        "preprocessor_sha256": request.source.selected.preprocessor_digest,
        "source_set_sha256": request.candidate_source_recipe,
        "input_dimension": candidate.input_dimension(),
        "hidden_width": candidate.hidden_width(), "output_bits": candidate.output_bits()});
    let manifest_raw = serde_json::to_vec(&manifest)
        .map_err(|error| format!("candidate_manifest_encode:{error}"))?;
    let mut selected = request.source.selected.clone();
    selected.generation = generation;
    selected.weights_digest = candidate.digest().to_string();
    selected.head_digest = candidate.head_digest().to_string();
    selected.model_manifest_digest = Digest32::of_bytes(&manifest_raw).to_string();
    let selected_raw = serde_json::to_vec(&selected)
        .map_err(|error| format!("candidate_selection_encode:{error}"))?;
    let manifest_attachment = journal.attach("candidate.manifest.json", &manifest_raw, 32_768)?;
    let selected_attachment = journal.attach("candidate.selected.json", &selected_raw, 16_384)?;
    Ok(json!({"status": "candidate_ready",
        "candidate_model_identity": model_identity(bytes, &manifest_raw, &selected_raw),
        "artifact": artifact_attachment, "manifest": manifest_attachment,
        "selected": selected_attachment, "candidate": encode::artifact(&candidate),
        "proposal_receipt": encode::receipt(receipt),
        "source_model_identity": request.source_model_identity,
        "expected_frontier": request.expected_frontier,
        "producer_build_identity": request.producer_build_identity,
        "candidate_source_recipe": request.candidate_source_recipe,
        "generation": generation, "original_serving_generation": request.source.selected.generation,
        "inherited_calibration_is_not_a_new_measurement": true,
        "owner_adoption_authorized": false, "source_use_authority_granted": false,
        "independent_user_utility_proven": false}))
}
