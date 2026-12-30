//! Canonical bounded backup evidence. The receipt never grants owner authority.

use std::collections::BTreeSet;
use std::path::Path;
use std::path::PathBuf;
use std::str::FromStr;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::ArtifactOwnerReconciliationError;
use super::BACKUP_COMPLETE_MAGIC;
use super::BACKUP_MANIFEST_MAGIC;
use super::MAX_BACKUP_FILE_BYTES;
use super::MAX_BACKUP_FILES;
use super::MAX_BACKUP_TOTAL_BYTES;
use super::io::excluded;
use super::io::validate_relative;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct BackupRecordV1 {
    pub relative: PathBuf,
    pub bytes: u64,
    pub digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct BackupManifestV1 {
    pub backup_id: StableId,
    pub total_bytes: u64,
    pub records: Vec<BackupRecordV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct BackupCompleteV1 {
    pub backup_id: StableId,
    pub manifest_digest: Digest32,
    pub file_count: usize,
    pub total_bytes: u64,
}

pub(super) fn validate_backup_id(value: &StableId) -> Result<(), ArtifactOwnerReconciliationError> {
    let path = Path::new(value.as_str());
    validate_relative(path)?;
    if path.components().count() != 1 {
        return Err(ArtifactOwnerReconciliationError::PathBoundary);
    }
    Ok(())
}

pub(super) fn encode_manifest(
    manifest: &BackupManifestV1,
) -> Result<Vec<u8>, ArtifactOwnerReconciliationError> {
    validate_backup_id(&manifest.backup_id)?;
    if manifest.records.len() > MAX_BACKUP_FILES || manifest.total_bytes > MAX_BACKUP_TOTAL_BYTES {
        return Err(ArtifactOwnerReconciliationError::Capacity);
    }
    let mut total = 0u64;
    let mut previous: Option<&Path> = None;
    let mut seen = BTreeSet::new();
    let mut output = format!(
        "{BACKUP_MANIFEST_MAGIC}\n{}\n{}\n{}\n",
        manifest.backup_id,
        manifest.records.len(),
        manifest.total_bytes,
    );
    for record in &manifest.records {
        validate_relative(&record.relative)?;
        if excluded(&record.relative)
            || record.relative == Path::new("BACKUP.manifest")
            || record.relative == Path::new("BACKUP.complete")
            || !seen.insert(&record.relative)
            || previous.is_some_and(|path| path >= record.relative.as_path())
        {
            return Err(ArtifactOwnerReconciliationError::CorruptBackup);
        }
        previous = Some(&record.relative);
        if record.bytes > MAX_BACKUP_FILE_BYTES {
            return Err(ArtifactOwnerReconciliationError::Capacity);
        }
        total = total
            .checked_add(record.bytes)
            .ok_or(ArtifactOwnerReconciliationError::Capacity)?;
        if total > MAX_BACKUP_TOTAL_BYTES {
            return Err(ArtifactOwnerReconciliationError::Capacity);
        }
        let relative = record
            .relative
            .to_str()
            .ok_or(ArtifactOwnerReconciliationError::PathBoundary)?;
        output.push_str(&format!("{relative}|{}|{}\n", record.bytes, record.digest));
    }
    if total != manifest.total_bytes {
        return Err(ArtifactOwnerReconciliationError::CorruptBackup);
    }
    if output.len() > 8 * 1024 * 1024 {
        return Err(ArtifactOwnerReconciliationError::Capacity);
    }
    Ok(output.into_bytes())
}

pub(super) fn decode_manifest(
    bytes: &[u8],
) -> Result<BackupManifestV1, ArtifactOwnerReconciliationError> {
    if bytes.len() > 8 * 1024 * 1024 {
        return Err(ArtifactOwnerReconciliationError::Capacity);
    }
    let text =
        std::str::from_utf8(bytes).map_err(|_| ArtifactOwnerReconciliationError::CorruptBackup)?;
    if !text.ends_with('\n') {
        return Err(ArtifactOwnerReconciliationError::CorruptBackup);
    }
    let mut lines = text.split_terminator('\n');
    if lines.next() != Some(BACKUP_MANIFEST_MAGIC) {
        return Err(ArtifactOwnerReconciliationError::CorruptBackup);
    }
    let backup_id = StableId::new(required(lines.next())?.to_owned())
        .map_err(|_| ArtifactOwnerReconciliationError::CorruptBackup)?;
    let count = usize::try_from(number(lines.next())?)
        .map_err(|_| ArtifactOwnerReconciliationError::Capacity)?;
    let total_bytes = number(lines.next())?;
    if count > MAX_BACKUP_FILES || total_bytes > MAX_BACKUP_TOTAL_BYTES {
        return Err(ArtifactOwnerReconciliationError::Capacity);
    }
    let mut records = Vec::with_capacity(count);
    for _ in 0..count {
        let line = required(lines.next())?;
        let mut fields = line.split('|');
        let relative = PathBuf::from(required(fields.next())?);
        let bytes = number(fields.next())?;
        let digest = Digest32::from_str(required(fields.next())?)
            .map_err(|_| ArtifactOwnerReconciliationError::CorruptBackup)?;
        if fields.next().is_some() {
            return Err(ArtifactOwnerReconciliationError::CorruptBackup);
        }
        records.push(BackupRecordV1 {
            relative,
            bytes,
            digest,
        });
    }
    if lines.next().is_some() {
        return Err(ArtifactOwnerReconciliationError::CorruptBackup);
    }
    let manifest = BackupManifestV1 {
        backup_id,
        total_bytes,
        records,
    };
    if encode_manifest(&manifest)? != bytes {
        return Err(ArtifactOwnerReconciliationError::CorruptBackup);
    }
    Ok(manifest)
}

pub(super) fn encode_complete(value: &BackupCompleteV1) -> Vec<u8> {
    format!(
        "{BACKUP_COMPLETE_MAGIC}\n{}\n{}\n{}\n{}\n",
        value.backup_id, value.manifest_digest, value.file_count, value.total_bytes,
    )
    .into_bytes()
}

pub(super) fn decode_complete(
    bytes: &[u8],
) -> Result<BackupCompleteV1, ArtifactOwnerReconciliationError> {
    if bytes.len() > 16 * 1024 {
        return Err(ArtifactOwnerReconciliationError::Capacity);
    }
    let text =
        std::str::from_utf8(bytes).map_err(|_| ArtifactOwnerReconciliationError::CorruptBackup)?;
    let mut lines = text.split_terminator('\n');
    if !text.ends_with('\n') || lines.next() != Some(BACKUP_COMPLETE_MAGIC) {
        return Err(ArtifactOwnerReconciliationError::CorruptBackup);
    }
    let backup_id = StableId::new(required(lines.next())?.to_owned())
        .map_err(|_| ArtifactOwnerReconciliationError::CorruptBackup)?;
    validate_backup_id(&backup_id)?;
    let manifest_digest = Digest32::from_str(required(lines.next())?)
        .map_err(|_| ArtifactOwnerReconciliationError::CorruptBackup)?;
    let file_count = usize::try_from(number(lines.next())?)
        .map_err(|_| ArtifactOwnerReconciliationError::Capacity)?;
    let total_bytes = number(lines.next())?;
    if file_count > MAX_BACKUP_FILES || total_bytes > MAX_BACKUP_TOTAL_BYTES {
        return Err(ArtifactOwnerReconciliationError::Capacity);
    }
    let complete = BackupCompleteV1 {
        backup_id,
        manifest_digest,
        file_count,
        total_bytes,
    };
    if lines.next().is_some() || encode_complete(&complete) != bytes {
        return Err(ArtifactOwnerReconciliationError::CorruptBackup);
    }
    Ok(complete)
}

fn required(value: Option<&str>) -> Result<&str, ArtifactOwnerReconciliationError> {
    value.ok_or(ArtifactOwnerReconciliationError::CorruptBackup)
}

fn number(value: Option<&str>) -> Result<u64, ArtifactOwnerReconciliationError> {
    required(value)?
        .parse()
        .map_err(|_| ArtifactOwnerReconciliationError::CorruptBackup)
}
