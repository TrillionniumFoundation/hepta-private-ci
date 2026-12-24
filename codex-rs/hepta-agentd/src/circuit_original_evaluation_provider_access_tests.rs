//! Test-only wall-clock fixture. All material and release methods below are
//! the same private methods used by the production SystemTime entry points.
use super::*;
use pretty_assertions::assert_eq;

pub(crate) struct CohortAt {
    pub(crate) original: OriginalCircuitEvaluationCohortV1,
    pub(crate) at: u64,
}
impl CohortAt {
    pub(crate) fn read(
        owners: OriginalCircuitEvaluationSourceOwnersV1,
        config: OriginalCircuitEvaluationCohortConfigV1,
        at: u64,
    ) -> Result<Self, Error> {
        Ok(Self {
            original: OriginalCircuitEvaluationCohortV1::read_original_with_clock(
                owners,
                config,
                || Ok(at),
            )?,
            at,
        })
    }

    pub(crate) fn current(&mut self) -> Result<Digest32, Error> {
        self.original
            .read_current_with_clock(|| Ok(self.at))
            .map(|data| data.manifest)
    }

    pub(crate) fn bytes(&mut self) -> anyhow::Result<[Vec<u8>; 2]> {
        Ok(self
            .original
            .owners
            .ledger
            .qualification_file_bytes(/*maximum_bytes*/ 8 * 1024 * 1024)?)
    }

    pub(crate) fn validate_signature(
        &self,
        signed: &SignedLearningEvidenceV1,
        freeze: bool,
    ) -> anyhow::Result<()> {
        let (role, payload) = if freeze {
            (
                codex_hepta_learning_ledger::LearningEvidenceRoleV1::Evaluator,
                codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2(
                    &self.original.owners.ledger.snapshot()?,
                    &self.original.config.freeze_plan,
                )?,
            )
        } else {
            (
                codex_hepta_learning_ledger::LearningEvidenceRoleV1::Generator,
                codex_hepta_learning_artifacts::learning_iteration_receipt_signing_bytes_v1(
                    &self.original.config.training.receipts[2],
                )?,
            )
        };
        self.original
            .config
            .verifier
            .verify(role, signed, &payload, self.at)?;
        Ok(())
    }

    pub(crate) fn resign_freeze(&mut self, signature: SignedLearningEvidenceV1) {
        self.original.config.freeze_evidence = signature;
    }

    pub(crate) fn resign_training(&mut self, signature: SignedLearningEvidenceV1) {
        self.original.config.training_evidence = signature;
    }

    pub(crate) fn original_config(&self) -> &OriginalCircuitEvaluationCohortConfigV1 {
        &self.original.config
    }

    pub(crate) fn consume(self, plan: CellEvaluationPlanV1) -> Result<ProviderAt, Error> {
        let at = self.at;
        let original = self.original.into_final_holdout_provider(plan)?;
        assert_eq!(original.release_attempted, false);
        Ok(ProviderAt {
            original,
            at,
            manifest_calls: 0,
            releases: 0,
        })
    }

    pub(crate) fn readonly(
        self,
        plan: CellEvaluationPlanV1,
    ) -> Result<OriginalCircuitEvaluationCohortReadbackV1, Error> {
        OriginalCircuitEvaluationCohortReadbackV1::fixture_cold(self.original, plan, self.at)
    }
}

pub(crate) struct ProviderAt {
    original: OriginalCircuitFinalHoldoutProviderV1,
    at: u64,
    pub(crate) manifest_calls: usize,
    pub(crate) releases: usize,
}
impl ProviderAt {
    pub(crate) fn into_original_readback(
        self,
    ) -> Result<OriginalCircuitEvaluationCohortReadbackV1, Error> {
        Ok(self.original.into_original_readback()?.fixture_at(self.at))
    }
}
impl FinalHoldoutProviderV1 for ProviderAt {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        self.manifest_calls += 1;
        self.original.manifest_with_clock(|| Ok(self.at))
    }
    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
    ) -> Result<TemporalComparisonInputsV1, ProductProviderErrorV1> {
        self.releases += 1;
        self.original.release_with_clock(receipt, || Ok(self.at))
    }
}

use codex_hepta_learning_ledger::SignedLearningEvidenceV1;

/// Bind this fixture's preregistered identities to the original ledger namespace.
/// Only declaration metadata is read here; outcomes remain behind consumption.
pub(crate) fn bind_preregistered_fixture_lineage(
    cohort: &OriginalCircuitEvaluationCohortV1,
    rule: &OriginalCircuitEvaluationCohortRuleV1,
    plan: &mut codex_hepta_intelligence_eval::CrossFoldPlanV1,
) -> anyhow::Result<()> {
    let ledger_binding = cohort.owners.ledger.binding_digest();
    let principal = |phase: &str, index: usize| {
        StableId::new(format!(
            "principal:{}",
            Digest32::of_bytes(format!("{}-{phase}-principal-{index}", rule.plan_id).as_bytes(),)
        ))
    };
    let episode = |episode_id: &StableId| {
        StableId::new(format!(
            "episode:{}",
            Digest32::of_parts(&[
                b"hepta.circuit.original-evaluation-episode.v1\0",
                ledger_binding.as_array(),
                episode_id.as_str().as_bytes(),
            ])
        ))
    };
    let final_window = plan.final_holdout_window_id.clone();
    let final_fold = plan
        .folds
        .iter_mut()
        .find(|fold| fold.holdout_windows.contains(&final_window))
        .ok_or_else(|| anyhow::anyhow!("fixture final holdout fold"))?;
    final_fold.training_principals = (0..rule.history.len())
        .map(|index| principal("history", index))
        .collect::<Result<Vec<_>, _>>()?;
    final_fold.training_episodes = rule
        .history
        .iter()
        .map(|row| episode(&row.episode_id))
        .collect::<Result<Vec<_>, _>>()?;
    final_fold.training_windows = vec![rule.history_window_id.clone()];
    final_fold.holdout_principals = (0..rule.targets.len())
        .map(|index| principal("heldout", index))
        .collect::<Result<Vec<_>, _>>()?;
    final_fold.holdout_episodes = rule
        .targets
        .iter()
        .map(|row| episode(&row.episode.episode_id))
        .collect::<Result<Vec<_>, _>>()?;
    final_fold.holdout_windows = vec![rule.holdout_window_id.clone()];
    plan.final_holdout_window_id = rule.holdout_window_id.clone();
    Ok(())
}
