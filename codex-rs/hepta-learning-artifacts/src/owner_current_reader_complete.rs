//! Complete private CURRENT reads for the actual owner-side withdrawal route.
//!
//! This profile retains an independently authenticated exact head and withdrawal
//! prefix. It neither creates public files nor supplies cross-UID access. A
//! non-Root selector must use the authenticated descriptor channel.

use super::super::LearningArtifactOwnerHost;
use super::ArtifactOwnerCurrentReaderV1;
use super::ArtifactOwnerHostError;
use super::ArtifactOwnerTrustV1;
use super::SignedCurrentArtifactHeadV1;
use crate::DatasetWithdrawalRegistry;
use crate::VerifiedCurrentRegistryViewV1;
use std::path::Path;

impl ArtifactOwnerCurrentReaderV1 {
    /// Read complete V2 provenance through the existing private owner-file
    /// checks. The supplied head and registry are independently retained owner
    /// inputs, not authority accepted from a selection or wire request.
    ///
    /// This exact profile must be reopened after a head or withdrawal change.
    /// It grants no OS access, writer lease, signing key or effect authority.
    pub fn open_with_complete_provenance(
        root: impl AsRef<Path>,
        trust: ArtifactOwnerTrustV1,
        required_current_head: SignedCurrentArtifactHeadV1,
        withdrawals: DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<Self, ArtifactOwnerHostError> {
        let mut reader = Self::open_existing(root, trust, required_current_head, now)?;
        reader.complete_withdrawals = Some(withdrawals);
        reader.current_registry_view(now)?;
        Ok(reader)
    }

    /// Return the signed head only after a fresh physical CURRENT read.
    /// The result is a point-in-time observation, not publication permission.
    pub fn protected_current_head(
        &self,
        now: u64,
    ) -> Result<SignedCurrentArtifactHeadV1, ArtifactOwnerHostError> {
        Ok(self.current_registry_view(now)?.signed_head().clone())
    }

    pub(super) fn require_complete_profile_floor(&self) -> Result<(), ArtifactOwnerHostError> {
        let Some(withdrawals) = &self.complete_withdrawals else {
            return Ok(());
        };
        if withdrawals.scope_digest() != Some(self.verifier.trust.withdrawal_scope_digest) {
            return Err(ArtifactOwnerHostError::WithdrawalFloorConflict);
        }
        crate::owner_service::DurableWithdrawalFloor::new(
            &self.root,
            &self.verifier.trust.registry_id,
            self.verifier.trust.withdrawal_scope_digest,
            self.required_current_head.binding,
        )
        .require_complete(withdrawals)
        .map_err(|_| ArtifactOwnerHostError::WithdrawalFloorConflict)
    }

    pub(super) fn apply_complete_profile(
        &self,
        mut view: VerifiedCurrentRegistryViewV1,
        now: u64,
    ) -> Result<VerifiedCurrentRegistryViewV1, ArtifactOwnerHostError> {
        let Some(withdrawals) = &self.complete_withdrawals else {
            return Ok(view);
        };
        if view.signed_head() != &self.required_current_head {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        let provenance =
            self.store_reader()
                .current_provenance(view.registry(), withdrawals, now)?;
        view.restrict_eligibility(provenance.ineligible);
        view.bind_source_datasets(provenance.source_datasets);
        view.bind_provenance_currentness(withdrawals.head_digest(), provenance.eligible_until);
        Ok(view)
    }
}

impl LearningArtifactOwnerHost {
    pub(crate) fn require_complete_delivery_writer(
        &self,
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        if !self.requires_complete_provenance() {
            return Err(ArtifactOwnerHostError::ProvenanceMismatch);
        }
        self.require_current_writer(now)?;
        Ok(())
    }

    pub(crate) fn complete_delivery_reader(
        &self,
        withdrawals: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<ArtifactOwnerCurrentReaderV1, ArtifactOwnerHostError> {
        self.require_complete_delivery_writer(now)?;
        let signed = self
            .discover_current_head(now)?
            .ok_or(ArtifactOwnerHostError::CurrentHeadContext)?
            .signed;
        let reader = ArtifactOwnerCurrentReaderV1::open_with_complete_provenance(
            &self.root,
            self.verifier.trust.clone(),
            signed,
            withdrawals.clone(),
            now,
        )?;
        self.require_complete_delivery_writer(now)?;
        Ok(reader)
    }
}
