use super::ProspectiveBehaviorRequestV1;
use super::controller::PreparedProspectiveProgramV1;
use super::controller::ProspectiveBehaviorIntentV1;
use super::controller::ProspectiveGoalErrorControllerV1;
use crate::NativeTerminalDecisionV1;
use crate::ProspectiveGoalErrorPoliciesV1;
use crate::RegisteredSoftwareActionRequestV1;
use crate::RegisteredSoftwareProcessConfigV1;
use crate::SemanticPredictionResultV1;
use codex_hepta_learning_ledger::CandidateSetCompletenessReceiptV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::candidate_ids_digest_v2;
use codex_hepta_learning_ledger::candidate_order_digest_v2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use std::sync::Arc;

pub(super) fn code_digest() -> Digest32 {
    Digest32::of_parts(&[
        include_bytes!("prospective_behavior_decision.rs"),
        include_bytes!("prospective_behavior_controller.rs"),
        include_bytes!("prospective_behavior_process.rs"),
        include_bytes!("prospective_behavior_prepared.rs"),
        include_bytes!("prospective_behavior_wire.rs"),
        include_bytes!("prospective_behavior_observe.rs"),
        include_bytes!("prospective_behavior_evaluation.rs"),
        include_bytes!("registered_software_capture_source.rs"),
        include_bytes!("cognitive_current_cut_bundle.rs"),
    ])
}

impl ProspectiveGoalErrorControllerV1 {
    /// Freeze and sign the actual owner assignment before any randomness or
    /// effect. The signature authenticates the assignment, not independence.
    pub async fn prepare_once(
        &self,
        policies: Arc<ProspectiveGoalErrorPoliciesV1>,
        intent: ProspectiveBehaviorIntentV1,
    ) -> SemanticPredictionResultV1<PreparedProspectiveProgramV1> {
        {
            let mut claimed = self
                .claimed
                .lock()
                .map_err(|_| "prospective owner poisoned")?;
            if *claimed {
                return Err("prospective owner was already attempted; do not redraw".into());
            }
            *claimed = true;
        }
        self.outcomes
            .require_independent_subject(&policies.identity.agent_id)?;
        if !intent.actor_attempts.is_absolute()
            || !std::fs::symlink_metadata(&intent.actor_attempts)?.is_dir()
            || intent.owner_context.principal_id != self.generator.principal().principal_id.as_str()
            || intent.owner_context.objective_id != policies.objective.to_string()
        {
            return Err(
                "original prospective subject, objective, principal or effect directory differs"
                    .into(),
            );
        }
        self.shadow
            .lock()
            .await
            .require_prospective_current(&policies)
            .await?;
        let request = ProspectiveBehaviorRequestV1 {
            schema: "hepta.prospective-program-request.v1".into(),
            run_id: policies.prediction.request().request_id.clone(),
            action_id: intent.action_id,
            workload_episode_id: intent.workload_episode_id,
            owner_context: intent.owner_context,
            policies: policies.policies.clone(),
        };
        request.validate(&policies.public)?;
        let clock = self.outcomes.original_clock();
        let issued = clock.now_unix_ms()?;
        let expires = issued
            .checked_add(60_000)
            .ok_or("prospective expiry overflow")?;
        let context_payload = serde_json::to_vec(
            &serde_json::json!({"schema":"hepta.original-prospective-owner-context.v1","request":request,
            "policy_pair":serde_json::from_slice::<serde_json::Value>(policies.source_bytes())?,"code_sha256":code_digest().to_string(),
            "subject":policies.identity.agent_id.to_string(),"spawn_generation":policies.identity.spawn_generation,
            "objective_sha256":policies.objective.to_string(),"workload_sha256":self.process.config.workload_digest.to_string(),
            "issued_unix_ms":issued,"expires_unix_ms":expires,"role":"Generator","effect_permission":"separate original FinalUse",
            "collection":"record-only; never automatically fit prospective data","scientific_independence_certified":false}),
        )?;
        let context_signature = self.generator.sign_original(&context_payload, issued)?;
        self.outcomes
            .learning
            .with_writer(|writer| -> SemanticPredictionResultV1<()> {
                let verified = writer.verifier().verify(
                    LearningEvidenceRoleV1::Generator,
                    &context_signature,
                    &context_payload,
                    clock.now_unix_ms()?,
                )?;
                if verified.principal() != &self.generator.principal()
                    || verified.objective_digest() != policies.objective
                {
                    return Err("native Generator context provenance differs".into());
                }
                Ok(())
            })??;
        let envelope = serde_json::to_vec(
            &serde_json::json!({"payload":serde_json::from_slice::<serde_json::Value>(&context_payload)?,
            "evidence_signing_bytes":context_signature.signing_bytes(),"signature":context_signature.signature.to_vec(),
            "original_trust_sha256":context_signature.trust_digest.to_string()}),
        )?;
        let envelope_digest = Digest32::of_bytes(&envelope);
        let process = self.process.clone();
        let directory = intent.directory;
        let prepared = tokio::task::spawn_blocking(move || {
            process.prepare_native(request, &directory, &envelope)
        })
        .await??;
        if prepared.public.candidates != policies.public.candidates
            || prepared.public != policies.public
            || prepared.started_ms < issued
            || prepared.completed_ms >= expires
        {
            return Err("actual draw did not follow the frozen owner context".into());
        }
        self.shadow
            .lock()
            .await
            .require_prospective_current(&policies)
            .await?;
        let mut source = b"hepta.native-original-prospective-behavior.v1".to_vec();
        let envelope = crate::cell_semantic_process::read_pinned(
            &prepared.directory.join("native-predecision.json"),
            envelope_digest,
            1024 * 1024,
        )?;
        for raw in [
            envelope.as_slice(),
            prepared.source_bytes(),
            policies.source_bytes(),
        ] {
            source.extend_from_slice(&(raw.len() as u64).to_le_bytes());
            source.extend_from_slice(raw);
        }
        let support = Digest32::of_bytes(&source);
        let mut ids = prepared
            .public
            .candidates
            .iter()
            .map(|c| StableId::new(&c.candidate_id))
            .collect::<Result<Vec<_>, _>>()?;
        ids.push(StableId::new("abstain")?);
        let decision = ProductionDecisionV2 {
            record_id: StableId::new(format!("prospective:{support}"))?,
            episode_id: StableId::new(&prepared.request.owner_context.episode_id)?,
            run_snapshot_digest: support,
            objective_digest: policies.objective,
            policy_digest: code_digest(),
            candidate_ids: ids.clone(),
            selected_candidate_id: ids[prepared.chosen].clone(),
            selected_propensity: ProbabilityQ32::from_raw(1_u64 << 31)?,
            completeness: CandidateSetCompletenessReceiptV1 {
                set_id: StableId::new(format!("prospective-set:{support}"))?,
                state_digest: policies.prediction.source_digest(),
                generator_id: self.generator.principal().principal_id,
                generator_code_digest: code_digest(),
                grammar_digest: Digest32::of_bytes(
                    b"two exact registered public candidates and abstain; Bernoulli .5/.5/0",
                ),
                hard_filter_digest: self.process.config.workload_digest,
                truncation_digest: Digest32::of_bytes(b"no truncation"),
                candidates_digest: candidate_ids_digest_v2(&ids),
                candidate_count: 3,
                omitted_count_bound: 0,
                canonical_order_digest: candidate_order_digest_v2(&ids),
                complete_for_generator: true,
            },
            support_digest: support,
        };
        let evidence = self.generator.sign_original(
            &decision_signing_payload_v2(&decision)?,
            clock.now_unix_ms()?,
        )?;
        let (original, history) =
            self.outcomes
                .learning
                .with_writer(|writer| -> SemanticPredictionResultV1<_> {
                    writer.verifier().verify(
                        LearningEvidenceRoleV1::Generator,
                        &context_signature,
                        &context_payload,
                        clock.now_unix_ms()?,
                    )?;
                    let predecessor = writer.snapshot()?.head_digest;
                    writer.append_decision(
                        predecessor,
                        decision.clone(),
                        &evidence,
                        clock.now_unix_ms()?,
                    )?;
                    let history = writer
                        .historical_decision_receipt(predecessor, &decision, &evidence)?
                        .ok_or("prospective Decision not durable")?;
                    if history.state != HistoricalAppendStateV1::WitnessAcknowledged {
                        return Err("prospective Decision acknowledgement missing".into());
                    }
                    Ok((
                        NativeTerminalDecisionV1 {
                            predecessor,
                            decision,
                            evidence,
                        },
                        history,
                    ))
                })??;
        let view = &prepared.public.candidates[prepared.chosen].view;
        let request = RegisteredSoftwareActionRequestV1 {
            schema: "hepta.registered-software-action.v1".into(),
            run_id: prepared.request.run_id.clone(),
            action_id: prepared.request.action_id.clone(),
            episode_id: prepared.request.workload_episode_id.clone(),
            candidate_id: prepared.chosen_candidate_id().into(),
            public_evidence_sha256: Digest32::of_bytes(
                &crate::cell_semantic_wire::public_canonical_bytes(&serde_json::to_value(view)?)?,
            )
            .to_string(),
            policy_receipt_sha256: history.append.event_digest.to_string(),
        };
        let config = RegisteredSoftwareProcessConfigV1 {
            python: self.process.config.python.clone(),
            project_root: prepared.directory.join("package"),
            workload: prepared.directory.join("workload.json"),
            attempts_root: intent.actor_attempts,
            maximum_elapsed: std::time::Duration::from_secs(30),
        };
        let result = PreparedProspectiveProgramV1 {
            request,
            policies,
            original,
            learning: self.outcomes.learning.clone(),
            decision_event: history.append.event_digest,
            ledger_binding: history.ledger_binding_digest,
            prepared,
            config,
            sources: self.process.config.source_pins.clone(),
            source,
            captured_source: None,
            workload_digest: self.process.config.workload_digest,
            context_payload,
            context_signature,
            clock,
            expires,
        };
        result
            .learning
            .with_writer(|writer| result.require_current_decision(writer))??;
        Ok(result)
    }
}
