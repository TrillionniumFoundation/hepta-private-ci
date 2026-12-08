//! Small durable head witness for the state/index commit protocol.
//!
//! The head advances only after the state and permanent indexes are synced.
//! Recovery permits exactly one unsealed successor; a missing acknowledged
//! state, a missing head, or an unexplained gap cannot reset the store.

use super::*;

const HEAD_FILE: &str = "head-v2.json";
const MAX_HEAD_BYTES: u64 = 4_096;

#[derive(Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct HeadV2 {
    schema_version: u32,
    generation: u64,
    state_sha256: String,
    operation_index_sha256: Option<String>,
}

enum Publication {
    Initialize,
    Advance,
}

pub(super) fn initialize(
    root: &PrivateDirectory,
    state: &DurableFleetStateV1,
) -> Result<(), DurableFleetError> {
    if state.generation != 0 {
        return Err(DurableFleetError::CorruptState);
    }
    publish(
        root,
        &HeadV2 {
            schema_version: DURABLE_FLEET_STATE_SCHEMA_VERSION,
            generation: 0,
            state_sha256: state.content_sha256.clone(),
            operation_index_sha256: None,
        },
        Publication::Initialize,
    )
}

pub(super) fn validate(
    root: &PrivateDirectory,
    state: &DurableFleetStateV1,
) -> Result<(), DurableFleetError> {
    check_state(&read(root)?, state)
}

pub(super) fn seal(
    root: &PrivateDirectory,
    state: &DurableFleetStateV1,
    operation_index_sha256: Option<&str>,
) -> Result<(), DurableFleetError> {
    let previous = read(root)?;
    check_state(&previous, state)?;
    let next = HeadV2 {
        schema_version: DURABLE_FLEET_STATE_SCHEMA_VERSION,
        generation: state.generation,
        state_sha256: state.content_sha256.clone(),
        operation_index_sha256: operation_index_sha256.map(str::to_owned),
    };
    if previous.generation == next.generation {
        if previous != next {
            return Err(DurableFleetError::CorruptState);
        }
        // A prior rename may have succeeded before directory sync failed.
        root.open_published(HEAD_FILE, MAX_HEAD_BYTES)?.sync()?;
        root.sync()?;
        return Ok(());
    }
    publish(root, &next, Publication::Advance)
}

fn check_state(head: &HeadV2, state: &DurableFleetStateV1) -> Result<(), DurableFleetError> {
    if head.schema_version != DURABLE_FLEET_STATE_SCHEMA_VERSION
        || !valid_digest(&head.state_sha256)
        || (head.generation == 0) != head.operation_index_sha256.is_none()
        || head
            .operation_index_sha256
            .as_ref()
            .is_some_and(|digest| !valid_digest(digest))
    {
        return Err(DurableFleetError::CorruptState);
    }
    if head.generation == state.generation && head.state_sha256 == state.content_sha256 {
        return Ok(());
    }
    if head.generation.checked_add(1) == Some(state.generation)
        && head.state_sha256 == state.previous_state_sha256
    {
        return Ok(());
    }
    Err(DurableFleetError::CorruptState)
}

fn read(root: &PrivateDirectory) -> Result<HeadV2, DurableFleetError> {
    Ok(serde_json::from_slice(
        &root.read(HEAD_FILE, MAX_HEAD_BYTES)?,
    )?)
}

fn publish(
    root: &PrivateDirectory,
    head: &HeadV2,
    publication: Publication,
) -> Result<(), DurableFleetError> {
    let mut bytes = serde_json::to_vec(head)?;
    bytes.push(b'\n');
    if bytes.len() as u64 > MAX_HEAD_BYTES {
        return Err(DurableFleetError::CorruptState);
    }
    match publication {
        Publication::Initialize => root
            .publish_new(HEAD_FILE, &bytes, || Ok(()))
            .map_err(|error| DurableFleetError::Io(error.source))?,
        Publication::Advance => root.replace(HEAD_FILE, &bytes, MAX_HEAD_BYTES)?,
    }
    Ok(())
}
