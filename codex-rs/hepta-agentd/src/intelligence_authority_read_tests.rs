use super::super::authority_read::AuthorityFileRead;
use super::*;
use std::io::Write;

// The original inclusive authority-file contract is 64 KiB.
const MAX_INTELLIGENCE_AUTHORITY_FILE_BYTES: usize = 64 * 1024;

#[test]
fn authority_read_rejects_replacement_and_accepts_next_complete_generation() {
    let fixture = fixture();
    let temp = tempfile::tempdir().expect("temporary authority root");
    let path = temp.path().join("authority.json");
    let floor = crate::intelligence_authority_test_support::fixture_floor(temp.path())
        .expect("independent host authority floor");
    let replacement = temp.path().join("replacement.json");
    let initial_frontier = fixture.request.snapshot.revocation_frontier_digest();
    write_authority_file(&path, &fixture.owners, initial_frontier);
    let opened = AuthorityFileRead::open(&path).expect("open original authority descriptor");

    let next_frontier = digest("next complete authority generation");
    write_authority_file(&replacement, &fixture.owners, next_frontier);
    std::fs::rename(&replacement, &path).expect("atomic authority publication");
    assert!(opened.read().is_err());

    let current =
        FileBackedFreshnessOracleV1::new(path, authority_verifier(), std::sync::Arc::clone(&floor))
            .current(&fixture.owners[0].owner_id)
            .expect("next read authenticates the complete replacement");
    assert_eq!(current.revocation_frontier_digest, next_frontier);
    assert_ne!(current.revocation_frontier_digest, initial_frontier);
}

#[test]
fn authority_read_rejects_growth_after_descriptor_admission() {
    let fixture = fixture();
    let temp = tempfile::tempdir().expect("temporary authority root");
    let path = temp.path().join("authority.json");
    let floor = crate::intelligence_authority_test_support::fixture_floor(temp.path())
        .expect("independent host authority floor");
    write_authority_file(
        &path,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let original = std::fs::read(&path).expect("original signed authority");
    let opened = AuthorityFileRead::open(&path).expect("admit the original short file");
    let mut writer = std::fs::OpenOptions::new()
        .append(true)
        .open(&path)
        .expect("same-file authority writer");
    writer
        .write_all(&vec![
            b' ';
            MAX_INTELLIGENCE_AUTHORITY_FILE_BYTES as usize + 1
        ])
        .expect("grow the file after the size check");
    drop(writer);
    assert!(opened.read().is_err());

    std::fs::write(&path, original).expect("restore complete signed authority bytes");
    assert!(
        FileBackedFreshnessOracleV1::new(path, authority_verifier(), std::sync::Arc::clone(&floor))
            .current(&fixture.owners[0].owner_id)
            .is_ok()
    );
}

#[test]
fn authority_reader_accepts_exact_limit_and_rejects_oversize() {
    let fixture = fixture();
    let temp = tempfile::tempdir().expect("temporary authority root");
    let path = temp.path().join("authority.json");
    let floor = crate::intelligence_authority_test_support::fixture_floor(temp.path())
        .expect("independent host authority floor");
    let frontier = fixture.request.snapshot.revocation_frontier_digest();
    write_authority_file(&path, &fixture.owners, frontier);
    let mut bytes = std::fs::read(&path).expect("signed authority JSON");
    assert!(bytes.len() < MAX_INTELLIGENCE_AUTHORITY_FILE_BYTES as usize);
    bytes.resize(MAX_INTELLIGENCE_AUTHORITY_FILE_BYTES as usize, b' ');
    std::fs::write(&path, &bytes).expect("exact-limit valid JSON with trailing whitespace");
    let current = FileBackedFreshnessOracleV1::new(
        path.clone(),
        authority_verifier(),
        std::sync::Arc::clone(&floor),
    )
    .current(&fixture.owners[0].owner_id)
    .expect("the original inclusive size limit remains supported");
    assert_eq!(current.revocation_frontier_digest, frontier);

    bytes.push(b' ');
    std::fs::write(&path, bytes).expect("one byte beyond the original bound");
    assert!(matches!(
        FileBackedFreshnessOracleV1::new(path, authority_verifier(), std::sync::Arc::clone(&floor))
            .current(&fixture.owners[0].owner_id),
        Err(CanonicalIntelligenceError::FreshnessUnavailable(_))
    ));
}
