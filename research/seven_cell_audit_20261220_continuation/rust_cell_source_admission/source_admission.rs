//! Consume an A1 HEPTACH1 head only inside real owner CURRENT revalidation.
use codex_hepta_head_candidate_research::ActionWeightV1;
use codex_hepta_head_candidate_research::HeadAdapterError;
use codex_hepta_head_candidate_research::ScalarCreditInputsV1;
use codex_hepta_head_candidate_research::ScalarCreditRowV1;
use codex_hepta_head_candidate_research::ScalarCreditUpdatePortV1;
use codex_hepta_head_candidate_research::decode_head_v1;
use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::CellParameterBundleOwnerV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_learning_artifacts::RegistrySnapshotReceipt;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::TemporalCreditContractV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

/// Retained manifest is revalidated and matched to the actual registered bytes.
/// Both owner borrows exclude writes through these same owners during consume.
pub struct ScalarCreditSourceOwnersV1<'a> {
    pub bundles: &'a CellParameterBundleOwnerV1,
    pub artifacts: &'a LearningArtifactOwnerService,
    pub head_manifest: &'a ValidatedArtifactManifestV2,
}

/// Rows remain caller-declared; this source adapter does not authenticate them.
pub struct ScalarCreditOperationV1<'a> {
    pub scope: &'a CellScopeV1,
    pub source_frontier: Digest32,
    pub contract: TemporalCreditContractV1,
    pub parameter: ActionWeightV1,
    pub rows: &'a [ScalarCreditRowV1],
}

/// Informational association receipt, never an admission or activation token.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AdmittedHeadSourceReceiptV1 {
    pub bundle_digest: Digest32,
    pub bundle_owner_head: Digest32,
    pub scope_digest: Digest32,
    /// Caller-declared CellPartitionOwner frontier; checked by its own outer API.
    pub declared_cell_source_frontier: Digest32,
    pub source_manifest_digest: Digest32,
    pub source_payload_digest: Digest32,
    pub source_head_digest: Digest32,
    pub encoder_digest: Digest32,
    pub generation: Generation,
    pub registry_receipt: RegistrySnapshotReceipt,
    pub authority: AuthorityPosture,
}

#[derive(Debug)]
pub enum SourceAdmissionErrorV1 {
    Binding(&'static str),
    Manifest(ArtifactClosureError),
    Current(LearningArtifactOwnerServiceError),
    Load(PinnedCandidateLoadError),
    Head(HeadAdapterError),
    Update(CellExecutionError),
}

impl std::fmt::Display for SourceAdmissionErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for SourceAdmissionErrorV1 {}

/// A versioned research payload profile; it is not CellHeadArtifactV1's codec.
pub fn scalar_credit_head_schema_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.cell-head.payload.HEPTACH1.v1")
}

/// Read source identity from the actual current bundle, then consume exactly
/// the authenticated payload inside the existing revalidation boundary.
/// The caller supplies its real clock and bounded synchronous local computation.
/// This is no distributed current-to-adoption transaction; no external effects.
/// Re-entry creates a new in-memory attempt: durable attempts remain external.
pub fn with_admitted_scalar_credit_v1<R>(
    owners: ScalarCreditSourceOwnersV1<'_>,
    loaded: &mut RevalidatingCandidate,
    operation: ScalarCreditOperationV1<'_>,
    now: u64,
    consume: impl for<'a> FnOnce(&AdmittedHeadSourceReceiptV1, &mut ScalarCreditUpdatePortV1<'a>) -> R,
) -> Result<R, SourceAdmissionErrorV1> {
    let bundle = owners
        .bundles
        .current()
        .ok_or(SourceAdmissionErrorV1::Binding("no admitted bundle"))?;
    let validated = owners.head_manifest;
    let v = &validated.manifest;
    if owners.bundles.scope_digest() != operation.scope.digest()
        || bundle.identity.scope_digest != operation.scope.digest()
        || bundle.identity.cell_id != operation.scope.cell_id
        || bundle.identity.generation != v.generation
        || v.kind != ArtifactKind::Policy
        || v.schema_profile_digest != scalar_credit_head_schema_v1()
    {
        return Err(SourceAdmissionErrorV1::Binding(
            "bundle scope, cell, generation or schema",
        ));
    }
    let actual = owners
        .artifacts
        .withdrawal_registry()
        .admit_manifest(v.clone(), now)
        .map_err(SourceAdmissionErrorV1::Manifest)?;
    if actual != *validated {
        return Err(SourceAdmissionErrorV1::Binding(
            "canonical retained manifest",
        ));
    }
    let reference = &bundle.head.artifact;
    if reference.artifact_id != v.artifact_id
        || reference.content_digest != v.bytes_digest
        || reference.manifest_digest != validated.manifest_digest
        || reference.compatibility_digest != v.compatibility_digest
        || reference.encoded_size_bytes != v.encoded_size_bytes
        || bundle.head.compatibility_digest != v.compatibility_digest
        || loaded.spec().manifest != projection(validated)
    {
        return Err(SourceAdmissionErrorV1::Binding(
            "admitted head CAS and registry manifest",
        ));
    }
    let current = match owners
        .artifacts
        .current_registry_view(now)
        .and_then(|view| {
            owners
                .artifacts
                .revalidate_current_registry_view(&view, now)?;
            Ok(view)
        }) {
        Ok(view) => view,
        Err(error) => {
            // Preserve the owner's actual error and close the original cache.
            let _ = loaded.with_current_result(Err(PinnedCandidateLoadError::Unavailable), |_| ());
            return Err(SourceAdmissionErrorV1::Current(error));
        }
    };
    let registry_receipt = current.receipt();
    loaded
        .with_current_result(Ok(current), |payload| {
            let head =
                decode_head_v1(payload, v.bytes_digest).map_err(SourceAdmissionErrorV1::Head)?;
            if head.cell_id() != &bundle.identity.cell_id
                || head.generation() != bundle.identity.generation
            {
                return Err(SourceAdmissionErrorV1::Binding("decoded head identity"));
            }
            let receipt = AdmittedHeadSourceReceiptV1 {
                bundle_digest: bundle.bundle_digest,
                bundle_owner_head: owners.bundles.head_digest(),
                scope_digest: operation.scope.digest(),
                declared_cell_source_frontier: operation.source_frontier,
                source_manifest_digest: validated.manifest_digest,
                source_payload_digest: v.bytes_digest,
                source_head_digest: head.head_digest(),
                encoder_digest: head.encoder_digest(),
                generation: head.generation(),
                registry_receipt,
                authority: AuthorityPosture::DENY_ALL,
            };
            let mut port = ScalarCreditUpdatePortV1::new(ScalarCreditInputsV1 {
                source_payload: payload,
                source_pin: v.bytes_digest,
                scope: operation.scope,
                base_bundle_digest: bundle.bundle_digest,
                source_frontier: operation.source_frontier,
                contract: operation.contract,
                parameter: operation.parameter,
                rows: operation.rows,
            })
            .map_err(SourceAdmissionErrorV1::Update)?;
            Ok(consume(&receipt, &mut port))
        })
        .map_err(SourceAdmissionErrorV1::Load)?
}

pub(crate) fn projection(validated: &ValidatedArtifactManifestV2) -> ArtifactManifest {
    let v = &validated.manifest;
    ArtifactManifest {
        artifact_id: v.artifact_id.clone(),
        kind: v.kind,
        generation: v.generation,
        predecessor_id: if v.predecessor_ids.len() == 1 {
            v.predecessor_ids.first().cloned()
        } else {
            None
        },
        content_digest: v.bytes_digest,
        objective_digest: v.objective_class_digest,
        support_digest: validated.manifest_digest,
        producer_id: v.producer_id.clone(),
        compatibility_digest: v.compatibility_digest,
        encoded_size_bytes: v.encoded_size_bytes,
    }
}
