use super::*;

impl LearningArtifactOwnerHost {
    pub(crate) fn reject_activated_withdrawal_frontier(
        &self,
    ) -> Result<(), ArtifactOwnerHostError> {
        match fs::symlink_metadata(self.root.join("writer").join(DIRECTORY)) {
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(()),
            Err(error) => Err(error.into()),
            Ok(_) => Err(ArtifactOwnerHostError::WithdrawalFrontierRequired),
        }
    }

    pub(crate) fn open_with_withdrawal_registry(
        root: &Path,
        trust: ArtifactOwnerTrustV1,
        lease: SignedArtifactWriterLeaseV1,
        required_current_head: Option<SignedCurrentArtifactHeadV1>,
        withdrawals: &DatasetWithdrawalRegistry,
        binding: Digest32,
        now: u64,
    ) -> Result<(Self, Option<SignedDatasetWithdrawalFrontierV1>), ArtifactOwnerHostError> {
        let host = Self::open_internal(root, trust, lease, required_current_head, now)?;
        if host.required_current_head.is_some() {
            host.discover_current_head(now)?;
        }
        let frontier = host.recover_withdrawal_frontier(withdrawals, binding, now)?;
        Ok((host, frontier))
    }

    pub(crate) fn open_with_complete_provenance_and_withdrawal_registry(
        root: &Path,
        trust: ArtifactOwnerTrustV1,
        lease: SignedArtifactWriterLeaseV1,
        required_current_head: Option<SignedCurrentArtifactHeadV1>,
        withdrawals: &DatasetWithdrawalRegistry,
        binding: Digest32,
        now: u64,
    ) -> Result<(Self, Option<SignedDatasetWithdrawalFrontierV1>), ArtifactOwnerHostError> {
        let host =
            Self::open_with_complete_provenance(root, trust, lease, required_current_head, now)?;
        let frontier = host.recover_withdrawal_frontier(withdrawals, binding, now)?;
        Ok((host, frontier))
    }

    pub(crate) fn verify_new_withdrawal_frontier(
        &self,
        signed: &SignedDatasetWithdrawalFrontierV1,
        binding: Digest32,
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        self.verifier.verify_withdrawal_frontier(
            signed,
            binding,
            now,
            FrontierVerification::CurrentInstallation,
        )
    }

    /// The complete latest registry is required. Stored heads do not reconstruct
    /// notices. One bounded snapshot and one pass cover at most 4096 signatures,
    /// 4096 constant-time prefix lookups and 8 MiB of row bytes.
    pub(crate) fn recover_withdrawal_frontier(
        &self,
        withdrawals: &DatasetWithdrawalRegistry,
        binding: Digest32,
        now: u64,
    ) -> Result<Option<SignedDatasetWithdrawalFrontierV1>, ArtifactOwnerHostError> {
        let directory = self.root.join("writer").join(DIRECTORY);
        match fs::symlink_metadata(&directory) {
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(None),
            Err(error) => return Err(error.into()),
            Ok(metadata) => {
                if !metadata.is_dir() || metadata.file_type().is_symlink() {
                    return Err(ArtifactOwnerHostError::PathBoundary);
                }
                #[cfg(unix)]
                if metadata.mode() & 0o077 != 0 {
                    return Err(ArtifactOwnerHostError::PathBoundary);
                }
            }
        }
        #[cfg(not(unix))]
        {
            let _ = (withdrawals, binding, now);
            Err(ArtifactOwnerHostError::WithdrawalFrontierUnsupportedPlatform)
        }
        #[cfg(unix)]
        {
            let mut paths = Vec::new();
            for entry in fs::read_dir(&directory)? {
                if paths.len() == MAX_FRONTIER_ROWS {
                    return Err(ArtifactOwnerHostError::Capacity);
                }
                paths.push(entry?.path());
            }
            paths.sort();
            if paths.is_empty() {
                return Err(ArtifactOwnerHostError::WithdrawalFrontierRequired);
            }
            let snapshot = withdrawals.snapshot();
            let scope = snapshot
                .scope()
                .ok_or(ArtifactOwnerHostError::WithdrawalFrontierConflict)?;
            let genesis = DatasetWithdrawalRegistry::new_scoped(scope.clone()).head_digest();
            let mut previous: Option<SignedDatasetWithdrawalFrontierV1> = None;
            let mut total = 0usize;
            for (index, path) in paths.iter().enumerate() {
                if path.file_name().and_then(|name| name.to_str())
                    != Some(format!("{:020}.frontier", index + 1).as_str())
                {
                    return Err(ArtifactOwnerHostError::WithdrawalFrontierConflict);
                }
                let remaining = MAX_FRONTIER_BYTES
                    .checked_sub(total)
                    .ok_or(ArtifactOwnerHostError::Capacity)?;
                let (file, bytes) = open_small_record(path, remaining.min(MAX_FRONTIER_ROW_BYTES))?;
                verify_owner_file(&file, path)?;
                total = total
                    .checked_add(bytes.len())
                    .ok_or(ArtifactOwnerHostError::Capacity)?;
                if total > MAX_FRONTIER_BYTES {
                    return Err(ArtifactOwnerHostError::Capacity);
                }
                let signed = decode(&bytes)?;
                self.verifier.verify_withdrawal_frontier(
                    &signed,
                    binding,
                    now,
                    FrontierVerification::HistoricalRecord,
                )?;
                let prefix = if signed.records == 0 {
                    Some(genesis)
                } else {
                    usize::try_from(signed.records - 1)
                        .ok()
                        .and_then(|index| snapshot.records().get(index))
                        .map(|record| record.chain_digest)
                };
                if signed.statement_sequence != (index + 1) as u64
                    || Some(signed.withdrawal_head_digest) != prefix
                    || snapshot.scope_digest() != Some(signed.withdrawal_scope_digest)
                    || signed.predecessor_statement_digest
                        != previous.as_ref().map_or(
                            Digest32::ZERO,
                            SignedDatasetWithdrawalFrontierV1::statement_digest,
                        )
                    || previous.as_ref().is_some_and(|old| {
                        signed.records < old.records || signed.issued_at < old.issued_at
                    })
                {
                    return Err(ArtifactOwnerHostError::WithdrawalFrontierConflict);
                }
                sync_recovered_owner_file(&file, path)?;
                previous = Some(signed);
            }
            let last = previous
                .as_ref()
                .ok_or(ArtifactOwnerHostError::WithdrawalFrontierRequired)?;
            if last.records != snapshot.records().len() as u64
                || last.withdrawal_head_digest != snapshot.head_digest
            {
                return Err(ArtifactOwnerHostError::WithdrawalFrontierConflict);
            }
            sync_owner_directory(&directory)?;
            Ok(previous)
        }
    }

    /// Called only after pure request/signature validation. Any failure may
    /// leave a profile marker or row and must fence the live service.
    pub(crate) fn persist_withdrawal_frontier(
        &self,
        current: &DatasetWithdrawalRegistry,
        expected: Option<&SignedDatasetWithdrawalFrontierV1>,
        signed: &SignedDatasetWithdrawalFrontierV1,
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        #[cfg(not(unix))]
        {
            let _ = (current, expected, signed, now);
            Err(ArtifactOwnerHostError::WithdrawalFrontierUnsupportedPlatform)
        }
        #[cfg(unix)]
        {
            let recovered =
                self.recover_withdrawal_frontier(current, signed.storage_binding, now)?;
            if recovered.as_ref() != expected {
                return Err(ArtifactOwnerHostError::WithdrawalFrontierConflict);
            }
            let bytes = encode(signed);
            if bytes.len() > MAX_FRONTIER_ROW_BYTES {
                return Err(ArtifactOwnerHostError::Capacity);
            }
            let writer = self.root.join("writer");
            let directory = writer.join(DIRECTORY);
            if expected.is_none() {
                let mut builder = fs::DirBuilder::new();
                #[cfg(unix)]
                {
                    use std::os::unix::fs::DirBuilderExt;
                    builder.mode(0o700);
                }
                builder.create(&directory)?;
                sync_owner_directory(&writer)?;
            }
            let path = directory.join(format!("{:020}.frontier", signed.statement_sequence));
            write_create_only_or_exact(&path, &bytes)
        }
    }
}
