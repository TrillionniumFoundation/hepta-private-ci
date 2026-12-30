use std::fs;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::ArtifactOwnerReconciliationError;
use super::BACKUP_MANIFEST_MAGIC;
use super::MAX_BACKUP_FILE_BYTES;
use super::codec::BackupManifestV1;
use super::codec::BackupRecordV1;
use super::codec::decode_manifest;
use super::codec::encode_manifest;
use super::io::read_bounded_file;
use super::io::validate_relative;
use crate::durable_write_new_v1;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;

type TestResult = Result<(), Box<dyn std::error::Error>>;

#[test]
fn backup_manifest_retains_canonical_v1_roundtrip() -> TestResult {
    let manifest = BackupManifestV1 {
        backup_id: StableId::new("backup".to_owned()).fixture("backup id"),
        total_bytes: 3,
        records: vec![BackupRecordV1 {
            relative: PathBuf::from("payloads/value"),
            bytes: 3,
            digest: Digest32::of_bytes(b"abc"),
        }],
    };
    let encoded = encode_manifest(&manifest)?;
    assert_eq!(decode_manifest(&encoded)?, manifest);
    assert!(encoded.starts_with(b"HEPTA-LEARNING-ARTIFACTD-BACKUP-V1\n"));
    Ok(())
}

#[test]
fn backup_manifest_rejects_duplicate_and_reserved_paths() -> TestResult {
    let record = BackupRecordV1 {
        relative: PathBuf::from("payloads/value"),
        bytes: 3,
        digest: Digest32::of_bytes(b"abc"),
    };
    let mut manifest = BackupManifestV1 {
        backup_id: StableId::new("backup".to_owned()).fixture("backup id"),
        total_bytes: 6,
        records: vec![record.clone(), record],
    };
    assert!(encode_manifest(&manifest).is_err());
    manifest.records.truncate(/*len*/ 1);
    manifest.total_bytes = 3;
    for path in [
        "writer/owner.lock",
        "host/status/old",
        "host/backups/old",
        "BACKUP.manifest",
        "BACKUP.complete",
    ] {
        manifest.records[0].relative = PathBuf::from(path);
        assert!(encode_manifest(&manifest).is_err(), "{path}");
    }
    Ok(())
}

#[test]
fn backup_manifest_checks_lengths_before_summing() {
    let digest = Digest32::of_bytes(b"abc");
    let input = format!(
        "{BACKUP_MANIFEST_MAGIC}\nbackup\n2\n0\npayloads/a|{}|{digest}\npayloads/b|1|{digest}\n",
        u64::MAX
    );
    assert!(matches!(
        decode_manifest(input.as_bytes()),
        Err(ArtifactOwnerReconciliationError::Capacity)
    ));
}

#[test]
fn backup_paths_reject_escape_and_ambiguous_components() {
    for path in [
        "..",
        ".",
        "../outside",
        "/outside",
        "a/../outside",
        "a/./value",
        "a//value",
        "a\\value",
        "a|value",
        "a\nvalue",
    ] {
        assert!(validate_relative(Path::new(path)).is_err(), "{path}");
    }
}

#[test]
fn backup_descriptor_reads_reject_links() -> TestResult {
    let directory = artifact_test_dir();
    let root = fs::canonicalize(directory.path())?;
    let file = root.join("evidence");
    durable_write_new_v1(&file, b"abc")?;
    assert_eq!(read_bounded_file(&file, MAX_BACKUP_FILE_BYTES)?, b"abc");
    let hard = root.join("hard");
    fs::hard_link(&file, &hard)?;
    assert!(read_bounded_file(&file, MAX_BACKUP_FILE_BYTES).is_err());
    fs::remove_file(hard)?;
    let symbolic = root.join("symbolic");
    std::os::unix::fs::symlink(&file, &symbolic)?;
    assert!(read_bounded_file(&symbolic, MAX_BACKUP_FILE_BYTES).is_err());
    Ok(())
}
