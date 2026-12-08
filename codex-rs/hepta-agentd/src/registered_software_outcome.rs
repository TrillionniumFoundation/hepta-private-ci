//! Join the actual selected program's observation to the original Decision
//! and current-cut Memory. This records an environment outcome; the existing
//! policy-imitation learner remains unchanged and receives no new target.

use std::sync::Arc;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SourceDraft;
use codex_hepta_memory::SourceRevisionId;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

#[path = "registered_outcome_reception.rs"]
mod reception;
pub use reception::RegisteredProgramReceptionOwnerV1;
#[path = "fresh_goal_error.rs"]
pub(crate) mod fresh;

use crate::HostCurrentCutMemoryV1;
use crate::IntuitionPolicyLearningSink;
use crate::NativeTerminalSignedOutcomeWireV1;
use crate::PreparedRegisteredSoftwareActionV1;
use crate::RegisteredSoftwareActionObservationV1;
use crate::SemanticPredictionResultV1;
use crate::SignedNativeTerminalOutcomeV1;

/// An independently enrolled Observer owns its actual signing key. The native
/// actor receives signatures for the immutable factual material only, never a
/// key or a way to mint Generator, evaluation, effect or adoption permission.
pub trait RegisteredSoftwareObserverV1: Send + Sync {
    fn principal(&self) -> AuthenticatedPrincipalV1;
    fn sign_observed(
        &self,
        material: &RegisteredSoftwareOutcomeSigningV1,
    ) -> SemanticPredictionResultV1<RegisteredSoftwareOutcomeSignaturesV1>;
}

pub struct RegisteredSoftwareOutcomeSigningV1 {
    outcome: AuthenticatedOutcomeV1,
    relation: Vec<u8>,
    now: u64,
}

impl RegisteredSoftwareOutcomeSigningV1 {
    pub fn outcome(&self) -> &AuthenticatedOutcomeV1 {
        &self.outcome
    }
    pub fn relation_payload(&self) -> &[u8] {
        &self.relation
    }
    pub fn now(&self) -> u64 {
        self.now
    }
}

pub struct RegisteredSoftwareOutcomeSignaturesV1 {
    pub outcome: SignedLearningEvidenceV1,
    pub relation: SignedLearningEvidenceV1,
}

pub struct RegisteredSoftwareOutcomeOwnerV1 {
    pub(crate) learning: Arc<IntuitionPolicyLearningSink>,
    memory: Arc<HostCurrentCutMemoryV1>,
    access: CognitiveAccess,
    observer: Arc<dyn RegisteredSoftwareObserverV1>,
    clock: Arc<dyn AuthorityClock>,
}

pub struct RegisteredSoftwareOutcomeReceiptV1 {
    pub append: Option<AppendReceipt>,
    pub outcome_source: SourceRevisionId,
    pub semantic_source: SourceRevisionId,
    pub relation_digest: Digest32,
    /// Original CurrentCut index with all three source citations. A descriptive
    /// cold routing record only, never a Replay or ModelUpdate grant.
    pub feedback_memory: Option<codex_hepta_memory::MemoryRevisionRecord>,
}

#[derive(Debug, thiserror::Error)]
#[error(
    "registered program Outcome was durably acknowledged before current Memory revalidation failed: {reason}"
)]
pub struct RegisteredSoftwareOutcomeAcknowledgedErrorV1 {
    pub append: AppendReceipt,
    pub reason: String,
}

impl RegisteredSoftwareOutcomeOwnerV1 {
    pub(crate) fn original_clock(&self) -> Arc<dyn AuthorityClock> {
        self.clock.clone()
    }
    pub(crate) fn require_independent_subject(
        &self,
        subject: &codex_hepta_contracts::AgentId,
    ) -> SemanticPredictionResultV1<()> {
        if self.memory.owner_agent_id() != subject {
            return Err("independent verifier differs from original Outcome Memory owner".into());
        }
        Ok(())
    }
    pub(crate) fn require_feedback_owner(
        &self,
        feedback: &crate::ObservedGoalErrorFeedbackConsumerV1,
    ) -> SemanticPredictionResultV1<()> {
        feedback.require_original_owners(&self.memory, &self.learning)
    }
    pub fn new(
        memory: Arc<HostCurrentCutMemoryV1>,
        access: CognitiveAccess,
        learning: Arc<IntuitionPolicyLearningSink>,
        observer: Arc<dyn RegisteredSoftwareObserverV1>,
        clock: Arc<dyn AuthorityClock>,
    ) -> SemanticPredictionResultV1<Self> {
        if memory.owner_agent_id() != access.agent_id() {
            return Err("actual registered Outcome Memory owner differs".into());
        }
        Ok(Self {
            learning,
            memory,
            access,
            observer,
            clock,
        })
    }

    pub(crate) async fn record_actual(
        &self,
        action: &PreparedRegisteredSoftwareActionV1,
        observation: &RegisteredSoftwareActionObservationV1,
        state: &crate::AgentdState,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
    ) -> SemanticPredictionResultV1<RegisteredSoftwareOutcomeReceiptV1> {
        self.record_origin(
            &crate::registered_outcome_origin::RegisteredOutcomeOriginV1::Canonical {
                action,
                state,
                record,
            },
            observation,
        )
        .await
    }

    pub(crate) async fn record_independent_verification(
        &self,
        action: &crate::registered_verification_controller::PreparedRegisteredVerificationV1,
        observation: &RegisteredSoftwareActionObservationV1,
    ) -> SemanticPredictionResultV1<RegisteredSoftwareOutcomeReceiptV1> {
        self.record_origin(
            &crate::registered_outcome_origin::RegisteredOutcomeOriginV1::Independent(action),
            observation,
        )
        .await
    }

    pub(crate) async fn record_prospective(
        &self,
        action: &crate::PreparedProspectiveProgramV1,
        observation: &RegisteredSoftwareActionObservationV1,
    ) -> SemanticPredictionResultV1<RegisteredSoftwareOutcomeReceiptV1> {
        if action.capture_source().is_none() {
            return Err(
                "original prospective observation must be independently checked before signing"
                    .into(),
            );
        }
        self.record_origin(
            &crate::registered_outcome_origin::RegisteredOutcomeOriginV1::Prospective(action),
            observation,
        )
        .await
    }

    #[cfg(target_os="linux")]
    pub(crate) async fn record_learned_research(&self,original:&crate::research_learning_namespace::ResearchReadoutProgramAttemptV1)
        -> SemanticPredictionResultV1<RegisteredSoftwareOutcomeReceiptV1> {
        // Factual execution remains recordable after a source postcheck fails.
        // This requires the actual joint dispatch and fully collected terminal;
        // UNKNOWN never supplies an invented binary label or another dispatch.
        let observation=original.factual_original()?;
        self.record_origin(&crate::registered_outcome_origin::RegisteredOutcomeOriginV1::LearnedResearch(original.action()),observation).await
    }

    async fn record_origin(
        &self,
        source: &crate::registered_outcome_origin::RegisteredOutcomeOriginV1<'_>,
        observation: &RegisteredSoftwareActionObservationV1,
    ) -> SemanticPredictionResultV1<RegisteredSoftwareOutcomeReceiptV1> {
        source.require_run()?;
        if !Arc::ptr_eq(&self.learning, source.learning())
            || self.access.agent_id() != source.owner()
            || observation.request() != source.request()
        {
            return Err("actual Outcome source, selected program or original owner differs".into());
        }
        self.learning
            .with_writer(|writer| source.require_current_decision(writer))??;
        let now = self.clock.now_unix_ms()?;
        let observed_at = observation.completed_unix_ms();
        if observed_at == 0 || observed_at > now {
            return Err("actual observation host clock invalid".into());
        }
        let seconds = i64::try_from(observed_at / 1000)?;
        let (semantic_digest, semantic_bytes) = source.semantic()?;
        let mut citations = Vec::new();
        let mut originals = vec![
            ("predecision", semantic_digest, semantic_bytes),
            (
                "selected-program",
                observation.source_digest(),
                observation.source_bytes(),
            ),
        ];
        if let Some(bytes) = source.additional_source() {
            originals.push(("prospective-predecision", Digest32::of_bytes(bytes), bytes));
        }
        for (name, digest, bytes) in originals {
            citations.push(
                self.memory
                    .append_source(
                        &self.access,
                        &SourceDraft {
                            scope: CognitiveScope::AgentPrivate,
                            kind: LedgerSourceKind::PersistedToolResult,
                            event_key: format!("registered-program:{name}:{digest}"),
                            content: bytes.to_vec(),
                            observed_at_unix_seconds: seconds,
                        },
                    )
                    .await?,
            );
        }
        let relation = serde_json::to_vec(&serde_json::json!({
            "schema": "hepta.actual-selected-program-outcome-relation.v1",
            "target_semantics": "observed selected-program independent-reference success = 1 - goal_error; no fitting authorization",
            "run_id": source.request().run_id, "action_id": source.request().action_id,
            "candidate_id": source.request().candidate_id, "public_evidence_sha256": source.request().public_evidence_sha256,
            "decision_record_id": source.original().decision.record_id.as_str(),
            "decision_event_sha256": source.decision_event().to_string(), "ledger_binding_sha256": source.ledger_binding().to_string(),
            "canonical_observation_sha256": source.canonical_observation().map(|v|v.to_string()),
            "semantic_source_sha256": semantic_digest.to_string(), "outcome_source_sha256": observation.source_digest().to_string(),
            "operation_id": observation.operation_id().map(|value| value.to_string()),
            "memory_citations": citations, "observed_at_ms": observed_at,
            "goal_error": observation.goal_error(), "counterfactual": false,
            "learning_target_recipe": source.target_route(), "controller_source": source.name(),
        }))?;
        let relation_digest = Digest32::of_bytes(&relation);
        self.memory
            .create_memory(
                &self.access,
                &MemoryDraft {
                    stable_key: format!("actual-program-outcome:{relation_digest}"),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content: String::from_utf8(relation.clone())?,
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: seconds,
                        valid_to_unix_seconds: None,
                        citations: citations.clone(),
                    },
                },
            )
            .await?;
        let mut result = RegisteredSoftwareOutcomeReceiptV1 {
            append: None,
            semantic_source: citations[0].clone(),
            outcome_source: citations[1].clone(),
            relation_digest,
            feedback_memory: None,
        };
        let Some(goal_error) = observation.goal_error() else {
            // The original UNKNOWN receipt remains in Memory. No binary
            // Outcome, credit batch or learner target is invented.
            return Ok(result);
        };
        let outcome = AuthenticatedOutcomeV1 {
            record_id: StableId::new(format!("registered-outcome:{relation_digest}"))?,
            outcome_id: StableId::new(format!(
                "registered-result:{}",
                observation.source_digest()
            ))?,
            episode_id: source.original().decision.episode_id.clone(),
            observer: self.observer.principal(),
            observed_at: Some(observed_at),
            value: Some(if goal_error {
                FixedQ32::ZERO
            } else {
                FixedQ32::ONE
            }),
            unit_profile_digest: Digest32::of_bytes(
                b"hepta.registered-program.actual-selected-reference-success.v1:1-goal_error",
            ),
            support_digest: relation_digest,
            watermark: OutcomeWatermarkV1 {
                latest_observable_at: observed_at,
                expected_delay_profile_digest: Digest32::of_bytes(
                    b"hepta.registered-program.actual-child-completion.v1",
                ),
                terminality: OutcomeTerminalityV1::Terminal,
                censoring_reason: None,
                correction_predecessor: None,
                finalized_at: Some(observed_at),
            },
        };
        let mut relation_payload =
            b"hepta.agentd.registered-program.signed-outcome-join.v1".to_vec();
        relation_payload.extend_from_slice(&(relation.len() as u64).to_le_bytes());
        relation_payload.extend_from_slice(&relation);
        relation_payload.extend_from_slice(&outcome_signing_payload_v2(&outcome));
        let material = RegisteredSoftwareOutcomeSigningV1 {
            outcome,
            relation: relation_payload,
            now: self.clock.now_unix_ms()?,
        };
        let evidence = self.observer.sign_observed(&material)?;
        // This existing wire type contains generic Outcome + two evidence
        // envelopes only; no native-terminal physical status is fabricated.
        let wire = NativeTerminalSignedOutcomeWireV1::from_signed(&SignedNativeTerminalOutcomeV1 {
            outcome: material.outcome.clone(),
            outcome_evidence: evidence.outcome.clone(),
            relation_evidence: evidence.relation.clone(),
        });
        let signed_source = serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.registered-program.original-signed-outcome.v1", "signed": wire,
            "relation": serde_json::from_slice::<serde_json::Value>(&relation)?,
            "relation_payload_sha256": Digest32::of_bytes(&material.relation).to_string(),
        }))?;
        let signed_citation = self
            .memory
            .append_source(
                &self.access,
                &SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::PersistedToolResult,
                    event_key: format!("registered-program-signed-outcome:{relation_digest}"),
                    content: signed_source.clone(),
                    observed_at_unix_seconds: seconds,
                },
            )
            .await?;
        let mut current_sources = vec![
            (&citations[0], semantic_bytes),
            (&citations[1], observation.source_bytes()),
            (&signed_citation, signed_source.as_slice()),
        ];
        if let Some(bytes) = source.additional_source() {
            current_sources.push((&citations[2], bytes));
        }
        for (citation, expected) in &current_sources {
            if self
                .memory
                .read_citation(&self.access, citation)
                .await?
                .content
                != *expected
            {
                return Err("current actual outcome Memory source changed before append".into());
            }
        }
        let append = self
            .learning
            .with_writer(|writer| -> SemanticPredictionResultV1<_> {
                source.require_current_decision(writer)?;
                let now = self.clock.now_unix_ms()?;
                let verifier = writer.verifier();
                let observer = verifier.verify(
                    LearningEvidenceRoleV1::Observer,
                    &evidence.outcome,
                    &outcome_signing_payload_v2(&material.outcome),
                    now,
                )?;
                let relation_observer = verifier.verify(
                    LearningEvidenceRoleV1::Observer,
                    &evidence.relation,
                    &material.relation,
                    now,
                )?;
                if observer.principal() != relation_observer.principal()
                    || observer.controller_id() != relation_observer.controller_id()
                {
                    return Err(
                        "actual Outcome and source relation have different Observers".into(),
                    );
                }
                let predecessor = writer.snapshot()?.head_digest;
                Ok(writer.append_outcome(predecessor, material.outcome, &evidence.outcome, now)?)
            })??;
        for (citation, expected) in &current_sources {
            match self.memory.read_citation(&self.access, citation).await {
                Ok(value) if value.content == *expected => {}
                _ => return Err(RegisteredSoftwareOutcomeAcknowledgedErrorV1 {
                    append,
                    reason:
                        "original current-cut citation unavailable or changed after acknowledgement"
                            .into(),
                }
                .into()),
            }
        }
        let index = serde_json::to_string(&serde_json::json!({
            "schema":"hepta.registered-program.observed-feedback-index.v1",
            "request_sha256": Digest32::of_bytes(&crate::cell_semantic_wire::public_canonical_bytes(&serde_json::to_value(source.request())?)?).to_string(),
            "relation_sha256": relation_digest.to_string(),
            "decision_event_sha256": source.decision_event().to_string(),
            "outcome_event_sha256": append.event_digest.to_string(),
            "outcome_chain_sha256": append.chain_digest.to_string(),
            "outcome_sequence": append.sequence.get(),
            "semantic_source_sha256": semantic_digest.to_string(),
            "outcome_source_sha256": observation.source_digest().to_string(),
            "signed_source_sha256": Digest32::of_bytes(&signed_source).to_string(),
            "authority": "descriptive-original-source-only",
        }))?;
        let mut feedback_citations =
            vec![citations[0].clone(), citations[1].clone(), signed_citation];
        if source.additional_source().is_some() {
            feedback_citations.push(citations[2].clone());
        }
        let feedback = self
            .memory
            .create_memory(
                &self.access,
                &MemoryDraft {
                    stable_key: format!("observed-program-feedback:{relation_digest}"),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content: index,
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: seconds,
                        valid_to_unix_seconds: None,
                        citations: feedback_citations,
                    },
                },
            )
            .await
            .map_err(|error| RegisteredSoftwareOutcomeAcknowledgedErrorV1 {
                append: append.clone(),
                reason: format!("feedback index after actual Outcome: {error}"),
            })?;
        result.feedback_memory = Some(feedback);
        result.append = Some(append);
        Ok(result)
    }
}

#[path = "registered_software_capture_source.rs"]
mod prospective_capture;
