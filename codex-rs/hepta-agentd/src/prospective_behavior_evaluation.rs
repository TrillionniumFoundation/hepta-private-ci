//! Materialize paired IPS/SNIPS inputs from the original signed ledger and
//! current Memory. This is a data producer, not a temporal/fold qualification.

use super::controller::PreparedProspectiveProgramV1;
use crate::ObservedGoalErrorEvaluatorV1;
use crate::RegisteredSoftwareOutcomeOwnerV1;
use crate::RegisteredSoftwareOutcomeReceiptV1;
use crate::SemanticPredictionResultV1;
use codex_hepta_intelligence_eval::OpeAction;
use codex_hepta_intelligence_eval::OpeRow;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use std::sync::Arc;

pub struct ProspectiveProgramCaptureV1 {
    pub(super) action: PreparedProspectiveProgramV1,
    pub(super) owner: Arc<RegisteredSoftwareOutcomeOwnerV1>,
    pub(super) receipt: RegisteredSoftwareOutcomeReceiptV1,
}

pub struct ProspectiveIpsEvidenceV1 {
    pub baseline: OpeRow,
    pub candidate: OpeRow,
    pub dataset: DatasetSnapshotReceiptV3,
    pub original_capture_digest: Digest32,
    pub authority: AuthorityPosture,
    pub scientific_independence_certified: bool,
}

impl ProspectiveProgramCaptureV1 {
    pub fn original_outcome(&self) -> &RegisteredSoftwareOutcomeReceiptV1 {
        &self.receipt
    }
    pub fn predecision_source_digest(&self) -> Digest32 {
        self.action.source_digest()
    }

    /// The Evaluator signs the original snapshot, never a Python PASS string.
    /// This receipt includes the owner's complete active objective projection;
    /// it does not pretend that a caller-selected subset is a new holdout.
    pub async fn freeze_original_ips_evidence(
        &self,
        snapshot_id: StableId,
        evaluator: &dyn ObservedGoalErrorEvaluatorV1,
    ) -> SemanticPredictionResultV1<ProspectiveIpsEvidenceV1> {
        let capture = self
            .action
            .capture_source()
            .ok_or("original prospective capture absent")?;
        self.owner
            .require_current_prospective_capture(&self.receipt, capture)
            .await?;
        let append = self
            .receipt
            .append
            .as_ref()
            .ok_or("UNKNOWN has no finalized OPE target")?;
        let plan=DatasetFreezePlanV2 {snapshot_id,objective_digest:self.action.policies.objective,inclusion_policy_digest:Digest32::of_bytes(b"original complete active objective projection; separately materialize exact prospective Decision/Outcome; no fold claims.v1")};
        let payload =
            self.action
                .learning
                .with_writer(|writer| -> SemanticPredictionResultV1<_> {
                    Ok(dataset_freeze_signing_payload_v2(
                        &writer.snapshot()?,
                        &plan,
                    )?)
                })??;
        let signed =
            evaluator.sign_original_snapshot(&payload, self.action.clock.now_unix_ms()?)?;
        let (dataset, outcome) =
            self.action
                .learning
                .with_writer(|writer| -> SemanticPredictionResultV1<_> {
                    let now = self.action.clock.now_unix_ms()?;
                    let dataset = writer.freeze_dataset(plan, &signed, now)?;
                    let records = writer.read_dataset_records(&dataset, now)?;
                    let decision = records
                        .iter()
                        .find(|r| r.event_digest == self.action.decision_event)
                        .ok_or("original prospective Decision absent from frozen owner source")?;
                    let outcome = records
                        .iter()
                        .find(|r| r.event_digest == append.event_digest)
                        .ok_or("original prospective Outcome absent from frozen owner source")?;
                    let LedgerEvent::AuthenticatedDecisionV2(d) = &decision.event else {
                        return Err("original Generator decision type changed".into());
                    };
                    let LedgerEvent::AuthenticatedOutcomeV2(o) = &outcome.event else {
                        return Err("original Observer outcome type changed".into());
                    };
                    if d.record_id != self.action.original.decision.record_id
                        || d.selected_candidate_id
                            != self.action.original.decision.selected_candidate_id
                        || d.selected_propensity != ProbabilityQ32::from_raw(1_u64 << 31)?
                        || d.generator_id.as_str()
                            != self.action.prepared.request.owner_context.principal_id
                        || d.support_digest != self.action.source_digest()
                        || o.episode_id != d.episode_id
                        || o.support_digest != self.receipt.relation_digest
                        || o.observed_at.is_none()
                        || o.value.is_none()
                        || o.authentication_digest.is_zero()
                        || o.correction_predecessor.is_some()
                        || o.finalized_at != o.observed_at
                    {
                        return Err("original current signed prospective source differs".into());
                    }
                    Ok((dataset.clone(), o.clone()))
                })??;
        let row = |role: &str| -> SemanticPredictionResultV1<OpeRow> {
            let policy = &self.action.prepared.request.policies[role];
            let mut actions = Vec::new();
            for (id, p) in policy.candidate_ids.iter().zip(policy.action_probabilities) {
                actions.push(OpeAction {
                    action_id: StableId::new(id)?,
                    behavior_probability: ProbabilityQ32::from_raw(1_u64 << 31)?,
                    evaluation_probability: super::wire::probability(p)?,
                    predicted_outcome: FixedQ32::ZERO,
                });
            }
            actions.push(OpeAction {
                action_id: StableId::new("abstain")?,
                behavior_probability: ProbabilityQ32::ZERO,
                evaluation_probability: ProbabilityQ32::ZERO,
                predicted_outcome: FixedQ32::ZERO,
            });
            Ok(OpeRow {decision_id:self.action.original.decision.record_id.clone(),chosen_action:self.action.original.decision.selected_candidate_id.clone(),complete_candidates:true,actions,finalized_outcome:outcome.value,
                outcome_observed_at:outcome.observed_at.ok_or("actual observation time missing")?,outcome_evidence:append.event_digest,
                // This explicit constant is a zero nuisance function for IPS/
                // SNIPS. It is not a trained or calibrated outcome predictor.
                outcome_model_evidence:Digest32::of_bytes(b"prospective IPS/SNIPS producer; frozen zero nuisance function; no learned outcome-model qualification.v1")})
        };
        let baseline = row("baseline")?;
        let candidate = row("candidate")?;
        self.owner
            .require_current_prospective_capture(&self.receipt, capture)
            .await?;
        self.action
            .learning
            .with_writer(|w| -> SemanticPredictionResultV1<_> {
                Ok(w.revalidate_dataset_snapshot(&dataset, self.action.clock.now_unix_ms()?)?)
            })??;
        Ok(ProspectiveIpsEvidenceV1 {
            baseline,
            candidate,
            dataset,
            original_capture_digest: Digest32::of_bytes(capture),
            authority: AuthorityPosture::DENY_ALL,
            scientific_independence_certified: false,
        })
    }
}
