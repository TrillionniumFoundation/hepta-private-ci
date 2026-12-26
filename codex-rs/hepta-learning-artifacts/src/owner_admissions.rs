//! Complete admission records for the existing fenced owner.
//!
//! The manifest index retains the first immutable same-manifest/same-scope
//! record. Each admission digest separately identifies the entire canonical
//! admission. The two files are independent private inodes, never hard links.
use super::*;
use crate::admission_storage::MAX_ARTIFACT_ADMISSION_BYTES;
use crate::admission_storage::encode_artifact_admission;
use crate::read_artifact_admission_by_digest;
use crate::read_artifact_admission_by_manifest_digest;
use std::collections::BTreeSet;

pub(crate) struct CurrentArtifactProvenance {
    pub(crate) ineligible: BTreeSet<StableId>,
    pub(crate) source_datasets: BTreeMap<StableId, BTreeSet<Digest32>>,
    pub(crate) eligible_until: Option<u64>,
}

impl LearningArtifactOwnerHost {
    pub(crate) fn open_with_complete_provenance(
        root: impl AsRef<Path>,
        trust: ArtifactOwnerTrustV1,
        lease: SignedArtifactWriterLeaseV1,
        required_current_head: Option<SignedCurrentArtifactHeadV1>,
        now: u64,
    ) -> Result<Self, ArtifactOwnerHostError> {
        let mut host = Self::open_internal(root, trust, lease, required_current_head, now)?;
        ensure_real_directory(&host.root, "admissions")?;
        host.complete_provenance_required = true;
        if host.required_current_head.is_some() {
            host.discover_current_head(now)?;
        }
        Ok(host)
    }

    pub(crate) fn requires_complete_provenance(&self) -> bool {
        self.complete_provenance_required
    }

    pub(super) fn persist_admission(
        &self,
        admission: &WithdrawalBoundArtifactAdmissionV3,
    ) -> Result<(), ArtifactOwnerHostError> {
        let bytes = encode_artifact_admission(admission)?;
        let path = self
            .root
            .join("admissions")
            .join(format!("{}.bin", admission.admission_digest));
        write_admission_record(&path, &bytes, admission, /*manifest_index*/ false)?;
        let manifest_path = self
            .store_reader()
            .manifest_admission_path(admission.validated_manifest.manifest_digest);
        write_admission_record(
            &manifest_path,
            &bytes,
            admission,
            /*manifest_index*/ true,
        )
    }

    pub(crate) fn current_provenance(
        &self,
        registry: &ArtifactRegistry,
        withdrawals: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<CurrentArtifactProvenance, ArtifactOwnerHostError> {
        self.store_reader()
            .current_provenance(registry, withdrawals, now)
    }
}

fn write_admission_record(
    path: &Path,
    bytes: &[u8],
    admission: &WithdrawalBoundArtifactAdmissionV3,
    manifest_index: bool,
) -> Result<(), ArtifactOwnerHostError> {
    if bytes.len() > MAX_ARTIFACT_ADMISSION_BYTES {
        return Err(ArtifactOwnerHostError::Capacity);
    }
    let mut options = OpenOptions::new();
    options.read(true).write(true).create_new(true);
    #[cfg(unix)]
    options.mode(0o600);
    match options.open(path) {
        Ok(mut file) => {
            verify_owner_file(&file, path)?;
            file.write_all(bytes)
                .and_then(|()| file.sync_all())
                .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
            verify_owner_file(&file, path)?;
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            let file = open_owner_file(path)?;
            let existing = if manifest_index {
                read_artifact_admission_by_manifest_digest(
                    file.try_clone()?,
                    admission.validated_manifest.manifest_digest,
                )?
            } else {
                read_artifact_admission_by_digest(file.try_clone()?, admission.admission_digest)?
            };
            verify_owner_file(&file, path)?;
            if if manifest_index {
                existing.validated_manifest != admission.validated_manifest
                    || existing.withdrawal_scope_digest != admission.withdrawal_scope_digest
            } else {
                existing != *admission
            } {
                return Err(ArtifactOwnerHostError::ProvenanceMismatch);
            }
            sync_recovered_owner_file(&file, path)?;
        }
        Err(error) => return Err(error.into()),
    }
    let parent = path.parent().ok_or(ArtifactOwnerHostError::PathBoundary)?;
    sync_owner_directory(parent)
}

#[cfg(test)]
#[path = "owner_admissions_tests.rs"]
mod tests;
