use std::fmt::Debug;

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use super::LegacyPlannerState;
use super::LegacyPlannerStateError;
use super::LegacyPlannerStateSchema;
use super::MAX_REVOKED_DIGESTS;
use super::MAX_STORE_BYTES;
use super::STORE_V1_MAGIC;
use super::STORE_V2_MAGIC;
use super::decode_legacy_state;
use super::digest_store_v1;
use super::digest_store_v2;
use crate::PlannerJournalError;
use crate::PlannerJournalV1;

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

#[derive(Clone, Copy)]
enum ReferenceState {
    Selected,
    Revoked,
    TwoRevoked,
}

fn reference_journal(state: ReferenceState) -> PlannerJournalV1 {
    let decision = digest("decision");
    let mut records = vec![
        (1_u8, decision, decision),
        (2, digest("selection-identity"), decision),
    ];
    match state {
        ReferenceState::Selected => {}
        ReferenceState::Revoked | ReferenceState::TwoRevoked => {
            records.push((3, digest("revocation-identity"), decision));
        }
    }
    if matches!(state, ReferenceState::TwoRevoked) {
        let second = digest("second-decision");
        records.push((1, second, second));
        records.push((3, digest("second-revocation"), second));
    }
    must(PlannerJournalV1::reopen(&reference_journal_bytes(&records)))
}

fn reference_journal_bytes(records: &[(u8, Digest32, Digest32)]) -> Vec<u8> {
    let mut bytes = b"HCPJNL01".to_vec();
    bytes.extend_from_slice(&must(u32::try_from(records.len())).to_be_bytes());
    let mut predecessor = Digest32::ZERO;
    for (index, &(kind, identity, payload)) in records.iter().enumerate() {
        let sequence = must(u64::try_from(index + 1));
        let mut record = sequence.to_be_bytes().to_vec();
        record.push(kind);
        record.extend_from_slice(identity.as_array());
        record.extend_from_slice(payload.as_array());
        record.extend_from_slice(predecessor.as_array());
        let mut digest_input = b"hepta.control.planner-journal-entry.v1".to_vec();
        digest_input.extend_from_slice(&record);
        predecessor = Digest32::of_bytes(&digest_input);
        bytes.extend_from_slice(&record);
        bytes.extend_from_slice(predecessor.as_array());
    }
    bytes
}

fn v2_envelope(journal_bytes: &[u8], revoked: &[Digest32]) -> Vec<u8> {
    let mut bytes = STORE_V2_MAGIC.to_vec();
    bytes.extend_from_slice(&must(u32::try_from(journal_bytes.len())).to_be_bytes());
    bytes.extend_from_slice(&must(u32::try_from(revoked.len())).to_be_bytes());
    bytes.extend_from_slice(journal_bytes);
    for entry in revoked {
        bytes.extend_from_slice(entry.as_array());
    }
    bytes.extend_from_slice(digest_store_v2(journal_bytes, revoked).as_array());
    bytes
}

fn envelope(schema: LegacyPlannerStateSchema, journal: &PlannerJournalV1) -> Vec<u8> {
    let journal_bytes = journal.export_bytes();
    match schema {
        LegacyPlannerStateSchema::V1 => {
            let mut bytes = STORE_V1_MAGIC.to_vec();
            bytes.extend_from_slice(&must(u32::try_from(journal_bytes.len())).to_be_bytes());
            bytes.extend_from_slice(&journal_bytes);
            bytes.extend_from_slice(digest_store_v1(&journal_bytes).as_array());
            bytes
        }
        LegacyPlannerStateSchema::V2 => {
            let revoked: Vec<_> = journal.revoked_digests().into_iter().collect();
            v2_envelope(&journal_bytes, &revoked)
        }
    }
}

#[test]
fn both_legacy_layouts_preserve_complete_journal_and_original_bytes() {
    let journal = reference_journal(ReferenceState::Selected);
    for schema in [LegacyPlannerStateSchema::V1, LegacyPlannerStateSchema::V2] {
        let bytes = envelope(schema, &journal);
        assert_eq!(
            must(decode_legacy_state(bytes.clone(), &[])),
            LegacyPlannerState {
                schema,
                journal: journal.clone(),
                original_bytes: bytes,
            }
        );
    }
}

#[test]
fn both_layouts_enforce_current_revocation_floor() {
    let selected = reference_journal(ReferenceState::Selected);
    let revoked = reference_journal(ReferenceState::Revoked);
    for schema in [LegacyPlannerStateSchema::V1, LegacyPlannerStateSchema::V2] {
        assert_eq!(
            decode_legacy_state(envelope(schema, &selected), &[digest("decision")]),
            Err(LegacyPlannerStateError::RevocationRegression)
        );
        let decoded = must(decode_legacy_state(
            envelope(schema, &revoked),
            &[digest("decision")],
        ));
        assert_eq!(decoded.journal, revoked);
        assert_eq!(decoded.journal.selected_plan_digest(), None);
    }
}

#[test]
fn duplicate_or_oversized_recovery_floors_are_rejected() {
    let bytes = envelope(
        LegacyPlannerStateSchema::V2,
        &reference_journal(ReferenceState::Revoked),
    );
    for floor in [
        vec![digest("decision"); 2],
        vec![digest("decision"); MAX_REVOKED_DIGESTS + 1],
    ] {
        assert_eq!(
            decode_legacy_state(bytes.clone(), &floor),
            Err(LegacyPlannerStateError::RevocationRegression)
        );
    }
}

#[test]
fn malformed_headers_lengths_truncations_and_checksums_are_rejected() {
    let original = envelope(
        LegacyPlannerStateSchema::V2,
        &reference_journal(ReferenceState::Selected),
    );
    for end in 0..original.len() {
        assert!(decode_legacy_state(original[..end].to_vec(), &[]).is_err());
    }
    let mut trailing = original.clone();
    trailing.push(/*value*/ 0);
    assert_eq!(
        decode_legacy_state(trailing, &[]),
        Err(LegacyPlannerStateError::CorruptState)
    );
    let mut unknown = original.clone();
    unknown[..8].copy_from_slice(b"HCPSTR99");
    assert_eq!(
        decode_legacy_state(unknown, &[]),
        Err(LegacyPlannerStateError::UnsupportedSchema)
    );
    let mut checksum = original;
    let last = checksum.len() - 1;
    checksum[last] ^= 1;
    assert_eq!(
        decode_legacy_state(checksum, &[]),
        Err(LegacyPlannerStateError::CorruptState)
    );
}

#[test]
fn declared_lengths_and_byte_limits_are_checked_before_allocation() {
    assert_eq!(
        decode_legacy_state(vec![0; MAX_STORE_BYTES + 1], &[]),
        Err(LegacyPlannerStateError::LimitExceeded)
    );
    let original = envelope(LegacyPlannerStateSchema::V2, &PlannerJournalV1::new());
    let mut records = original.clone();
    records[12..16].copy_from_slice(&must(u32::try_from(MAX_REVOKED_DIGESTS + 1)).to_be_bytes());
    assert_eq!(
        decode_legacy_state(records, &[]),
        Err(LegacyPlannerStateError::LimitExceeded)
    );
    let mut journal_length = original;
    journal_length[8..12].copy_from_slice(&u32::MAX.to_be_bytes());
    assert_eq!(
        decode_legacy_state(journal_length, &[]),
        Err(LegacyPlannerStateError::CorruptState)
    );
}

#[test]
fn v2_revocations_must_match_the_canonical_journal_list_exactly() {
    let journal = reference_journal(ReferenceState::TwoRevoked);
    let ordered: Vec<_> = journal.revoked_digests().into_iter().collect();
    assert_eq!(
        must(decode_legacy_state(
            v2_envelope(&journal.export_bytes(), &ordered),
            &ordered
        ))
        .journal,
        journal
    );
    let mut reversed = ordered.clone();
    reversed.reverse();
    for list in [
        Vec::new(),
        vec![ordered[0]; 2],
        vec![digest("other")],
        reversed,
    ] {
        assert_eq!(
            decode_legacy_state(v2_envelope(&journal.export_bytes(), &list), &[]),
            Err(LegacyPlannerStateError::CorruptState)
        );
    }
}

#[test]
fn outer_checksum_cannot_substitute_for_journal_validation() {
    let mut journal = PlannerJournalV1::new().export_bytes();
    journal[0] ^= 1;
    assert_eq!(
        decode_legacy_state(v2_envelope(&journal, &[]), &[]),
        Err(LegacyPlannerStateError::Journal(
            PlannerJournalError::CorruptHeader
        ))
    );
    let mut shared_magic = STORE_V1_MAGIC.to_vec();
    shared_magic.extend_from_slice(&[0; 128]);
    assert!(decode_legacy_state(shared_magic, &[]).is_err());
    for schema in [LegacyPlannerStateSchema::V1, LegacyPlannerStateSchema::V2] {
        let empty = PlannerJournalV1::new();
        assert_eq!(
            must(decode_legacy_state(envelope(schema, &empty), &[])).journal,
            empty
        );
    }
}

#[cfg(unix)]
fn write_private(path: &std::path::Path, bytes: &[u8]) {
    use std::io::Write;
    use std::os::unix::fs::OpenOptionsExt;

    let mut file = must(
        std::fs::OpenOptions::new()
            .create_new(true)
            .write(true)
            .mode(0o600)
            .open(path),
    );
    must(file.write_all(bytes));
    must(file.sync_all());
}

#[cfg(unix)]
fn private_fixture(
    schema: LegacyPlannerStateSchema,
    journal: &PlannerJournalV1,
) -> (tempfile::TempDir, std::fs::File, Vec<u8>) {
    use std::os::unix::fs::DirBuilderExt;

    let temporary = must(tempfile::tempdir());
    let root = temporary.path().join("legacy");
    must(std::fs::DirBuilder::new().mode(0o700).create(&root));
    let bytes = envelope(schema, journal);
    write_private(&root.join(super::STATE_FILE), &bytes);
    write_private(&root.join(super::LOCK_FILE), b"existing-legacy-lock");
    let directory = must(super::open_legacy_directory(&root));
    (temporary, directory, bytes)
}

#[cfg(unix)]
#[test]
fn read_preserves_v1_bytes_and_ignores_uncommitted_next_file() {
    let journal = reference_journal(ReferenceState::Selected);
    let (temporary, directory, bytes) = private_fixture(LegacyPlannerStateSchema::V1, &journal);
    let root = temporary.path().join("legacy");
    write_private(&root.join("planner.next"), b"torn-uncommitted-successor");
    assert_eq!(
        must(super::read_legacy_state(&directory, &[])),
        LegacyPlannerState {
            schema: LegacyPlannerStateSchema::V1,
            journal,
            original_bytes: bytes.clone(),
        }
    );
    assert_eq!(must(std::fs::read(root.join(super::STATE_FILE))), bytes);
    assert_eq!(
        must(std::fs::read(root.join(super::LOCK_FILE))),
        b"existing-legacy-lock"
    );
    assert_eq!(
        must(std::fs::read(root.join("planner.next"))),
        b"torn-uncommitted-successor"
    );
    let mut corrupt = bytes;
    let last = corrupt.len() - 1;
    corrupt[last] ^= 1;
    must(std::fs::remove_file(root.join(super::STATE_FILE)));
    write_private(&root.join(super::STATE_FILE), &corrupt);
    assert_eq!(
        super::read_legacy_state(&directory, &[]),
        Err(LegacyPlannerStateError::CorruptState)
    );
    assert_eq!(must(std::fs::read(root.join(super::STATE_FILE))), corrupt);
}

#[cfg(unix)]
#[test]
fn retained_directory_handle_does_not_follow_a_replaced_path() {
    use std::os::unix::fs::DirBuilderExt;

    let journal = reference_journal(ReferenceState::Selected);
    let (temporary, directory, bytes) = private_fixture(LegacyPlannerStateSchema::V2, &journal);
    let root = temporary.path().join("legacy");
    must(std::fs::rename(&root, temporary.path().join("original")));
    must(std::fs::DirBuilder::new().mode(0o700).create(&root));
    let replacement = envelope(LegacyPlannerStateSchema::V2, &PlannerJournalV1::new());
    write_private(&root.join(super::STATE_FILE), &replacement);
    assert_eq!(
        must(super::read_legacy_state(&directory, &[])).original_bytes,
        bytes
    );
    assert_eq!(
        must(std::fs::read(root.join(super::STATE_FILE))),
        replacement
    );
}

#[cfg(unix)]
#[test]
fn unsafe_permissions_links_and_directory_aliases_are_rejected() {
    use std::os::unix::fs::PermissionsExt;

    let (temporary, directory, bytes) =
        private_fixture(LegacyPlannerStateSchema::V2, &PlannerJournalV1::new());
    let root = temporary.path().join("legacy");
    let state = root.join(super::STATE_FILE);
    must(std::fs::set_permissions(
        &state,
        std::fs::Permissions::from_mode(/*mode*/ 0o644),
    ));
    assert_eq!(
        super::read_legacy_state(&directory, &[]),
        Err(LegacyPlannerStateError::UnsafeStateDirectory)
    );
    must(std::fs::set_permissions(
        &state,
        std::fs::Permissions::from_mode(/*mode*/ 0o600),
    ));
    let alias = root.join("state-alias");
    must(std::fs::hard_link(&state, &alias));
    assert_eq!(
        super::read_legacy_state(&directory, &[]),
        Err(LegacyPlannerStateError::UnsafeStateDirectory)
    );
    must(std::fs::remove_file(&alias));
    must(std::fs::remove_file(&state));
    write_private(&alias, &bytes);
    must(std::os::unix::fs::symlink(&alias, &state));
    assert_eq!(
        super::read_legacy_state(&directory, &[]),
        Err(LegacyPlannerStateError::UnsafeStateDirectory)
    );
    let root_alias = temporary.path().join("root-alias");
    must(std::os::unix::fs::symlink(&root, &root_alias));
    assert!(matches!(
        super::open_legacy_directory(&root_alias),
        Err(LegacyPlannerStateError::UnsafeStateDirectory)
    ));
    must(std::fs::set_permissions(
        &root,
        std::fs::Permissions::from_mode(/*mode*/ 0o755),
    ));
    assert_eq!(
        super::read_legacy_state(&directory, &[]),
        Err(LegacyPlannerStateError::UnsafeStateDirectory)
    );
}

#[cfg(unix)]
#[test]
fn missing_non_regular_and_oversized_states_are_rejected_without_writes() {
    let (temporary, directory, _) =
        private_fixture(LegacyPlannerStateSchema::V2, &PlannerJournalV1::new());
    let state = temporary.path().join("legacy").join(super::STATE_FILE);
    must(std::fs::remove_file(&state));
    assert_eq!(
        super::read_legacy_state(&directory, &[]),
        Err(LegacyPlannerStateError::MissingState)
    );
    must(std::fs::create_dir(&state));
    assert_eq!(
        super::read_legacy_state(&directory, &[]),
        Err(LegacyPlannerStateError::UnsafeStateDirectory)
    );
    must(std::fs::remove_dir(&state));
    write_private(&state, &[]);
    let file = must(std::fs::OpenOptions::new().write(true).open(&state));
    must(file.set_len(must(u64::try_from(MAX_STORE_BYTES + 1))));
    assert_eq!(
        super::read_legacy_state(&directory, &[]),
        Err(LegacyPlannerStateError::LimitExceeded)
    );
    assert_eq!(
        must(file.metadata()).len(),
        must(u64::try_from(MAX_STORE_BYTES + 1))
    );
}

#[cfg(unix)]
#[test]
fn observed_growth_short_reads_and_entry_replacement_fail_the_read_guards() {
    use std::io::Write;

    let (temporary, directory, bytes) =
        private_fixture(LegacyPlannerStateSchema::V2, &PlannerJournalV1::new());
    let state = temporary.path().join("legacy").join(super::STATE_FILE);
    let file = must(std::fs::File::open(&state));
    let before = must(file.metadata());
    assert_eq!(
        super::validate_read_snapshot(&before, &before, bytes.len() - 1),
        Err(LegacyPlannerStateError::ChangedDuringRead)
    );
    let mut writer = must(std::fs::OpenOptions::new().append(true).open(&state));
    must(writer.write_all(b"x"));
    let after = must(file.metadata());
    assert_eq!(
        super::validate_read_snapshot(&before, &after, bytes.len()),
        Err(LegacyPlannerStateError::ChangedDuringRead)
    );
    must(std::fs::rename(&state, state.with_extension("old")));
    write_private(&state, &bytes);
    assert_eq!(
        super::same_directory_entry(&directory, &file, super::STATE_FILE),
        Err(LegacyPlannerStateError::ChangedDuringRead)
    );
    assert_eq!(
        must(super::read_legacy_state(&directory, &[])).original_bytes,
        bytes
    );
}

#[test]
fn legacy_envelope_does_not_relax_the_current_decision_identity_contract() {
    let bytes =
        reference_journal_bytes(&[(1, digest("legacy-distinct-identity"), digest("decision"))]);
    assert_eq!(
        decode_legacy_state(v2_envelope(&bytes, &[]), &[]),
        Err(LegacyPlannerStateError::Journal(
            PlannerJournalError::InvalidDecisionRecord
        ))
    );
}

#[cfg(unix)]
#[test]
fn existing_lock_excludes_old_writers_until_the_importer_releases_it() {
    use std::os::unix::fs::MetadataExt;

    let (temporary, directory, bytes) =
        private_fixture(LegacyPlannerStateSchema::V2, &PlannerJournalV1::new());
    let lock_path = temporary.path().join("legacy").join(super::LOCK_FILE);
    let before = must(std::fs::metadata(&lock_path));
    let lock = must(super::lock_legacy_state(&directory));
    assert!(matches!(
        super::lock_legacy_state(&directory),
        Err(LegacyPlannerStateError::StateLocked)
    ));
    let old_writer = must(
        std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .open(&lock_path),
    );
    assert!(matches!(
        old_writer.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    assert_eq!(
        must(super::read_legacy_state(&directory, &[])).original_bytes,
        bytes
    );
    assert_eq!(must(std::fs::read(&lock_path)), b"existing-legacy-lock");
    let after = must(lock.metadata());
    assert_eq!(
        (after.dev(), after.ino(), after.len()),
        (before.dev(), before.ino(), before.len())
    );
    drop(lock);
    must(old_writer.try_lock());
    assert!(matches!(
        super::lock_legacy_state(&directory),
        Err(LegacyPlannerStateError::StateLocked)
    ));
    drop(old_writer);
    let _reopened_lock = must(super::lock_legacy_state(&directory));
    assert_eq!(must(std::fs::read(&lock_path)), b"existing-legacy-lock");
}

#[cfg(unix)]
#[test]
fn missing_or_unsafe_locks_are_rejected_without_creating_or_replacing_them() {
    use std::os::unix::fs::PermissionsExt;

    let (temporary, directory, _) =
        private_fixture(LegacyPlannerStateSchema::V2, &PlannerJournalV1::new());
    let root = temporary.path().join("legacy");
    let lock_path = root.join(super::LOCK_FILE);
    must(std::fs::remove_file(&lock_path));
    assert!(matches!(
        super::lock_legacy_state(&directory),
        Err(LegacyPlannerStateError::MissingLock)
    ));
    assert!(!lock_path.exists());
    write_private(&lock_path, b"existing-legacy-lock");
    must(std::fs::set_permissions(
        &lock_path,
        std::fs::Permissions::from_mode(/*mode*/ 0o644),
    ));
    assert!(matches!(
        super::lock_legacy_state(&directory),
        Err(LegacyPlannerStateError::UnsafeStateDirectory)
    ));
    must(std::fs::set_permissions(
        &lock_path,
        std::fs::Permissions::from_mode(/*mode*/ 0o600),
    ));
    let alias = root.join("lock-alias");
    must(std::fs::hard_link(&lock_path, &alias));
    assert!(matches!(
        super::lock_legacy_state(&directory),
        Err(LegacyPlannerStateError::UnsafeStateDirectory)
    ));
    must(std::fs::remove_file(&alias));
    must(std::fs::remove_file(&lock_path));
    write_private(&alias, b"aliased-lock");
    must(std::os::unix::fs::symlink(&alias, &lock_path));
    assert!(matches!(
        super::lock_legacy_state(&directory),
        Err(LegacyPlannerStateError::UnsafeStateDirectory)
    ));
    assert_eq!(must(std::fs::read(&alias)), b"aliased-lock");
    must(std::fs::remove_file(&lock_path));
    must(std::fs::create_dir(&lock_path));
    assert!(matches!(
        super::lock_legacy_state(&directory),
        Err(LegacyPlannerStateError::UnsafeStateDirectory)
    ));
    assert!(lock_path.is_dir());
}
