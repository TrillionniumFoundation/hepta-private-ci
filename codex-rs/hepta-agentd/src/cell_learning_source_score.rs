//! Preserve a real captured task while scoring with the selected source head.
use super::*;
use crate::AgentdObservedInvocationInputV1;
use crate::CalibratedCellActivationProfileV1;
use crate::CellHeadColdAdmissionV1;
use crate::descriptive_calibrated_request_from_bytes_v1;
use codex_hepta_intuition::AssignmentCommitmentV2;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::ScoringCommitmentV2;
use codex_hepta_intuition::canonical_assignment_distribution_digest_v2;
use codex_hepta_intuition::canonical_candidate_identity_digest_v2;
use codex_hepta_intuition::canonical_candidate_set_digest_v1;
use codex_hepta_intuition::canonical_scored_outputs_digest_v2;
use codex_hepta_types::FixedQ32;

impl CellHeadSourceColdPolicyV1 {
    #[allow(clippy::too_many_arguments)]
    pub fn score<S: CurrentCellHeadPolicySourceV1>(
        &self,
        source: &mut S,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        original: &AgentdObservedInvocationInputV1,
        encoder: &CalibratedCellActivationProfileV1,
        mut request: CalibratedDecisionRequestV1,
        persist_admission: impl FnOnce(&CellHeadColdAdmissionV1) -> CellHeadColdStartResultV1<()>,
    ) -> CellHeadColdStartResultV1<CellHeadSourceColdAttemptV1> {
        self.require_source(source)?;
        original.require_owner_run(&self.identity, &StableId::new(original.run_id())?)?;
        let before = descriptive_calibrated_request_from_bytes_v1(original.request_bytes())?;
        if request.policy_digest != self.profile.policy_digest
            || request.policy_generation != self.profile.generation
            || request.objective_class_digest != self.profile.objective_class_digest
            || request.calibration.artifact_digest != self.profile.calibration_artifact_digest
            || request.ood.artifact_digest != self.profile.ood_artifact_digest
            || request
                .candidates
                .iter()
                .map(|candidate| &candidate.candidate_id)
                .ne(self.binding.spec.candidate_ids.iter())
        {
            return Err(
                "policy input differs from the selected profile or action interpretation".into(),
            );
        }
        if request.decision_id != before.decision_id
            || request.objective_digest != before.objective_digest
            || request.state_digest != before.state_digest
            || request.objective_class_digest != before.objective_class_digest
            || canonical_candidate_identity_digest_v2(&request.candidates)?
                != canonical_candidate_identity_digest_v2(&before.candidates)?
        {
            return Err("new policy must retain the original task and candidate identities".into());
        }
        let activation = encoder.encode(&before)?;
        let input = CellActionHeadRequestV1 {
            request_id: before.decision_id,
            binding_digest: self.binding.binding_digest,
            source_cell_id: self.binding.head_cell_id.clone(),
            source_evidence_digest: original.anchor().checkpoint_digest,
            source_profile_digest: activation.source_profile_digest(),
            input_digest: activation.input_digest(),
            input_q24: activation.values_q24().to_vec(),
        };
        let request_digest = input.digest_for(&self.binding)?;
        source.check_current(owner, clock)?;
        let now = clock.now_unix_ms()? / 1000;
        self.selector
            .verify(&self.selection, &owner.current_registry_view(now)?, now)?;
        let token = self.activation.verifier.verify_use(
            self.activation.lease_id.as_str(),
            self.activation.revision,
            &self.activation_binding,
        )?;
        let lease_digest = Digest32::of_bytes(&serde_json::to_vec(token.lease())?);
        let profile_digest = canonical_policy_profile_digest_v1(&self.profile)?;
        let numerical = self.activation.verifier.with_verified_use(
            token,
            &self.activation_binding,
            || {
                source.execute_current(owner, clock, &input, |admission| {
                    let now = clock.now_unix_ms()? / 1000;
                    let current = owner.current_registry_view(now)?;
                    self.selector.verify(&self.selection, &current, now)?;
                    if admission.artifact_digest != self.binding.spec.artifact_digest
                        || admission.binding_digest != self.binding.binding_digest
                        || admission.request_digest != request_digest
                        || admission.source_use_digest != self.source_use_digest
                        || admission.registry_head_digest != current.receipt().head_digest
                        || admission.registry_witness_digest != current.witness_digest()
                        || admission.artifact_owner_trust_digest != current.trust_digest()
                    {
                        return Err(
                            "source admission differs from selected task or current owner".into(),
                        );
                    }
                    persist_admission(&CellHeadColdAdmissionV1 {
                        numerical: admission.clone(),
                        selection_digest: self.selection_digest,
                        activation_lease_digest: lease_digest,
                        policy_profile_digest: profile_digest,
                    })
                })
            },
        )??;
        let activation_postcheck = self
            .activation
            .verifier
            .verify_use(
                self.activation.lease_id.as_str(),
                self.activation.revision,
                &self.activation_binding,
            )
            .map(|_| ())
            .map_err(Into::into);
        let selection_postcheck = (|| -> CellHeadColdStartResultV1<()> {
            let now = clock.now_unix_ms()? / 1000;
            self.selector
                .verify(&self.selection, &owner.current_registry_view(now)?, now)?;
            Ok(())
        })();
        let scored = (|| -> CellHeadColdStartResultV1<CellHeadScoredPolicyInputV1> {
            if numerical.source_postcheck.is_err()
                || numerical.artifact_postcheck.is_err()
                || activation_postcheck.is_err()
                || selection_postcheck.is_err()
                || numerical.authority != AuthorityPosture::DENY_ALL
                || numerical.numerical.authority != AuthorityPosture::DENY_ALL
                || numerical.numerical.binding_digest != self.binding.binding_digest
                || numerical.numerical.request_digest != Some(request_digest)
            {
                return Err("current use or numerical binding refused policy input".into());
            }
            let output = numerical
                .numerical
                .outcome
                .as_ref()
                .map_err(std::string::ToString::to_string)?;
            if output.abstain || output.action_logits_q24.len() != request.candidates.len() {
                return Err("head abstained or output width changed".into());
            }
            for (candidate, value) in request
                .candidates
                .iter_mut()
                .zip(output.action_logits_q24.iter())
            {
                candidate.utility =
                    FixedQ32::from_raw(value.checked_mul(256).ok_or("Q24 to Q32 overflow")?);
            }
            request.completeness.candidate_set_digest =
                canonical_candidate_set_digest_v1(&request.candidates)?;
            let scoring = ScoringCommitmentV2 {
                model_artifact_digest: self.binding.spec.artifact_digest,
                feature_snapshot_digest: input.input_digest,
                feature_schema_digest: input.source_profile_digest,
                scorer_contract_digest: self.profile.scorer.scorer_contract_digest,
                candidate_identity_digest: canonical_candidate_identity_digest_v2(
                    &request.candidates,
                )?,
                scored_outputs_digest: canonical_scored_outputs_digest_v2(&request)?,
                policy_digest: request.policy_digest,
                policy_generation: PolicyGeneration::new(request.policy_generation)?,
            };
            let assignment = AssignmentCommitmentV2::Deterministic {
                distribution_digest: canonical_assignment_distribution_digest_v2(&request)?,
            };
            Ok(CellHeadScoredPolicyInputV1 {
                request,
                scoring,
                assignment,
            })
        })();
        Ok(CellHeadSourceColdAttemptV1 {
            numerical,
            activation_postcheck,
            selection_postcheck,
            scored,
        })
    }
}
