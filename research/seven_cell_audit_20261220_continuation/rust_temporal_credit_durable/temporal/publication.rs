//! Temporal completion to the existing Artifact owner, without selection or activation.
//! Source checks and publication are sequential observations, not a distributed transaction.

use codex_hepta_head_candidate_research::decode_head_v1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_source_admission_research::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::*;

#[path = "publication_lineage.rs"]
mod lineage;

#[path = "publication_consumer.rs"]
mod consumer;
pub use consumer::PublishedTemporalActionHeadV1;
pub use consumer::TemporalActionConsumerResultV1;
pub use consumer::TemporalActionConsumptionAdmissionV1;
pub use consumer::TemporalActionConsumptionAttemptV1;

pub const TEMPORAL_ACTION_PUBLICATION_PROFILE_V1: &str =
    "hepta.temporal-credit.native-action-publication.v1";

/// Original action interpretation must already be bound by the parent manifest.
/// Host build pins are descriptive until an independently issued request is used.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TemporalActionPublicationPinsV1 {
    pub artifact_id: StableId,
    pub parent_action_spec: CellActionHeadSpecV1,
    pub predecessor_closure: Vec<ValidatedArtifactManifestV2>,
    pub training_code_digest: Digest32,
    pub runtime_tuple_digest: Digest32,
    pub device_profile_digest: Digest32,
}

#[derive(Debug)]
pub enum TemporalActionPublicationErrorV1 {
    Binding(&'static str),
    Training(CellHeadTrainingErrorV1),
    Source(SourceAdmissionErrorV1),
    Head(CellActionHeadErrorV1),
    Manifest(ArtifactClosureError),
    Owner(LearningArtifactOwnerServiceError),
}
impl std::fmt::Display for TemporalActionPublicationErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for TemporalActionPublicationErrorV1 {}
type Error = TemporalActionPublicationErrorV1;

fn require_original_registry_prefix(
    original: RegistrySnapshotReceipt,
    current: &VerifiedCurrentRegistryViewV1,
) -> Result<(), Error> {
    if current.receipt().binding != original.binding
        || current.receipt().records < original.records
        || original.records == 0
        || current
            .registry()
            .records()
            .get(original.records - 1)
            .map(|record| record.chain_digest)
            != Some(original.head_digest)
    {
        return Err(Error::Binding("original registry prefix"));
    }
    Ok(())
}

/// Actual source consumers supplied by the host. No constructor issues authority.
pub struct TemporalActionPublicationSourceV1<'a, A: TemporalCreditAuthorizationOwnerV1> {
    pub bundles: &'a CellParameterBundleOwnerV1,
    pub loaded_parent: &'a mut RevalidatingCandidate,
    pub authorization: &'a mut A,
}

/// Preserve the writer result and exact historical ACK independently of postchecks.
/// Even a failed publication call can have an ACK; neither postcheck grants use.
#[derive(Debug)]
pub struct TemporalActionPublicationAttemptV1 {
    pub publication_attempted: bool,
    pub publication: Result<ArtifactPublicationReceiptV1, Error>,
    pub historical_ack:
        Result<Option<ArtifactPublicationReceiptV1>, LearningArtifactOwnerServiceError>,
    pub source_postcheck: Option<Result<AdmittedHeadSourceReceiptV1, Error>>,
    pub artifact_postcheck: Option<Result<RegistrySnapshotReceipt, Error>>,
    pub authority: AuthorityPosture,
}

/// Private construction requires the original durable completion and real codecs.
/// This is a publication candidate, not an evaluation qualification or live policy.
pub struct PreparedTemporalActionHeadPublicationV1 {
    pins: TemporalActionPublicationPinsV1,
    handoff: ScalarCreditHeadHandoffV1,
    admission: TemporalCreditAdmissionV1,
    completion: ScalarCreditCompletionV1,
    binding: CellActionHeadBindingV1,
    lineage: lineage::Lineage,
}

impl<W: AnchorWitnessStore> TemporalCreditJournalV1<W> {
    pub fn prepare_action_publication(
        &mut self,
        handoff_binding: &ScalarCreditHandoffBindingV1,
        samples: &[ScalarCreditEvaluationSampleV1],
        pins: TemporalActionPublicationPinsV1,
    ) -> Result<PreparedTemporalActionHeadPublicationV1, Error> {
        if !(5..=64).contains(&pins.parent_action_spec.source_input_width)
            || [
                pins.training_code_digest,
                pins.runtime_tuple_digest,
                pins.device_profile_digest,
            ]
            .into_iter()
            .any(Digest32::is_zero)
        {
            return Err(Error::Binding("action publication profile"));
        }
        let handoff = self
            .read_candidate_handoff(handoff_binding, samples)
            .map_err(Error::Training)?;
        let TemporalCreditStatusV1::Completed {
            admission,
            completion,
        } = self.readback().map_err(Error::Training)?
        else {
            return Err(Error::Binding("original completed temporal candidate"));
        };
        let material = &admission.material;
        let parent = decode_head_v1(&material.payload, material.source.source_payload_digest)
            .map_err(|_| Error::Binding("original parent bytes"))?;
        let parent_native = CellHeadArtifactV1::from_head(parent)
            .to_bytes()
            .map_err(|_| Error::Binding("parent native interpretation"))?;
        let parent_model = FrozenCellActionHeadV1::from_activation_identity_bytes(
            &parent_native,
            pins.parent_action_spec.clone(),
        )
        .map_err(Error::Head)?;
        let lineage = lineage::Lineage::bind(&pins, material, parent_model.binding(), &handoff)?;
        let mut spec = pins.parent_action_spec.clone();
        spec.artifact_digest = handoff.native_payload_digest;
        let candidate_model =
            FrozenCellActionHeadV1::from_activation_identity_bytes(&handoff.native_payload, spec)
                .map_err(Error::Head)?;
        Ok(PreparedTemporalActionHeadPublicationV1 {
            pins,
            handoff,
            admission: *admission,
            completion: *completion,
            binding: candidate_model.binding().clone(),
            lineage,
        })
    }
}

impl PreparedTemporalActionHeadPublicationV1 {
    pub fn binding(&self) -> &CellActionHeadBindingV1 {
        &self.binding
    }
    pub fn payload(&self) -> &[u8] {
        &self.handoff.native_payload
    }

    /// Unsigned exact proposal for the actual Artifact owner and its issuer.
    pub fn manifest(&self, created_at: u64, expires_at: u64) -> LearningArtifactManifestV2 {
        LearningArtifactManifestV2 {
            artifact_id: self.pins.artifact_id.clone(),
            kind: ArtifactKind::Policy,
            generation: self.binding.head_generation,
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: self.lineage.datasets.clone(),
            lineage_digests: self.lineage.digests.clone(),
            predecessor_ids: vec![self.lineage.parent.manifest.artifact_id.clone()],
            rollback_predecessor: None,
            bytes_digest: self.handoff.native_payload_digest,
            encoded_size_bytes: self.payload().len() as u64,
            training_code_digest: self.pins.training_code_digest,
            runtime_tuple_digest: self.pins.runtime_tuple_digest,
            device_profile_digest: self.pins.device_profile_digest,
            objective_class_digest: self.lineage.parent.manifest.objective_class_digest,
            compatibility_digest: self.binding.binding_digest,
            schema_profile_digest: Digest32::of_bytes(
                TEMPORAL_ACTION_PUBLICATION_PROFILE_V1.as_bytes(),
            ),
            normalization_digest: self.binding.spec.source_profile_digest,
            producer_id: self.handoff.owners.training_owner_id.clone(),
            created_at,
            expires_at,
        }
    }

    fn require_source<W: AnchorWitnessStore, A: TemporalCreditAuthorizationOwnerV1>(
        &self,
        journal: &mut TemporalCreditJournalV1<W>,
        source: &mut TemporalActionPublicationSourceV1<'_, A>,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<AdmittedHeadSourceReceiptV1, Error> {
        if journal.owners != self.handoff.owners
            || journal.readback().map_err(Error::Training)?
                != (TemporalCreditStatusV1::Completed {
                    admission: Box::new(self.admission.clone()),
                    completion: Box::new(self.completion.clone()),
                })
        {
            return Err(Error::Binding("original attempt changed"));
        }
        let material = &self.admission.material;
        let usage = TemporalCreditUseV1 {
            owners: &self.handoff.owners,
            material,
            digest: self.admission.use_digest,
        };
        let auth = source
            .authorization
            .read_source_use(&usage)
            .map_err(Error::Training)?;
        crate::training_wire::validate_auth(
            &self.handoff.owners,
            material,
            usage.digest(),
            &auth,
            /*source*/ true,
        )
        .map_err(Error::Training)?;
        let current = owner.current_registry_view(now).map_err(Error::Owner)?;
        owner
            .revalidate_current_registry_view(&current, now)
            .map_err(Error::Owner)?;
        require_original_registry_prefix(material.source.registry_receipt, &current)?;
        self.lineage.require_current(owner, &current, now)?;
        with_admitted_scalar_credit_v1(
            ScalarCreditSourceOwnersV1 {
                bundles: source.bundles,
                artifacts: owner,
                head_manifest: &self.lineage.parent,
            },
            source.loaded_parent,
            ScalarCreditOperationV1 {
                scope: &material.request.scope,
                source_frontier: material.request.source_frontier,
                contract: material.contract,
                parameter: material.parameter,
                rows: &material.rows,
            },
            now,
            |observed, _port| {
                // Publishing a child legitimately advances CURRENT. Preserve the historical
                // material. The original storage binding and chain prefix were checked
                // independently above; a newly loaded cache cannot replace that history.
                // Compare the remaining invariants and return the fresh observation.
                let mut comparable = observed.clone();
                comparable.registry_receipt = material.source.registry_receipt;
                if comparable != material.source {
                    return Err(Error::Binding("original current source"));
                }
                Ok(observed.clone())
            },
        )
        .map_err(Error::Source)?
    }

    fn require_artifact(
        &self,
        owner: &LearningArtifactOwnerService,
        manifest: &ValidatedArtifactManifestV2,
        now: u64,
    ) -> Result<RegistrySnapshotReceipt, Error> {
        let current = owner.current_registry_view(now).map_err(Error::Owner)?;
        owner
            .revalidate_current_registry_view(&current, now)
            .map_err(Error::Owner)?;
        self.lineage.require_current(owner, &current, now)?;
        if owner
            .withdrawal_registry()
            .admit_manifest(manifest.manifest.clone(), now)
            .map_err(Error::Manifest)?
            != *manifest
            || current.registry().manifest(&manifest.manifest.artifact_id)
                != Some(&lineage::projection(manifest))
            || !current
                .registry()
                .is_eligible(&manifest.manifest.artifact_id)
        {
            return Err(Error::Binding("current candidate publication"));
        }
        Ok(current.receipt())
    }

    /// The host supplies a previously issued exact request and its actual clock.
    /// No signer, writer lease, selection, activation or model-update grant is made.
    /// Source precheck -> writer -> two postchecks are not an atomic transaction.
    pub fn publish<W: AnchorWitnessStore, A: TemporalCreditAuthorizationOwnerV1>(
        &self,
        journal: &mut TemporalCreditJournalV1<W>,
        source: &mut TemporalActionPublicationSourceV1<'_, A>,
        owner: &mut LearningArtifactOwnerService,
        mut request: LearningArtifactPublishRequestV1,
        mut clock_seconds: impl FnMut() -> Result<u64, Error>,
    ) -> Result<TemporalActionPublicationAttemptV1, Error> {
        let manifest = request.admission.validated_manifest.clone();
        let value = &manifest.manifest;
        if validate_artifact_manifest_v2(value.clone(), value.created_at)
            .map_err(Error::Manifest)?
            != manifest
            || value != &self.manifest(value.created_at, value.expires_at)
            || request.payload.as_slice() != self.payload()
        {
            return Err(Error::Binding("exact issued publication request"));
        }
        let precheck =
            clock_seconds().and_then(|now| self.require_source(journal, source, owner, now));
        if let Err(error) = precheck {
            return Ok(TemporalActionPublicationAttemptV1 {
                publication_attempted: false,
                publication: Err(error),
                historical_ack: owner.acknowledged_publication_receipt(&request),
                source_postcheck: None,
                artifact_postcheck: None,
                authority: AuthorityPosture::DENY_ALL,
            });
        }
        request.now = match clock_seconds() {
            Ok(now) => now,
            Err(error) => {
                return Ok(TemporalActionPublicationAttemptV1 {
                    publication_attempted: false,
                    publication: Err(error),
                    historical_ack: owner.acknowledged_publication_receipt(&request),
                    source_postcheck: None,
                    artifact_postcheck: None,
                    authority: AuthorityPosture::DENY_ALL,
                });
            }
        };
        let publication = owner.publish(request.clone()).map_err(Error::Owner);
        let historical_ack = owner.acknowledged_publication_receipt(&request);
        // Do not short-circuit or erase an ACK when either observation fails.
        let source_postcheck =
            clock_seconds().and_then(|now| self.require_source(journal, source, owner, now));
        let artifact_postcheck =
            clock_seconds().and_then(|now| self.require_artifact(owner, &manifest, now));
        Ok(TemporalActionPublicationAttemptV1 {
            publication_attempted: true,
            publication,
            historical_ack,
            source_postcheck: Some(source_postcheck),
            artifact_postcheck: Some(artifact_postcheck),
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

#[cfg(test)]
#[path = "publication_tests.rs"]
mod tests;
