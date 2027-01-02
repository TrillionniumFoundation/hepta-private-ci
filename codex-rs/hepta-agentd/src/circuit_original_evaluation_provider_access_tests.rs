//! Test-only wall-clock fixture. All material and release methods below are
//! the same private methods used by the production SystemTime entry points.
use super::*;
use pretty_assertions::assert_eq;

/// Preregister lineage metadata from the actual original source publications.
/// This test adapter never releases rows or reads independently observed labels.
pub(crate) fn preregistered_final_cohorts(
    original: &OriginalCircuitEvaluationCohortV1,
) -> Result<[Vec<StableId>; 6], Error> {
    let lineage = |episode: &OriginalCircuitEvaluationEpisodeV1| {
        let source = original
            .owners
            .sources
            .iter()
            .find(|source| source.run_id == episode.behavior_run_id)
            .ok_or(Error::Binding("original preregistered source"))?;
        let publication = crate::CircuitTaskSourceReadbackV1::read_run_publication(
            &source.source,
            &source.identity,
            &source.run_id,
        )?;
        let principal = StableId::new(format!(
            "principal:{}",
            publication.input().scope.principal_digest,
        ))
        .map_err(|_| Error::Binding("original preregistered principal"))?;
        let episode = StableId::new(format!(
            "episode:{}",
            Digest32::of_parts(&[
                b"hepta.circuit.original-evaluation-episode.v1\0",
                original.owners.ledger.binding_digest().as_array(),
                episode.episode_id.as_str().as_bytes(),
            ]),
        ))
        .map_err(|_| Error::Binding("original preregistered episode"))?;
        Ok::<_, Error>((principal, episode))
    };
    let training = original
        .config
        .rule
        .history
        .iter()
        .map(&lineage)
        .collect::<Result<Vec<_>, _>>()?;
    let holdout = original
        .config
        .rule
        .targets
        .iter()
        .map(|target| lineage(&target.episode))
        .collect::<Result<Vec<_>, _>>()?;
    let mut groups = [
        training
            .iter()
            .map(|(principal, _)| principal.clone())
            .collect(),
        training
            .iter()
            .map(|(_, episode)| episode.clone())
            .collect(),
        vec![original.config.rule.history_window_id.clone()],
        holdout
            .iter()
            .map(|(principal, _)| principal.clone())
            .collect(),
        holdout.iter().map(|(_, episode)| episode.clone()).collect(),
        vec![original.config.rule.holdout_window_id.clone()],
    ];
    for group in &mut groups {
        group.sort();
        group.dedup();
    }
    Ok(groups)
}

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
    pub(crate) fn compatibility_release(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
    ) -> Result<TemporalComparisonInputsV1, ProductProviderErrorV1> {
        self.original.release_after_consumption(receipt)
    }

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
    fn release_after_original_consumption(
        &mut self,
        consumed: OriginalFinalHoldoutConsumptionV1<'_>,
    ) -> Result<TemporalComparisonInputsV1, ProductProviderErrorV1> {
        self.releases += 1;
        self.original
            .release_original_with_clock(consumed, || Ok(self.at))
    }
}

use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
