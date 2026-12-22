//! Strict V2 owner snapshots beside the unchanged public V1 host-file decoder.
//! Cell material and runtime bytes remain pinned inputs, never use authority.

use std::collections::BTreeMap;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_types::Digest32;
use serde::Deserialize;

use super::HostFile;
use super::MAX_HOST_FILE_BYTES;
use super::PinnedFile;
use super::ResourceGrantFile;
use super::WorkerFile;
use super::decode_host_fields;
use super::read_pinned_file;
use crate::smollm_cognitive_host::SmolLmCognitiveCellHostInputsV2;
use crate::smollm_cognitive_host::SmolLmCognitiveHostInputsV2;
use crate::smollm_neural_read::ControlledCellInputsV2;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct WorkerFileV2 {
    python: PathBuf,
    script: PathBuf,
    materials: PathBuf,
    run_directory: PathBuf,
    source_pins: BTreeMap<PathBuf, String>,
    runtime_snapshot: PinnedFile,
    target_contract: PinnedFile,
    wrapped_adapter: PinnedFile,
    contract_digest: String,
    adapter_digest: String,
    backbone_digest: String,
    tokenizer_digest: String,
    action_completions: BTreeMap<String, String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct HostFileV2 {
    schema: String,
    descriptor: PinnedFile,
    worker: WorkerFileV2,
    worker_id: String,
    resource_grant: ResourceGrantFile,
    inference_journal: PathBuf,
    inference_journal_capacity: usize,
    final_use_authorizer_config: PathBuf,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct CellHostFileV2 {
    schema: String,
    owner: HostFileV2,
    sidecar: PinnedFile,
    dependency_closure: PinnedFile,
    dependency_closure_id: String,
    operation_id: String,
}

/// Decode the exact separately pinned runtime owner. No journal, authority or
/// model is opened by decoding this explicit V2 schema.
pub fn load_smollm_cognitive_host_inputs_v2(
    path: &Path,
    expected: Digest32,
) -> Result<SmolLmCognitiveHostInputsV2, String> {
    let bytes = read_pinned_file(path, expected, MAX_HOST_FILE_BYTES)?;
    let file: HostFileV2 = serde_json::from_slice(&bytes).map_err(|error| error.to_string())?;
    decode_host_v2(file)
}

fn decode_host_v2(file: HostFileV2) -> Result<SmolLmCognitiveHostInputsV2, String> {
    if file.schema != "hepta-smollm-cognitive-host-v2" {
        return Err("unsupported neural cognitive host schema".to_owned());
    }
    let raw = file.worker;
    let runtime = raw.runtime_snapshot;
    let owner = decode_host_fields(HostFile {
        schema: file.schema,
        descriptor: file.descriptor,
        worker: WorkerFile {
            python: raw.python,
            script: raw.script,
            materials: raw.materials,
            run_directory: raw.run_directory,
            source_pins: raw.source_pins,
            target_contract: raw.target_contract,
            wrapped_adapter: raw.wrapped_adapter,
            contract_digest: raw.contract_digest,
            adapter_digest: raw.adapter_digest,
            backbone_digest: raw.backbone_digest,
            tokenizer_digest: raw.tokenizer_digest,
            action_completions: raw.action_completions,
        },
        worker_id: file.worker_id,
        resource_grant: file.resource_grant,
        inference_journal: file.inference_journal,
        inference_journal_capacity: file.inference_journal_capacity,
        final_use_authorizer_config: file.final_use_authorizer_config,
    })?;
    let runtime_snapshot = read_pinned_file(
        &runtime.path,
        runtime
            .sha256
            .parse::<Digest32>()
            .map_err(|error| error.to_string())?,
        /*limit*/ 16 * 1024 * 1024,
    )?;
    Ok(SmolLmCognitiveHostInputsV2 {
        owner,
        runtime_snapshot,
    })
}

/// Decode the explicit Cell schema while retaining every original owner input.
pub fn load_smollm_cognitive_cell_host_inputs_v2(
    path: &Path,
    expected: Digest32,
) -> Result<SmolLmCognitiveCellHostInputsV2, String> {
    let bytes = read_pinned_file(path, expected, MAX_HOST_FILE_BYTES)?;
    let file: CellHostFileV2 = serde_json::from_slice(&bytes).map_err(|error| error.to_string())?;
    if file.schema != "hepta-smollm-cognitive-cell-host-v2" {
        return Err("unsupported Cell neural cognitive host schema".to_owned());
    }
    let sidecar_digest = file
        .sidecar
        .sha256
        .parse::<Digest32>()
        .map_err(|e| e.to_string())?;
    let sidecar = read_pinned_file(&file.sidecar.path, sidecar_digest, /*limit*/ 65_536)?;
    let dependency_wire = read_pinned_file(
        &file.dependency_closure.path,
        file.dependency_closure
            .sha256
            .parse::<Digest32>()
            .map_err(|e| e.to_string())?,
        /*limit*/ 1_048_576,
    )?;
    let dependency_id = file
        .dependency_closure_id
        .parse::<Digest32>()
        .map_err(|e| e.to_string())?;
    if dependency_id.is_zero()
        || file.operation_id.is_empty()
        || file.operation_id.len() > 128
        || !file
            .operation_id
            .bytes()
            .all(|byte| byte.is_ascii_graphic())
    {
        return Err("Cell host dependency pin or operation identity".to_owned());
    }
    Ok(SmolLmCognitiveCellHostInputsV2 {
        owner: decode_host_v2(file.owner)?,
        cell: ControlledCellInputsV2 {
            sidecar,
            sidecar_digest,
            dependency_wire,
            dependency_id,
            operation_id: file.operation_id,
        },
    })
}

#[cfg(test)]
#[path = "smollm_cell_host_input_tests.rs"]
mod tests;
