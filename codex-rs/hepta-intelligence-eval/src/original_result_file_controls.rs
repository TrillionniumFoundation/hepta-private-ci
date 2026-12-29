//! Test-only injected returned IO error; no production switch or physical-failure claim.
use super::*;

pub(crate) fn write_full_result_then_inject_sync_error(
    owner: &mut LockedFileProductOriginalResultV1,
    inputs: &TemporalComparisonInputsV1,
) {
    owner.check().expect("live claimed owner");
    let previous = owner.state.claim_digest.expect("actual claim");
    assert!(owner.state.inputs.is_none());
    let payload = original_inputs_codec::encode(inputs).expect("complete original codec");
    let (frame, _) =
        frames::frame(&owner.binding, previous, frames::RESULT, &payload).expect("actual frame");
    let next = owner.length + frame.len() as u64;
    assert!(next <= frames::MAX_FILE_BYTES as u64);
    owner
        .file
        .seek(SeekFrom::Start(owner.length))
        .expect("actual position");
    owner
        .file
        .write_all(&frame)
        .expect("actual complete frame write");
    // Model a sync_all returned error after the complete write. The normal
    // append completion consumes exactly this IO result and poisons the handle.
    let result = owner.complete_append(
        Err(std::io::Error::other(
            "injected sync return error after complete write",
        )),
        next,
    );
    assert!(matches!(result, Err(Error::Indeterminate)));
    assert!(matches!(owner.anchor(), Err(Error::Poisoned)));
    assert!(matches!(owner.store_original(inputs), Err(Error::Poisoned)));
}
