//! Explicit, local withdrawal-floor enablement. The immutable marker is outside
//! the floor namespace; actual withdrawal.CURRENT anchors the committed prefix.
//! These records do not authenticate notices or detect a whole-store rollback.

use std::fs;
#[cfg(unix)]
use std::fs::File;
#[cfg(unix)]
use std::fs::OpenOptions;
use std::io;
#[cfg(unix)]
use std::io::Read;
#[cfg(unix)]
use std::io::Write;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::LearningArtifactOwnerService;
use super::LearningArtifactOwnerServiceConfigV1;
use super::LearningArtifactOwnerServiceError;
use super::durable_withdrawals::DurableWithdrawalFloor;
use crate::ArtifactOwnerHostError;
use crate::ArtifactOwnerTrustV1;
use crate::DatasetWithdrawalRegistry;
use crate::LearningArtifactOwnerHost;
use crate::MAX_DURABLE_ARTIFACT_RECORDS;
use crate::durable_snapshots::encode_withdrawal_snapshot;

const MARKER: &str = "withdrawal-durable-enabled-v1";

#[derive(Clone, Copy, Eq, PartialEq)]
pub(super) enum WithdrawalOpenMode {
    Compatibility,
    Floor,
    EnableAnchor,
    RequireAnchor,
}

impl WithdrawalOpenMode {
    pub(super) fn requires_floor(self) -> bool {
        self != Self::Compatibility
    }
}

fn invalid(message: &'static str) -> LearningArtifactOwnerServiceError {
    LearningArtifactOwnerServiceError::ControlIo(io::Error::new(
        io::ErrorKind::InvalidData,
        message,
    ))
}

pub(super) fn resolve_open_mode(
    root: &Path,
    requested: WithdrawalOpenMode,
) -> Result<WithdrawalOpenMode, LearningArtifactOwnerServiceError> {
    match fs::symlink_metadata(root.join("writer").join(MARKER)) {
        Ok(_) => Ok(WithdrawalOpenMode::RequireAnchor),
        Err(error)
            if error.kind() == io::ErrorKind::NotFound
                && requested != WithdrawalOpenMode::RequireAnchor =>
        {
            Ok(requested)
        }
        Err(error) => Err(LearningArtifactOwnerServiceError::ControlIo(error)),
    }
}

pub(super) struct WithdrawalAnchor {
    root: PathBuf,
    floor: DurableWithdrawalFloor,
    registry_id: StableId,
    scope: Digest32,
    binding: Digest32,
    // None exists only while an explicit adoption is being completed. No
    // service is returned until the complete marker and its directories sync.
    marker: Option<Vec<u8>>,
}

impl WithdrawalAnchor {
    pub(super) fn open(
        host: &LearningArtifactOwnerHost,
        root: &Path,
        trust: &ArtifactOwnerTrustV1,
        binding: Digest32,
        supplied: &DatasetWithdrawalRegistry,
        mode: WithdrawalOpenMode,
    ) -> Result<Option<Self>, LearningArtifactOwnerServiceError> {
        if matches!(
            mode,
            WithdrawalOpenMode::Compatibility | WithdrawalOpenMode::Floor
        ) {
            return Ok(None);
        }
        super::controls::require_platform_durability(/*required*/ true)?;
        let root = fs::canonicalize(root).map_err(LearningArtifactOwnerServiceError::ControlIo)?;
        let mut anchor = Self {
            floor: DurableWithdrawalFloor::new(
                &root,
                &trust.registry_id,
                trust.withdrawal_scope_digest,
                binding,
            ),
            root,
            registry_id: trust.registry_id.clone(),
            scope: trust.withdrawal_scope_digest,
            binding,
            marker: None,
        };
        if mode == WithdrawalOpenMode::RequireAnchor {
            anchor.marker = Some(anchor.read_marker()?);
        }
        anchor.validate(host, supplied)?;
        Ok(Some(anchor))
    }

    #[cfg(unix)]
    fn marker_file(&self) -> io::Result<(File, Vec<u8>)> {
        let path = self.root.join("writer").join(MARKER);
        let before = DurableWithdrawalFloor::private_file_metadata(&path)?;
        let mut file = OpenOptions::new()
            .read(/*read*/ true)
            .write(/*write*/ true)
            .open(&path)?;
        DurableWithdrawalFloor::verify_private_file(&file, &path, &before)?;
        let mut bytes = Vec::new();
        (&mut file).take(/*limit*/ 4097).read_to_end(&mut bytes)?;
        DurableWithdrawalFloor::verify_private_file(&file, &path, &before)?;
        Ok((file, bytes))
    }

    fn read_marker(&self) -> Result<Vec<u8>, LearningArtifactOwnerServiceError> {
        #[cfg(unix)]
        {
            self.marker_file()
                .map(|(_, bytes)| bytes)
                .map_err(LearningArtifactOwnerServiceError::ControlIo)
        }
        #[cfg(not(unix))]
        {
            let _ = &self.root;
            Err(LearningArtifactOwnerServiceError::ControlIo(
                io::Error::new(
                    io::ErrorKind::Unsupported,
                    "anchored withdrawals require directory synchronization",
                ),
            ))
        }
    }

    fn prefix_marker(
        &self,
        actual: &DatasetWithdrawalRegistry,
        records: usize,
    ) -> Result<Vec<u8>, LearningArtifactOwnerServiceError> {
        let snapshot = actual.snapshot();
        if actual.scope_digest() != Some(self.scope)
            || records > snapshot.records().len()
            || records > MAX_DURABLE_ARTIFACT_RECORDS
        {
            return Err(invalid("withdrawal enablement is not a prefix of CURRENT"));
        }
        let mut prefix = DatasetWithdrawalRegistry::new_scoped(
            snapshot
                .scope()
                .ok_or_else(|| invalid("unscoped withdrawal anchor"))?
                .clone(),
        );
        for record in snapshot.records().iter().take(records) {
            prefix
                .append(record.notice.clone())
                .map_err(|_| invalid("invalid withdrawal anchor prefix"))?;
        }
        let encoded = encode_withdrawal_snapshot(&prefix, self.binding)
            .map_err(|_| invalid("invalid withdrawal anchor encoding"))?;
        let digest = Digest32::of_bytes(&encoded);
        let bytes = format!(
            "HEPTA-ARTIFACT-WITHDRAWAL-ANCHOR-V1\n{}\n{}\n{}\n{records}\n{digest}\n",
            self.registry_id, self.scope, self.binding,
        )
        .into_bytes();
        if bytes.len() > 4096 {
            return Err(invalid("withdrawal enablement marker exceeds its budget"));
        }
        Ok(bytes)
    }

    pub(super) fn validate(
        &self,
        host: &LearningArtifactOwnerHost,
        supplied: &DatasetWithdrawalRegistry,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        let actual = host.inspect_withdrawal_frontier_for_anchor(supplied, self.binding)?;
        if let Some(marker) = &self.marker {
            if self.read_marker()? != *marker {
                return Err(invalid("withdrawal enablement marker changed"));
            }
            let actual = actual.ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
            let fields: Vec<_> = std::str::from_utf8(marker)
                .map_err(|_| invalid("invalid withdrawal enablement marker"))?
                .lines()
                .collect();
            if fields.len() != 6 {
                return Err(invalid("invalid withdrawal enablement marker"));
            }
            let records = fields[4]
                .parse()
                .map_err(|_| invalid("invalid withdrawal anchor length"))?;
            if self.prefix_marker(&actual, records)? != *marker {
                return Err(invalid("foreign or rolled-back withdrawal enablement"));
            }
            self.floor
                .validate_committed_prefix(&actual, supplied)
                .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
        } else {
            // Adoption is explicit. Existing bytes must be an exact supplied
            // prefix; ordinary reopen never takes this initialization path.
            self.prefix_marker(supplied, supplied.snapshot().records().len())?;
            self.floor
                .validate(supplied)
                .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
        }
        Ok(())
    }

    pub(super) fn finish(
        &mut self,
        host: &LearningArtifactOwnerHost,
        frontier: &DatasetWithdrawalRegistry,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        host.require_original_withdrawal_frontier(frontier, self.binding)?;
        self.floor
            .validate_committed_prefix(frontier, frontier)
            .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
        #[cfg(unix)]
        {
            if self.marker.is_none() {
                let bytes = self.prefix_marker(frontier, frontier.snapshot().records().len())?;
                let path = self.root.join("writer").join(MARKER);
                let mut file = OpenOptions::new()
                    .write(/*write*/ true)
                    .create_new(/*create_new*/ true)
                    .mode(/*mode*/ 0o600)
                    .open(&path)
                    .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
                let before = file
                    .metadata()
                    .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
                DurableWithdrawalFloor::verify_private_file(&file, &path, &before)
                    .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
                file.write_all(&bytes)
                    .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
                file.sync_all()
                    .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
                DurableWithdrawalFloor::verify_private_file(&file, &path, &before)
                    .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
                self.marker = Some(bytes);
            }
            self.validate(host, frontier)?;
            let (file, bytes) = self
                .marker_file()
                .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
            if Some(&bytes) != self.marker.as_ref() {
                return Err(invalid("withdrawal marker changed before sync"));
            }
            file.sync_all()
                .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
            File::open(self.root.join("writer"))
                .and_then(|directory| directory.sync_all())
                .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
            File::open(&self.root)
                .and_then(|directory| directory.sync_all())
                .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
            Ok(())
        }
        #[cfg(not(unix))]
        {
            Err(LearningArtifactOwnerServiceError::ControlIo(
                io::Error::new(
                    io::ErrorKind::Unsupported,
                    "anchored withdrawals require directory synchronization",
                ),
            ))
        }
    }
}

impl LearningArtifactOwnerService {
    /// Explicitly enable or adopt a Unix local withdrawal floor, then return
    /// the sole writer only after floor, CURRENT and the independent marker sync.
    /// The caller authenticates the supplied frontier and authorizes adoption.
    /// This may initialize absent state; use the require-existing entry point
    /// on normal restart. A malformed existing marker is never overwritten.
    pub fn enable_anchored_withdrawals(
        config: LearningArtifactOwnerServiceConfigV1,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        Self::open_inner(config, WithdrawalOpenMode::EnableAnchor)
    }

    /// Reopen a previously enabled Unix store. Missing enablement, CURRENT or
    /// any committed floor record is an error before withdrawal staging writes.
    /// The caller supplies the complete authenticated frontier, at least as new
    /// as CURRENT. A pending already-renamed target is recovered exactly first.
    /// Unmarked compatibility stores retain their prior initialization policy;
    /// marked stores enforce this policy even through the compatibility APIs.
    /// Whole-store rollback still requires an independently retained frontier.
    pub fn open_with_anchored_withdrawals(
        config: LearningArtifactOwnerServiceConfigV1,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        Self::open_inner(config, WithdrawalOpenMode::RequireAnchor)
    }
}

#[cfg(all(test, unix))]
#[path = "owner_service_withdrawal_anchor_tests.rs"]
mod tests;
