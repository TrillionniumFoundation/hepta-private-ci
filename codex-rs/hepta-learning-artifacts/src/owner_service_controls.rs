//! Persistent local stop intent and optional withdrawal floors.
//!
//! The sole owner fence is already held when these controls are opened.
//! Ancestors must be protected by the host. Local records constrain supplied
//! authority; they do not authenticate actors or detect whole-store rollback.

use std::io;
use std::path::Path;

use super::LearningArtifactOwnerService;
use super::LearningArtifactOwnerServiceConfigV1;
use super::LearningArtifactOwnerServiceError;
use super::durable_withdrawals::DurableWithdrawalFloor;
use crate::ArtifactOwnerHostError;
use crate::ArtifactOwnerTrustV1;
use crate::ArtifactStorageError;
use crate::DatasetWithdrawalRegistry;
use crate::LearningArtifactOwnerHost;
use codex_hepta_types::Digest32;

pub(super) struct OwnerDurableControls {
    withdrawals: Option<DurableWithdrawalFloor>,
    #[cfg(not(unix))]
    portable_withdrawals: Option<crate::owner_host::PortableWithdrawalFloorV1>,
    pub(super) initial_draining: bool,
    drain_durable: bool,
    drain_uncertain: bool,
    withdrawal_uncertain: bool,
}

fn drain_control_error(error: ArtifactOwnerHostError) -> LearningArtifactOwnerServiceError {
    let kind = match &error {
        ArtifactOwnerHostError::Io(kind)
        | ArtifactOwnerHostError::Storage(ArtifactStorageError::Io(kind)) => *kind,
        ArtifactOwnerHostError::IdentityConflict
        | ArtifactOwnerHostError::PathBoundary
        | ArtifactOwnerHostError::Capacity
        | ArtifactOwnerHostError::Storage(
            ArtifactStorageError::InvalidPath
            | ArtifactStorageError::PathEscape
            | ArtifactStorageError::NotRegular,
        ) => io::ErrorKind::InvalidData,
        ArtifactOwnerHostError::WriterFenceBusy => io::ErrorKind::WouldBlock,
        // Host write/sync failures are already collapsed to Indeterminate.
        // Keep that diagnostic without inventing a lost OS error kind.
        _ => io::ErrorKind::Other,
    };
    LearningArtifactOwnerServiceError::ControlIo(io::Error::new(kind, error))
}

pub(super) fn require_platform_durability(
    required: bool,
) -> Result<(), LearningArtifactOwnerServiceError> {
    if required && !cfg!(unix) {
        return Err(LearningArtifactOwnerServiceError::ControlIo(
            io::Error::new(
                io::ErrorKind::Unsupported,
                "durable owner controls require directory synchronization",
            ),
        ));
    }
    Ok(())
}

impl OwnerDurableControls {
    pub(super) fn require_complete_withdrawal_floor(
        &self,
        frontier: &DatasetWithdrawalRegistry,
    ) -> Result<(), ArtifactOwnerHostError> {
        if let Some(floor) = &self.withdrawals {
            floor.require_complete(frontier)?;
        }
        #[cfg(not(unix))]
        if let Some(floor) = &self.portable_withdrawals {
            floor.require_complete(frontier)?;
        }
        Ok(())
    }

    pub(super) fn has_withdrawal_floor(&self) -> bool {
        #[cfg(unix)]
        {
            self.withdrawals.is_some()
        }
        #[cfg(not(unix))]
        {
            self.withdrawals.is_some() || self.portable_withdrawals.is_some()
        }
    }

    pub(super) fn open(
        host: &LearningArtifactOwnerHost,
        root: &Path,
        trust: &ArtifactOwnerTrustV1,
        binding: Digest32,
        frontier: &DatasetWithdrawalRegistry,
        require_durable_withdrawals: bool,
        portable_floor: bool,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        let root =
            std::fs::canonicalize(root).map_err(LearningArtifactOwnerServiceError::ControlIo)?;
        let initial_draining = host
            .has_durable_drain(binding)
            .map_err(drain_control_error)?;
        if initial_draining {
            // The exact existing bytes can follow an uncertain earlier sync.
            host.persist_durable_drain(binding)
                .map_err(drain_control_error)?;
        }
        let floor = DurableWithdrawalFloor::new(
            &root,
            &trust.registry_id,
            trust.withdrawal_scope_digest,
            binding,
        );
        let use_modern_floor = cfg!(unix) || !portable_floor;
        let withdrawals = if use_modern_floor
            && (require_durable_withdrawals
                || floor
                    .exists()
                    .map_err(LearningArtifactOwnerServiceError::ControlIo)?)
        {
            // A compatibility reopen cannot silently discard an existing floor.
            // The separately authenticated supplied frontier must extend it.
            floor
                .validate(frontier)
                .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
            Some(floor)
        } else {
            None
        };
        #[cfg(not(unix))]
        let portable_withdrawals = if portable_floor {
            let floor = crate::owner_host::PortableWithdrawalFloorV1::new(
                &root,
                &trust.registry_id,
                trust.withdrawal_scope_digest,
                binding,
            );
            floor.validate(frontier)?;
            Some(floor)
        } else {
            None
        };
        let withdrawal_uncertain = withdrawals.is_some();
        #[cfg(not(unix))]
        let withdrawal_uncertain = withdrawal_uncertain || portable_withdrawals.is_some();
        Ok(Self {
            withdrawals,
            #[cfg(not(unix))]
            portable_withdrawals,
            initial_draining,
            drain_durable: initial_draining,
            drain_uncertain: false,
            withdrawal_uncertain,
        })
    }
}

impl LearningArtifactOwnerService {
    /// Require a local durable withdrawal floor in addition to the existing
    /// authenticated owner service. Unsupported platforms fail before opening
    /// or creating the store. The host still supplies authenticated frontiers,
    /// current time and an independent floor when restoring a whole-store backup.
    pub fn open_with_durable_withdrawals(
        config: LearningArtifactOwnerServiceConfigV1,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        Self::open_inner(config, /*require_durable_withdrawals*/ true)
    }

    /// Close publication admission for this process without releasing its lock.
    /// This preserves the existing begin_shutdown behavior: pending work also
    /// remains fenced. Historical ACK lookup has its separate read-only API.
    pub fn begin_drain(&mut self) {
        self.begin_shutdown();
    }

    /// Persist a scope-bound stop intent before acknowledging an operator stop.
    ///
    /// The host must authorize the action. A failed write keeps publication
    /// admission closed and drain completion uncertain. This does not resolve
    /// pending publication, release the writer fence, or clear an earlier stop.
    pub fn begin_drain_durable(&mut self) -> Result<(), LearningArtifactOwnerServiceError> {
        self.begin_shutdown();
        self.controls.drain_uncertain = true;
        self.host
            .persist_durable_drain(self.storage_binding)
            .map_err(drain_control_error)?;
        self.controls.drain_durable = true;
        self.controls.drain_uncertain = false;
        Ok(())
    }

    /// Local storage acknowledgement, not external operator authorization.
    #[must_use]
    pub fn durable_drain_requested(&self) -> bool {
        self.controls.drain_durable && !self.controls.drain_uncertain
    }

    /// Process-local drain observation. The writer lock remains held, and a
    /// successful observation does not prove host durability or deployment exit.
    #[must_use]
    pub fn is_drained(&self) -> bool {
        self.draining
            && !self.controls.drain_uncertain
            && self.withdrawals_settled()
            && self.recovery_required.is_none()
            && !self.original_preparation_active
            && !self
                .original_preparation_fenced
                .load(std::sync::atomic::Ordering::Acquire)
    }

    /// True only when this owner actually uses and has synchronized the local
    /// withdrawal floor. Compatibility mode without a floor returns false.
    #[must_use]
    pub fn withdrawal_frontier_is_durable(&self) -> bool {
        self.controls.has_withdrawal_floor() && self.withdrawals_settled()
    }

    pub(super) fn withdrawals_settled(&self) -> bool {
        !self.controls.withdrawal_uncertain && !self.original_withdrawal_pending
    }

    pub(super) fn require_settled_withdrawals(
        &self,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        if !self.withdrawals_settled() {
            return Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown);
        }
        self.host.require_original_withdrawal_frontier(
            &self.withdrawal_registry,
            self.storage_binding,
        )?;
        self.controls
            .require_complete_withdrawal_floor(&self.withdrawal_registry)?;
        Ok(())
    }

    pub(super) fn persist_withdrawal_frontier(
        &mut self,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        if let Some(floor) = &self.controls.withdrawals {
            // Keep the newer in-memory frontier on failure. Rolling it back
            // could restore authority that the caller has already withdrawn.
            self.controls.withdrawal_uncertain = true;
            floor
                .persist(&self.withdrawal_registry)
                .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
            self.controls.withdrawal_uncertain = false;
        }
        #[cfg(not(unix))]
        if let Some(floor) = &self.controls.portable_withdrawals {
            self.controls.withdrawal_uncertain = true;
            floor.persist(&self.withdrawal_registry)?;
            self.controls.withdrawal_uncertain = false;
        }
        Ok(())
    }
}
