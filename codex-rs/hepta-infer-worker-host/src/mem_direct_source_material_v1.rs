//! Bounded original parameter selection material for the direct-writer profile.
//! This encoding preserves identities; authority remains with the retained owner.
use std::io::Cursor;

use codex_hepta_agentd::AgentdCellParameterReaderV1;
use codex_hepta_types::AuthorityPosture;
use serde_json::json;

use super::MemDirectParameterErrorV1;

pub(super) fn encode_source_material(
    parameters: &AgentdCellParameterReaderV1,
) -> Result<Vec<u8>, MemDirectParameterErrorV1> {
    let bundle = parameters.bundle();
    bundle
        .validate()
        .map_err(|_| MemDirectParameterErrorV1::Binding)?;
    let receipt = parameters.selection_receipt();
    if receipt.bundle_id != bundle.bundle_id
        || receipt.bundle_digest != bundle.bundle_digest
        || receipt.head_digest.is_zero()
        || receipt.authority != AuthorityPosture::DENY_ALL
        || bundle.identity.scope_digest != parameters.scope().digest()
    {
        return Err(MemDirectParameterErrorV1::Binding);
    }
    let artifacts = [
        &bundle.shared_base,
        &bundle.adapter.artifact,
        &bundle.head.artifact,
    ];
    let components = [&bundle.adapter, &bundle.head];
    let predecessors = [
        bundle.parent_predecessor.as_ref(),
        bundle.rollback_target.as_ref(),
    ];
    let mut ids = vec![
        bundle.bundle_id.as_str(),
        bundle.identity.cell_id.as_str(),
        bundle.identity.child_id.as_str(),
        bundle.artifact_manifest.manifest_id.as_str(),
        receipt.operation_id.as_str(),
        receipt.bundle_id.as_str(),
    ];
    ids.extend(artifacts.iter().map(|value| value.artifact_id.as_str()));
    ids.extend(components.iter().map(|value| value.component_id.as_str()));
    ids.extend(
        predecessors
            .iter()
            .flatten()
            .map(|value| value.bundle_id.as_str()),
    );
    if ids.iter().any(|id| id.len() > 256) {
        return Err(MemDirectParameterErrorV1::Capacity);
    }
    let artifact_records = artifacts
        .iter()
        .map(|value| {
            json!({
                "artifact_id": value.artifact_id.as_str(),
                "content_digest": value.content_digest.to_string(),
                "manifest_digest": value.manifest_digest.to_string(),
                "compatibility_digest": value.compatibility_digest.to_string(),
                "encoded_size_bytes": value.encoded_size_bytes,
            })
        })
        .collect::<Vec<_>>();
    // Fixed V1 enum order: Cloned=0/Reinitialized=1; receipt
    // Appended=0/IdempotentReplay=1. These are wire tags, never Debug text.
    let component_records = components
        .iter()
        .enumerate()
        .map(|(index, value)| {
            json!({
                "component_id": value.component_id.as_str(),
                "mode": value.mode as u8,
                "artifact_slot": index + 1,
                "source_artifact_digest": value.source_artifact_digest.map(|d| d.to_string()),
                "compatibility_digest": value.compatibility_digest.to_string(),
            })
        })
        .collect::<Vec<_>>();
    let predecessor_records = predecessors
        .iter()
        .map(|value| {
            value.map(|p| {
                json!({
                    "bundle_id": p.bundle_id.as_str(),
                    "bundle_digest": p.bundle_digest.to_string(),
                    "generation": p.generation.get(),
                    "lineage_digest": p.lineage_digest.to_string(),
                })
            })
        })
        .collect::<Vec<_>>();
    // Preserve the exact original manifest order as indices into the complete
    // three artifact records, after the original bundle validator matched them.
    let manifest_entries = bundle
        .artifact_manifest
        .entries
        .iter()
        .map(|entry| {
            artifacts
                .iter()
                .position(|actual| *actual == entry)
                .ok_or(MemDirectParameterErrorV1::Binding)
        })
        .collect::<Result<Vec<_>, _>>()?;
    let definition_digest = parameters
        .definition()
        .semantic_digest()
        .map_err(MemDirectParameterErrorV1::Cell)?;
    let compatibility_digest = parameters
        .compatibility()
        .digest()
        .map_err(|_| MemDirectParameterErrorV1::Binding)?;
    let document = json!({
        "schema": "hepta.mem.direct-quarter.original-parameter-source.v1",
        "definition_digest": definition_digest.to_string(),
        "compatibility_digest": compatibility_digest.to_string(),
        "output_schema_digest": parameters.compatibility().components.output_schema.to_string(),
        "bundle": {
            "bundle_id": bundle.bundle_id.as_str(),
            "identity": {
                "cell_id": bundle.identity.cell_id.as_str(),
                "child_id": bundle.identity.child_id.as_str(),
                "generation": bundle.identity.generation.get(),
                "scope_digest": bundle.identity.scope_digest.to_string(),
                "lineage_digest": bundle.identity.lineage_digest.to_string(),
            },
            "parent_predecessor": predecessor_records[0],
            "artifacts": artifact_records,
            "adapter": component_records[0],
            "head": component_records[1],
            "state_schema_digest": bundle.state_schema_digest.to_string(),
            "optimizer_lineage_digest": bundle.optimizer_lineage_digest.to_string(),
            "artifact_manifest": {
                "manifest_id": bundle.artifact_manifest.manifest_id.as_str(),
                "cas_root_digest": bundle.artifact_manifest.cas_root_digest.to_string(),
                "entries": manifest_entries,
                "manifest_digest": bundle.artifact_manifest.manifest_digest.to_string(),
            },
            "rollback_target": predecessor_records[1],
            "bundle_digest": bundle.bundle_digest.to_string(),
        },
        "selection_receipt": {
            "disposition": receipt.disposition as u8,
            "operation_id": receipt.operation_id.as_str(),
            "sequence": receipt.sequence,
            "bundle_id": receipt.bundle_id.as_str(),
            "bundle_digest": receipt.bundle_digest.to_string(),
            "predecessor_head_digest": receipt.predecessor_head_digest.to_string(),
            "head_digest": receipt.head_digest.to_string(),
            "authority": "DENY_ALL",
        },
    });
    // A fixed stack slice bounds encoded bytes before any output Vec allocation.
    let mut storage = [0_u8; 16 * 1024];
    let mut writer = Cursor::new(storage.as_mut_slice());
    serde_json::to_writer(&mut writer, &document)
        .map_err(|_| MemDirectParameterErrorV1::Capacity)?;
    let size =
        usize::try_from(writer.position()).map_err(|_| MemDirectParameterErrorV1::Capacity)?;
    Ok(storage[..size].to_vec())
}
