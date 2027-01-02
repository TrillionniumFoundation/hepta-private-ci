//! Read-only learned ranking at the existing Agentd cognitive read boundary.
//!
//! An embedding host explicitly supplies a selected model and independently
//! authenticated current registry views. The normal CLI does not invent either.
//! This component can only permute already-admitted SQLite records; it cannot
//! add context, grant access, select a new artifact, train, or dispatch a turn.

use std::fs::File;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
#[cfg(not(feature = "hia-native"))]
use codex_hepta_bellman_operator::TabularPayloadError;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_intelligence_eval::VerifiedSelfEvolutionRollbackV1;
use codex_hepta_intelligence_eval::VerifiedSelfEvolutionSelectionV1;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
#[cfg(test)]
use codex_hepta_learning_artifacts::RegistrySnapshotReceipt;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_artifacts::load_pinned_candidate;
use codex_hepta_learning_artifacts::read_registry_snapshot;
use codex_hepta_learning_artifacts::validate_published_artifact_manifest_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use crate::CognitiveContextItem;

#[path = "neural_cognitive_execution.rs"]
mod execution;
#[path = "initial_neural_cognitive.rs"]
mod initial;
#[path = "neural_cognitive_ranker.rs"]
mod neural;
pub use execution::NeuralCognitiveExecutionV1;
pub use initial::InitialNeuralCognitiveBootstrapV2;
pub use initial::InitialNeuralCognitiveInferencePortV2;
pub use initial::InitialNeuralCognitiveObservationV2;
pub use initial::InitialNeuralCognitivePinV2;
pub use initial::InitialNeuralCognitiveRequestV2;
pub use neural::NeuralCognitiveInferencePortV1;
pub use neural::NeuralCognitiveObservationV1;
pub use neural::NeuralCognitivePinV1;
pub use neural::NeuralCognitiveRequestV1;

#[path = "cognitive_ranker_dataset.rs"]
mod dataset;
use dataset::CognitiveDatasetBindingV1;

#[path = "memory_context_value.rs"]
mod context_value;
pub use context_value::MemoryContextValueCalibrationPinV1;
pub use context_value::MemoryContextValueCalibrationRowV1;
pub use context_value::MemoryContextValueCalibrationV1;
pub use context_value::PinnedMemoryContextValueOwnerV1;
pub use context_value::encode_memory_context_value_calibration_v1;
pub use context_value::memory_context_value_semantics_v1;

#[path = "cognitive_rank_predictions.rs"]
mod predictions;
pub(crate) use predictions::CognitiveRankPredictionsV1;

#[path = "cognitive_rank_evaluation.rs"]
mod evaluation;
pub use evaluation::CognitiveRankArtifactHoldoutProviderV1;
pub use evaluation::CognitiveRankEvaluationContextV1;
pub use evaluation::CognitiveRankHoldoutInputsV1;
pub use evaluation::CognitiveRankHoldoutSourceV1;
pub use evaluation::cognitive_rank_context_digest_v1;
pub use evaluation::cognitive_rank_evaluation_semantics_v1;

#[cfg(feature = "hia-native")]
#[path = "cognitive_learned_order_native.rs"]
mod learned_order_native;

#[cfg(feature = "hia-native")]
pub(crate) use learned_order_native::order as order_cognitive_scores;

#[cfg(feature = "hia-native")]
#[path = "cognitive_rank_batch_native.rs"]
mod rank_batch_native;

enum CognitiveRankModel {
    Tabular(LoadedTabularOperatorV1, TabularPayloadPinV1),
    Neural(neural::NeuralCognitiveModelV1),
    InitialNeural(initial::InitialNeuralCognitiveModelV2),
}

enum RankerMaterial {
    Candidate(RevalidatingCandidate),
    Initial(codex_hepta_learning_artifacts::SelectedPublicInitialSmolLmMaterialV2),
}

impl RankerMaterial {
    fn with_current_at<T>(
        &mut self,
        current: VerifiedCurrentRegistryViewV1,
        now: u64,
        consume: impl FnOnce(&[u8]) -> T,
    ) -> Result<T, String> {
        match self {
            Self::Candidate(candidate) => candidate
                .with_current_at(current, now, consume)
                .map_err(|error| error.to_string()),
            Self::Initial(material) => material
                .with_current(current, now, consume)
                .map_err(|error| error.to_string()),
        }
    }
}

enum RankerEvaluationAdmission {
    HostPinned,
    SelectedInitial,
    Selected(Box<VerifiedSelfEvolutionSelectionV1>),
    Rollback(Box<VerifiedSelfEvolutionRollbackV1>),
}

impl RankerEvaluationAdmission {
    fn validate_at(&self, now: u64) -> Result<(), String> {
        match self {
            Self::HostPinned | Self::SelectedInitial => Ok(()),
            Self::Selected(selection) => selection
                .validate_at(now)
                .map_err(|error| error.to_string()),
            Self::Rollback(rollback) => {
                rollback.validate_at(now).map_err(|error| error.to_string())
            }
        }
    }
}

/// The artifact authority, not the model or a caller-supplied receipt,
/// determines currentness. Implementations must return an opaque view issued
/// only after signed CURRENT verification and exact snapshot binding.
/// Production providers must also hold the original owner's observation fence
/// through settled-ACK reconciliation and reject unsettled or unknown writes.
/// A public host diagnostic view alone does not meet that contract. The ordinary
/// process provider uses `ArtifactOwnerCurrentReaderV1` for this boundary.
pub trait CurrentCognitiveRegistry: Send + Sync {
    fn current(&self) -> Result<VerifiedCurrentRegistryViewV1, String>;
}

/// The existing artifact owner's read-only store supplies the real registry.
/// Construction retains its independently admitted head floor and trust; each
/// call reacquires signed CURRENT without opening another writer. Agentd uses
/// the original Ledger millisecond clock on both sides of that read.
impl CurrentCognitiveRegistry for codex_hepta_learning_artifacts::ArtifactOwnerCurrentReaderV1 {
    fn current(&self) -> Result<VerifiedCurrentRegistryViewV1, String> {
        self.current_registry_view_with_clock(|| {
            codex_hepta_intelligence_eval::SelfEvolutionSelectionClockV1::from_system_time(
                std::time::SystemTime::now(),
            )
            .map(codex_hepta_intelligence_eval::SelfEvolutionSelectionClockV1::ledger_unix_millis)
            .map_err(|_| codex_hepta_learning_artifacts::ArtifactOwnerHostError::CurrentHeadContext)
        })
        .map_err(|error| error.to_string())
    }
}

#[cfg(test)]
pub(crate) fn verified_fixture_current_view(
    snapshot: File,
    receipt: RegistrySnapshotReceipt,
    expected_predecessor_head_digest: Digest32,
) -> Result<VerifiedCurrentRegistryViewV1, String> {
    verified_fixture_current_view_with_signer(
        snapshot,
        receipt,
        expected_predecessor_head_digest,
        ed25519_dalek::SigningKey::from_bytes(&[23_u8; 32]),
    )
}

#[cfg(test)]
pub(crate) fn verified_fixture_current_view_with_signer(
    snapshot: File,
    receipt: RegistrySnapshotReceipt,
    expected_predecessor_head_digest: Digest32,
    key: ed25519_dalek::SigningKey,
) -> Result<VerifiedCurrentRegistryViewV1, String> {
    verified_fixture_current_view_with_window(
        snapshot,
        receipt,
        expected_predecessor_head_digest,
        key,
        current_unix_micros()? / 1_000_000,
        /*expires_at*/ 4_102_444_800,
    )
}

#[cfg(test)]
pub(crate) fn verified_fixture_current_view_with_window(
    snapshot: File,
    receipt: RegistrySnapshotReceipt,
    expected_predecessor_head_digest: Digest32,
    key: ed25519_dalek::SigningKey,
    now: u64,
    expires_at: u64,
) -> Result<VerifiedCurrentRegistryViewV1, String> {
    use codex_hepta_learning_artifacts::ArtifactOwnerTrustV1;
    use codex_hepta_learning_artifacts::ArtifactOwnerVerifierV1;
    use codex_hepta_learning_artifacts::RegistryHeadRequirementV1;
    use codex_hepta_learning_artifacts::RegistryHeadWitnessV1;
    use codex_hepta_learning_artifacts::SignedCurrentArtifactHeadV1;
    use codex_hepta_learning_artifacts::TrustedArtifactSignerV1;
    use codex_hepta_types::Generation;
    use ed25519_dalek::Signer;
    let verifying_key = key.verifying_key().to_bytes();
    let signer_id = StableId::new("agentd-current-fixture-signer".to_owned())
        .map_err(|error| error.to_string())?;
    let registry_id = StableId::new("agentd-current-fixture-registry".to_owned())
        .map_err(|error| error.to_string())?;
    let scope_digest = Digest32::of_bytes(b"agentd-current-fixture-scope");
    let signer = TrustedArtifactSignerV1 {
        signer_id: signer_id.clone(),
        verifying_key,
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 10,
        valid_from: 1,
        // Keep owner trust identical when only the head's signed validity
        // changes, so expiry tests cannot pass via trust-substitution refusal.
        expires_at: 4_102_444_800,
        revoked_at: None,
    };
    let verifier = ArtifactOwnerVerifierV1::new(ArtifactOwnerTrustV1 {
        registry_id: registry_id.clone(),
        withdrawal_scope_digest: scope_digest,
        minimum_registry_generation: Generation::new(/*value*/ 1)
            .map_err(|error| error.to_string())?,
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer],
    })
    .map_err(|error| error.to_string())?;
    let generation =
        Generation::new(u64::try_from(receipt.records).map_err(|error| error.to_string())?)
            .map_err(|error| error.to_string())?;
    let mut signed = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: scope_digest,
        binding: receipt.binding,
        witness: RegistryHeadWitnessV1 {
            registry_id: registry_id.clone(),
            generation,
            head_digest: receipt.head_digest,
            predecessor_head_digest: expected_predecessor_head_digest,
            authority_epoch: 1,
            signer_id,
            signing_key_digest: Digest32::of_bytes(&verifying_key),
            issued_at: now,
            expires_at,
        },
        signature: [0; 64],
    };
    signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
    let requirement = RegistryHeadRequirementV1 {
        registry_id,
        minimum_generation: generation,
        expected_predecessor_head_digest,
        minimum_authority_epoch: 1,
        now,
    };
    verifier
        .verify_current_registry_view(snapshot, receipt, &signed, &requirement)
        .map_err(|error| error.to_string())
}

/// Monotonic product counters for learned-ranker application and degradation.
///
/// These counters expose no artifact bytes or query content. Operators should
/// alert on increases in `current_view_failures`, `revalidation_failures`,
/// `prediction_failures` and `ranker_unavailable`, and should track the ratio of
/// `unsupported_abstentions` to successful `rankings_applied`.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct CognitiveRankerMetricsV1 {
    pub rankings_applied: u64,
    pub unsupported_abstentions: u64,
    pub current_view_failures: u64,
    pub revalidation_failures: u64,
    pub prediction_failures: u64,
    pub ranker_unavailable: u64,
    pub identity_rejections: u64,
    pub input_rejections: u64,
}

#[derive(Debug, Default)]
struct CognitiveRankerCountersV1 {
    rankings_applied: AtomicU64,
    unsupported_abstentions: AtomicU64,
    current_view_failures: AtomicU64,
    revalidation_failures: AtomicU64,
    prediction_failures: AtomicU64,
    ranker_unavailable: AtomicU64,
    identity_rejections: AtomicU64,
    input_rejections: AtomicU64,
}

impl CognitiveRankerCountersV1 {
    fn snapshot(&self) -> CognitiveRankerMetricsV1 {
        CognitiveRankerMetricsV1 {
            rankings_applied: self.rankings_applied.load(Ordering::Relaxed),
            unsupported_abstentions: self.unsupported_abstentions.load(Ordering::Relaxed),
            current_view_failures: self.current_view_failures.load(Ordering::Relaxed),
            revalidation_failures: self.revalidation_failures.load(Ordering::Relaxed),
            prediction_failures: self.prediction_failures.load(Ordering::Relaxed),
            ranker_unavailable: self.ranker_unavailable.load(Ordering::Relaxed),
            identity_rejections: self.identity_rejections.load(Ordering::Relaxed),
            input_rejections: self.input_rejections.load(Ordering::Relaxed),
        }
    }
}

/// Independently authenticated CURRENT learning trust supplied by the host.
/// Implementations must re-read their trusted currentness/revocation source,
/// authenticate the original signed distribution at the current time, and fail
/// when it changes or is unavailable. A retained historical verifier is not a
/// CURRENT source. The model and untrusted cold claims cannot implement trust.
pub trait CurrentCognitiveSelectionTrust: Send + Sync {
    fn current(&self) -> Result<codex_hepta_learning_ledger::ActivatedLearningTrustV1, String>;
}

/// Selection authority is retained only for config-admitted model loads.
/// Legacy loaders keep their existing contract. This guard grants no effects.
struct CurrentCognitiveSelectionV1 {
    selection: VerifiedSelfEvolutionSelectionV1,
    current: Arc<dyn CurrentCognitiveSelectionTrust>,
}

impl CurrentCognitiveSelectionV1 {
    fn require_current(&self) -> Result<(), String> {
        let current = self.current.current()?;
        // Sample after the actual CURRENT read; its IO may cross an expiry.
        let now = codex_hepta_intelligence_eval::SelfEvolutionSelectionClockV1::from_system_time(
            std::time::SystemTime::now(),
        )
        .map_err(|error| error.to_string())?;
        self.selection
            .revalidate_current(current.verifier(), now.evidence_unix_micros())
            .map_err(|error| error.to_string())
    }
}

/// A host-selected, generation-bound read-only ranking consumer. Replacing the
/// model requires an explicit new host/configuration, not a candidate's score.
pub struct PinnedCognitiveRanker {
    owner: AgentId,
    body_generation: u64,
    policy_digest: Digest32,
    model: CognitiveRankModel,
    current: Arc<dyn CurrentCognitiveRegistry>,
    current_owner_trust_digest: Digest32,
    admission: RankerEvaluationAdmission,
    source_window: Option<(u64, u64)>,
    cache: Mutex<Option<RankerMaterial>>,
    selection: Option<CurrentCognitiveSelectionV1>,
    // Only the explicit original-owner profile carries its additional live dataset fence.
    // Existing published-source and initial/neural constructors retain their own admission.
    dataset: Option<CognitiveDatasetBindingV1>,
    #[cfg(all(test, feature = "hia-native"))]
    ordering_test_invoke: Option<learned_order_native::TestOrderingInvoker>,
    metrics: CognitiveRankerCountersV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct CognitiveRankObservation {
    pub(crate) policy_digest: Digest32,
    pub(crate) propensity: ProbabilityQ32,
    pub(crate) applied: bool,
}

/// Stable query encoder shared by the trainer and runtime. It is not an
/// embedding model, and unobserved queries cause whole-ranking abstention.
pub fn cognitive_sensor_id(query: &str) -> Result<StableId, String> {
    if query.is_empty() || query.len() > 2048 {
        return Err("ranking query outside bounded read profile".to_string());
    }
    StableId::new(format!("query-{}", Digest32::of_bytes(query.as_bytes())))
        .map_err(|error| error.to_string())
}

/// Bind an action to the *exact* admitted revision and content. A correction or
/// deletion cannot inherit a score merely by retaining the same memory ID.
pub fn cognitive_action_id(item: &CognitiveContextItem) -> Result<StableId, String> {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(&(item.memory_id.len() as u64).to_be_bytes());
    bytes.extend_from_slice(item.memory_id.as_bytes());
    bytes.extend_from_slice(&item.revision.to_be_bytes());
    bytes.extend_from_slice(item.content_sha256.as_bytes());
    StableId::new(format!("memory-{}", Digest32::of_bytes(&bytes)))
        .map_err(|error| error.to_string())
}

impl PinnedCognitiveRanker {
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn load(
        owner: AgentId,
        body_generation: u64,
        snapshot: File,
        payload: File,
        selected: PinnedCandidateSpec,
        model_pin: TabularPayloadPinV1,
        current: Arc<dyn CurrentCognitiveRegistry>,
    ) -> Result<Self, String> {
        Self::load_source(
            owner,
            body_generation,
            snapshot,
            payload,
            selected,
            model_pin,
            current,
            None,
        )
    }

    #[allow(clippy::too_many_arguments)]
    fn load_with_dataset(
        owner: AgentId,
        body_generation: u64,
        snapshot: File,
        payload: File,
        selected: PinnedCandidateSpec,
        model_pin: TabularPayloadPinV1,
        current: Arc<dyn CurrentCognitiveRegistry>,
        dataset: CognitiveDatasetBindingV1,
    ) -> Result<Self, String> {
        Self::load_admitted_source(
            owner,
            body_generation,
            snapshot,
            payload,
            selected,
            model_pin,
            current,
            None,
            Some(dataset),
        )
    }

    #[allow(clippy::too_many_arguments)]
    fn load_source(
        owner: AgentId,
        body_generation: u64,
        snapshot: File,
        payload: File,
        selected: PinnedCandidateSpec,
        model_pin: TabularPayloadPinV1,
        current: Arc<dyn CurrentCognitiveRegistry>,
        source: Option<LearningArtifactManifestV2>,
    ) -> Result<Self, String> {
        Self::load_admitted_source(
            owner,
            body_generation,
            snapshot,
            payload,
            selected,
            model_pin,
            current,
            source,
            None,
        )
    }

    #[allow(clippy::too_many_arguments)]
    fn load_admitted_source(
        owner: AgentId,
        body_generation: u64,
        snapshot: File,
        payload: File,
        selected: PinnedCandidateSpec,
        model_pin: TabularPayloadPinV1,
        current: Arc<dyn CurrentCognitiveRegistry>,
        source: Option<LearningArtifactManifestV2>,
        dataset: Option<CognitiveDatasetBindingV1>,
    ) -> Result<Self, String> {
        if source.is_some() && dataset.is_some() {
            return Err("ranker source profiles must be admitted independently".to_owned());
        }
        let source_window = match source {
            Some(source) => {
                let validated = validate_published_artifact_manifest_v2(
                    &selected.manifest,
                    source,
                    current_unix_micros()? / 1_000_000,
                )
                .map_err(|error| error.to_string())?;
                if !validated
                    .manifest
                    .source_dataset_digests
                    .contains(&model_pin.dataset_digest)
                {
                    return Err(
                        "published ranker source does not include the model dataset".to_owned()
                    );
                }
                Some((validated.manifest.created_at, validated.manifest.expires_at))
            }
            None => {
                if let Some(dataset) = &dataset {
                    dataset.require_pin(&selected, &model_pin)?;
                } else if selected.manifest.support_digest != model_pin.dataset_digest {
                    return Err("legacy ranker dataset pin mismatch".to_owned());
                }
                None
            }
        };
        if selected.manifest.kind != codex_hepta_learning_artifacts::ArtifactKind::Policy
            || body_generation == 0
            || selected.manifest.content_digest != model_pin.payload_digest
            || selected.manifest.objective_digest != model_pin.objective_digest
            || selected.manifest.generation != model_pin.generation
        {
            return Err("ranker owner/model pin binding mismatch".to_string());
        }
        let candidate = load_pinned_candidate(snapshot, payload, selected)
            .map_err(|error| error.to_string())?;
        let model = LoadedTabularOperatorV1::from_pinned_payload(candidate.bytes(), &model_pin)
            .map_err(|error| error.to_string())?;
        if model.artifact_id() != &candidate.spec().manifest.artifact_id {
            return Err("model identity differs from selected registry artifact".to_string());
        }
        let current_view = current.current()?;
        let current_owner_trust_digest = current_view.trust_digest();
        let mut candidate = RevalidatingCandidate::new(candidate);
        candidate
            .with_current_at(current_view, current_unix_micros()? / 1_000_000, |_| ())
            .map_err(|error| error.to_string())?;
        let value = Self {
            owner,
            body_generation,
            policy_digest: model_pin.payload_digest,
            model: CognitiveRankModel::Tabular(model, model_pin),
            current,
            current_owner_trust_digest,
            admission: RankerEvaluationAdmission::HostPinned,
            source_window,
            cache: Mutex::new(Some(RankerMaterial::Candidate(candidate))),
            selection: None,
            dataset,
            #[cfg(all(test, feature = "hia-native"))]
            ordering_test_invoke: None,
            metrics: CognitiveRankerCountersV1::default(),
        };
        // Explicit main dataset profiles require the same live owner check at
        // construction, as well as before and after each later model use.
        if value.dataset.is_some() {
            value.revalidate()?;
        }
        Ok(value)
    }

    /// Compatibility profile for a V1 index that pins its dataset in support.
    /// It requires the original signed evaluation and independent selector,
    /// but does not establish canonical product qualification. Ordinary named
    /// publication installation uses `load_evaluated_published` instead.
    #[allow(clippy::too_many_arguments)]
    pub fn load_evaluated(
        owner: AgentId,
        body_generation: u64,
        snapshot: File,
        payload: File,
        selected: PinnedCandidateSpec,
        model_pin: TabularPayloadPinV1,
        current: Arc<dyn CurrentCognitiveRegistry>,
        selection: &VerifiedSelfEvolutionSelectionV1,
    ) -> Result<Self, String> {
        Self::load_evaluated_source(
            owner,
            body_generation,
            snapshot,
            payload,
            selected,
            model_pin,
            current,
            selection,
            None,
        )
    }

    /// Named-owner publication profile. The V1 index must commit to the full
    /// validated V2 source, whose dataset set must bind the model and selection.
    /// Selection must retain the canonical runner's sealed qualification and
    /// evaluator byte binding. There is no fallback to the compatibility path.
    #[allow(clippy::too_many_arguments)]
    pub fn load_evaluated_published(
        owner: AgentId,
        body_generation: u64,
        snapshot: File,
        payload: File,
        selected: PinnedCandidateSpec,
        model_pin: TabularPayloadPinV1,
        source_manifest: LearningArtifactManifestV2,
        current: Arc<dyn CurrentCognitiveRegistry>,
        selection: &VerifiedSelfEvolutionSelectionV1,
    ) -> Result<Self, String> {
        selection
            .require_product_qualification()
            .map_err(|error| error.to_string())?;
        Self::load_evaluated_source(
            owner,
            body_generation,
            snapshot,
            payload,
            selected,
            model_pin,
            current,
            selection,
            Some(source_manifest),
        )
    }

    #[allow(clippy::too_many_arguments)]
    fn load_evaluated_source(
        owner: AgentId,
        body_generation: u64,
        snapshot: File,
        payload: File,
        selected: PinnedCandidateSpec,
        model_pin: TabularPayloadPinV1,
        current: Arc<dyn CurrentCognitiveRegistry>,
        selection: &VerifiedSelfEvolutionSelectionV1,
        source: Option<LearningArtifactManifestV2>,
    ) -> Result<Self, String> {
        let receipt = selection.receipt();
        selection
            .validate_at(current_unix_micros()?)
            .map_err(|error| error.to_string())?;
        let registry = read_registry_snapshot(
            snapshot.try_clone().map_err(|error| error.to_string())?,
            selected.registry_receipt,
        )
        .map_err(|error| error.to_string())?;
        let predecessor = registry
            .manifest(&receipt.predecessor_id)
            .ok_or("independently evaluated predecessor is absent from the selected snapshot")?;
        if predecessor.generation != receipt.predecessor_generation
            || predecessor.content_digest != receipt.predecessor_artifact_digest
            || !registry.is_eligible(&receipt.predecessor_id)
        {
            return Err(
                "selected registry predecessor differs from independent evaluation".to_string(),
            );
        }
        // Fleet launch epochs and learned-artifact lineage generations are
        // independent counters. The launch is bound by require_identity;
        // the model is bound by the exact selected/evaluated generation.
        if selected.manifest.artifact_id != receipt.candidate_id
            || selected.manifest.predecessor_id.as_ref() != Some(&receipt.predecessor_id)
            || selected.manifest.generation != receipt.candidate_generation
            || selected.manifest.content_digest != receipt.candidate_artifact_digest
            || selected.manifest.objective_digest != receipt.objective_digest
            || model_pin.dataset_digest != receipt.dataset_digest
        {
            return Err(
                "selected ranker does not match independently admitted candidate".to_string(),
            );
        }
        let mut value = Self::load_source(
            owner,
            body_generation,
            snapshot,
            payload,
            selected,
            model_pin,
            current,
            source,
        )?;
        value.admission = RankerEvaluationAdmission::Selected(Box::new(selection.clone()));
        value.revalidate()?;
        Ok(value)
    }

    /// Internal bridge from an admitted configuration, never caller-supplied
    /// host identity. Artifact/model generations retain their original checks.
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn load_evaluated_for_config(
        config: &crate::AgentdConfig,
        snapshot: File,
        payload: File,
        selected: PinnedCandidateSpec,
        model_pin: TabularPayloadPinV1,
        current: Arc<dyn CurrentCognitiveRegistry>,
        selection: VerifiedSelfEvolutionSelectionV1,
        selection_trust: Arc<dyn CurrentCognitiveSelectionTrust>,
    ) -> Result<Self, String> {
        let receipt = selection.receipt();
        if selected.manifest.artifact_id != receipt.candidate_id
            || selected.manifest.generation != receipt.candidate_generation
            || selected.manifest.content_digest != receipt.candidate_artifact_digest
            || selected.manifest.objective_digest != receipt.objective_digest
            || selected.manifest.support_digest != receipt.dataset_digest
        {
            return Err(
                "selected ranker does not match independently admitted candidate".to_string(),
            );
        }
        let authority = CurrentCognitiveSelectionV1 {
            selection,
            current: selection_trust,
        };
        authority.require_current()?;
        let identity = config.identity();
        let mut value = Self::load_evaluated(
            identity.agent_id.clone(),
            identity.spawn_generation,
            snapshot,
            payload,
            selected,
            model_pin,
            current,
            &authority.selection,
        )?;
        value.selection = Some(authority);
        value.revalidate()?;
        Ok(value)
    }

    /// Reload the exact predecessor only after an independent evaluator has
    /// admitted rollback for the selected candidate. Rollback restores bytes,
    /// not the old runtime generation or a revoked current witness.
    #[allow(clippy::too_many_arguments)]
    pub fn load_evaluated_rollback(
        owner: AgentId,
        body_generation: u64,
        snapshot: File,
        payload: File,
        selected: PinnedCandidateSpec,
        model_pin: TabularPayloadPinV1,
        current: Arc<dyn CurrentCognitiveRegistry>,
        rollback: &VerifiedSelfEvolutionRollbackV1,
    ) -> Result<Self, String> {
        let receipt = rollback.selection().receipt();
        if selected.manifest.artifact_id != receipt.predecessor_id
            || selected.manifest.generation != receipt.predecessor_generation
            || selected.manifest.content_digest != receipt.predecessor_artifact_digest
            || selected.manifest.objective_digest != receipt.objective_digest
        {
            return Err(
                "rollback ranker does not match independently admitted predecessor".to_string(),
            );
        }
        let mut value = Self::load(
            owner,
            body_generation,
            snapshot,
            payload,
            selected,
            model_pin,
            current,
        )?;
        value.admission = RankerEvaluationAdmission::Rollback(Box::new(rollback.clone()));
        value.revalidate()?;
        Ok(value)
    }

    /// Read passive monotonic counters; this does not authorize a ranking.
    #[must_use]
    pub fn metrics(&self) -> CognitiveRankerMetricsV1 {
        self.metrics.snapshot()
    }

    pub(crate) fn require_identity(&self, owner: &AgentId, generation: u64) -> Result<(), String> {
        if owner != &self.owner || generation != self.body_generation {
            self.metrics
                .identity_rejections
                .fetch_add(1, Ordering::Relaxed);
            return Err("ranking host belongs to another agent generation".to_string());
        }
        Ok(())
    }

    fn require_current_selection(&self) -> Result<(), String> {
        if let Some(selection) = &self.selection
            && let Err(error) = selection.require_current()
        {
            self.metrics
                .revalidation_failures
                .fetch_add(1, Ordering::Relaxed);
            // A failed live trust observation leaves the original cache absent.
            return Err(error);
        }
        Ok(())
    }

    fn with_current<T>(&self, consume: impl FnOnce() -> Result<T, String>) -> Result<T, String> {
        let mut cache = self.cache.lock().map_err(|_| {
            self.metrics
                .ranker_unavailable
                .fetch_add(1, Ordering::Relaxed);
            "ranker lock poisoned".to_string()
        })?;
        let Some(mut candidate) = cache.take() else {
            self.metrics
                .ranker_unavailable
                .fetch_add(1, Ordering::Relaxed);
            return Err("ranker unavailable; explicit reload required".to_string());
        };
        self.admission.validate_at(current_unix_micros()?)?;
        self.validate_source_window(current_unix_micros()? / 1_000_000)?;
        // Keep the cache absent on witness errors, panics and failed refreshes.
        // The provider cannot inject a bare file/receipt: the artifact authority
        // must first issue an opaque verified CURRENT view.
        let current = self.current.current().map_err(|error| {
            self.metrics
                .current_view_failures
                .fetch_add(1, Ordering::Relaxed);
            error
        })?;
        let current_validity = current.use_window().map_err(|error| error.to_string())?;
        if current.trust_digest() != self.current_owner_trust_digest {
            return Err(
                "ranker CURRENT owner trust changed; independent reload required".to_string(),
            );
        }
        let checked = match &self.dataset {
            Some(CognitiveDatasetBindingV1::OriginalOwner(binding)) => {
                self.require_selection_current()?;
                // Selection IO precedes the original owner's live fence. This
                // profile admits only the bounded tabular model, not an actor callback.
                binding
                    .with_current_with_clock(
                        current,
                        || {
                            codex_hepta_intelligence_eval::SelfEvolutionSelectionClockV1::from_system_time(
                                std::time::SystemTime::now(),
                            )
                            .map(codex_hepta_intelligence_eval::SelfEvolutionSelectionClockV1::ledger_unix_millis)
                            .map_err(|_| codex_hepta_learning_artifacts::ArtifactOwnerHostError::CurrentHeadContext)
                        },
                        |current| {
                            candidate.with_current_at(
                                current,
                                current_unix_micros()? / 1_000_000,
                                |_| consume(),
                            )
                        },
                    )
                    .map_err(|error| {
                        self.metrics.revalidation_failures.fetch_add(1, Ordering::Relaxed);
                        error.to_string()
                    })?
            }
            Some(CognitiveDatasetBindingV1::LegacySupport) | None => {
                candidate.with_current_at(current, current_unix_micros()? / 1_000_000, |_| {
                    self.require_current_selection()?;
                    consume()
                })
            }
        };
        let result = checked.map_err(|error| {
            self.metrics
                .revalidation_failures
                .fetch_add(1, Ordering::Relaxed);
            error
        })??;
        // Reobserve the original owner before making a computed permutation
        // visible. A publication or revocation while computing must extend the
        // same frontier and leave this exact candidate eligible. The outer
        // product FinalUse fence still owns serialization with actual effects.
        let current_after = self.current.current().map_err(|error| {
            self.metrics
                .current_view_failures
                .fetch_add(1, Ordering::Relaxed);
            error
        })?;
        let validity_after = current_after
            .use_window()
            .map_err(|error| error.to_string())?;
        if current_after.trust_digest() != self.current_owner_trust_digest {
            return Err("ranker CURRENT owner trust changed during read".to_owned());
        }
        let checked_after = match &self.dataset {
            Some(CognitiveDatasetBindingV1::OriginalOwner(binding)) => binding
                .with_current_with_clock(
                    current_after,
                    || {
                        codex_hepta_intelligence_eval::SelfEvolutionSelectionClockV1::from_system_time(
                            std::time::SystemTime::now(),
                        )
                        .map(codex_hepta_intelligence_eval::SelfEvolutionSelectionClockV1::ledger_unix_millis)
                        .map_err(|_| codex_hepta_learning_artifacts::ArtifactOwnerHostError::CurrentHeadContext)
                    },
                    |current| {
                        candidate.with_current_at(
                            current,
                            current_unix_micros()? / 1_000_000,
                            |_| (),
                        )
                    },
                )
                .map_err(|error| {
                    self.metrics.revalidation_failures.fetch_add(1, Ordering::Relaxed);
                    error.to_string()
                })?,
            Some(CognitiveDatasetBindingV1::LegacySupport) | None => candidate.with_current_at(
                current_after,
                current_unix_micros()? / 1_000_000,
                |_| (),
            ),
        };
        checked_after.map_err(|error| {
            self.metrics
                .revalidation_failures
                .fetch_add(1, Ordering::Relaxed);
            error
        })?;
        self.require_current_selection()?;
        let completed_at = current_unix_micros()?;
        current_validity
            .revalidate_at(completed_at / 1_000_000)
            .map_err(|error| error.to_string())?;
        validity_after
            .revalidate_at(completed_at / 1_000_000)
            .map_err(|error| error.to_string())?;
        self.admission.validate_at(completed_at)?;
        self.validate_source_window(completed_at / 1_000_000)?;
        *cache = Some(candidate);
        Ok(result)
    }

    fn validate_source_window(&self, now: u64) -> Result<(), String> {
        if self
            .source_window
            .is_some_and(|(created_at, expires_at)| now < created_at || now > expires_at)
        {
            return Err("published ranker source validity ended".to_owned());
        }
        Ok(())
    }

    pub(crate) fn revalidate(&self) -> Result<(), String> {
        self.with_current(|| Ok(()))
    }

    /// Recheck the original owner and CURRENT authorities without fabricating
    /// an empty ranking decision or incrementing the product ranking counter.
    pub(crate) fn current_policy_digest(
        &self,
        owner: &AgentId,
        generation: u64,
    ) -> Result<Digest32, String> {
        self.require_identity(owner, generation)?;
        self.with_current(|| Ok(self.policy_digest))
    }

    #[cfg(test)]
    pub(crate) fn rank(
        &self,
        owner: &AgentId,
        generation: u64,
        query: &str,
        items: &mut [CognitiveContextItem],
    ) -> Result<CognitiveRankObservation, String> {
        self.rank_with_execution(
            owner,
            generation,
            query,
            items,
            &NeuralCognitiveExecutionV1::bounded_read(),
        )
    }

    pub(crate) fn rank_with_execution(
        &self,
        owner: &AgentId,
        generation: u64,
        query: &str,
        items: &mut [CognitiveContextItem],
        execution: &NeuralCognitiveExecutionV1,
    ) -> Result<CognitiveRankObservation, String> {
        execution.check()?;
        self.require_identity(owner, generation)?;
        if items.len() > 1024 {
            self.metrics
                .input_rejections
                .fetch_add(1, Ordering::Relaxed);
            return Err("ranking candidates exceed cognitive read bound".to_string());
        }
        let sensor = cognitive_sensor_id(query).map_err(|error| {
            self.metrics
                .input_rejections
                .fetch_add(1, Ordering::Relaxed);
            error
        })?;
        let (observation, ranked) = self.with_current(|| {
            let neural_scores = match &self.model {
                CognitiveRankModel::Neural(model) => {
                    Some(model.score(owner, generation, query, items, execution))
                }
                CognitiveRankModel::InitialNeural(model) => {
                    Some(model.score(owner, generation, query, items, execution))
                }
                CognitiveRankModel::Tabular(..) => None,
            };
            if let Some(scores) = neural_scores {
                let scores = scores.map_err(|error| {
                    self.metrics
                        .prediction_failures
                        .fetch_add(1, Ordering::Relaxed);
                    error
                })?;
                let applied = scores.is_some();
                let ranked = scores.map(|scores| {
                    let mut order = scores.into_iter().enumerate().collect::<Vec<_>>();
                    order.sort_by(|left, right| right.1.cmp(&left.1).then(left.0.cmp(&right.0)));
                    order
                        .into_iter()
                        .map(|(index, _)| items[index].clone())
                        .collect::<Vec<_>>()
                });
                return Ok((
                    CognitiveRankObservation {
                        policy_digest: self.policy_digest,
                        propensity: ProbabilityQ32::ONE,
                        applied,
                    },
                    ranked,
                ));
            }
            let CognitiveRankModel::Tabular(model, _) = &self.model else {
                return Err("unsupported cognitive model profile".to_owned());
            };
            #[cfg(not(feature = "hia-native"))]
            let mut scored = Vec::with_capacity(items.len());
            #[cfg(not(feature = "hia-native"))]
            for (index, item) in items.iter().enumerate() {
                let action = cognitive_action_id(item).map_err(|error| {
                    self.metrics
                        .prediction_failures
                        .fetch_add(1, Ordering::Relaxed);
                    error
                })?;
                match model.predict(&sensor, &action) {
                    Ok(prediction) => scored.push((index, prediction.value.raw())),
                    // Partial support abstains from this downstream policy
                    // decision rather than silently assigning a fabricated
                    // propensity to a partially observed action set.
                    Err(TabularPayloadError::UnsupportedCell) => {
                        return Ok((
                            CognitiveRankObservation {
                                policy_digest: self.policy_digest,
                                propensity: ProbabilityQ32::ONE,
                                applied: false,
                            },
                            None,
                        ));
                    }
                    Err(error) => {
                        self.metrics
                            .prediction_failures
                            .fetch_add(1, Ordering::Relaxed);
                        return Err(error.to_string());
                    }
                }
            }
            #[cfg(feature = "hia-native")]
            let scored = match rank_batch_native::score(model, &sensor, items, cognitive_action_id)
            {
                Ok(scored) => scored,
                Err(rank_batch_native::BatchScoreError::UnsupportedCell) => {
                    return Ok((
                        CognitiveRankObservation {
                            policy_digest: self.policy_digest,
                            propensity: ProbabilityQ32::ONE,
                            applied: false,
                        },
                        None,
                    ));
                }
                Err(rank_batch_native::BatchScoreError::Prediction(error)) => {
                    self.metrics
                        .prediction_failures
                        .fetch_add(1, Ordering::Relaxed);
                    return Err(error);
                }
            };
            #[cfg(feature = "hia-native")]
            let order = {
                #[cfg(not(test))]
                let result = learned_order_native::order(&scored);
                #[cfg(test)]
                let result = match &self.ordering_test_invoke {
                    Some(invoke) => learned_order_native::order_with_test_invoker(&scored, invoke),
                    None => learned_order_native::order(&scored),
                };
                result.inspect_err(|_| {
                    self.metrics
                        .ranker_unavailable
                        .fetch_add(1, Ordering::Relaxed);
                })?
            };
            #[cfg(not(feature = "hia-native"))]
            let order = {
                scored.sort_by(|left, right| right.1.cmp(&left.1).then(left.0.cmp(&right.0)));
                scored
                    .into_iter()
                    .map(|(index, _)| index)
                    .collect::<Vec<_>>()
            };
            let ranked = order
                .into_iter()
                .map(|source| items[source].clone())
                .collect::<Vec<_>>();
            Ok((
                CognitiveRankObservation {
                    policy_digest: self.policy_digest,
                    propensity: ProbabilityQ32::ONE,
                    applied: true,
                },
                Some(ranked),
            ))
        })?;
        execution.check()?;
        if let Some(ranked) = ranked {
            items.clone_from_slice(&ranked);
        }
        if observation.applied {
            self.metrics
                .rankings_applied
                .fetch_add(1, Ordering::Relaxed);
        } else {
            self.metrics
                .unsupported_abstentions
                .fetch_add(1, Ordering::Relaxed);
        }
        Ok(observation)
    }
}

fn current_unix_micros() -> Result<u64, String> {
    let elapsed = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|error| error.to_string())?;
    u64::try_from(elapsed.as_micros()).map_err(|error| error.to_string())
}

#[cfg(test)]
mod metric_tests {
    use super::*;

    #[test]
    fn ranker_metrics_snapshot_is_monotonic_and_reason_specific() {
        let counters = CognitiveRankerCountersV1::default();
        counters.rankings_applied.fetch_add(2, Ordering::Relaxed);
        counters
            .unsupported_abstentions
            .fetch_add(3, Ordering::Relaxed);
        counters
            .current_view_failures
            .fetch_add(5, Ordering::Relaxed);
        counters
            .revalidation_failures
            .fetch_add(7, Ordering::Relaxed);
        counters
            .prediction_failures
            .fetch_add(11, Ordering::Relaxed);
        counters.ranker_unavailable.fetch_add(13, Ordering::Relaxed);
        counters
            .identity_rejections
            .fetch_add(17, Ordering::Relaxed);
        counters.input_rejections.fetch_add(19, Ordering::Relaxed);
        assert_eq!(
            counters.snapshot(),
            CognitiveRankerMetricsV1 {
                rankings_applied: 2,
                unsupported_abstentions: 3,
                current_view_failures: 5,
                revalidation_failures: 7,
                prediction_failures: 11,
                ranker_unavailable: 13,
                identity_rejections: 17,
                input_rejections: 19,
            }
        );
    }
}

#[cfg(test)]
#[path = "cognitive_ranker_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "cognitive_registry_owner_tests.rs"]
mod current_owner_tests;
