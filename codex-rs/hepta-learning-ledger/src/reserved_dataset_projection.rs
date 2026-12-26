//! Canonical mixed V2/V3 projection with every reserved Decision ancestor.

use std::collections::BTreeSet;

use super::super::DatasetFreezePlanV2;
use super::super::DerivedDataset;
use super::super::ProductionLedgerError;
use super::super::digest_cut;
use crate::AuthenticatedOutcomeTerminality;
use crate::AuthenticatedReservedOutcomeRecordV3;
use crate::LearningLedger;
use crate::LedgerEvent;
use crate::LedgerSnapshot;

pub(super) fn derive(
    snapshot: &LedgerSnapshot,
    plan: &DatasetFreezePlanV2,
) -> Result<DerivedDataset, ProductionLedgerError> {
    if snapshot.records().is_empty()
        || snapshot.head_digest.is_zero()
        || plan.objective_digest.is_zero()
        || plan.inclusion_policy_digest.is_zero()
    {
        return Err(ProductionLedgerError::Binding("reserved dataset identity"));
    }
    let ledger = LearningLedger::from_snapshot(snapshot.clone())?;
    let active = ledger.active_records();
    let mut episodes = BTreeSet::new();
    let mut reservations = BTreeSet::new();
    for record in &active {
        match &record.event {
            LedgerEvent::AuthenticatedDecisionV2(value)
                if value.objective_digest == plan.objective_digest =>
            {
                episodes.insert(value.episode_id.clone());
            }
            LedgerEvent::AuthenticatedDecisionV3(value)
                if value.decision.objective_digest == plan.objective_digest =>
            {
                episodes.insert(value.decision.episode_id.clone());
                reservations.insert(value.reservation.reservation_record_id.clone());
            }
            _ => {}
        }
    }
    if reservations.is_empty() {
        return Err(ProductionLedgerError::Binding(
            "reserved dataset requires V3 Decision",
        ));
    }
    let mut sources = Vec::new();
    let mut outcomes = BTreeSet::new();
    let mut outcome_watermark = 0;
    let mut pending_outcomes = 0_u32;
    let mut censored_outcomes = 0_u32;
    for record in active {
        match &record.event {
            LedgerEvent::AuthenticatedInputReservationV1(value)
                if reservations.contains(&value.record_id) =>
            {
                sources.push(record.event_digest)
            }
            LedgerEvent::AuthenticatedDecisionV3(value)
                if episodes.contains(&value.decision.episode_id) =>
            {
                sources.push(record.event_digest)
            }
            LedgerEvent::AuthenticatedDecisionV2(value) if episodes.contains(&value.episode_id) => {
                sources.push(record.event_digest)
            }
            LedgerEvent::AuthenticatedOutcomeV2(value)
            | LedgerEvent::AuthenticatedReservedOutcomeV3(AuthenticatedReservedOutcomeRecordV3 {
                outcome: value,
                ..
            }) if episodes.contains(&value.episode_id) => {
                sources.push(record.event_digest);
                outcomes.insert(value.episode_id.clone());
                outcome_watermark = outcome_watermark.max(value.latest_observable_at);
                match value.terminality {
                    AuthenticatedOutcomeTerminality::Pending => pending_outcomes += 1,
                    AuthenticatedOutcomeTerminality::Censored => censored_outcomes += 1,
                    AuthenticatedOutcomeTerminality::Terminal => {}
                }
            }
            LedgerEvent::CreditBatchV2(value) if episodes.contains(&value.episode_id) => {
                sources.push(record.event_digest)
            }
            _ => {}
        }
    }
    // The validated ledger has at most 1,000,000 records; arithmetic stays u32.
    pending_outcomes += u32::try_from(episodes.len() - outcomes.len())
        .map_err(|_| ProductionLedgerError::Binding("reserved pending count"))?;
    if outcome_watermark == 0 {
        return Err(ProductionLedgerError::OutcomeWatermarkRequired);
    }
    let mut corrections = Vec::new();
    let mut revocations = Vec::new();
    for record in snapshot.records() {
        match &record.event {
            LedgerEvent::AuthenticatedOutcomeV2(value)
            | LedgerEvent::AuthenticatedReservedOutcomeV3(AuthenticatedReservedOutcomeRecordV3 {
                outcome: value,
                ..
            }) if episodes.contains(&value.episode_id)
                && value.correction_predecessor.is_some() =>
            {
                corrections.push(record.event_digest);
            }
            LedgerEvent::Revocation(_) | LedgerEvent::UnlearningLineageV1(_) => {
                revocations.push(record.event_digest);
            }
            _ => {}
        }
    }
    sources.sort_unstable();
    if sources.len() > 4096 {
        return Err(ProductionLedgerError::Binding(
            "reserved dataset materialization bound",
        ));
    }
    Ok(DerivedDataset {
        eligible_frontier: snapshot
            .records()
            .last()
            .ok_or(ProductionLedgerError::Binding("empty ledger"))?
            .sequence
            .get(),
        outcome_watermark,
        correction_cut_digest: digest_cut(
            b"hepta.learning-ledger.reserved-correction-cut.v1",
            &corrections,
        ),
        revocation_cut_digest: digest_cut(
            b"hepta.learning-ledger.reserved-revocation-cut.v1",
            &revocations,
        ),
        source_record_digests: sources,
        pending_outcomes,
        censored_outcomes,
    })
}
