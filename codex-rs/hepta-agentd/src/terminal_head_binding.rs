use codex_hepta_bellman_operator::TabularOperatorPlanV1;
use codex_hepta_intelligence::ObservedActionTargetV1;
use codex_hepta_plasticity::authorize_parameter_mutation_v1;

use super::*;

impl<'a> TerminalHeadUpdatePortV1<'a> {
    /// Compose existing owners; this grants no publication or adoption ability.
    /// The action order is the terminal profile's canonical sorted order.
    pub fn new(
        ledger: &'a LedgerWriter,
        frozen: FrozenTerminalCellV1,
        base: CellHeadV1,
        profile: TerminalHeadUpdateProfileV1,
        policy: ParameterMutationPolicyV1,
    ) -> Result<Self, TerminalHeadUpdateErrorV1> {
        let now = crate::authbus_ingress::now_ms()
            .map_err(|_| TerminalHeadUpdateErrorV1::Binding("native clock unavailable"))?;
        let plan = frozen.current_plan(ledger, now)?;
        if profile.scope.cell_id != *base.cell_id()
            || profile.scope.principal_digest.is_zero()
            || profile.base_bundle_digest.is_zero()
            || profile.source_frontier.is_zero()
            || profile.selected_artifact_digest.is_zero()
            || profile.action_ids != plan.action_ids
            || profile.action_ids.len() != base.action_width()
            || profile.action_ids.get(profile.action_index) != Some(&profile.action_id)
            || base.generation().next().ok() != Some(plan.generation)
        {
            return Err(TerminalHeadUpdateErrorV1::Binding(
                "head/terminal profile mismatch",
            ));
        }
        authorize_parameter_mutation_v1(
            &policy,
            profile.selected_artifact_digest,
            &profile.window,
            &profile.layer_id,
            &profile.parameter_id,
            profile.lower_bound,
            profile.upper_bound,
        )
        .map_err(|_| TerminalHeadUpdateErrorV1::Binding("mutation policy mismatch"))?;
        let rows = project_rows(plan, frozen.unit_profile_digest(), &profile.action_id)?;
        if rows.observations().len() < plan.minimum_samples_per_cell {
            return Err(TerminalHeadUpdateErrorV1::Binding(
                "insufficient observed action samples",
            ));
        }
        let candidate_generation = plan.generation;
        let mut credit = b"hepta.terminal-selected-action-bias.exact-q32-q24.v1\0".to_vec();
        credit.extend_from_slice(b"unit-weight-terminal-return;constant-selected-row;no-counterfactual-targets;linux-absolute-process-virtual-peak-v1\0");
        for digest in [
            plan.dataset_digest,
            plan.objective_digest,
            plan.sensor_core_digest,
            plan.training_profile_digest,
            frozen.unit_profile_digest(),
            rows.digest(),
            base.head_digest(),
            profile.base_bundle_digest,
            profile.source_frontier,
            profile.selected_artifact_digest,
            profile.scope.principal_digest,
            policy.policy_digest,
        ] {
            credit.extend_from_slice(digest.as_array());
        }
        for id in [
            &profile.scope.agent_id,
            &profile.scope.cell_id,
            &profile.scope.run_id,
            &profile.action_id,
            &profile.layer_id,
            &profile.parameter_id,
        ]
        .into_iter()
        .chain(profile.action_ids.iter())
        {
            credit.extend_from_slice(&(id.as_str().len() as u64).to_be_bytes());
            credit.extend_from_slice(id.as_str().as_bytes());
        }
        credit.extend_from_slice(&(profile.action_index as u64).to_be_bytes());
        credit.extend_from_slice(&profile.lower_bound.raw().to_be_bytes());
        credit.extend_from_slice(&profile.upper_bound.raw().to_be_bytes());
        credit.extend_from_slice(&profile.output_difference_budget_q24.to_be_bytes());
        credit.extend_from_slice(&candidate_generation.get().to_be_bytes());
        Ok(Self {
            ledger,
            frozen,
            base,
            profile,
            policy,
            rows,
            credit_profile_bytes: credit,
            candidate_generation,
            prepared: None,
            last_attempt: None,
        })
    }

    pub fn request(
        &self,
        proposal_id: StableId,
        budget: CellUpdateBudgetV1,
    ) -> CellUpdateRequestV1 {
        let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
        mask.extend_from_slice(&(self.profile.parameter_id.as_str().len() as u32).to_be_bytes());
        mask.extend_from_slice(self.profile.parameter_id.as_str().as_bytes());
        CellUpdateRequestV1 {
            proposal_id,
            scope: self.profile.scope.clone(),
            base_bundle_digest: self.profile.base_bundle_digest,
            source_frontier: self.profile.source_frontier,
            dataset_digest: self.frozen.dataset().snapshot.dataset_digest,
            dataset_bytes: self.rows.encoded_size_bytes(),
            credit_profile_digest: Digest32::of_bytes(&self.credit_profile_bytes),
            trainable_mask_digest: Digest32::of_bytes(&mask),
            trainable_parameters: vec![self.profile.parameter_id.clone()],
            from_generation: self.base.generation(),
            candidate_generation: self.candidate_generation,
            budget,
        }
    }
}

pub(super) fn project_rows(
    plan: &TabularOperatorPlanV1,
    units: Digest32,
    action: &StableId,
) -> Result<ObservedActionRowsV1, TerminalHeadUpdateErrorV1> {
    ObservedActionRowsV1::new(
        units,
        plan.samples
            .iter()
            .filter(|sample| &sample.action_id == action)
            .map(|sample| ObservedActionTargetV1 {
                sample_id: sample.sample_id.clone(),
                action_id: sample.action_id.clone(),
                target: sample.target,
                evidence_digest: sample.evidence_digest,
            })
            .collect(),
    )
    .map_err(TerminalHeadUpdateErrorV1::Numeric)
}
