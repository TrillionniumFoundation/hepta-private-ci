use std::fmt::Debug;
use std::fs::OpenOptions;
use std::io::Write;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use tempfile::tempdir;

use super::ScopeLaneFileWalV1;
use super::ScopeLaneWalError;
use super::ScopeLaneWalV1;
use super::ScopeOwnerEnvelopeV1;

fn must<T, E: Debug>(value: Result<T, E>) -> T {
    value.unwrap_or_else(|error| panic!("unexpected result: {error:?}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn id(value: &str) -> StableId {
    must(StableId::new(value))
}

fn generation(value: u64) -> Generation {
    must(Generation::new(value))
}

fn envelope(scope: &str, owner: &str, generation_value: u64, suffix: &str) -> ScopeOwnerEnvelopeV1 {
    must(ScopeOwnerEnvelopeV1::new(
        digest(scope),
        id(owner),
        generation(generation_value),
        digest(&format!("message:{suffix}")),
        digest(&format!("payload:{suffix}")),
    ))
}

#[test]
fn scope_lanes_are_independent_and_fenced() {
    let mut wal = ScopeLaneWalV1::new();
    let first = envelope("scope-a", "owner-a", /*generation_value*/ 1, "first");
    let second_scope = envelope(
        "scope-b",
        "owner-b",
        /*generation_value*/ 1,
        "second-scope",
    );
    let next_generation = envelope(
        "scope-a",
        "owner-a",
        /*generation_value*/ 2,
        "next-generation",
    );
    let first_receipt = must(wal.append(first.clone()));
    let second_receipt = must(wal.append(second_scope));
    let next_receipt = must(wal.append(next_generation));

    assert_eq!(wal.lane_count(), 2);
    assert_eq!(wal.record_count(), 3);
    assert_eq!(first_receipt.sequence, 1);
    assert_eq!(second_receipt.sequence, 1);
    assert_eq!(next_receipt.sequence, 2);
    assert_eq!(first_receipt.authority.flags().wire_mask(), 0);
    assert_eq!(wal.append(first).expect("idempotent append"), first_receipt);

    let owner_conflict = envelope(
        "scope-a",
        "owner-b",
        /*generation_value*/ 3,
        "owner-conflict",
    );
    assert_eq!(
        wal.append(owner_conflict),
        Err(ScopeLaneWalError::OwnerConflict)
    );
    let generation_regression = envelope(
        "scope-a",
        "owner-a",
        /*generation_value*/ 1,
        "regression",
    );
    assert_eq!(
        wal.append(generation_regression),
        Err(ScopeLaneWalError::GenerationRegression)
    );
}

#[test]
fn export_reopen_roundtrip_and_bad_frame_rejection() {
    let mut wal = ScopeLaneWalV1::new();
    must(wal.append(envelope(
        "scope-a", "owner-a", /*generation_value*/ 1, "first",
    )));
    must(wal.append(envelope(
        "scope-a", "owner-a", /*generation_value*/ 1, "second",
    )));
    must(wal.append(envelope(
        "scope-b", "owner-b", /*generation_value*/ 1, "other",
    )));
    let bytes = wal.export_bytes();
    let reopened = must(ScopeLaneWalV1::reopen(&bytes));
    assert_eq!(reopened, wal);

    let mut corrupted = bytes;
    let body_offset = 16 + 4;
    corrupted[body_offset] ^= 0x01;
    assert_eq!(
        ScopeLaneWalV1::reopen(&corrupted),
        Err(ScopeLaneWalError::CorruptFrame)
    );

    let mut bad_chain = wal.export_bytes();
    let first_body_start = 16 + 4;
    let first_body_len =
        u32::from_be_bytes(bad_chain[16..20].try_into().expect("frame length bytes")) as usize;
    let first_entry_digest = first_body_start + first_body_len - 32;
    bad_chain[first_entry_digest] ^= 0x01;
    let first_checksum = first_body_start + first_body_len;
    let checksum =
        Digest32::of_bytes(&bad_chain[first_body_start..first_body_start + first_body_len]);
    bad_chain[first_checksum..first_checksum + 32].copy_from_slice(checksum.as_array());
    assert_eq!(
        ScopeLaneWalV1::reopen(&bad_chain),
        Err(ScopeLaneWalError::CorruptEntryDigest)
    );
}

#[test]
fn file_wal_syncs_frames_and_repairs_torn_tail() {
    let directory = must(tempdir());
    let path = directory.path().join("scope-lanes.wal");
    let first = envelope("scope-a", "owner-a", /*generation_value*/ 1, "first");
    let second = envelope("scope-a", "owner-a", /*generation_value*/ 1, "second");
    let third = envelope(
        "scope-a",
        "owner-a",
        /*generation_value*/ 1,
        "after-recovery",
    );
    {
        let mut wal = must(ScopeLaneFileWalV1::open(&path));
        assert_eq!(must(wal.append(first.clone())).sequence, 1);
        assert_eq!(must(wal.append(second.clone())).sequence, 2);
        let size_before_duplicate = must(std::fs::metadata(&path)).len();
        must(wal.append(second.clone()));
        assert_eq!(must(std::fs::metadata(&path)).len(), size_before_duplicate);
    }

    let complete_len = must(std::fs::metadata(&path)).len();
    {
        let mut file = must(OpenOptions::new().append(true).open(&path));
        must(file.write_all(&[0, 0, 0, 64, 0xaa, 0xbb]));
        must(file.sync_all());
    }
    {
        let mut wal = must(ScopeLaneFileWalV1::open(&path));
        assert_eq!(wal.wal().record_count(), 2);
        assert_eq!(must(std::fs::metadata(&path)).len(), complete_len);
        assert_eq!(must(wal.append(third.clone())).sequence, 3);
    }

    let reopened = must(ScopeLaneFileWalV1::open(&path));
    let entries = reopened
        .wal()
        .entries(digest("scope-a"))
        .expect("scope present");
    assert_eq!(entries.len(), 3);
    assert_eq!(entries[0].envelope, first);
    assert_eq!(entries[1].envelope, second);
    assert_eq!(entries[2].envelope, third);
}

#[test]
fn file_wal_reopens_through_locked_handle_and_keeps_other_writers_out() {
    let directory = must(tempdir());
    let path = directory.path().join("locked-reopen-scope-lanes.wal");
    let first = envelope("scope-a", "owner-a", /*generation_value*/ 1, "first");
    let second = envelope("scope-a", "owner-a", /*generation_value*/ 1, "second");
    let mut writer = must(ScopeLaneFileWalV1::open(&path));
    let first_receipt = must(writer.append(first.clone()));
    let second_receipt = must(writer.append(second.clone()));
    let committed = writer.wal().clone();
    assert!(matches!(
        ScopeLaneFileWalV1::open(&path),
        Err(ScopeLaneWalError::Busy)
    ));
    drop(writer);

    // Reopening a nonempty WAL must replay through its newly locked handle.
    // Windows rejects reads through a second handle while this lock is held.
    let mut reopened = must(ScopeLaneFileWalV1::open(&path));
    assert_eq!(reopened.wal(), &committed);
    assert!(matches!(
        ScopeLaneFileWalV1::open(&path),
        Err(ScopeLaneWalError::Busy)
    ));
    assert_eq!(must(reopened.append(first)), first_receipt);
    assert_eq!(must(reopened.append(second)), second_receipt);
    assert_eq!(reopened.wal(), &committed);

    must(reopened.append(envelope(
        "scope-a",
        "owner-a",
        /*generation_value*/ 2,
        "after-reopen",
    )));
    let extended = reopened.wal().clone();
    drop(reopened);
    let replay = must(ScopeLaneFileWalV1::open(&path));
    assert_eq!(replay.wal(), &extended);
}

#[test]
fn incremental_scope_lanes_replay_many_distinct_committed_frames() {
    let directory = must(tempdir());
    let path = directory.path().join("incremental-scope-lanes.wal");
    {
        let mut writer = must(ScopeLaneFileWalV1::open(&path));
        for index in 0..64 {
            let scope = if index % 2 == 0 { "scope-a" } else { "scope-b" };
            let owner = if index % 2 == 0 { "owner-a" } else { "owner-b" };
            let candidate = envelope(
                scope,
                owner,
                /*generation_value*/ 1,
                &format!("entry-{index}"),
            );
            let receipt = must(writer.append(candidate.clone()));
            assert_eq!(receipt.sequence, index / 2 + 1);
            assert_eq!(must(writer.append(candidate)), receipt);
        }
        assert_eq!(writer.wal().lane_count(), 2);
        assert_eq!(writer.wal().record_count(), 64);
    }
    let reopened = must(ScopeLaneFileWalV1::open(&path));
    assert_eq!(reopened.wal().lane_count(), 2);
    assert_eq!(reopened.wal().record_count(), 64);
}

#[test]
fn poisoned_scope_writer_cannot_acknowledge_even_an_old_duplicate() {
    let directory = must(tempdir());
    let path = directory.path().join("poisoned-scope-lanes.wal");
    let first = envelope("scope-a", "owner-a", /*generation_value*/ 1, "first");
    let mut writer = must(ScopeLaneFileWalV1::open(&path));
    must(writer.append(first.clone()));
    let durable_len = must(std::fs::metadata(&path)).len();

    // Model an incomplete write/fsync: the live handle must be permanently
    // fenced until the locked file is reopened and validated.
    writer.poisoned = true;
    assert_eq!(
        writer.append(envelope(
            "scope-a", "owner-a", /*generation_value*/ 1, "second"
        )),
        Err(ScopeLaneWalError::Poisoned)
    );
    assert_eq!(writer.append(first), Err(ScopeLaneWalError::Poisoned));
    assert_eq!(must(std::fs::metadata(&path)).len(), durable_len);
    drop(writer);

    let mut recovered = must(ScopeLaneFileWalV1::open(&path));
    assert_eq!(recovered.wal().record_count(), 1);
    must(recovered.append(envelope(
        "scope-a", "owner-a", /*generation_value*/ 1, "second",
    )));
    assert_eq!(recovered.wal().record_count(), 2);
}

#[test]
fn file_wal_repairs_incomplete_length_before_new_commits() {
    let directory = must(tempdir());
    let path = directory.path().join("partial-length-scope-lanes.wal");
    {
        let mut writer = must(ScopeLaneFileWalV1::open(&path));
        must(writer.append(envelope(
            "scope-a", "owner-a", /*generation_value*/ 1, "first",
        )));
    }
    let committed_len = must(std::fs::metadata(&path)).len();
    {
        let mut interrupted = must(OpenOptions::new().append(true).open(&path));
        must(interrupted.write_all(&[0, 0, 0]));
        must(interrupted.sync_all());
    }

    // Reopening must truncate an incomplete frame-length prefix on Windows
    // as well as Unix, and it must not acknowledge the uncommitted tail.
    let mut recovered = must(ScopeLaneFileWalV1::open(&path));
    assert_eq!(must(std::fs::metadata(&path)).len(), committed_len);
    assert_eq!(recovered.wal().record_count(), 1);
    must(recovered.append(envelope(
        "scope-a", "owner-a", /*generation_value*/ 1, "second",
    )));
    drop(recovered);
    let reopened = must(ScopeLaneFileWalV1::open(&path));
    assert_eq!(reopened.wal().record_count(), 2);
}

#[cfg(unix)]
#[test]
fn file_wal_rejects_symlink_and_hardlink_before_writing_header() {
    use std::os::unix::fs::symlink;

    let directory = must(tempdir());
    let target = directory.path().join("unrelated-target");
    must(std::fs::write(&target, []));
    let symlink_path = directory.path().join("scope-symlink.wal");
    must(symlink(&target, &symlink_path));

    assert!(ScopeLaneFileWalV1::open(&symlink_path).is_err());
    assert_eq!(must(std::fs::read(&target)), Vec::<u8>::new());

    let hardlink_path = directory.path().join("scope-hardlink.wal");
    must(std::fs::hard_link(&target, &hardlink_path));
    assert!(matches!(
        ScopeLaneFileWalV1::open(&hardlink_path),
        Err(ScopeLaneWalError::NotRegular)
    ));
    assert_eq!(must(std::fs::read(&target)), Vec::<u8>::new());
}

#[cfg(unix)]
#[test]
fn newly_created_scope_wal_is_owner_only_on_unix() {
    use std::os::unix::fs::PermissionsExt;

    let directory = must(tempdir());
    let path = directory.path().join("secure-scope.wal");
    let wal = must(ScopeLaneFileWalV1::open(&path));
    assert_eq!(wal.wal().record_count(), 0);
    assert_eq!(
        must(std::fs::metadata(path)).permissions().mode() & 0o077,
        0
    );
}

#[test]
fn torn_tail_recovery_can_append_again_without_overwriting_predecessor() {
    let directory = must(tempdir());
    let path = directory.path().join("scope-lanes-reappend.wal");
    let first = envelope("scope-a", "owner-a", /*generation_value*/ 1, "first");
    let second = envelope(
        "scope-a",
        "owner-a",
        /*generation_value*/ 1,
        "after-recovery",
    );
    {
        let mut writer = must(ScopeLaneFileWalV1::open(&path));
        assert_eq!(must(writer.append(first.clone())).sequence, 1);
    }
    let committed_len = must(std::fs::metadata(&path)).len();
    // Simulate an interrupted, durable physical frame.
    {
        let mut partial = must(OpenOptions::new().append(true).open(&path));
        must(partial.write_all(&[0, 0, 0, 64, 0xab]));
        must(partial.sync_all());
    }
    {
        let mut recovered = must(ScopeLaneFileWalV1::open(&path));
        assert_eq!(must(std::fs::metadata(&path)).len(), committed_len);
        assert_eq!(recovered.wal().record_count(), 1);
        assert_eq!(must(recovered.append(second.clone())).sequence, 2);
    }
    let replay = must(ScopeLaneFileWalV1::open(&path));
    let entries = replay
        .wal()
        .entries(digest("scope-a"))
        .expect("scope present");
    assert_eq!(entries.len(), 2);
    assert_eq!(entries[0].envelope, first);
    assert_eq!(entries[1].envelope, second);
}

#[cfg(unix)]
#[test]
fn file_wal_refuses_to_write_after_live_path_replacement() {
    let directory = must(tempdir());
    let path = directory.path().join("live-path.wal");
    let orphaned = path.with_extension("orphaned");
    let first = envelope("scope-a", "owner-a", /*generation_value*/ 1, "first");
    let mut writer = must(ScopeLaneFileWalV1::open(&path));
    must(writer.append(first.clone()));
    let committed = writer.wal().clone();
    let original_bytes = must(std::fs::read(&path));

    // The lock still protects the old inode after a same-length replacement.
    must(std::fs::rename(&path, &orphaned));
    must(std::fs::copy(&orphaned, &path));
    assert_eq!(
        writer.append(envelope(
            "scope-a", "owner-a", /*generation_value*/ 1, "next"
        )),
        Err(ScopeLaneWalError::Poisoned)
    );
    assert_eq!(writer.wal(), &committed);
    assert_eq!(must(std::fs::read(&orphaned)), original_bytes);
    assert_eq!(must(std::fs::read(&path)), original_bytes);

    must(std::fs::remove_file(&path));
    must(std::fs::rename(&orphaned, &path));
    assert_eq!(writer.append(first), Err(ScopeLaneWalError::Poisoned));
    assert_eq!(writer.wal(), &committed);
    drop(writer);
    assert_eq!(must(ScopeLaneFileWalV1::open(&path)).wal(), &committed);
}

#[cfg(unix)]
#[test]
fn file_wal_refuses_out_of_band_tail_growth_while_writer_is_live() {
    let directory = must(tempdir());
    let path = directory.path().join("external-growth.wal");
    let first = envelope("scope-a", "owner-a", /*generation_value*/ 1, "first");
    let mut writer = must(ScopeLaneFileWalV1::open(&path));
    must(writer.append(first.clone()));
    let committed = writer.wal().clone();
    let mut other = must(OpenOptions::new().append(true).open(&path));
    must(other.write_all(b"unexpected"));
    must(other.sync_all());
    let damaged_bytes = must(std::fs::read(&path));

    assert_eq!(
        writer.append(envelope(
            "scope-a", "owner-a", /*generation_value*/ 1, "next"
        )),
        Err(ScopeLaneWalError::Poisoned)
    );
    assert_eq!(writer.append(first), Err(ScopeLaneWalError::Poisoned));
    assert_eq!(writer.wal(), &committed);
    assert_eq!(must(std::fs::read(&path)), damaged_bytes);
    drop(other);
    drop(writer);
    assert!(matches!(
        ScopeLaneFileWalV1::open(&path),
        Err(ScopeLaneWalError::FrameTooLarge)
    ));
    assert_eq!(must(std::fs::read(&path)), damaged_bytes);
}

#[cfg(unix)]
#[test]
fn file_wal_refuses_a_duplicate_after_live_truncation() {
    let directory = must(tempdir());
    let path = directory.path().join("live-truncation.wal");
    let first = envelope("scope-a", "owner-a", /*generation_value*/ 1, "first");
    let mut writer = must(ScopeLaneFileWalV1::open(&path));
    must(writer.append(first.clone()));
    let committed = writer.wal().clone();
    let original_len = must(std::fs::metadata(&path)).len();
    let other = must(OpenOptions::new().write(true).open(&path));
    must(other.set_len(original_len - 1));
    must(other.sync_all());
    let damaged_bytes = must(std::fs::read(&path));

    assert_eq!(writer.append(first), Err(ScopeLaneWalError::Poisoned));
    assert_eq!(writer.wal(), &committed);
    assert_eq!(must(std::fs::read(&path)), damaged_bytes);
}

#[cfg(unix)]
#[test]
fn file_wal_refuses_a_live_hardlink_and_latches_poison() {
    let directory = must(tempdir());
    let path = directory.path().join("live-hardlink.wal");
    let alias = directory.path().join("wal-alias");
    let first = envelope("scope-a", "owner-a", /*generation_value*/ 1, "first");
    let mut writer = must(ScopeLaneFileWalV1::open(&path));
    must(writer.append(first.clone()));
    let committed = writer.wal().clone();
    let original_bytes = must(std::fs::read(&path));
    must(std::fs::hard_link(&path, &alias));

    assert_eq!(
        writer.append(first.clone()),
        Err(ScopeLaneWalError::Poisoned)
    );
    must(std::fs::remove_file(&alias));
    assert_eq!(writer.append(first), Err(ScopeLaneWalError::Poisoned));
    assert_eq!(writer.wal(), &committed);
    assert_eq!(must(std::fs::read(&path)), original_bytes);
}

#[cfg(unix)]
#[test]
fn file_wal_refuses_shared_permissions_while_writer_is_live() {
    use std::os::unix::fs::PermissionsExt;

    let directory = must(tempdir());
    let path = directory.path().join("live-permissions.wal");
    let first = envelope("scope-a", "owner-a", /*generation_value*/ 1, "first");
    let mut writer = must(ScopeLaneFileWalV1::open(&path));
    must(writer.append(first.clone()));
    let committed = writer.wal().clone();
    let original_bytes = must(std::fs::read(&path));
    must(std::fs::set_permissions(
        &path,
        std::fs::Permissions::from_mode(/*mode*/ 0o640),
    ));

    assert_eq!(
        writer.append(first.clone()),
        Err(ScopeLaneWalError::Poisoned)
    );
    must(std::fs::set_permissions(
        &path,
        std::fs::Permissions::from_mode(/*mode*/ 0o600),
    ));
    assert_eq!(writer.append(first), Err(ScopeLaneWalError::Poisoned));
    assert_eq!(writer.wal(), &committed);
    assert_eq!(must(std::fs::read(&path)), original_bytes);
}

#[test]
fn file_wal_rejects_a_corrupt_complete_frame_without_truncating() {
    let directory = must(tempdir());
    let path = directory.path().join("corrupt-complete-frame.wal");
    let mut writer = must(ScopeLaneFileWalV1::open(&path));
    must(writer.append(envelope(
        "scope-a", "owner-a", /*generation_value*/ 1, "first",
    )));
    drop(writer);
    let mut corrupted = must(std::fs::read(&path));
    *corrupted.last_mut().expect("complete frame checksum") ^= 1;
    must(std::fs::write(&path, &corrupted));

    assert!(matches!(
        ScopeLaneFileWalV1::open(&path),
        Err(ScopeLaneWalError::CorruptFrame)
    ));
    assert_eq!(must(std::fs::read(&path)), corrupted);
}

#[test]
fn file_wal_rejects_the_legacy_header_without_rewriting_it() {
    let directory = must(tempdir());
    let path = directory.path().join("legacy-header.wal");
    drop(must(ScopeLaneFileWalV1::open(&path)));
    let legacy = b"HEPTA-CONTROL-SCOPE-WAL-V1\0";
    must(std::fs::write(&path, legacy));

    assert!(matches!(
        ScopeLaneFileWalV1::open(&path),
        Err(ScopeLaneWalError::CorruptHeader)
    ));
    assert_eq!(must(std::fs::read(&path)), legacy.to_vec());
}

#[test]
fn file_wal_failed_validation_preserves_the_durable_projection() {
    let directory = must(tempdir());
    let path = directory.path().join("failed-validation.wal");
    let first = envelope("scope-a", "owner-a", /*generation_value*/ 2, "first");
    let mut writer = must(ScopeLaneFileWalV1::open(&path));
    let receipt = must(writer.append(first.clone()));
    let committed = writer.wal().clone();
    let committed_len = must(std::fs::metadata(&path)).len();

    assert_eq!(
        writer.append(envelope(
            "scope-a",
            "owner-b",
            /*generation_value*/ 3,
            "wrong-owner"
        )),
        Err(ScopeLaneWalError::OwnerConflict)
    );
    assert_eq!(
        writer.append(envelope(
            "scope-a",
            "owner-a",
            /*generation_value*/ 1,
            "old-generation"
        )),
        Err(ScopeLaneWalError::GenerationRegression)
    );
    assert_eq!(writer.wal(), &committed);
    assert_eq!(must(std::fs::metadata(&path)).len(), committed_len);
    assert_eq!(must(writer.append(first)), receipt);
    must(writer.append(envelope(
        "scope-a", "owner-a", /*generation_value*/ 3, "valid",
    )));
    let extended = writer.wal().clone();
    drop(writer);
    assert_eq!(must(ScopeLaneFileWalV1::open(&path)).wal(), &extended);
}

#[cfg(windows)]
#[test]
fn file_wal_windows_sharing_blocks_live_rename_and_same_length_replacement() {
    let directory = must(tempdir());
    let path = directory.path().join("windows-live-path.wal");
    let renamed = directory.path().join("windows-renamed.wal");
    let replacement = directory.path().join("windows-replacement.wal");
    let first = envelope("scope-a", "owner-a", /*generation_value*/ 1, "first");
    let receipt = {
        let mut writer = must(ScopeLaneFileWalV1::open(&path));
        must(writer.append(first.clone()))
    };
    // Prepare a distinct, same-length file before taking the exclusive lock.
    let original_bytes = must(std::fs::read(&path));
    must(std::fs::write(&replacement, &original_bytes));
    let mut writer = must(ScopeLaneFileWalV1::open(&path));
    let committed = writer.wal().clone();

    assert!(std::fs::rename(&path, &renamed).is_err());
    assert!(!renamed.exists());
    assert!(std::fs::rename(&replacement, &path).is_err());
    assert!(replacement.exists());
    assert_eq!(
        must(std::fs::metadata(&path)).len(),
        original_bytes.len() as u64
    );
    assert_eq!(writer.wal(), &committed);
    assert_eq!(must(writer.append(first)), receipt);
    assert!(matches!(
        ScopeLaneFileWalV1::open(&path),
        Err(ScopeLaneWalError::Busy)
    ));

    drop(writer);
    assert_eq!(must(std::fs::read(&path)), original_bytes);
    assert_eq!(must(std::fs::read(&replacement)), original_bytes);
    // The same operations must succeed once the guarding handle is closed.
    must(std::fs::rename(&replacement, &path));
    assert!(!replacement.exists());
    must(std::fs::rename(&path, &renamed));
    must(std::fs::rename(&renamed, &path));
    assert_eq!(must(ScopeLaneFileWalV1::open(&path)).wal(), &committed);
}

#[cfg(any(target_os = "linux", target_os = "android", target_vendor = "apple"))]
#[test]
fn directory_sync_failure_keeps_initialization_retryable() {
    use std::os::unix::fs::PermissionsExt;

    let root = must(tempdir());
    let directory = root.path().join("owner");
    must(std::fs::create_dir(&directory));
    let path = directory.join("scope.wal");
    must(std::fs::set_permissions(
        &directory,
        std::fs::Permissions::from_mode(/*mode*/ 0o300),
    ));
    let parent_can_be_read = std::fs::File::open(&directory).is_ok();
    let first_open = ScopeLaneFileWalV1::open(&path);
    must(std::fs::set_permissions(
        &directory,
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    ));
    // Privileged callers can bypass directory read permissions entirely.
    if parent_can_be_read {
        return;
    }

    pretty_assertions::assert_eq!(
        first_open.map(drop),
        Err(ScopeLaneWalError::Io(std::io::ErrorKind::PermissionDenied))
    );
    pretty_assertions::assert_eq!(must(std::fs::metadata(&path)).len(), 0);
    let reopened = must(ScopeLaneFileWalV1::open(&path));
    pretty_assertions::assert_eq!(reopened.wal().record_count(), 0);
}
