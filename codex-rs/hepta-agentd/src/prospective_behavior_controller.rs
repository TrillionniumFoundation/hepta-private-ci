//! A separate original randomized controller. Its one real effect is admitted
//! by FinalUse; its counterfactual policies remain uncalibrated DENY_ALL. This
//! route only records data and never fits on a prospective evaluation window.

use super::PreparedProspectiveBehaviorV1;
use super::ProspectiveBehaviorOwnerContextV1;
use super::ProspectiveBehaviorProcessV1;
use crate::AgentdFinalUseGrantProvider;
use crate::IntuitionPolicyLearningSink;
use crate::NativeTerminalDecisionV1;
use crate::ObservedGoalErrorShadowV1;
use crate::ProspectiveGoalErrorPoliciesV1;
use crate::RegisteredSoftwareActionRequestV1;
use crate::RegisteredSoftwareOutcomeOwnerV1;
use crate::SemanticPredictionResultV1;
use crate::cell_semantic_process::write_new;
use crate::cell_semantic_wire::public_canonical_bytes;
use crate::registered_execution_basis::RegisteredExecutionBasisV1;
use crate::registered_software_process::RegisteredProcessSourceV1;
use crate::registered_software_process::stage_registered_process;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::claim_final_use;
use codex_hepta_contracts::dispatch_final_use_with_witness;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_types::Digest32;
use std::fs::File;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;

/// The original enrolled Generator signs exact context/Decision material and
/// retains its own key. Signing an assignment does not certify independence.
pub trait ProspectiveBehaviorGeneratorV1: Send + Sync {
    fn principal(&self) -> AuthenticatedPrincipalV1;
    fn sign_original(
        &self,
        payload: &[u8],
        now: u64,
    ) -> SemanticPredictionResultV1<SignedLearningEvidenceV1>;
}

pub struct ProspectiveBehaviorIntentV1 {
    pub action_id: String,
    pub workload_episode_id: String,
    pub owner_context: ProspectiveBehaviorOwnerContextV1,
    pub directory: PathBuf,
    pub actor_attempts: PathBuf,
}

pub struct ProspectiveGoalErrorControllerV1 {
    pub(super) process: Arc<ProspectiveBehaviorProcessV1>,
    pub(super) shadow: Arc<tokio::sync::Mutex<ObservedGoalErrorShadowV1>>,
    pub(super) generator: Arc<dyn ProspectiveBehaviorGeneratorV1>,
    pub(super) outcomes: Arc<RegisteredSoftwareOutcomeOwnerV1>,
    final_use: FinalUseAuthority,
    grants: Arc<dyn AgentdFinalUseGrantProvider>,
    pub(super) claimed: Mutex<bool>,
}

/// Only this original native controller can construct a spendable prepared
/// action. A JSON preparation or a descriptive digest cannot be substituted.
pub struct PreparedProspectiveProgramV1 {
    pub(crate) request: RegisteredSoftwareActionRequestV1,
    pub(crate) policies: Arc<ProspectiveGoalErrorPoliciesV1>,
    pub(crate) original: NativeTerminalDecisionV1,
    pub(crate) learning: Arc<IntuitionPolicyLearningSink>,
    pub(crate) decision_event: Digest32,
    pub(crate) ledger_binding: Digest32,
    pub(super) prepared: PreparedProspectiveBehaviorV1,
    pub(super) config: crate::RegisteredSoftwareProcessConfigV1,
    pub(super) sources: std::collections::BTreeMap<PathBuf, Digest32>,
    pub(super) source: Vec<u8>,
    pub(super) captured_source: Option<Vec<u8>>,
    pub(super) workload_digest: Digest32,
    pub(super) context_payload: Vec<u8>,
    pub(super) context_signature: SignedLearningEvidenceV1,
    pub(super) clock: Arc<dyn AuthorityClock>,
    pub(super) expires: u64,
}

impl PreparedProspectiveProgramV1 {
    pub fn request(&self) -> &RegisteredSoftwareActionRequestV1 {
        &self.request
    }
    pub fn source_bytes(&self) -> &[u8] {
        &self.source
    }
    pub fn source_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.source)
    }
    pub(crate) fn capture_source(&self) -> Option<&[u8]> {
        self.captured_source.as_deref()
    }
    pub(crate) fn basis(&self) -> RegisteredExecutionBasisV1 {
        RegisteredExecutionBasisV1::ProspectiveBehavior {
            plan: self.source_digest(),
            workload: self.workload_digest,
        }
    }
    pub(crate) fn require_live_clock(&self) -> SemanticPredictionResultV1<()> {
        let now = self.clock.now_unix_ms()?;
        if now >= self.expires || now < self.prepared.completed_ms {
            return Err("original prospective action expired or clock regressed".into());
        }
        Ok(())
    }
    pub(crate) fn require_current_decision(
        &self,
        writer: &LedgerWriter,
    ) -> SemanticPredictionResultV1<()> {
        self.require_live_clock()?;
        let verified = writer.verifier().verify(
            LearningEvidenceRoleV1::Generator,
            &self.context_signature,
            &self.context_payload,
            self.clock.now_unix_ms()?,
        )?;
        if verified.principal().principal_id.as_str()
            != self.prepared.request.owner_context.principal_id
        {
            return Err("original prospective assignment principal changed".into());
        }
        let history = writer
            .historical_decision_receipt(
                self.original.predecessor,
                &self.original.decision,
                &self.original.evidence,
            )?
            .ok_or("original prospective Decision not acknowledged")?;
        if history.state != HistoricalAppendStateV1::WitnessAcknowledged
            || history.append.event_digest != self.decision_event
            || history.ledger_binding_digest != self.ledger_binding
        {
            return Err("original prospective Decision owner changed".into());
        }
        writer.verify_active_decision_binding(
            &self.original.decision.record_id,
            &self.original.decision.episode_id,
        )?;
        Ok(())
    }
    pub fn final_use_binding(&self) -> SemanticPredictionResultV1<FinalUseBinding> {
        Ok(FinalUseBinding {
            subject_id: self.policies.identity.agent_id.to_string(),
            destination_id: format!("registered-pure-software:{}", self.basis().workload()),
            request_sha256: Digest32::of_bytes(&public_canonical_bytes(&serde_json::to_value(
                &self.request,
            )?)?)
            .into_array(),
            scope_sha256: self.basis().effect_scope().into_array(),
            payload_sha256: self
                .request
                .public_evidence_sha256
                .parse::<Digest32>()?
                .into_array(),
        })
    }
}

impl ProspectiveGoalErrorControllerV1 {
    pub fn new(
        process: Arc<ProspectiveBehaviorProcessV1>,
        shadow: Arc<tokio::sync::Mutex<ObservedGoalErrorShadowV1>>,
        generator: Arc<dyn ProspectiveBehaviorGeneratorV1>,
        outcomes: Arc<RegisteredSoftwareOutcomeOwnerV1>,
        final_use: FinalUseAuthority,
        grants: Arc<dyn AgentdFinalUseGrantProvider>,
    ) -> SemanticPredictionResultV1<Self> {
        if !Arc::ptr_eq(&process.clock, &outcomes.original_clock()) {
            return Err(
                "prospective producer and Observer must share the original host clock".into(),
            );
        }
        Ok(Self {
            process,
            shadow,
            generator,
            outcomes,
            final_use,
            grants,
            claimed: Mutex::new(false),
        })
    }

    /// A single original sampled effect. Only factual capture follows it; no
    /// training, calibration, model adoption or implicit retry is performed.
    pub async fn execute_prepared(
        &self,
        action: PreparedProspectiveProgramV1,
    ) -> SemanticPredictionResultV1<super::evaluation::ProspectiveProgramCaptureV1> {
        if !Arc::ptr_eq(&action.learning, &self.outcomes.learning) {
            return Err("prospective effect belongs to another original ledger".into());
        }
        if self
            .process
            .recover_completed(&action.prepared.directory)?
            .source_bytes()
            != action.prepared.source_bytes()
        {
            return Err("original prospective draw changed before effect".into());
        }
        self.shadow
            .lock()
            .await
            .require_prospective_current(&action.policies)
            .await?;
        action
            .learning
            .with_writer(|w| action.require_current_decision(w))??;
        let binding = action.final_use_binding()?;
        let staged = stage_registered_process(
            &action.config,
            RegisteredProcessSourceV1 {
                request: &action.request,
                binding: &binding,
                semantic: action.policies.prediction.source_bytes(),
                basis: action.basis(),
                provenance: &action.source,
                sources: &action.sources,
            },
        )?;
        let path = action.config.attempts_root.join(
            Digest32::of_bytes(&public_canonical_bytes(&serde_json::to_value(
                &action.request,
            )?)?)
            .to_string(),
        );
        write_new(
            &path.join("original-decision-payload.bin"),
            &decision_signing_payload_v2(&action.original.decision)?,
        )?;
        write_new(
            &path.join("original-generator-evidence-payload.bin"),
            &action.original.evidence.signing_bytes(),
        )?;
        write_new(
            &path.join("original-generator-signature.bin"),
            &action.original.evidence.signature,
        )?;
        let grant = self.grants.signed_grant(&binding)?;
        staged.record_grant(&grant)?;
        let token = claim_final_use(&self.final_use, &grant, &binding)?;
        let pending =
            dispatch_final_use_with_witness(&self.final_use, token, &binding, |witness| {
                action
                    .learning
                    .try_with_writer(|w| -> SemanticPredictionResultV1<_> {
                        action.require_current_decision(w)?;
                        staged.spawn(witness)
                    })?
            })?
            .0?;
        let observed = tokio::task::spawn_blocking(move || pending.wait()).await??;
        let process = self.process.clone();
        let actor_directory = path.join("actor-result");
        let (mut action, observed, checked) =
            tokio::task::spawn_blocking(move || -> SemanticPredictionResultV1<_> {
                let checked =
                    process.observe_after_actual(&action.prepared, &actor_directory, &observed)?;
                Ok((action, observed, checked))
            })
            .await??;
        let mut captured =
            b"hepta.native-prospective-predecision-and-actual-observation.v1".to_vec();
        for bytes in [action.source.as_slice(), checked.source.as_slice()] {
            captured.extend_from_slice(&(bytes.len() as u64).to_le_bytes());
            captured.extend_from_slice(bytes);
        }
        action.captured_source = Some(captured);
        let receipt = self.outcomes.record_prospective(&action, &observed).await?;
        write_new(
            &path.join("prospective-observed-route.json"),
            &serde_json::to_vec(
                &serde_json::json!({"schema":"hepta.prospective-original-observed-route.v1",
            "decision_event_sha256":action.decision_event.to_string(),"outcome_event_sha256":receipt.append.as_ref().map(|a|a.event_digest.to_string()),
            "relation_sha256":receipt.relation_digest.to_string(),"source_sha256":action.source_digest().to_string(),
            "goal_error":observed.goal_error(),"unselected_target":null,"behavior_probability":0.5,
            "original_paired_observation":checked.value,
            "training_attempts":0,"authority":"DENY_ALL","candidate_adopted":false,"fold_independence_certified":false}),
            )?,
        )?;
        File::open(path)?.sync_all()?;
        Ok(super::evaluation::ProspectiveProgramCaptureV1 {
            action,
            owner: self.outcomes.clone(),
            receipt,
        })
    }
}
