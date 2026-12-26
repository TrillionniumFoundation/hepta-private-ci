//! A narrow, host-owned Memory writer with an independently durable current cut.
//!
//! The external frontier and real authority/clock custody must survive rollback
//! of the Cognitive directory. A coordinated rollback of all of them is outside
//! this host trust model. File-frontier capacity/error fences; never reset it.
//! Pending is not an old Current: interrupted work is unavailable until a
//! separate authenticated reconciliation protocol is implemented.

use std::fs::File;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityFrontierStore;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveRecoveryAnchor;
use codex_hepta_memory::CognitiveRecoveryError;
use codex_hepta_memory::CognitiveRecoveryRequirement;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryRevisionRecord;
use codex_hepta_memory::ProductionAuthorityVerifier;
use codex_hepta_memory::SharedExperienceGrantV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_memory::SharedReplayConsumerOutcomeV1;
use codex_hepta_memory::SharedReplayOwnerV1;
use codex_hepta_memory::SourceCitationRecord;
use codex_hepta_memory::SourceDraft;
use codex_hepta_memory::SourceRevisionId;
use codex_hepta_memory::StableMemoryId;
use codex_hepta_neuron::CellHeadSourceRowsViewV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_paths::HeptaAgentLayout;
use serde::Deserialize;
use serde::Serialize;
use tokio::sync::Semaphore;
use tokio::sync::SemaphorePermit;

use crate::CellHeadMemoryPayloadGroupV1;
use crate::CellHeadMemoryReplayEntryV1;
use crate::CellHeadMemoryReplayTargetV1;
use crate::with_cell_head_memory_replay_v1;

#[path = "cognitive_current_cut_mutation.rs"]
mod mutation;

#[path = "cognitive_current_cut_authority.rs"]
mod authority;
pub use authority::HostMemoryRecoveryScopeV1;
pub use authority::RegistryMemoryAuthorityV1;
pub use authority::host_memory_recovery_binding_v1;

#[path = "cognitive_current_cut_dual_publication.rs"]
mod dual_publication;
#[path = "cognitive_current_cut_dual_source.rs"]
mod dual_source;
pub use dual_publication::CellHeadDualNextUseLeaseV1;
pub use dual_publication::CellHeadDualNextUseMaterialV1;
pub use dual_publication::CellHeadDualNextUseOutcomeV1;
pub use dual_publication::CellHeadDualPublicationEntryV1;
pub use dual_publication::CellHeadDualPublicationLeaseV1;
pub use dual_publication::CellHeadDualPublicationPreviewV1;
pub use dual_publication::CellHeadDualPublicationScopeOutcomeV1;
pub(crate) use dual_publication::DualPublicationSourceIdentity;
pub use dual_publication::cell_head_dual_next_use_binding_v1;
pub use dual_publication::cell_head_dual_publication_binding_v1;
pub use dual_source::CellHeadDualCurrentReplayOutcomeV1;
pub use dual_source::CellHeadDualCurrentReplayRequestV1;
#[path = "cognitive_current_cut_pair.rs"]
mod paired;
pub use paired::CellHeadCurrentReplayPairOutcomeV1;
pub use paired::CellHeadCurrentReplayRequestV1;
pub use paired::with_current_cell_head_replay_pair_v1;
#[path = "cognitive_current_cut_parent_use.rs"]
mod parent_use;
#[path = "cognitive_current_cut_replay_restore.rs"]
mod replay_restore;
pub use parent_use::CellHeadParentPreparationEntryV1;
pub use parent_use::CellHeadParentPreparationLeaseV1;
pub use parent_use::CellHeadParentPreparationOutcomeV1;
pub use parent_use::CellHeadParentPreparationRequestV1;
pub use parent_use::CellHeadParentReauthorizationPreviewV1;
pub use parent_use::CellHeadParentUseEntryV1;
pub use parent_use::CellHeadParentUseLeaseV1;
pub use parent_use::CellHeadParentUseOriginPreviewV1;
pub use parent_use::CellHeadParentUseOriginV1;
pub use parent_use::CellHeadParentUseOutcomeV1;
pub use parent_use::CellHeadParentUseRequestV1;
pub use parent_use::cell_head_parent_preparation_binding_v1;
pub use parent_use::cell_head_parent_use_binding_v1;

const PROFILE: &str = "hepta.host.memory-exact-current-cut.v1";
type Result<T> = std::result::Result<T, HostCurrentCutMemoryErrorV1>;
use HostCurrentCutMemoryErrorV1 as E;

#[derive(Debug, thiserror::Error)]
pub enum HostCurrentCutMemoryErrorV1 {
    #[error("invalid current-cut Memory request: {0}")]
    Invalid(&'static str),
    #[error("current-cut Memory owner is fenced: {0}")]
    Fenced(&'static str),
    #[error("current-cut Memory authority rejected: {0}")]
    Authority(String),
    #[error(transparent)]
    Trust(#[from] AuthorityTrustError),
    #[error(transparent)]
    Io(#[from] std::io::Error),
    #[error(transparent)]
    Encoding(#[from] serde_json::Error),
    #[error(transparent)]
    Memory(#[from] CognitiveStoreError),
    #[error(transparent)]
    Recovery(#[from] CognitiveRecoveryError),
    #[error(transparent)]
    Source(#[from] CellHeadTrainingErrorV1),
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "phase", rename_all = "snake_case", deny_unknown_fields)]
enum CutPhase {
    Uninitialized,
    Provisioning {
        operation: Sha256Digest,
    },
    Current {
        anchor: CognitiveRecoveryAnchor,
    },
    Pending {
        previous: CognitiveRecoveryAnchor,
        operation: Sha256Digest,
    },
}

/// Complete external CAS value. Deserialize reads a descriptive frontier;
/// authenticity/currentness comes only from the independently retained store.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MemoryCurrentCutFrontierV1 {
    profile: String,
    binding_digest: Sha256Digest,
    sequence: u64,
    phase: CutPhase,
}

impl MemoryCurrentCutFrontierV1 {
    /// Used solely as the initial value of a genuinely absent external store.
    /// Never recreate this value/file to recover an existing owner.
    pub fn uninitialized(
        layout: &HeptaAgentLayout,
        scope: &HostMemoryRecoveryScopeV1,
    ) -> Result<Self> {
        let binding = host_memory_recovery_binding_v1(layout, scope)?;
        Ok(Self {
            profile: PROFILE.into(),
            binding_digest: hash(&("hepta.host.memory-recovery.binding.v1", binding))?,
            sequence: 0,
            phase: CutPhase::Uninitialized,
        })
    }

    pub fn phase_name(&self) -> &'static str {
        match self.phase {
            CutPhase::Uninitialized => "uninitialized",
            CutPhase::Provisioning { .. } => "provisioning",
            CutPhase::Current { .. } => "current",
            CutPhase::Pending { .. } => "pending",
        }
    }

    pub fn sequence(&self) -> u64 {
        self.sequence
    }

    fn next(&self, phase: CutPhase) -> Result<Self> {
        Ok(Self {
            sequence: self
                .sequence
                .checked_add(1)
                .ok_or(E::Fenced("current-cut sequence exhausted"))?,
            phase,
            ..self.clone()
        })
    }

    fn anchor(&self) -> Result<&CognitiveRecoveryAnchor> {
        match &self.phase {
            CutPhase::Current { anchor } => Ok(anchor),
            _ => Err(E::Fenced("external frontier is not Current")),
        }
    }

    fn require_binding(&self, authority: &RegistryMemoryAuthorityV1) -> Result<()> {
        if self.profile != PROFILE || self.binding_digest != authority.binding_digest()? {
            return Err(E::Fenced("external current-cut owner/root/scope changed"));
        }
        Ok(())
    }
}

struct LiveCut {
    value: MemoryCurrentCutFrontierV1,
    failed: bool,
}

/// No raw CognitiveStore getter or Clone is exposed. All supported mutations
/// pass the same serialized Pending->Current gate. The external store should
/// be the tested FileAuthorityFrontierStoreV1 in distinct host custody; this
/// generic interface does not claim to attest that deployment assertion.
pub struct HostCurrentCutMemoryV1 {
    store: CognitiveStore,
    authority: Arc<RegistryMemoryAuthorityV1>,
    frontier: Arc<dyn AuthorityFrontierStore<MemoryCurrentCutFrontierV1>>,
    // Own the complete async operation without borrowing its mutable state.
    operation_gate: Semaphore,
    current: Mutex<LiveCut>,
}

impl HostCurrentCutMemoryV1 {
    /// The only legacy bootstrap path: a prior external Uninitialized value,
    /// an authorized durable Provisioning transition, and create-new root.
    /// Success closes the bootstrap handle and performs genuine exact-cut
    /// recovery before exposing an owner. Existing directories are refused.
    pub async fn initialize_absent(
        layout: &HeptaAgentLayout,
        authority: Arc<RegistryMemoryAuthorityV1>,
        frontier: Arc<dyn AuthorityFrontierStore<MemoryCurrentCutFrontierV1>>,
    ) -> Result<Self> {
        authority.require_layout(layout)?;
        let owner = &authority.scope().cut_owner_id;
        let previous = frontier.load(owner)?;
        previous.require_binding(&authority)?;
        if previous.phase != CutPhase::Uninitialized || previous.sequence != 0 {
            return Err(E::Fenced(
                "bootstrap requires the original Uninitialized frontier",
            ));
        }
        let pending = previous.next(CutPhase::Provisioning {
            operation: hash(&("initialize-absent-cognitive-root", &previous.binding_digest))?,
        })?;
        authority.admit_pending(|| {
            frontier.compare_and_set(owner, &previous, &pending)?;
            Ok(())
        })?;
        let root = checked_root(layout)?;
        std::fs::DirBuilder::new().mode(0o700).create(&root)?;
        // The directory entry, not only files inside it, must be durable.
        File::open(root.parent().ok_or(E::Invalid("Memory root parent"))?)?.sync_all()?;
        let store = CognitiveStore::open(layout).await?;
        let captured = store.recovery_anchor().await;
        // Release SQLite workers and the initial shared fence even on failure.
        store.close().await;
        let anchor = captured?;
        let current = pending.next(CutPhase::Current { anchor })?;
        frontier.compare_and_set(owner, &pending, &current)?;
        Self::open_current(layout, authority, frontier).await
    }

    /// Reopen only the independently retained exact Current cut. Pending and
    /// Provisioning never call legacy open or recapture a suspect backup.
    /// A reused recovery destination may require a newly issued real registry
    /// lease revision; no local random token or automatic renewal is invented.
    pub async fn open_current(
        layout: &HeptaAgentLayout,
        authority: Arc<RegistryMemoryAuthorityV1>,
        frontier: Arc<dyn AuthorityFrontierStore<MemoryCurrentCutFrontierV1>>,
    ) -> Result<Self> {
        authority.require_layout(layout)?;
        authority.check_current()?;
        let value = frontier.load(&authority.scope().cut_owner_id)?;
        value.require_binding(&authority)?;
        let anchor = value.anchor()?;
        let store = CognitiveStore::open_with_recovery(
            layout,
            CognitiveRecoveryRequirement::ExactCurrentCut(anchor),
            authority.production_authority(),
            authority.as_ref() as &dyn ProductionAuthorityVerifier,
        )
        .await?;
        let admitted = (|| {
            authority.check_current()?;
            if frontier.load(&authority.scope().cut_owner_id)? != value {
                return Err(E::Fenced("current cut changed during recovery"));
            }
            Ok(())
        })();
        if let Err(error) = admitted {
            store.close().await;
            return Err(error);
        }
        Ok(Self {
            store,
            authority,
            frontier,
            operation_gate: Semaphore::new(/*permits*/ 1),
            current: Mutex::new(LiveCut {
                value,
                failed: false,
            }),
        })
    }

    pub fn owner_agent_id(&self) -> &AgentId {
        self.store.owner_agent_id()
    }

    /// Diagnostic path, not another writable store capability.
    pub fn database_path(&self) -> &std::path::Path {
        self.store.path()
    }

    /// Only returns an already externally acknowledged current cut. This never
    /// manufactures a new witness from Pending or a suspect restored database.
    pub async fn current_anchor(&self) -> Result<CognitiveRecoveryAnchor> {
        let _permit = self.begin_operation().await?;
        self.with_current(|current| {
            self.require_current(current)?;
            Ok(current.value.anchor()?.clone())
        })
    }

    pub async fn close(self) {
        self.store.close().await;
    }

    /// Descriptive owner reads, not Replay or ModelUpdate authorization. Hold
    /// the current-cut gate across the store read and recheck before returning.
    pub async fn read_memory_head(
        &self,
        access: &CognitiveAccess,
        memory_id: &StableMemoryId,
    ) -> Result<MemoryRevisionRecord> {
        self.check_access(access)?;
        let _permit = self.begin_operation().await?;
        self.with_current(|current| self.require_current(current))?;
        let record = self.store.read_memory_head(access, memory_id).await?;
        self.with_current(|current| self.require_current(current))?;
        Ok(record)
    }

    /// Resolve an actual stored citation with owner/scope/content checks. A
    /// Pending, revoked, changed or unavailable external cut never permits it.
    pub async fn read_citation(
        &self,
        access: &CognitiveAccess,
        citation: &SourceRevisionId,
    ) -> Result<SourceCitationRecord> {
        self.check_access(access)?;
        let _permit = self.begin_operation().await?;
        self.with_current(|current| self.require_current(current))?;
        let record = self.store.read_citation(access, citation).await?;
        self.with_current(|current| self.require_current(current))?;
        Ok(record)
    }

    // The permit, not a data-lock guard, owns the whole async operation.
    // Dropping an interrupted operation releases only serialization: an
    // already-published Pending cut remains fenced by require_current.
    async fn begin_operation(&self) -> Result<SemaphorePermit<'_>> {
        self.operation_gate
            .acquire()
            .await
            .map_err(|_| E::Fenced("current-cut operation gate closed"))
    }

    // No caller can suspend while this short state borrow is live. Every
    // supported read/mutation/replay already holds the operation permit.
    fn with_current<T>(&self, use_current: impl FnOnce(&mut LiveCut) -> Result<T>) -> Result<T> {
        let mut current = self
            .current
            .lock()
            .map_err(|_| E::Fenced("current-cut state lock poisoned"))?;
        use_current(&mut current)
    }

    fn require_current(&self, current: &mut LiveCut) -> Result<()> {
        if current.failed {
            return Err(E::Fenced("uncertain earlier operation"));
        }
        let observed = self.frontier.load(&self.authority.scope().cut_owner_id);
        match observed {
            Ok(observed) if observed == current.value => {}
            _ => {
                current.failed = true;
                return Err(E::Fenced(
                    "independent frontier changed or became unavailable",
                ));
            }
        }
        current.value.require_binding(&self.authority)?;
        current.value.anchor()?;
        self.authority.check_current()
    }
}

fn hash(value: &impl Serialize) -> Result<Sha256Digest> {
    Ok(Sha256Digest::for_bytes(&serde_json::to_vec(value)?))
}

fn checked_root(layout: &HeptaAgentLayout) -> Result<PathBuf> {
    let root = layout.cognitive_root();
    let parent = root.parent().ok_or(E::Invalid("Memory root parent"))?;
    if !root.is_absolute()
        || parent.canonicalize()? != parent
        || !parent.is_dir()
        || parent.metadata()?.permissions().mode() & 0o077 != 0
    {
        return Err(E::Invalid(
            "Memory parent must be existing canonical private host directory",
        ));
    }
    Ok(root.to_path_buf())
}

#[cfg(test)]
#[path = "cognitive_current_cut_host_tests.rs"]
mod tests;

pub use parent_use::CellHeadDerivedReplayPairOutcomeV1;
pub use parent_use::CellHeadParentReplayEntryV1;
pub use parent_use::CellHeadPreparationReplayEntryV1;
pub(crate) use parent_use::binding as derived_parent_use_binding;
pub use parent_use::with_current_cell_head_parent_replay_v1;
pub use parent_use::with_current_cell_head_preparation_replay_v1;

pub(crate) use parent_use::ParentUseSourceOwner;

pub use parent_use::CellHeadSourceAuthorityEntryV1;
pub use parent_use::CellHeadSourceAuthorityLeaseV1;
pub use parent_use::CellHeadSourceAuthorityOutcomeV1;
pub use parent_use::CellHeadSourceAuthorityOwnerV1;
pub use parent_use::CellHeadSourceAuthorityUseRequestV1;
pub use parent_use::cell_head_source_authority_use_bindings_v1;
pub use parent_use::with_current_cell_head_source_authority_v1;

pub use parent_use::CellHeadSourceAuthorityPreparationEntryV1;
pub use parent_use::CellHeadSourceAuthorityPreparationLeaseV1;
pub use parent_use::CellHeadSourceAuthorityPreparationOwnerV1;
pub use parent_use::cell_head_source_authority_preparation_bindings_v1;
pub use parent_use::with_current_cell_head_source_authority_preparation_v1;

pub use parent_use::CellHeadSourceAuthorityParentReplayEntryV1;
pub use parent_use::CellHeadSourceAuthorityPreparationReplayEntryV1;
pub use parent_use::CellHeadSourceAuthorityReplayOutcomeV1;
pub use parent_use::CellHeadThreeSourceAuthorityEntryV1;
pub use parent_use::CellHeadThreeSourceAuthorityLeaseV1;
pub use parent_use::CellHeadThreeSourceAuthorityOutcomeV1;
pub use parent_use::CellHeadThreeSourceAuthorityOwnerV1;
pub use parent_use::cell_head_three_source_authority_use_bindings_v1;
pub use parent_use::with_current_cell_head_source_authority_parent_replay_v1;
pub use parent_use::with_current_cell_head_source_authority_preparation_replay_v1;
pub use parent_use::with_current_cell_head_three_source_authority_v1;
