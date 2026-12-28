//! Canonical bounded data record; it contains no lease, grant or private key.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::HcsnMaterialPinsErrorV1 as Error;
use super::MAX_RECORD_BYTES;
use crate::HcsnCellMaterialBindingV1;
use crate::HcsnPenPhaseProfileV1;

const SCHEMA: &str = "hepta.hcsn.cell-material-pins.v1";

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Record {
    schema: String,
    version: String,
    store_id: String,
    operation: String,
    contract: String,
    catalog_generation: u64,
    catalog_commitment: String,
    artifact_id: String,
    generation: u64,
    manifest_digest: String,
    payload_digest: String,
    normalization_digest: String,
    schema_profile: String,
    runtime_profile: String,
    device_profile: String,
    objective_profile: String,
    compatibility_profile: String,
}

pub(super) fn encode(value: &HcsnCellMaterialBindingV1) -> Result<Vec<u8>, Error> {
    value.validate_independent_pins()?;
    // Every string below is fixed-width hex or an already bounded StableId.
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut version = String::with_capacity(128);
    for byte in value.version {
        version.push(char::from(HEX[usize::from(byte >> 4)]));
        version.push(char::from(HEX[usize::from(byte & 15)]));
    }
    let record = Record {
        schema: SCHEMA.into(),
        version,
        store_id: value.store_id.to_string(),
        operation: value.operation.to_string(),
        contract: value.contract.to_string(),
        catalog_generation: value.catalog_generation,
        catalog_commitment: value.catalog_commitment.to_string(),
        artifact_id: value.artifact_id.to_string(),
        generation: value.generation.get(),
        manifest_digest: value.manifest_digest.to_string(),
        payload_digest: value.payload_digest.to_string(),
        normalization_digest: value.normalization_digest.to_string(),
        schema_profile: value.profile.schema.to_string(),
        runtime_profile: value.profile.runtime.to_string(),
        device_profile: value.profile.device.to_string(),
        objective_profile: value.profile.objective.to_string(),
        compatibility_profile: value.profile.compatibility.to_string(),
    };
    let mut bytes = serde_json::to_vec(&record)?;
    bytes.push(b'\n');
    if bytes.len() > MAX_RECORD_BYTES {
        return Err(Error::Invalid("material pin record size"));
    }
    Ok(bytes)
}

pub(super) fn decode(bytes: &[u8]) -> Result<HcsnCellMaterialBindingV1, Error> {
    if bytes.is_empty() || bytes.len() > MAX_RECORD_BYTES {
        return Err(Error::Invalid("material pin record size"));
    }
    let record: Record = serde_json::from_slice(bytes)?;
    if record.schema != SCHEMA
        || record.version.len() != 128
        || !record
            .version
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err(Error::Invalid("material pin record schema or version"));
    }
    let digest = |value: &str| {
        value
            .parse::<Digest32>()
            .map_err(|_| Error::Invalid("canonical material pin digest"))
    };
    let mut version = [0; 64];
    version[..32].copy_from_slice(digest(&record.version[..64])?.as_array());
    version[32..].copy_from_slice(digest(&record.version[64..])?.as_array());
    let value = HcsnCellMaterialBindingV1 {
        version,
        store_id: digest(&record.store_id)?,
        operation: digest(&record.operation)?,
        contract: digest(&record.contract)?,
        catalog_generation: record.catalog_generation,
        catalog_commitment: digest(&record.catalog_commitment)?,
        artifact_id: StableId::new(record.artifact_id)
            .map_err(|_| Error::Invalid("material artifact identity"))?,
        generation: Generation::new(record.generation)
            .map_err(|_| Error::Invalid("material artifact generation"))?,
        manifest_digest: digest(&record.manifest_digest)?,
        payload_digest: digest(&record.payload_digest)?,
        normalization_digest: digest(&record.normalization_digest)?,
        profile: HcsnPenPhaseProfileV1 {
            schema: digest(&record.schema_profile)?,
            runtime: digest(&record.runtime_profile)?,
            device: digest(&record.device_profile)?,
            objective: digest(&record.objective_profile)?,
            compatibility: digest(&record.compatibility_profile)?,
        },
    };
    value.validate_independent_pins()?;
    if encode(&value)? != bytes {
        return Err(Error::Invalid("canonical material pin record"));
    }
    Ok(value)
}
