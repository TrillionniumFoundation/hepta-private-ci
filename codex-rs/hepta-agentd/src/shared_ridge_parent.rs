//! Cold, current published-parent identity. This module never proves installation.
//! V1's actual g1 genesis and complete g2 source are still the only accepted chain.

use std::fs::File;
use std::sync::Arc;

use codex_hepta_intelligence::LoadedCellRidgeArtifactV2;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::AgentdSharedReplayHostV1;
use crate::SharedRidgeCellErrorV1;
use crate::SharedRidgeRestorePinV1;
use crate::shared_ridge_source::SharedRidgeSourceV1;

/// Identity from the actual durable Ledger and activated trust, never a sidecar.
#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct RidgeLedgerIdentityV2 {
    binding: Digest32,
    scope: Digest32,
    distribution: Digest32,
}

impl RidgeLedgerIdentityV2 {
    pub(crate) fn current(ledger: &LedgerWriter) -> Self {
        Self {
            binding: ledger.binding_digest(),
            scope: ledger.verifier().scope_digest(),
            distribution: ledger.trust_distribution_digest(),
        }
    }

    pub(crate) fn digest(&self) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.shared-ridge.ledger-identity.v2",
            self.binding.as_array(),
            self.scope.as_array(),
            self.distribution.as_array(),
        ])
    }
}

/// An actual owner-published g2 payload, loaded through the original V1 source
/// checks. Private fields cannot be minted from an ACK or an installed flag.
/// Retained identity is historical metadata: every continuation compilation
/// rechecks the real owners. This is not an installed-parent or fit capability.
pub struct CurrentPublishedRidgeParent {
    pub(crate) source: SharedRidgeSourceV1,
    pub(crate) memory_owner: Arc<CognitiveStore>,
    pub(crate) loaded: Option<LoadedCellRidgeArtifactV2>,
    pub(crate) head: CellHeadV1,
    pub(crate) manifest: ValidatedArtifactManifestV2,
    pub(crate) genesis_manifest: ValidatedArtifactManifestV2,
    pub(crate) ledger: RidgeLedgerIdentityV2,
    pub(crate) principal: Digest32,
}

impl CurrentPublishedRidgeParent {
    pub fn artifact_id(&self) -> &StableId {
        &self.manifest.manifest.artifact_id
    }

    pub fn head_digest(&self) -> Digest32 {
        self.head.head_digest()
    }

    pub fn generation(&self) -> Generation {
        self.head.generation()
    }

    pub fn source_dataset_digests(&self) -> &[Digest32] {
        &self.manifest.manifest.source_dataset_digests
    }
}

impl AgentdSharedReplayHostV1 {
    /// Read the actual published payload and all supported ancestry through
    /// load_ridge. Its g1 zero-prior, dataset-independent genesis checks remain
    /// mandatory; trained ancestors are not admitted by weakening that gate.
    /// Uses fixed-time direct-owner semantics, not a cross-store atomic fence.
    #[allow(
        clippy::too_many_arguments,
        reason = "retain independent current owners and actual file handles"
    )]
    pub async fn read_current_published_ridge_parent(
        &self,
        pin: &SharedRidgeRestorePinV1,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        request: &LearningArtifactPublishRequestV1,
        snapshot: File,
        payload: File,
        now: u64,
    ) -> Result<CurrentPublishedRidgeParent, SharedRidgeCellErrorV1> {
        let identity = RidgeLedgerIdentityV2::current(ledger);
        let model = self
            .load_ridge(pin, ledger, owner, request, snapshot, payload, now)
            .await?;
        let (source, mut loaded, _) = model.into_circuit_parts()?;
        let head = loaded.with_head(owner, now, CellHeadV1::clone)?;
        self.revalidate_ridge_source(&source, ledger, now).await?;
        if identity != RidgeLedgerIdentityV2::current(ledger) {
            return Err(SharedRidgeCellErrorV1::Binding("parent Ledger changed"));
        }
        Ok(CurrentPublishedRidgeParent {
            memory_owner: Arc::clone(self.ridge_memory_owner()),
            source,
            loaded: Some(loaded),
            head,
            manifest: request.admission.validated_manifest.clone(),
            genesis_manifest: pin.artifact.numerical.parent_manifest.clone(),
            ledger: identity,
            principal: pin.artifact.numerical.update.scope.principal_digest,
        })
    }

    pub(crate) async fn check_ridge_parent_current(
        &self,
        parent: &CurrentPublishedRidgeParent,
        loaded: &mut LoadedCellRidgeArtifactV2,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<(), SharedRidgeCellErrorV1> {
        if parent.ledger != RidgeLedgerIdentityV2::current(ledger) {
            return Err(SharedRidgeCellErrorV1::Binding("parent Ledger owner/scope"));
        }
        // Registry eligibility and a formerly valid manifest do not refresh the
        // time window of an ancestor. The supported V1 chain has exactly these
        // retained g1 and g2 manifests; current owner checks still follow.
        for retained in [&parent.genesis_manifest, &parent.manifest] {
            if validate_artifact_manifest_v2(retained.manifest.clone(), now)? != *retained {
                return Err(SharedRidgeCellErrorV1::Binding("parent manifest changed"));
            }
        }
        self.revalidate_ridge_source(&parent.source, ledger, now)
            .await?;
        loaded.with_head(owner, now, |head| {
            if head != &parent.head {
                return Err(SharedRidgeCellErrorV1::Binding("published parent payload"));
            }
            Ok(())
        })?
    }
}

/// A new-interface operation may temporarily let an existing helper restore the
/// loaded consumer. Every early return or cancelled future must still close it.
pub(crate) struct RidgeParentUseGuardV2<'a> {
    parent: &'a mut CurrentPublishedRidgeParent,
    committed: bool,
}

impl<'a> RidgeParentUseGuardV2<'a> {
    pub(crate) fn new(parent: &'a mut CurrentPublishedRidgeParent) -> Self {
        Self {
            parent,
            committed: false,
        }
    }

    pub(crate) fn parent(&mut self) -> &mut CurrentPublishedRidgeParent {
        self.parent
    }

    pub(crate) fn commit(mut self) {
        self.committed = true;
    }
}

impl Drop for RidgeParentUseGuardV2<'_> {
    fn drop(&mut self) {
        if !self.committed {
            self.parent.loaded.take();
        }
    }
}
