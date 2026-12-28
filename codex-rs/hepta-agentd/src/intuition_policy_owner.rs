//! Explicit process-local policy selection. The learning owner serializes CAS
//! with actual Decision append; immutable hosts keep their original pins.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::Weak;

use codex_hepta_intuition::PolicyGeneration;
use codex_hepta_types::Digest32;

use super::AgentdIntuitionPolicyError;
use super::AgentdIntuitionPolicyHostV1;
use super::AgentdIntuitionPolicyPinsV2;
use super::IntuitionPolicyLearningSink;
use super::PreparedAgentdIntuitionDecisionV3;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalRuntimeErrorV1;
use crate::SharedTerminalRuntimeModelV1;

#[derive(Clone, Debug)]
pub struct AgentdIntuitionPolicyRevisionV1 {
    owner: Weak<()>,
    revision: u64,
    generation: PolicyGeneration,
    model: Digest32,
}

impl AgentdIntuitionPolicyRevisionV1 {
    pub fn revision(&self) -> u64 {
        self.revision
    }

    pub fn generation(&self) -> PolicyGeneration {
        self.generation
    }

    pub fn model_artifact_digest(&self) -> Digest32 {
        self.model
    }

    fn matches(&self, other: &Self) -> bool {
        Weak::ptr_eq(&self.owner, &other.owner)
            && self.revision == other.revision
            && self.generation == other.generation
            && self.model == other.model
    }
}

/// A snapshot is a staleable input, not a promise that a later commit will pass.
#[derive(Clone)]
pub struct AgentdIntuitionPolicySelectionV1 {
    revision: AgentdIntuitionPolicyRevisionV1,
    host: Arc<AgentdIntuitionPolicyHostV1>,
    pins: Arc<AgentdIntuitionPolicyPinsV2>,
    model: Option<SharedTerminalRuntimeModelV1>,
    qualification: Option<PreparedAgentdIntuitionDecisionV3>,
    handoff: Option<AgentdIntuitionPolicyHandoffReceiptV1>,
}

impl AgentdIntuitionPolicySelectionV1 {
    pub fn revision(&self) -> &AgentdIntuitionPolicyRevisionV1 {
        &self.revision
    }

    pub fn host(&self) -> &Arc<AgentdIntuitionPolicyHostV1> {
        &self.host
    }

    pub fn pins(&self) -> &AgentdIntuitionPolicyPinsV2 {
        &self.pins
    }

    pub fn model(&self) -> Option<&SharedTerminalRuntimeModelV1> {
        self.model.as_ref()
    }

    /// Exact original signed qualification; expiry is never extended by adoption.
    pub fn qualification(&self) -> Option<&PreparedAgentdIntuitionDecisionV3> {
        self.qualification.as_ref()
    }

    /// Read the last successful CAS using its original admission time. This
    /// bounded process-local fact lets a lost-reply caller avoid repeating work.
    pub fn handoff(&self) -> Option<&AgentdIntuitionPolicyHandoffReceiptV1> {
        self.handoff.as_ref()
    }
}

/// Historical process-local selection fact. This is not a durable archive,
/// FinalUse token, publication acknowledgement or effect authority.
#[derive(Clone, Debug)]
pub struct AgentdIntuitionPolicyHandoffReceiptV1 {
    pub prior: AgentdIntuitionPolicyRevisionV1,
    pub current: AgentdIntuitionPolicyRevisionV1,
    pub prepared_digest: Digest32,
    pub profile_qualification_payload_digest: Digest32,
    pub dataset_digest: Digest32,
    pub learning_head: Digest32,
    pub admitted_at: u64,
}

pub struct AgentdIntuitionPolicyOwnerV1 {
    identity: Arc<()>,
    learning: Arc<IntuitionPolicyLearningSink>,
    selected: Mutex<AgentdIntuitionPolicySelectionV1>,
}

impl AgentdIntuitionPolicyOwnerV1 {
    pub fn new(host: Arc<AgentdIntuitionPolicyHostV1>) -> Result<Self, AgentdIntuitionPolicyError> {
        let product = host
            .product
            .as_ref()
            .ok_or(AgentdIntuitionPolicyError::ProductHostRequired)?;
        let learning = Arc::clone(&product.learning);
        let identity = Arc::new(());
        let revision = AgentdIntuitionPolicyRevisionV1 {
            owner: Arc::downgrade(&identity),
            revision: 0,
            generation: product.pins.policy_generation,
            model: product.pins.model_artifact_digest,
        };
        let mut ledger = learning
            .writer
            .lock()
            .map_err(|_| AgentdIntuitionPolicyError::LearningLockPoisoned)?;
        if ledger.policy_owner.is_some() {
            return Err(AgentdIntuitionPolicyError::InvalidHost(
                "policy selection owner already attached",
            ));
        }
        ledger.policy_owner = Some(Arc::downgrade(&identity));
        ledger.selected_policy = Some(Arc::downgrade(&host));
        drop(ledger);
        Ok(Self {
            identity,
            learning,
            selected: Mutex::new(AgentdIntuitionPolicySelectionV1 {
                revision,
                pins: Arc::new(product.pins.clone()),
                host,
                model: None,
                qualification: None,
                handoff: None,
            }),
        })
    }

    pub fn snapshot(&self) -> Result<AgentdIntuitionPolicySelectionV1, AgentdIntuitionPolicyError> {
        // Lock order is always learning, then selection. No guard crosses await.
        let _ledger = self
            .learning
            .writer
            .lock()
            .map_err(|_| AgentdIntuitionPolicyError::LearningLockPoisoned)?;
        self.selected
            .lock()
            .map(|selected| selected.clone())
            .map_err(|_| AgentdIntuitionPolicyError::LearningLockPoisoned)
    }

    pub(crate) fn require_learning_sink(
        &self,
        learning: &Arc<IntuitionPolicyLearningSink>,
    ) -> Result<(), AgentdIntuitionPolicyError> {
        if Arc::ptr_eq(&self.learning, learning) {
            Ok(())
        } else {
            Err(AgentdIntuitionPolicyError::PreparedOwnerMismatch)
        }
    }

    /// Only the native runtime can supply the resident, revalidated model.
    /// Final admission and qualification are checked under the actual writer.
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn adopt(
        &self,
        expected: AgentdIntuitionPolicyRevisionV1,
        host: Arc<AgentdIntuitionPolicyHostV1>,
        prepared: PreparedAgentdIntuitionDecisionV3,
        model: SharedTerminalRuntimeModelV1,
        candidate: &SharedTerminalCandidateV1,
        admission_clock: impl FnOnce() -> Result<u64, SharedTerminalRuntimeErrorV1>,
    ) -> Result<AgentdIntuitionPolicyHandoffReceiptV1, SharedTerminalRuntimeErrorV1> {
        host.require_learning_sink(&self.learning)?;
        let product = host
            .product
            .as_ref()
            .ok_or(AgentdIntuitionPolicyError::ProductHostRequired)?;
        let artifact = candidate.artifact();
        if artifact.artifact_digest != product.pins.model_artifact_digest
            || artifact.generation.get() != product.pins.policy_generation.get()
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "policy model identity",
            ));
        }
        let mut ledger = self
            .learning
            .writer
            .lock()
            .map_err(|_| AgentdIntuitionPolicyError::LearningLockPoisoned)?;
        let mut selected = self
            .selected
            .lock()
            .map_err(|_| AgentdIntuitionPolicyError::LearningLockPoisoned)?;
        if !expected.matches(&selected.revision)
            || !Weak::ptr_eq(&expected.owner, &Arc::downgrade(&self.identity))
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "stale policy revision",
            ));
        }
        let prior = &selected.host;
        host.require_identity(&prior.agent_id, prior.spawn_generation)?;
        if host.verifier.trust_digest() != prior.verifier.trust_digest()
            || selected.revision.generation.get().checked_add(1)
                != Some(product.pins.policy_generation.get())
            || selected.revision.model == product.pins.model_artifact_digest
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "policy version transition",
            ));
        }
        if prepared.owner_agent_id != host.agent_id
            || prepared.owner_spawn_generation != host.spawn_generation
            || prepared.owner_trust_digest != host.verifier.trust_digest()
            || ledger.writer.verifier().trust_digest() != prepared.owner_trust_digest
        {
            return Err(AgentdIntuitionPolicyError::PreparedOwnerMismatch.into());
        }
        let binding = super::product_host_binding_digest(
            &host.agent_id,
            host.spawn_generation,
            host.verifier.trust_digest(),
            &product.pins,
            prepared.decision.authentication_digest,
        );
        if binding != prepared.host_binding_digest || prepared.production.is_none() {
            return Err(AgentdIntuitionPolicyError::PreparedProfileMismatch.into());
        }
        let now = admission_clock()?;
        super::validate_prepared_time(
            prepared.prepared_at,
            prepared.qualification_expires_at,
            now,
        )?;
        prepared
            .qualification
            .verify_at(ledger.writer.verifier(), now)
            .map_err(AgentdIntuitionPolicyError::QualificationV3)?;
        candidate.revalidate_ledger(&ledger.writer, now)?;
        let revision = AgentdIntuitionPolicyRevisionV1 {
            owner: Arc::downgrade(&self.identity),
            revision: selected.revision.revision.checked_add(1).ok_or(
                SharedTerminalRuntimeErrorV1::Binding("policy revision exhausted"),
            )?,
            generation: product.pins.policy_generation,
            model: product.pins.model_artifact_digest,
        };
        let receipt = AgentdIntuitionPolicyHandoffReceiptV1 {
            prior: selected.revision.clone(),
            current: revision.clone(),
            prepared_digest: prepared.prepared_digest,
            profile_qualification_payload_digest: prepared
                .decision
                .profile_qualification_payload_digest,
            dataset_digest: artifact.dataset_digest,
            learning_head: ledger.writer.snapshot()?.head_digest,
            admitted_at: now,
        };
        // Both state changes happen before releasing the same writer lock that
        // every direct or canonical product Decision commit must acquire.
        ledger.selected_policy = Some(Arc::downgrade(&host));
        *selected = AgentdIntuitionPolicySelectionV1 {
            revision,
            pins: Arc::new(product.pins.clone()),
            host,
            model: Some(model),
            qualification: Some(prepared),
            handoff: Some(receipt.clone()),
        };
        Ok(receipt)
    }
}
