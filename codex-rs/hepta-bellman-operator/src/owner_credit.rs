//! Per-artifact credit is an attribution target, distinct from terminal value.
//! The plain terminal profile retains its existing meaning. This estimator
//! accepts only complete owner data and exposes no deployable candidate.

use std::collections::BTreeMap;

use codex_hepta_learning_ledger::CreditAllocationBatchRecordV2;
use codex_hepta_learning_ledger::CreditAllocationRecordV2;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use super::TerminalCellError as Error;
use super::TerminalCellProfileV1;
use super::freeze_terminal_cell_from_owner_v1;
use crate::TabularOperatorArtifactV1;
use crate::fit_tabular_operator_strict_v2;
use crate::predict_tabular_operator_indexed_v2;

/// An offline mean on the selected action, with the credited object identified.
/// A value measures signed attribution, not the effect of intervening on that object.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactCreditEstimateV1 {
    pub target_artifact_id: StableId,
    pub action_id: StableId,
    pub value: FixedQ32,
    pub dataset_digest: Digest32,
    pub profile_digest: Digest32,
    pub cell_evidence_digest: Digest32,
    pub authority: AuthorityPosture,
}

/// An owner-bound diagnostic. The inner table cannot be published through this type.
#[derive(Debug)]
pub struct ArtifactCreditCellV1 {
    target: StableId,
    sensor: StableId,
    dataset: DatasetSnapshotReceiptV3,
    table: TabularOperatorArtifactV1,
    fitted_at: u64,
}

impl ArtifactCreditCellV1 {
    /// Revalidate the frozen dataset against active ledger records at use.
    pub fn estimate(
        &self,
        owner: &LedgerWriter,
        action: &StableId,
        now: u64,
    ) -> Result<ArtifactCreditEstimateV1, Error> {
        if now < self.fitted_at {
            return Err(Error::Unsupported("credit use predates fit"));
        }
        owner.revalidate_dataset_snapshot(&self.dataset, now)?;
        let result = predict_tabular_operator_indexed_v2(&self.table, &self.sensor, action)
            .map_err(Error::Fit)?;
        Ok(ArtifactCreditEstimateV1 {
            target_artifact_id: self.target.clone(),
            action_id: result.action_id,
            value: result.value,
            dataset_digest: self.table.dataset_digest,
            profile_digest: self.table.training_profile_digest,
            cell_evidence_digest: result.cell_evidence_digest,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

fn allocation(items: &[CreditAllocationRecordV2], target: &StableId) -> Result<FixedQ32, Error> {
    let mut matches = items.iter().filter(|x| x.target_artifact_id == *target);
    let value = matches
        .next()
        .ok_or(Error::Unsupported("credit target absent"))?;
    if matches.next().is_some() {
        return Err(Error::Unsupported("duplicate credit target"));
    }
    Ok(value.credit)
}

/// Require one active allocation for the exact terminal outcome of every
/// included episode. Absence cannot become an implicit zero or a dropped row.
pub fn fit_artifact_credit_cell_from_owner_v1(
    owner: &LedgerWriter,
    dataset: &DatasetSnapshotReceiptV3,
    profile: TerminalCellProfileV1,
    target_artifact_id: StableId,
    now: u64,
) -> Result<ArtifactCreditCellV1, Error> {
    let sensor = profile.sensor_id.clone();
    // Reuse the terminal checks for action coverage, units, state, objective,
    // active outcome, timestamps and exact frozen membership.
    let mut frozen = freeze_terminal_cell_from_owner_v1(owner, dataset, profile, now)?;
    let mut credits: BTreeMap<_, (&CreditAllocationBatchRecordV2, _)> = BTreeMap::new();
    let mut outcomes = BTreeMap::new();
    for row in owner.read_dataset_records(dataset, now)? {
        match &row.event {
            LedgerEvent::AuthenticatedOutcomeV2(outcome) => {
                if outcomes.insert(&outcome.record_id, outcome).is_some() {
                    return Err(Error::Unsupported("duplicate terminal identity"));
                }
            }
            LedgerEvent::CreditBatchV2(batch) => {
                let prior = credits.insert(&batch.episode_id, (batch, row.event_digest));
                if prior.is_some() {
                    return Err(Error::Unsupported("ambiguous credit episode"));
                }
            }
            _ => {}
        }
    }
    let plan = &mut frozen.plan;
    for sample in &mut plan.samples {
        let outcome = outcomes
            .remove(&sample.sample_id)
            .ok_or(Error::Unsupported("terminal identity absent"))?;
        let (batch, evidence) = credits
            .remove(&outcome.episode_id)
            .ok_or(Error::Unsupported("missing credit episode"))?;
        if batch.outcome_id != outcome.outcome_id || batch.terminal_outcome != sample.target {
            return Err(Error::Unsupported("credit does not match current outcome"));
        }
        sample.target = allocation(&batch.allocations, &target_artifact_id)?;
        sample.sample_id = batch.record_id.clone();
        sample.evidence_digest = evidence;
    }
    if !outcomes.is_empty() || !credits.is_empty() {
        return Err(Error::Unsupported("unused credit data"));
    }
    let mut bytes = b"hepta.artifact-credit.profile.v1\0".to_vec();
    bytes.extend_from_slice(plan.training_profile_digest.as_array());
    bytes.extend_from_slice(target_artifact_id.as_str().as_bytes());
    plan.training_profile_digest = Digest32::of_bytes(&bytes);
    let table = fit_tabular_operator_strict_v2(frozen.plan).map_err(Error::Fit)?;
    Ok(ArtifactCreditCellV1 {
        target: target_artifact_id,
        sensor,
        dataset: frozen.dataset,
        table,
        fitted_at: now,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn item(name: &str, credit: FixedQ32) -> CreditAllocationRecordV2 {
        CreditAllocationRecordV2 {
            target_artifact_id: StableId::new(name.to_owned()).expect("id"),
            credit,
        }
    }

    #[test]
    fn a_recorded_zero_is_not_missing_credit() {
        let own = item("own", FixedQ32::ZERO);
        let other = item("other", FixedQ32::ONE);
        let target = own.target_artifact_id.clone();
        assert!(matches!(
            allocation(std::slice::from_ref(&other), &target),
            Err(Error::Unsupported("credit target absent"))
        ));
        assert_eq!(
            allocation(&[other, own], &target).expect("zero"),
            FixedQ32::ZERO
        );
    }

    #[test]
    fn repeated_target_cannot_select_first_or_last() {
        let own = item("own", FixedQ32::ZERO);
        let target = own.target_artifact_id.clone();
        assert!(matches!(
            allocation(&[own, item("own", FixedQ32::ONE)], &target),
            Err(Error::Unsupported("duplicate credit target"))
        ));
    }
}
