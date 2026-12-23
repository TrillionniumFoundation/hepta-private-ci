//! Canonical bytes shared by retrieval selector producers and consumers.
//! This pure encoding binds coordinates only; it does not authenticate a Ledger,
//! prove a Started event, or authorize effects or training.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Serialize;

const DOMAIN: &[u8] = b"hepta.native.retrieval-selector-binding.v1\0";

#[derive(Serialize)]
struct Binding<'a, S: Serialize> {
    schema_version: u32,
    request_id: &'a str,
    dispatch_revision: u64,
    native_request_digest: &'a str,
    native_dispatch_digest: &'a str,
    owner_context_digest: &'a str,
    selector: &'a S,
}

/// Field order and domain exactly preserve the original inference journal v1.
/// Callers still validate the typed selector and query its original owner.
pub fn native_retrieval_selector_binding_digest_v1<S: Serialize>(
    request_id: &str,
    dispatch_revision: u64,
    native_request_digest: &str,
    native_dispatch_digest: &str,
    owner_context_digest: &str,
    selector: &S,
) -> Result<Digest32, String> {
    if request_id.trim().is_empty()
        || request_id.len() > 256
        || request_id.as_bytes().contains(&0)
        || dispatch_revision == 0
    {
        return Err("invalid native retrieval binding identity".to_string());
    }
    for text in [
        native_request_digest,
        native_dispatch_digest,
        owner_context_digest,
    ] {
        let digest = text
            .parse::<Digest32>()
            .map_err(|error| error.to_string())?;
        if digest.is_zero() || digest.to_string() != text {
            return Err("invalid native retrieval binding digest".to_string());
        }
    }
    let binding = Binding {
        schema_version: 1,
        request_id,
        dispatch_revision,
        native_request_digest,
        native_dispatch_digest,
        owner_context_digest,
        selector,
    };
    let json = serde_json::to_vec(&binding).map_err(|error| error.to_string())?;
    if json.len() > 4096 {
        return Err("native retrieval binding exceeds bounds".to_string());
    }
    let mut bytes = DOMAIN.to_vec();
    bytes.extend_from_slice(&json);
    Ok(Digest32::of_bytes(&bytes))
}

/// Preserve Agentd's original publication record identity byte for byte. Shape,
/// owner admission and generation validity remain the caller's responsibility.
pub fn retrieval_assignment_record_id_v2(
    owner: &str,
    generation: u64,
    original_request_id: u64,
    publication_id: Digest32,
) -> Result<StableId, String> {
    let mut bytes = b"hepta.agentd.retrieval-assignment.v2".to_vec();
    let owner_bytes = owner.as_bytes();
    bytes.extend_from_slice(
        &u64::try_from(owner_bytes.len())
            .unwrap_or(u64::MAX)
            .to_be_bytes(),
    );
    bytes.extend_from_slice(owner_bytes);
    bytes.extend_from_slice(&generation.to_be_bytes());
    bytes.extend_from_slice(&original_request_id.to_be_bytes());
    bytes.extend_from_slice(publication_id.as_array());
    StableId::new(format!(
        "retrieval-assignment-v2:{}",
        Digest32::of_bytes(&bytes)
    ))
    .map_err(|error| error.to_string())
}

#[cfg(test)]
#[path = "native_retrieval_binding_tests.rs"]
mod tests;
