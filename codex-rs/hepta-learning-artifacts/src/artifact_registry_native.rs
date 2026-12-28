//! Borrowed HIA decisions for the existing registry owner.
//! Identity interning is the only host preprocessing: the kernel receives every
//! state, predecessor, full-width generation, kind and all 32 objective bytes.
//! ABI failures use the existing ART-E008 internal-invariant error and happen
//! before append updates either its event index or its record/manifest storage.
use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;

use super::ArtifactRegistry;
use super::MAX_ARTIFACT_BYTES;
use crate::ArtifactKind;
use crate::ArtifactManifest;
use crate::ArtifactRegistryError;
use crate::ArtifactState;
use crate::StateChange;
use crate::limits::MAX_DURABLE_ARTIFACT_RECORDS;

const HEADER_BYTES: usize = 256;
const ROW_BYTES: usize = 72;
const REPLY_BYTES: usize = 16;
const MISSING: u64 = 4097;

#[derive(Clone, Copy)]
enum Request<'a> {
    Register(&'a ArtifactManifest),
    StateChange(&'a StateChange, ArtifactState),
    Eligible(&'a StableId),
    Candidates(ArtifactKind, Digest32),
}

struct Decision {
    value: u64,
    indices: Vec<usize>,
}

type NativeInvoker = fn(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>;

pub(super) fn validate_manifest(
    registry: &ArtifactRegistry,
    manifest: &ArtifactManifest,
) -> Result<(), ArtifactRegistryError> {
    decide(registry, Request::Register(manifest)).map(|_| ())
}

pub(super) fn validate_state_change(
    registry: &ArtifactRegistry,
    change: &StateChange,
    next: ArtifactState,
) -> Result<(), ArtifactRegistryError> {
    decide(registry, Request::StateChange(change, next)).map(|_| ())
}

pub(super) fn is_eligible(registry: &ArtifactRegistry, id: &StableId) -> bool {
    // A refused or malformed native reply never falls back to a host decision.
    decide(registry, Request::Eligible(id)).is_ok_and(|decision| decision.value == 1)
}

pub(super) fn eligible_candidates(
    registry: &ArtifactRegistry,
    kind: ArtifactKind,
    objective: Digest32,
) -> Vec<&ArtifactManifest> {
    let Ok(decision) = decide(registry, Request::Candidates(kind, objective)) else {
        return Vec::new();
    };
    let ordered: Vec<_> = registry.artifacts.values().collect();
    decision
        .indices
        .into_iter()
        .map(|index| &ordered[index].manifest)
        .collect()
}

fn state_code(state: ArtifactState) -> u64 {
    match state {
        ArtifactState::Candidate => 0,
        ArtifactState::Quarantined => 1,
        ArtifactState::Revoked => 2,
    }
}

fn put_word(bytes: &mut [u8], offset: usize, value: u64) {
    bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

fn word(bytes: &[u8], offset: usize) -> Result<u64, ArtifactRegistryError> {
    let slice = bytes
        .get(offset..offset + 8)
        .ok_or(ArtifactRegistryError::InternalInvariant)?;
    Ok(u64::from_le_bytes(
        slice
            .try_into()
            .map_err(|_| ArtifactRegistryError::InternalInvariant)?,
    ))
}

fn source(
    registry: &ArtifactRegistry,
    request: Request<'_>,
) -> Result<Vec<u8>, ArtifactRegistryError> {
    if registry.artifacts.len() > MAX_DURABLE_ARTIFACT_RECORDS {
        return Err(ArtifactRegistryError::InternalInvariant);
    }
    let mut identities = BTreeMap::new();
    let mut producers: BTreeSet<_> = registry
        .artifacts
        .values()
        .map(|entry| &entry.manifest.producer_id)
        .collect();
    if let Request::StateChange(change, _) = request {
        producers.insert(&change.evaluator_id);
    }
    let mut producer_ids = BTreeMap::new();
    for (index, id) in producers.into_iter().enumerate() {
        producer_ids.insert(
            id,
            u64::try_from(index + 1).map_err(|_| ArtifactRegistryError::InternalInvariant)?,
        );
    }
    for (index, id) in registry.artifacts.keys().enumerate() {
        identities.insert(
            id,
            u64::try_from(index + 1).map_err(|_| ArtifactRegistryError::InternalInvariant)?,
        );
    }
    let identity = |id: &StableId| identities.get(id).copied().unwrap_or(MISSING);
    let mut bytes = vec![0; HEADER_BYTES + ROW_BYTES * registry.artifacts.len()];
    put_word(&mut bytes, /*offset*/ 0, /*value*/ 1);
    put_word(
        &mut bytes,
        /*offset*/ 16,
        u64::try_from(registry.artifacts.len())
            .map_err(|_| ArtifactRegistryError::InternalInvariant)?,
    );
    match request {
        Request::Register(manifest) => {
            put_word(
                &mut bytes,
                /*offset*/ 24,
                identity(&manifest.artifact_id),
            );
            put_word(
                &mut bytes,
                /*offset*/ 32,
                manifest.predecessor_id.as_ref().map_or(0, identity),
            );
            put_word(&mut bytes, /*offset*/ 40, manifest.generation.get());
            put_word(
                &mut bytes,
                /*offset*/ 48,
                u64::from(manifest.kind.tag()),
            );
            put_word(&mut bytes, /*offset*/ 56, manifest.encoded_size_bytes);
            for (offset, digest) in [
                (80, manifest.content_digest),
                (112, manifest.objective_digest),
                (144, manifest.support_digest),
                (176, manifest.compatibility_digest),
            ] {
                bytes[offset..offset + 32].copy_from_slice(digest.as_array());
            }
        }
        Request::StateChange(change, next) => {
            put_word(&mut bytes, /*offset*/ 8, /*value*/ 1);
            put_word(
                &mut bytes,
                /*offset*/ 24,
                identity(&change.artifact_id),
            );
            put_word(
                &mut bytes,
                /*offset*/ 64,
                *producer_ids
                    .get(&change.evaluator_id)
                    .ok_or(ArtifactRegistryError::InternalInvariant)?,
            );
            put_word(&mut bytes, /*offset*/ 72, state_code(next));
            bytes[208..240].copy_from_slice(change.reason_digest.as_array());
        }
        Request::Eligible(id) => {
            put_word(&mut bytes, /*offset*/ 8, /*value*/ 2);
            put_word(&mut bytes, /*offset*/ 24, identity(id));
        }
        Request::Candidates(kind, objective) => {
            put_word(&mut bytes, /*offset*/ 8, /*value*/ 3);
            put_word(&mut bytes, /*offset*/ 48, u64::from(kind.tag()));
            bytes[112..144].copy_from_slice(objective.as_array());
        }
    }
    for (index, entry) in registry.artifacts.values().enumerate() {
        let row = HEADER_BYTES + ROW_BYTES * index;
        put_word(&mut bytes, row, state_code(entry.state));
        put_word(
            &mut bytes,
            row + 8,
            entry.manifest.predecessor_id.as_ref().map_or(0, identity),
        );
        put_word(&mut bytes, row + 16, entry.manifest.generation.get());
        put_word(&mut bytes, row + 24, u64::from(entry.manifest.kind.tag()));
        bytes[row + 32..row + 64].copy_from_slice(entry.manifest.objective_digest.as_array());
        put_word(
            &mut bytes,
            row + 64,
            *producer_ids
                .get(&entry.manifest.producer_id)
                .ok_or(ArtifactRegistryError::InternalInvariant)?,
        );
    }
    Ok(bytes)
}

fn decide(
    registry: &ArtifactRegistry,
    request: Request<'_>,
) -> Result<Decision, ArtifactRegistryError> {
    let invoke: NativeInvoker = codex_utils_hia_native::artifact_registry_decision;
    #[cfg(test)]
    let invoke = tests::invoker().unwrap_or(invoke);
    decide_with(registry, request, invoke)
}

fn decide_with(
    registry: &ArtifactRegistry,
    request: Request<'_>,
    invoke: NativeInvoker,
) -> Result<Decision, ArtifactRegistryError> {
    let source = source(registry, request)?;
    let prefix = REPLY_BYTES + source.len();
    let is_batch = matches!(request, Request::Candidates(..));
    let capacity = prefix
        + if is_batch {
            registry.artifacts.len() * 8
        } else {
            0
        };
    let mut output = vec![0; capacity];
    let written = usize::try_from(
        invoke(&source, &mut output, &mut [])
            .map_err(|_| ArtifactRegistryError::InternalInvariant)?,
    )
    .map_err(|_| ArtifactRegistryError::InternalInvariant)?;
    if written < prefix
        || written > capacity
        || output[REPLY_BYTES..prefix] != source
        || output[written..].iter().any(|byte| *byte != 0)
    {
        return Err(ArtifactRegistryError::InternalInvariant);
    }
    let status = word(&output, /*offset*/ 0)?;
    let value = word(&output, /*offset*/ 8)?;
    let mut indices = Vec::new();
    match request {
        Request::Candidates(..) => {
            let count =
                usize::try_from(value).map_err(|_| ArtifactRegistryError::InternalInvariant)?;
            if status != 0 || count > registry.artifacts.len() || written != prefix + count * 8 {
                return Err(ArtifactRegistryError::InternalInvariant);
            }
            let mut previous = 0;
            for offset in (prefix..written).step_by(8) {
                let ordinal = usize::try_from(word(&output, offset)?)
                    .map_err(|_| ArtifactRegistryError::InternalInvariant)?;
                if ordinal <= previous || ordinal > registry.artifacts.len() {
                    return Err(ArtifactRegistryError::InternalInvariant);
                }
                indices.push(ordinal - 1);
                previous = ordinal;
            }
        }
        Request::Eligible(_) => {
            if status != 0 || value > 1 || written != prefix {
                return Err(ArtifactRegistryError::InternalInvariant);
            }
        }
        Request::Register(manifest) => {
            if value != 0 || written != prefix {
                return Err(ArtifactRegistryError::InternalInvariant);
            }
            let error = match status {
                0 => None,
                1 => Some(ArtifactRegistryError::EmptyDigest("content")),
                2 => Some(ArtifactRegistryError::EmptyDigest("objective")),
                3 => Some(ArtifactRegistryError::EmptyDigest("support")),
                4 => Some(ArtifactRegistryError::EmptyDigest("compatibility")),
                5 => Some(ArtifactRegistryError::ZeroEncodedSize),
                6 => Some(ArtifactRegistryError::ArtifactTooLarge {
                    actual: manifest.encoded_size_bytes,
                    maximum: MAX_ARTIFACT_BYTES,
                }),
                7 => Some(ArtifactRegistryError::ArtifactAlreadyExists(
                    manifest.artifact_id.to_string(),
                )),
                8 | 9 => {
                    let predecessor = manifest
                        .predecessor_id
                        .as_ref()
                        .ok_or(ArtifactRegistryError::InternalInvariant)?;
                    Some(if status == 8 {
                        ArtifactRegistryError::PredecessorNotFound(predecessor.to_string())
                    } else {
                        ArtifactRegistryError::PredecessorUnavailable(predecessor.to_string())
                    })
                }
                10 => Some(ArtifactRegistryError::GenerationNotAdvanced),
                11 => Some(ArtifactRegistryError::ObjectiveLineageMismatch),
                12 => Some(ArtifactRegistryError::ArtifactKindLineageMismatch),
                _ => return Err(ArtifactRegistryError::InternalInvariant),
            };
            if let Some(error) = error {
                return Err(error);
            }
        }
        Request::StateChange(change, _) => {
            if value != 0 || written != prefix {
                return Err(ArtifactRegistryError::InternalInvariant);
            }
            let error = match status {
                0 => None,
                13 => Some(ArtifactRegistryError::EmptyDigest("state-change reason")),
                14 => Some(ArtifactRegistryError::ArtifactNotFound(
                    change.artifact_id.to_string(),
                )),
                15 => Some(ArtifactRegistryError::ProducerSelfEvaluates(
                    change.artifact_id.to_string(),
                )),
                16 => Some(ArtifactRegistryError::RevokedArtifactCannotTransition(
                    change.artifact_id.to_string(),
                )),
                17 => Some(ArtifactRegistryError::StateAlreadyApplied(
                    change.artifact_id.to_string(),
                )),
                _ => return Err(ArtifactRegistryError::InternalInvariant),
            };
            if let Some(error) = error {
                return Err(error);
            }
        }
    }
    Ok(Decision { value, indices })
}

#[cfg(test)]
#[path = "artifact_registry_native_tests.rs"]
mod tests;

#[cfg(test)]
pub(crate) use tests::with_native_refusal;
