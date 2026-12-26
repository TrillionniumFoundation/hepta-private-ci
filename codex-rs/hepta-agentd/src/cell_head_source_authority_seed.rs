//! A closed known-configuration seed, not a generation-number origin claim.
use super::*;
use crate::CellHeadParentUseEntryV1;
use crate::CellHeadParentUseOriginV1;
use codex_hepta_neuron::CellActionHeadSpecV1;
use serde::Deserialize;
use serde::Serialize;

const BASELINE_SHA: &str = "85faff104332293e0db9ae604f5422729088c3bf0cca5535cad5144af134388b";
const SOURCE_PROFILE: [u8; 32] = [
    98, 218, 218, 49, 120, 137, 95, 125, 84, 77, 68, 196, 137, 185, 147, 133, 3, 222, 209, 179, 29,
    187, 92, 171, 23, 201, 86, 117, 3, 85, 241, 41,
];

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct BaselineIdentity {
    pub manifest_digest: [u8; 32],
    acknowledgement_digest: [u8; 32],
    storage_binding: [u8; 32],
    trust_digest: [u8; 32],
}

/// Only actual first strict completion + current ParentUse + fixed baseline ACK
/// can create this witness. The fixed canonical bytes have no fitted weights.
/// It is not Clone/Deserialize, a general genesis attestation, or a lease.
pub struct CellHeadSingleSourceSeedV1 {
    pub(super) origin: CellHeadParentUseOriginV1,
    pub(super) baseline: BaselineIdentity,
    pub(super) first_manifest: [u8; 32],
}

pub(super) fn verify_baseline(
    owner: &LearningArtifactOwnerService,
    original: &LearningArtifactPublishRequestV1,
    baseline: &ValidatedArtifactManifestV2,
    clock: &dyn AuthorityClock,
    current_head: Digest32,
) -> Result<BaselineIdentity, Error> {
    let digest: Digest32 = BASELINE_SHA
        .parse()
        .map_err(|_| Error::Binding("fixed baseline digest"))?;
    let value = &baseline.manifest;
    let expected_lineage = [digest, Digest32::of_bytes(b"frozen-authored-configuration")];
    if original.admission.validated_manifest != *baseline
        || Digest32::of_bytes(&original.payload) != digest
        || original.payload.len() != 572
        || value.bytes_digest != digest
        || value.encoded_size_bytes != 572
        || value.kind != ArtifactKind::Policy
        || value.generation.get() != 1
        || value.provenance_mode != ProvenanceModeV1::DatasetDerived
        || !value.predecessor_ids.is_empty()
        || value.rollback_predecessor.is_some()
        || value.source_dataset_digests
            != [Digest32::of_bytes(
                b"authored-genesis-configuration-dataset",
            )]
        || value.lineage_digests.len() != 2
        || expected_lineage
            .iter()
            .any(|d| !value.lineage_digests.contains(d))
        || value.training_code_digest != Digest32::of_bytes(b"constant-genesis-constructor-no-fit")
        || value.schema_profile_digest != Digest32::of_bytes(b"cell-head-affine-q24-v1")
        || value.normalization_digest != Digest32::from_array(SOURCE_PROFILE)
    {
        return Err(Error::Binding(
            "unsupported initial configuration or inherited baseline",
        ));
    }
    let canonical = CellHeadArtifactV1::from_bytes(&original.payload)
        .map_err(|_| Error::Binding("canonical fixed baseline bytes"))?;
    if canonical
        .to_bytes()
        .map_err(|_| Error::Binding("fixed baseline encoding"))?
        != original.payload
    {
        return Err(Error::Binding("noncanonical fixed baseline bytes"));
    }
    let expected = FrozenCellActionHeadV1::from_activation_identity_bytes(
        &original.payload,
        CellActionHeadSpecV1 {
            artifact_digest: digest,
            source_profile_digest: Digest32::from_array(SOURCE_PROFILE),
            source_input_width: 14,
            candidate_ids: vec![
                StableId::new("route:a").map_err(|_| Error::Binding("fixed first action"))?,
                StableId::new("route:b").map_err(|_| Error::Binding("fixed second action"))?,
            ],
        },
    )?;
    if value.compatibility_digest != expected.binding().binding_digest {
        return Err(Error::Binding("fixed baseline complete interpretation"));
    }
    let receipt = owner
        .acknowledged_publication_receipt(original)?
        .ok_or(Error::Binding("fixed baseline has no actual durable ACK"))?;
    let now = clock.now_unix_ms()? / 1000;
    let current = owner.current_registry_view(now)?;
    owner.revalidate_current_registry_view(&current, now)?;
    if !owner.status(now).ready
        || current.receipt().head_digest != current_head
        || current.registry().manifest(&value.artifact_id) != Some(&lineage::projection(baseline))
        || !current.registry().is_eligible(&value.artifact_id)
        || !current
            .registry()
            .records()
            .iter()
            .any(|v| v.chain_digest == receipt.registry_head_digest)
        || validate_artifact_manifest_v2(value.clone(), now)? != *baseline
        || owner
            .withdrawal_registry()
            .admit_manifest(value.clone(), now)?
            != *baseline
    {
        return Err(Error::Binding("fixed baseline current owner/ACK/ancestor"));
    }
    let ack = serde_json::to_vec(&(
        "hepta.cell-head.source-authority.fixed-baseline-ack.v1",
        receipt.operation_id.as_str(),
        receipt.admission_digest.into_array(),
        receipt.registry_head_digest.into_array(),
        receipt.witness_digest.into_array(),
        receipt.state_digest.into_array(),
        receipt.acknowledged_at,
    ))
    .map_err(|_| Error::Binding("fixed baseline ACK identity"))?;
    Ok(BaselineIdentity {
        manifest_digest: baseline.manifest_digest.into_array(),
        acknowledgement_digest: Digest32::of_bytes(&ack).into_array(),
        storage_binding: original.signed_current_head.binding.into_array(),
        trust_digest: owner.trust_digest().into_array(),
    })
}

impl CellHeadPublishedShadowV1 {
    /// This deliberately accepts only the first fit of the fixed configuration
    /// profile. Re-numbering another model or supplying only generation two is
    /// insufficient. The actual original journal and baseline ACK are required.
    pub fn observe_single_source_seed<W: AnchorWitnessStore>(
        &mut self,
        source: &CellHeadParentUseEntryV1<'_>,
        journal: &mut CellHeadSourceSetTrainingJournalV1<W>,
        original_work: &CellUpdateRequestV1,
        baseline_request: &LearningArtifactPublishRequestV1,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        request: &CellHeadParentReadRequestV1,
        persist_admission: impl FnOnce(&CellHeadParentUseAdmissionV1) -> Result<(), Error>,
    ) -> Result<CellHeadDerivedParentAttemptV1<Result<CellHeadSingleSourceSeedV1, Error>>, Error>
    {
        let candidate = &self.published.candidate;
        if candidate.artifact.head().generation().get() != 2
            || candidate.pins.predecessor_closure.len() != 1
            || candidate.source_authority_root.is_some()
        {
            return Err(Error::Binding("single-source first-completion profile"));
        }
        let pins = candidate.pins.clone();
        let first_manifest = self.published.manifest.manifest_digest.into_array();
        let original_use = candidate.use_digest;
        self.with_derived_parent(source, owner, clock, request, persist_admission, |parent| {
            source.check_current()?;
            journal.with_completed_readback(original_work, |usage, completion| {
                source.require_completed(
                    parent.binding().spec.artifact_digest,
                    parent.binding().binding_digest,
                    original_use,
                )?;
                let first = CompletedCellHeadPublicationV1::from_completion(
                    pins.clone(),
                    original_work,
                    usage,
                    completion,
                )?;
                let baseline = &pins.predecessor_closure[0];
                if first.artifact != *parent.artifact()
                    || first.binding != *parent.binding()
                    || first.use_digest != original_use
                    || usage
                        .inputs()
                        .parent
                        .to_bytes()
                        .map_err(|_| Error::Binding("first baseline bytes"))?
                        != baseline_request.payload
                    || usage.inputs().binding.binding_digest
                        != baseline.manifest.compatibility_digest
                    || usage.inputs().binding.spec.artifact_digest != baseline.manifest.bytes_digest
                    || baseline.manifest.producer_id != usage.owners().training_owner_id
                {
                    return Err(Error::Binding(
                        "actual first strict completion or configuration binding",
                    ));
                }
                let baseline = verify_baseline(
                    owner,
                    baseline_request,
                    baseline,
                    clock,
                    source.current_head(),
                )?;
                source.check_current()?;
                Ok(CellHeadSingleSourceSeedV1 {
                    origin: source.inherited_origin()?.clone(),
                    baseline,
                    first_manifest,
                })
            })?
        })
    }
}
