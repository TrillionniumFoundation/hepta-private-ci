//! Cell-specific artifact inheritance and fenced publication.
//!
//! `CellSplitV1` describes which child bundles should exist.  This module is
//! the small owner-side seam that turns that description into independently
//! replayable child manifests and CAS receipts.  It deliberately accepts the
//! child payload digest and encoded size from a host; it never invents tensor
//! bytes or claims that a bundle was persisted merely because a digest exists.
//!
//! The transaction stages every child in memory, verifies every receipt and
//! appends the registry on a clone before replacing the caller's registry.
//! Consequently a registry conflict or one bad child cannot leave a partial
//! split.  Physical CAS creation, writer leases and signed host evidence remain
//! obligations of the caller and are represented by the fence and receipts.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;
use std::io::Write;

use codex_hepta_types::CellBundleBindingV1;
use codex_hepta_types::CellSplitContractErrorV1;
use codex_hepta_types::CellSplitV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::ArtifactEvent;
use crate::ArtifactKind;
use crate::ArtifactManifest;
use crate::ArtifactRegistry;
use crate::ArtifactRegistryError;
use crate::ArtifactStorageError;
use crate::CreateOnlyArtifactFile;
use crate::RegistryHeadRequirementV1;
use crate::RegistryHeadWitnessReceipt;
use crate::RegistryHeadWitnessV1;
use crate::RegistrySnapshotReceipt;
use crate::StateChange;

pub const MAX_CELL_ARTIFACT_CHILDREN_V1: usize = 64;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellArtifactPublicationStateV1 {
    Prepared,
    PayloadsDurable,
    RegistryCommitted,
    RegistryDurable,
    Acknowledged,
    Quarantined,
    RolledBack,
}

impl CellArtifactPublicationStateV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::Prepared => 0,
            Self::PayloadsDurable => 1,
            Self::RegistryCommitted => 2,
            Self::RegistryDurable => 3,
            Self::Acknowledged => 4,
            Self::Quarantined => 5,
            Self::RolledBack => 6,
        }
    }
}

#[path = "cell_split_models.rs"]
mod models;

pub use models::CellArtifactCasReceiptV1;
pub use models::CellArtifactOwnerErrorV1;
pub use models::CellArtifactPublicationReceiptV1;
pub use models::CellArtifactRegistryReceiptV1;
pub use models::CellParameterBundleManifestV1;
pub use models::CellParameterBundleMaterializationV1;

/// A fenced all-or-nothing artifact publication owner.  It has no signing or
/// filesystem authority; those are supplied by the host that produces the CAS
/// receipts.  Registry mutation happens only after every child receipt passes.
#[derive(Clone, Debug)]
pub struct CellArtifactPublicationV1 {
    operation_id: StableId,
    split_digest: Digest32,
    parent_artifact_id: StableId,
    parent_bundle_digest: Digest32,
    rollback_predecessor_id: StableId,
    expected_registry_head: Digest32,
    fence_digest: Digest32,
    children: Vec<CellParameterBundleManifestV1>,
    payload_receipts: BTreeMap<StableId, CellArtifactCasReceiptV1>,
    registry_receipt: Option<CellArtifactRegistryReceiptV1>,
    state: CellArtifactPublicationStateV1,
}

impl CellArtifactPublicationV1 {
    pub fn begin(
        operation_id: StableId,
        split: &CellSplitV1,
        parent: &ArtifactManifest,
        children: Vec<CellParameterBundleManifestV1>,
        expected_registry_head: Digest32,
    ) -> Result<Self, CellArtifactOwnerErrorV1> {
        split.validate_plan()?;
        let split_digest = split.evaluation_subject_digest()?;
        if parent.artifact_id
            != children
                .first()
                .map(|child| child.parent_artifact_id.clone())
                .unwrap_or_else(|| parent.artifact_id.clone())
        {
            return Err(CellArtifactOwnerErrorV1::ParentManifestMismatch);
        }
        if parent.kind != ArtifactKind::Parameters
            || parent.content_digest != split.parent_bundle_digest
            || parent.generation != split.predecessor_generation
        {
            return Err(CellArtifactOwnerErrorV1::ParentManifestMismatch);
        }
        if children.len() != split.children.len() || children.len() > MAX_CELL_ARTIFACT_CHILDREN_V1
        {
            return Err(CellArtifactOwnerErrorV1::ChildCount);
        }
        let expected_ids: BTreeSet<_> = split
            .children
            .iter()
            .map(|child| child.child_cell_id.clone())
            .collect();
        let mut seen = BTreeSet::new();
        for child in &children {
            child.validate()?;
            if child.split_digest != split_digest
                || child.parent_artifact_id != parent.artifact_id
                || child.parent_bundle_digest != parent.content_digest
                || child.generation != split.successor_generation
                || !expected_ids.contains(&child.cell_id)
                || !seen.insert(child.cell_id.clone())
            {
                return Err(CellArtifactOwnerErrorV1::ManifestBinding(
                    child.cell_id.clone(),
                ));
            }
        }
        if seen != expected_ids {
            return Err(CellArtifactOwnerErrorV1::ChildCount);
        }
        let fence_digest = digest_fence(&operation_id, split_digest, expected_registry_head);
        Ok(Self {
            operation_id,
            split_digest,
            parent_artifact_id: parent.artifact_id.clone(),
            parent_bundle_digest: parent.content_digest,
            rollback_predecessor_id: parent.artifact_id.clone(),
            expected_registry_head,
            fence_digest,
            children,
            payload_receipts: BTreeMap::new(),
            registry_receipt: None,
            state: CellArtifactPublicationStateV1::Prepared,
        })
    }

    #[must_use]
    pub const fn state(&self) -> CellArtifactPublicationStateV1 {
        self.state
    }

    #[must_use]
    pub const fn fence_digest(&self) -> Digest32 {
        self.fence_digest
    }

    #[must_use]
    pub fn children(&self) -> &[CellParameterBundleManifestV1] {
        &self.children
    }

    /// Persist the actual child bytes to a host-authorized create-only file.
    /// Receipt construction happens after `sync_all`; a caller cannot obtain
    /// a successful receipt for empty, wrong-sized or digest-drifted bytes.
    /// The host must sync the containing directory before publishing CURRENT.
    pub fn persist_payload(
        &self,
        child_artifact_id: &StableId,
        mut file: CreateOnlyArtifactFile,
        bytes: &[u8],
    ) -> Result<CellArtifactCasReceiptV1, CellArtifactOwnerErrorV1> {
        if self.state != CellArtifactPublicationStateV1::Prepared {
            return Err(CellArtifactOwnerErrorV1::InvalidState);
        }
        let child = self
            .children
            .iter()
            .find(|child| &child.artifact_id == child_artifact_id)
            .ok_or_else(|| CellArtifactOwnerErrorV1::UnknownChild(child_artifact_id.clone()))?;
        if bytes.len() as u64 != child.encoded_size_bytes
            || Digest32::of_bytes(bytes) != child.child_bundle_digest
        {
            return Err(CellArtifactOwnerErrorV1::ReceiptPayloadMismatch(
                child_artifact_id.clone(),
            ));
        }
        file.0
            .write_all(bytes)
            .map_err(|error| CellArtifactOwnerErrorV1::Io(error.kind()))?;
        crate::durable_io::sync_all(&file.0)
            .map_err(|error| CellArtifactOwnerErrorV1::Io(error.kind()))?;
        let mut receipt = CellArtifactCasReceiptV1 {
            operation_id: self.operation_id.clone(),
            child_artifact_id: child_artifact_id.clone(),
            payload_digest: child.child_bundle_digest,
            encoded_size_bytes: child.encoded_size_bytes,
            predecessor_cas_head_digest: self.parent_bundle_digest,
            fence_digest: self.fence_digest,
            receipt_digest: Digest32::ZERO,
        };
        receipt.receipt_digest = receipt.content_digest();
        Ok(receipt)
    }

    /// Record all CAS receipts in one call.  The state transition is all or
    /// nothing: a malformed or missing child leaves the transaction Prepared.
    pub fn record_payloads_durable(
        &mut self,
        receipts: Vec<CellArtifactCasReceiptV1>,
    ) -> Result<(), CellArtifactOwnerErrorV1> {
        if self.state != CellArtifactPublicationStateV1::Prepared {
            return Err(CellArtifactOwnerErrorV1::InvalidState);
        }
        let expected: BTreeMap<_, _> = self
            .children
            .iter()
            .map(|child| (child.artifact_id.clone(), child))
            .collect();
        if receipts.len() != expected.len() {
            return Err(CellArtifactOwnerErrorV1::ChildCount);
        }
        let mut next = BTreeMap::new();
        for receipt in receipts {
            receipt.validate()?;
            let child = expected.get(&receipt.child_artifact_id).ok_or_else(|| {
                CellArtifactOwnerErrorV1::UnknownChild(receipt.child_artifact_id.clone())
            })?;
            if receipt.operation_id != self.operation_id {
                return Err(CellArtifactOwnerErrorV1::ReceiptOperationMismatch(
                    receipt.child_artifact_id,
                ));
            }
            if receipt.fence_digest != self.fence_digest {
                return Err(CellArtifactOwnerErrorV1::ReceiptFenceMismatch(
                    receipt.child_artifact_id,
                ));
            }
            if receipt.payload_digest != child.child_bundle_digest
                || receipt.encoded_size_bytes != child.encoded_size_bytes
                || receipt.predecessor_cas_head_digest != self.parent_bundle_digest
            {
                return Err(CellArtifactOwnerErrorV1::ReceiptPayloadMismatch(
                    receipt.child_artifact_id,
                ));
            }
            if next
                .insert(receipt.child_artifact_id.clone(), receipt)
                .is_some()
            {
                return Err(CellArtifactOwnerErrorV1::DuplicateChild(
                    child.artifact_id.clone(),
                ));
            }
        }
        if next.len() != expected.len() {
            return Err(CellArtifactOwnerErrorV1::ChildCount);
        }
        self.payload_receipts = next;
        self.state = CellArtifactPublicationStateV1::PayloadsDurable;
        Ok(())
    }

    /// Append child manifests to a cloned registry and replace the caller only
    /// after every event succeeds.  This is the in-memory equivalent of an
    /// atomic fenced registry commit; the host still must persist the snapshot
    /// and its independent current-head witness.
    pub fn commit_registry(
        &mut self,
        registry: &mut ArtifactRegistry,
    ) -> Result<CellArtifactRegistryReceiptV1, CellArtifactOwnerErrorV1> {
        if self.state != CellArtifactPublicationStateV1::PayloadsDurable {
            return Err(CellArtifactOwnerErrorV1::InvalidState);
        }
        if registry.snapshot().head_digest != self.expected_registry_head {
            return Err(CellArtifactOwnerErrorV1::RegistryHeadMismatch);
        }
        let parent = registry
            .manifest(&self.parent_artifact_id)
            .ok_or(CellArtifactOwnerErrorV1::ParentManifestMismatch)?;
        if parent.content_digest != self.parent_bundle_digest
            || !registry.is_eligible(&self.parent_artifact_id)
        {
            return Err(CellArtifactOwnerErrorV1::ParentManifestMismatch);
        }
        let registry_objective = parent.objective_digest;
        let mut staged = registry.clone();
        let mut event_receipts = Vec::with_capacity(self.children.len());
        for child in &self.children {
            let event_id = event_id(&self.operation_id, &child.artifact_id)?;
            let mut manifest = child.as_registry_manifest();
            // The compatibility index retains the parent's objective class;
            // the complete sidecar keeps the child's specialized task objective.
            manifest.objective_digest = registry_objective;
            let receipt = staged.append(ArtifactEvent::Register { event_id, manifest })?;
            event_receipts.push(receipt);
        }
        let head_digest = staged.snapshot().head_digest;
        let child_event_digests = event_receipts
            .iter()
            .map(|receipt| receipt.event_digest)
            .collect::<Vec<_>>();
        let receipt_digest = digest_registry_receipt(
            &self.operation_id,
            self.expected_registry_head,
            head_digest,
            &child_event_digests,
            staged.records().len(),
        );
        let result = CellArtifactRegistryReceiptV1 {
            operation_id: self.operation_id.clone(),
            predecessor_head_digest: self.expected_registry_head,
            head_digest,
            child_event_digests,
            records: staged.records().len(),
            receipt_digest,
        };
        *registry = staged;
        self.registry_receipt = Some(result.clone());
        self.state = CellArtifactPublicationStateV1::RegistryCommitted;
        Ok(result)
    }

    /// Confirm the exact immutable snapshot and current-head witness produced
    /// by the existing artifact storage/owner path before acknowledgement.
    /// Signing-key verification remains `LearningArtifactOwnerHost` work.
    pub fn record_registry_durable(
        &mut self,
        snapshot: RegistrySnapshotReceipt,
        witness: &RegistryHeadWitnessV1,
        requirement: &RegistryHeadRequirementV1,
        witness_receipt: RegistryHeadWitnessReceipt,
    ) -> Result<(), CellArtifactOwnerErrorV1> {
        if self.state != CellArtifactPublicationStateV1::RegistryCommitted {
            return Err(CellArtifactOwnerErrorV1::InvalidState);
        }
        let registry = self
            .registry_receipt
            .as_ref()
            .ok_or(CellArtifactOwnerErrorV1::InvalidState)?;
        let validated = crate::validate_registry_head_witness(witness, requirement)
            .map_err(|_| CellArtifactOwnerErrorV1::DurabilityReceiptMismatch)?;
        if snapshot.binding != self.fence_digest
            || snapshot.head_digest != registry.head_digest
            || snapshot.records != registry.records
            || snapshot.file_digest.is_zero()
            || witness.head_digest != registry.head_digest
            || witness.predecessor_head_digest != self.expected_registry_head
            || witness_receipt.binding != self.fence_digest
            || witness_receipt.witness_digest != validated.witness_digest
            || witness_receipt.file_digest.is_zero()
        {
            return Err(CellArtifactOwnerErrorV1::DurabilityReceiptMismatch);
        }
        self.state = CellArtifactPublicationStateV1::RegistryDurable;
        Ok(())
    }

    pub fn acknowledge(
        &mut self,
    ) -> Result<CellArtifactPublicationReceiptV1, CellArtifactOwnerErrorV1> {
        if self.state != CellArtifactPublicationStateV1::RegistryDurable {
            return Err(CellArtifactOwnerErrorV1::InvalidState);
        }
        let registry = self
            .registry_receipt
            .clone()
            .ok_or(CellArtifactOwnerErrorV1::InvalidState)?;
        let mut cas_receipt_digests = self
            .payload_receipts
            .values()
            .map(|receipt| receipt.receipt_digest)
            .collect::<Vec<_>>();
        cas_receipt_digests.sort_unstable();
        self.state = CellArtifactPublicationStateV1::Acknowledged;
        let receipt_digest = digest_publication_receipt(
            &self.operation_id,
            self.split_digest,
            self.fence_digest,
            &registry,
            &cas_receipt_digests,
            self.state,
        );
        Ok(CellArtifactPublicationReceiptV1 {
            operation_id: self.operation_id.clone(),
            split_digest: self.split_digest,
            fence_digest: self.fence_digest,
            registry,
            cas_receipt_digests,
            rollback_predecessor_id: self.rollback_predecessor_id.clone(),
            state: self.state,
            receipt_digest,
        })
    }

    /// Quarantine every child as one staged registry mutation.  The parent is
    /// intentionally preserved as rollback predecessor and is never silently
    /// revoked by this operation.
    pub fn quarantine_children(
        &mut self,
        registry: &mut ArtifactRegistry,
        evaluator_id: StableId,
        reason_digest: Digest32,
    ) -> Result<(), CellArtifactOwnerErrorV1> {
        if !matches!(
            self.state,
            CellArtifactPublicationStateV1::RegistryCommitted
                | CellArtifactPublicationStateV1::RegistryDurable
                | CellArtifactPublicationStateV1::Acknowledged
        ) {
            return Err(CellArtifactOwnerErrorV1::InvalidState);
        }
        if evaluator_id == self.operation_id || reason_digest.is_zero() {
            return Err(CellArtifactOwnerErrorV1::SelfEvaluate(
                self.operation_id.clone(),
            ));
        }
        let mut staged = registry.clone();
        for child in &self.children {
            let event = ArtifactEvent::Quarantine(StateChange {
                event_id: event_id(
                    &self.operation_id,
                    &format_id("quarantine", &child.artifact_id)?,
                )?,
                artifact_id: child.artifact_id.clone(),
                evaluator_id: evaluator_id.clone(),
                reason_digest,
            });
            staged.append(event)?;
        }
        *registry = staged;
        self.state = CellArtifactPublicationStateV1::Quarantined;
        Ok(())
    }

    /// Mark the transaction rolled back after all children have been
    /// quarantined.  A rollback receipt always points at the immutable parent.
    pub fn rollback(&mut self) -> Result<StableId, CellArtifactOwnerErrorV1> {
        if self.state != CellArtifactPublicationStateV1::Quarantined {
            return Err(CellArtifactOwnerErrorV1::InvalidRollback(
                self.rollback_predecessor_id.clone(),
            ));
        }
        self.state = CellArtifactPublicationStateV1::RolledBack;
        Ok(self.rollback_predecessor_id.clone())
    }
}

#[path = "cell_split_digest.rs"]
mod digest;

use digest::digest_binding;
use digest::digest_fence;
use digest::digest_publication_receipt;
use digest::digest_registry_receipt;
use digest::event_id;
use digest::format_id;
use digest::push_id;
