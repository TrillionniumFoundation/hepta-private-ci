//! Descriptor-bound generation publication, readback and bounded retention.

use super::*;

pub(super) fn publish_state(
    root: &PrivateDirectory,
    state: &DurableFleetStateV1,
) -> Result<(), PublishStateError> {
    let mut encoded = serde_json::to_vec(state).map_err(PublishStateError::before_encode)?;
    encoded.push(b'\n');
    if encoded.len() as u64 > MAX_STATE_BYTES {
        return Err(PublishStateError {
            published: false,
            source: std::io::Error::new(ErrorKind::InvalidData, "fleet state exceeds its bound"),
        });
    }
    root.publish_new(
        &state_name(state.generation),
        &encoded,
        fail_after_state_link,
    )
    .map_err(|error| PublishStateError {
        published: error.published,
        source: error.source,
    })
}

pub(super) fn load_latest_state(
    root: &PrivateDirectory,
) -> Result<Option<DurableFleetStateV1>, DurableFleetError> {
    let mut generations = Vec::new();
    for name in root.names()? {
        if let Some(generation) = parse_state_generation(&name)? {
            generations.push((generation, name));
        }
    }
    generations.sort_unstable_by_key(|(generation, _)| *generation);
    let mut previous: Option<DurableFleetStateV1> = None;
    for (generation, name) in generations {
        let state: DurableFleetStateV1 =
            serde_json::from_slice(&root.read(&name, MAX_STATE_BYTES)?)?;
        if state.generation != generation || state.content_sha256 != state_digest(&state)? {
            return Err(DurableFleetError::CorruptState);
        }
        if let Some(earlier) = &previous
            && (earlier.generation.checked_add(1) != Some(state.generation)
                || state.previous_state_sha256 != earlier.content_sha256)
        {
            return Err(DurableFleetError::CorruptState);
        }
        previous = Some(state);
    }
    Ok(previous)
}

pub(super) fn compact_generation_files(root: &PrivateDirectory) -> Result<(), DurableFleetError> {
    let mut generations = Vec::new();
    for name in root.names()? {
        if let Some(generation) = parse_state_generation(&name)? {
            generations.push((generation, name));
        }
    }
    generations.sort_unstable_by_key(|(generation, _)| *generation);
    let remove = generations.len().saturating_sub(RETAINED_STATE_GENERATIONS);
    for (_, name) in generations.into_iter().take(remove) {
        root.remove_published(&name, MAX_STATE_BYTES)?;
    }
    if remove > 0 {
        root.sync()?;
    }
    Ok(())
}

pub(super) fn generation_backlog(root: &PrivateDirectory) -> Result<u64, DurableFleetError> {
    let count = root
        .names()?
        .iter()
        .filter(|name| name.starts_with(STATE_FILE_PREFIX))
        .count()
        .saturating_sub(RETAINED_STATE_GENERATIONS);
    usize_to_u64(count)
}
