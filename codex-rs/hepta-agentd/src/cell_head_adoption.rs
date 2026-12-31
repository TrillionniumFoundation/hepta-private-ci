//! Explicit head-only adoption through the real in-process bundle/state owners.
//! Publication and independent selection are prerequisites, not adoption rights.
//! The trusted host supplies both mutable owners and the complete independently
//! admitted successor runtime/calibration. No quality or effect grant is created.
use std::time::{SystemTime, UNIX_EPOCH};
use codex_hepta_learning_artifacts::{ArtifactSelectionError, ArtifactSelectionVerifierV1, CasArtifactRefV1,
    CellArtifactManifestV1, CellBundlePredecessorV1, CellComponentModeV1,
    CellParameterBundleErrorV1, CellParameterBundleOwnerV1, CellParameterBundlePublishRequestV1,
    CellParameterBundleReceiptV1, CellParameterBundleV1, LearningArtifactOwnerService,
    LearningArtifactOwnerServiceError, SignedArtifactSelectionV1};
use codex_hepta_memory::{CognitiveStore, CognitiveStoreError, SharedExperiencePurposeV1, SharedExperienceUseV1};
use codex_hepta_neuron::{CellDefinitionAdoptionReceiptV1, CellDefinitionAdoptionV1,
    CellExecutionError, CellPartitionOwnerV1, CellStateOwnerV1, PreparedCellHeadUpdateV1};
use codex_hepta_types::{AuthorityPosture, StableId};
use crate::{CellHeadPublicationErrorV1, LoadedPublishedCellHeadV1};

#[path = "cell_head_adoption_binding.rs"]
mod binding;
#[path = "cell_head_adoption_use.rs"]
mod prediction;
#[path = "cell_head_adoption_session.rs"]
mod session;
pub use prediction::CurrentAdoptedCellHeadV1;
pub use session::PublishedCellHeadAdoptionOwnerV1;

#[derive(Debug, thiserror::Error)]
pub enum CellHeadAdoptionErrorV1 {
    #[error("cell head adoption binding: {0}")]
    Binding(&'static str),
    #[error("published head: {0}")]
    Head(#[from] CellHeadPublicationErrorV1),
    #[error("artifact owner: {0}")]
    Owner(#[from] LearningArtifactOwnerServiceError),
    #[error("head selection: {0}")]
    Selection(#[from] ArtifactSelectionError),
    #[error("bundle owner: {0}")]
    Bundle(#[from] CellParameterBundleErrorV1),
    #[error("state owner: {0}")]
    State(#[from] CellExecutionError),
    #[error("original replay source: {0}")]
    Source(#[from] CognitiveStoreError),
    #[error("host wall clock is unavailable")]
    Clock,
}
use CellHeadAdoptionErrorV1 as E;

/// Explicit new operation/record identities, never authority credentials.
pub struct CellHeadAdoptionIdsV1 {
    pub operation_id: StableId,
    pub bundle_id: StableId,
    pub child_id: StableId,
    pub manifest_id: StableId,
}

/// The trusted host admits this exact update/source relation; the Native adapter
/// supplies its original sealed Replay. This does not grant adoption authority.
pub struct CellHeadAdoptionAdmissionV1<'a> {
    pub transition: &'a CellDefinitionAdoptionV1,
    pub source_owner: &'a CognitiveStore,
    pub source_use: &'a SharedExperienceUseV1,
}

pub struct PreparedPublishedCellHeadAdoptionV1 {
    binding: binding::Binding,
    update: PreparedCellHeadUpdateV1,
    bundle_request: CellParameterBundlePublishRequestV1,
    expected_bundle_receipt: CellParameterBundleReceiptV1,
}

/// Readback from both actual in-process owners. This is historical DENY_ALL
/// evidence; each next use rechecks the live state, bundle and artifact owners.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadAdoptionReceiptV1 {
    binding: binding::Binding,
    bundle: CellParameterBundleV1,
    bundle_receipt: CellParameterBundleReceiptV1,
    state_receipt: CellDefinitionAdoptionReceiptV1,
}
impl CellHeadAdoptionReceiptV1 {
    pub fn bundle_receipt(&self) -> &CellParameterBundleReceiptV1 { &self.bundle_receipt }
    pub fn state_receipt(&self) -> &CellDefinitionAdoptionReceiptV1 { &self.state_receipt }
    pub fn successor_bundle(&self) -> &CellParameterBundleV1 { &self.bundle }
    pub const fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
}

impl PreparedPublishedCellHeadAdoptionV1 {
    pub fn prepare(
        artifacts: &LearningArtifactOwnerService,
        bundles: &CellParameterBundleOwnerV1,
        heads: (&mut LoadedPublishedCellHeadV1, &mut LoadedPublishedCellHeadV1),
        selection: (&ArtifactSelectionVerifierV1, &SignedArtifactSelectionV1),
        update: &PreparedCellHeadUpdateV1,
        ids: CellHeadAdoptionIdsV1,
    ) -> Result<Self, E> {
        if [&ids.operation_id, &ids.bundle_id, &ids.child_id, &ids.manifest_id]
            .iter().any(|id| id.as_str().len() > 1024)
        { return Err(E::Binding("bounded adoption identities")); }
        let (binding, readback) = binding::Binding::capture(
            artifacts, bundles, heads, selection, update, now_ms()?,
        )?;
        let mut bundle = binding.bundle.clone();
        bundle.bundle_id = ids.bundle_id;
        bundle.identity.child_id = ids.child_id;
        bundle.identity.generation = binding.bundle.identity.generation.next()
            .map_err(|_| E::Binding("bundle generation exhausted"))?;
        bundle.parent_predecessor = Some(CellBundlePredecessorV1 {
            bundle_id: binding.bundle.bundle_id.clone(),
            bundle_digest: binding.bundle.bundle_digest,
            generation: binding.bundle.identity.generation,
            lineage_digest: binding.bundle.identity.lineage_digest,
        });
        bundle.rollback_target = None;
        bundle.adapter.mode = CellComponentModeV1::Cloned;
        bundle.adapter.source_artifact_digest = Some(bundle.adapter.artifact.content_digest);
        // In this existing schema Reinitialized means fresh artifact bytes, not
        // random weights. Training lineage stays in the actual published head.
        bundle.head.mode = CellComponentModeV1::Reinitialized;
        bundle.head.source_artifact_digest = None;
        let manifest = &binding.successor_manifest;
        bundle.head.artifact = CasArtifactRefV1 {
            artifact_id: manifest.manifest.artifact_id.clone(),
            content_digest: manifest.manifest.bytes_digest,
            manifest_digest: manifest.manifest_digest,
            compatibility_digest: manifest.manifest.compatibility_digest,
            encoded_size_bytes: manifest.manifest.encoded_size_bytes,
        };
        bundle.head.compatibility_digest = bundle.head.artifact.compatibility_digest;
        bundle.artifact_manifest = CellArtifactManifestV1::from_entries(ids.manifest_id,
            vec![bundle.shared_base.clone(), bundle.adapter.artifact.clone(), bundle.head.artifact.clone()])?;
        bundle.seal()?;
        let bundle_request = CellParameterBundlePublishRequestV1 {
            operation_id: ids.operation_id, expected_head_digest: binding.bundle_head, bundle,
        };
        // Preflight through the existing owner on an isolated value. This is
        // only an expected receipt until the original mutable owner is installed.
        let expected_bundle_receipt = bundles.clone().publish(bundle_request.clone())?;
        readback.revalidate(artifacts, selection, now_ms()?)?;
        Ok(Self { binding, update: update.clone(), bundle_request, expected_bundle_receipt })
    }

    pub fn successor_bundle(&self) -> &CellParameterBundleV1 { &self.bundle_request.bundle }

    /// The host holds explicit mutation authority for these two owners. It must
    /// authenticate the exact source relation and independent calibration admission;
    /// neither a publication ACK nor the loading selector grants those rights.
    ///
    /// All validation/allocation precedes the two local memory installations.
    /// Real Memory reads precede commit. No Artifact/Memory write is part of
    /// this operation. An already published
    /// head remains published if adoption fails; there is no distributed rollback.
    pub async fn adopt(
        &self,
        artifacts: &LearningArtifactOwnerService,
        owners: (&mut CellParameterBundleOwnerV1, &mut CellPartitionOwnerV1),
        heads: (&mut LoadedPublishedCellHeadV1, &mut LoadedPublishedCellHeadV1),
        selection: (&ArtifactSelectionVerifierV1, &SignedArtifactSelectionV1),
        admission: CellHeadAdoptionAdmissionV1<'_>,
    ) -> Result<CellHeadAdoptionReceiptV1, E> {
        let transition = admission.transition;
        let source = admission.source_use;
        if admission.source_owner.owner_agent_id() != source.owner_id()
            || source.consumer().agent_id().as_str() != transition.expected.scope.agent_id.as_str()
            || !matches!(source.purpose(), SharedExperiencePurposeV1::Replay {
                artifact_consumer, ..
            } if artifact_consumer == source.consumer().agent_id())
        {
            return Err(E::Binding("actual source owner, consumer and Replay purpose"));
        }
        admission.source_owner.revalidate_shared_experience(source).await?;
        let (bundles, state) = owners;
        let (source_head, successor_head) = heads;
        let (current, _) = binding::Binding::capture(
            artifacts, bundles, (&mut *source_head, &mut *successor_head), selection, &self.update, now_ms()?,
        )?;
        if current != self.binding || transition.operation_id != self.bundle_request.operation_id {
            return Err(E::Binding("original prepared owner relation changed"));
        }
        self.binding.require_definitions(transition, &self.bundle_request.bundle, &self.update)?;
        state.require_writable(&transition.expected.scope)?;
        if state.snapshot(&transition.expected.scope)? != transition.expected {
            return Err(E::Binding("state no longer at original predecessor"));
        }
        let mut staged_bundles = bundles.clone();
        let bundle_receipt = staged_bundles.publish(self.bundle_request.clone())?;
        if bundle_receipt != self.expected_bundle_receipt {
            return Err(E::Binding("original bundle append changed"));
        }
        let prepared_state = state.prepare_successor_and_reset(transition)?;
        let binding = self.binding.clone();
        let bundle = self.bundle_request.bundle.clone();
        // Keep the actual state partition exclusive across the final real
        // source read, then reread CURRENT and check time after all I/O.
        admission.source_owner.revalidate_shared_experience(source).await?;
        let (final_binding, readback) = binding::Binding::capture(
            artifacts, bundles, (&mut *source_head, &mut *successor_head), selection, &self.update, now_ms()?,
        )?;
        if final_binding != self.binding {
            return Err(E::Binding("actual owner relation changed during source read"));
        }
        let now = now_ms()?;
        readback.revalidate(artifacts, selection, now)?;
        source.revalidate_time_window(i64::try_from(now / 1000).map_err(|_| E::Clock)?)?;
        let state_receipt = prepared_state.commit();
        *bundles = staged_bundles;
        Ok(CellHeadAdoptionReceiptV1 { binding, bundle, bundle_receipt, state_receipt })
    }

    /// Query original history only; this never installs or reactivates anything.
    /// Return the original adoption receipt after both owner histories agree.
    /// A one-sided record is an explicit incomplete outcome, not success.
    pub fn acknowledged_receipt(
        &self,
        bundles: &CellParameterBundleOwnerV1,
        state: &CellPartitionOwnerV1,
        transition: &CellDefinitionAdoptionV1,
    ) -> Result<Option<CellHeadAdoptionReceiptV1>, E> {
        self.binding.require_definitions(transition, &self.bundle_request.bundle, &self.update)?;
        if transition.operation_id != self.bundle_request.operation_id {
            return Err(E::Binding("original operation"));
        }
        let state_receipt = state.acknowledged_definition_adoption(
            &transition.expected.scope, &transition.operation_id, transition.digest()?,
        )?;
        let bundle_receipt = bundles.replay_receipt(&self.expected_bundle_receipt);
        match (state_receipt, bundle_receipt) {
            (Some(state), Ok(mut bundle)) => {
                // replay_receipt has checked every immutable field against the
                // actual journal. Its disposition describes this readback;
                // adoption history retains the original append disposition.
                bundle.disposition = self.expected_bundle_receipt.disposition;
                Ok(Some(CellHeadAdoptionReceiptV1 {
                    binding: self.binding.clone(), bundle: self.bundle_request.bundle.clone(),
                    bundle_receipt: bundle, state_receipt: state,
                }))
            },
            (None, Err(CellParameterBundleErrorV1::ReceiptMismatch))
                if !bundles.records().iter().any(|b| b.bundle_id == self.bundle_request.bundle.bundle_id) => Ok(None),
            (Some(_), Err(_)) | (None, Ok(_)) | (None, Err(_)) => {
                Err(E::Binding("incomplete or conflicting local cutover history"))
            }
        }
    }
}

fn now_ms() -> Result<u64, E> {
    u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)
        .map_err(|_| E::Clock)?.as_millis()).map_err(|_| E::Clock)
}
