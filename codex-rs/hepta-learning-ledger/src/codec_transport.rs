//! Typed transport, not the persistent format and not an expected-byte oracle.
//! Every scalar/count/tag is one little-endian u64. IDs carry an eight-byte
//! count then original bytes; digests are 32 raw bytes. No hashes are computed.
use crate::AuthenticatedDecisionRecordV2;
use crate::AuthenticatedOutcomeRecordV2;
use crate::AuthenticatedOutcomeTerminality;
use crate::CandidateSetCompleteness;
use crate::CreditAllocationBatchRecordV2;
use crate::CreditAllocationRecordV2;
use crate::CreditAssignment;
use crate::EpisodeDecision;
use crate::LedgerEvent;
use crate::OutcomeFinality;
use crate::OutcomeObservation;
use crate::PromptDeliveryObservation;
use crate::RetrievalAssignmentFact;
use crate::Revocation;
use crate::UnlearningLineageEventV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

const MAX_TRANSPORT: usize = 1024 * 1024;
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum TransportError {
    Capacity,
    Malformed,
}

struct Writer(Vec<u8>);
impl Writer {
    fn blob(&mut self, bytes: &[u8]) -> Result<(), TransportError> {
        let end = self
            .0
            .len()
            .checked_add(bytes.len())
            .ok_or(TransportError::Capacity)?;
        if end > MAX_TRANSPORT {
            return Err(TransportError::Capacity);
        }
        self.0.extend_from_slice(bytes);
        Ok(())
    }
    fn word(&mut self, value: u64) -> Result<(), TransportError> {
        self.blob(&value.to_le_bytes())
    }
    fn id(&mut self, value: &StableId) -> Result<(), TransportError> {
        self.word(value.as_str().len() as u64)?;
        self.blob(value.as_str().as_bytes())
    }
}

pub(crate) fn encode(event: &LedgerEvent) -> Result<Vec<u8>, TransportError> {
    let mut w = Writer(Vec::new());
    match event {
        LedgerEvent::Decision(value) => {
            w.word(0)?;
            w.id(&value.record_id)?;
            w.id(&value.episode_id)?;
            w.blob(value.objective_digest.as_array())?;
            w.id(&value.policy_id)?;
            w.word(value.candidate_ids.len() as u64)?;
            for item in &value.candidate_ids {
                w.id(item)?;
            }
            w.id(&value.selected_candidate_id)?;
            w.word(value.selected_propensity.raw())?;
            w.word(u64::from(value.completeness.tag()))?;
            w.blob(value.support_digest.as_array())?;
        }
        LedgerEvent::Outcome(value) => {
            w.word(1)?;
            w.id(&value.record_id)?;
            w.id(&value.outcome_id)?;
            w.id(&value.episode_id)?;
            w.id(&value.observer_id)?;
            w.word(value.value.raw() as u64)?;
            w.word(u64::from(value.finality.tag()))?;
            w.blob(value.support_digest.as_array())?;
        }
        LedgerEvent::Credit(value) => {
            w.word(2)?;
            w.id(&value.record_id)?;
            w.id(&value.credit_id)?;
            w.id(&value.episode_id)?;
            w.id(&value.outcome_id)?;
            w.id(&value.target_artifact_id)?;
            w.id(&value.allocator_id)?;
            w.word(value.credit.raw() as u64)?;
            w.blob(value.support_digest.as_array())?;
        }
        LedgerEvent::Revocation(value) => {
            w.word(3)?;
            w.id(&value.record_id)?;
            w.id(&value.target_record_id)?;
            w.id(&value.authority_id)?;
            w.blob(value.reason_digest.as_array())?;
        }
        LedgerEvent::AuthenticatedOutcomeV2(value) => {
            w.word(4)?;
            w.id(&value.record_id)?;
            w.id(&value.outcome_id)?;
            w.id(&value.episode_id)?;
            w.id(&value.observer_id)?;
            w.id(&value.observer_controller_id)?;
            w.blob(value.observer_credential_chain_digest.as_array())?;
            w.blob(value.observer_signing_key_digest.as_array())?;
            w.blob(value.observer_scope_digest.as_array())?;
            w.word(value.observer_authority_epoch)?;
            if let Some(value) = &value.observed_at {
                w.word(1)?;
                w.word(*value)?;
            } else {
                w.word(0)?;
            }
            if let Some(value) = &value.value {
                w.word(1)?;
                w.word(value.raw() as u64)?;
            } else {
                w.word(0)?;
            }
            w.blob(value.unit_profile_digest.as_array())?;
            w.blob(value.support_digest.as_array())?;
            w.word(value.latest_observable_at)?;
            w.blob(value.expected_delay_profile_digest.as_array())?;
            w.word(u64::from(value.terminality.tag()))?;
            if let Some(value) = &value.censoring_reason {
                w.word(1)?;
                w.id(value)?;
            } else {
                w.word(0)?;
            }
            if let Some(value) = &value.correction_predecessor {
                w.word(1)?;
                w.id(value)?;
            } else {
                w.word(0)?;
            }
            if let Some(value) = &value.finalized_at {
                w.word(1)?;
                w.word(*value)?;
            } else {
                w.word(0)?;
            }
            w.blob(value.authentication_digest.as_array())?;
        }
        LedgerEvent::CreditBatchV2(value) => {
            w.word(5)?;
            w.id(&value.record_id)?;
            w.id(&value.batch_id)?;
            w.id(&value.episode_id)?;
            w.id(&value.outcome_id)?;
            w.id(&value.allocator_id)?;
            w.id(&value.allocator_controller_id)?;
            w.blob(value.allocator_credential_chain_digest.as_array())?;
            w.blob(value.allocator_signing_key_digest.as_array())?;
            w.blob(value.allocator_scope_digest.as_array())?;
            w.word(value.allocator_authority_epoch)?;
            w.word(value.terminal_outcome.raw() as u64)?;
            w.word(value.allocations.len() as u64)?;
            for item in &value.allocations {
                w.id(&item.target_artifact_id)?;
                w.word(item.credit.raw() as u64)?;
            }
            w.word(value.conservation_residual.raw() as u64)?;
            w.blob(value.support_digest.as_array())?;
            w.blob(value.authentication_digest.as_array())?;
        }
        LedgerEvent::UnlearningLineageV1(value) => {
            w.word(6)?;
            w.id(&value.record_id)?;
            w.id(&value.lineage_id)?;
            w.id(&value.source_record_id)?;
            w.blob(value.source_event_digest.as_array())?;
            w.id(&value.dataset_snapshot_id)?;
            w.blob(value.dataset_digest.as_array())?;
            w.id(&value.artifact_id)?;
            w.id(&value.authority_id)?;
            w.blob(value.reason_digest.as_array())?;
            w.blob(value.authentication_digest.as_array())?;
        }
        LedgerEvent::AuthenticatedDecisionV2(value) => {
            w.word(7)?;
            w.id(&value.record_id)?;
            w.id(&value.episode_id)?;
            w.blob(value.run_snapshot_digest.as_array())?;
            w.blob(value.objective_digest.as_array())?;
            w.blob(value.policy_digest.as_array())?;
            w.id(&value.generator_id)?;
            w.id(&value.generator_controller_id)?;
            w.blob(value.generator_credential_chain_digest.as_array())?;
            w.blob(value.generator_signing_key_digest.as_array())?;
            w.blob(value.generator_scope_digest.as_array())?;
            w.word(value.generator_authority_epoch)?;
            w.word(value.candidate_ids.len() as u64)?;
            for item in &value.candidate_ids {
                w.id(item)?;
            }
            w.id(&value.selected_candidate_id)?;
            w.word(value.selected_propensity.raw())?;
            w.blob(value.candidate_completeness_digest.as_array())?;
            w.blob(value.support_digest.as_array())?;
            w.blob(value.authentication_digest.as_array())?;
        }
        LedgerEvent::PromptDelivery(value) => {
            w.word(8)?;
            w.id(&value.record_id)?;
            w.id(&value.episode_id)?;
            w.id(&value.compilation_id)?;
            w.id(&value.observer_id)?;
            w.blob(value.portfolio_receipt_digest.as_array())?;
            w.blob(value.provider_request_digest.as_array())?;
            w.word(u64::from(value.delivered))?;
            if let Some(value) = &value.rejected_reason_digest {
                w.word(1)?;
                w.blob(value.as_array())?;
            } else {
                w.word(0)?;
            }
            if let Some(value) = &value.observed_token_positions_digest {
                w.word(1)?;
                w.blob(value.as_array())?;
            } else {
                w.word(0)?;
            }
            w.word(u64::from(value.truncation_observed))?;
            w.blob(value.context_delivery_observation_digest.as_array())?;
            w.blob(value.support_digest.as_array())?;
        }
        LedgerEvent::RetrievalAssignment(value) => {
            w.word(9)?;
            w.id(&value.record_id)?;
            w.id(&value.episode_id)?;
            w.blob(value.cue_digest.as_array())?;
            w.blob(value.policy_digest.as_array())?;
            w.blob(value.source_completeness_digest.as_array())?;
            w.blob(value.candidate_union_digest.as_array())?;
            w.blob(value.recall_packet_digest.as_array())?;
            w.word(value.enumerated_candidate_digests.len() as u64)?;
            for item in &value.enumerated_candidate_digests {
                w.blob(item.as_array())?;
            }
            w.word(value.legal_candidate_indices.len() as u64)?;
            for item in &value.legal_candidate_indices {
                w.word(u64::from(*item))?;
            }
            w.word(value.selected_candidate_indices.len() as u64)?;
            for item in &value.selected_candidate_indices {
                w.word(u64::from(*item))?;
            }
            w.word(value.delivered_candidate_indices.len() as u64)?;
            for item in &value.delivered_candidate_indices {
                w.word(u64::from(*item))?;
            }
            w.word(u64::from(value.context_exposed))?;
            if let Some(value) = &value.published_context_digest {
                w.word(1)?;
                w.blob(value.as_array())?;
            } else {
                w.word(0)?;
            }
            w.word(u64::from(value.omitted_by_policy_limits))?;
            w.word(value.assignment_propensity.raw())?;
            if let Some(value) = &value.downstream_policy_digest {
                w.word(1)?;
                w.blob(value.as_array())?;
            } else {
                w.word(0)?;
            }
            w.word(value.delivery_propensity.raw())?;
            w.word(u64::from(value.completeness.tag()))?;
            w.blob(value.support_digest.as_array())?;
        }
    }
    Ok(w.0)
}

struct Reader<'a>(&'a [u8]);
impl Reader<'_> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N], TransportError> {
        let (value, rest) = self
            .0
            .split_at_checked(N)
            .ok_or(TransportError::Malformed)?;
        self.0 = rest;
        value.try_into().map_err(|_| TransportError::Malformed)
    }
    fn word(&mut self) -> Result<u64, TransportError> {
        Ok(u64::from_le_bytes(self.take()?))
    }
    fn count(&mut self) -> Result<usize, TransportError> {
        let n = usize::try_from(self.word()?).map_err(|_| TransportError::Malformed)?;
        if n > 65536 {
            return Err(TransportError::Malformed);
        }
        Ok(n)
    }
    fn id(&mut self) -> Result<StableId, TransportError> {
        let n = self.count()?;
        if !(1..=128).contains(&n) {
            return Err(TransportError::Malformed);
        }
        let (bytes, rest) = self
            .0
            .split_at_checked(n)
            .ok_or(TransportError::Malformed)?;
        self.0 = rest;
        let text = std::str::from_utf8(bytes).map_err(|_| TransportError::Malformed)?;
        StableId::new(text).map_err(|_| TransportError::Malformed)
    }
    fn boolean(&mut self) -> Result<bool, TransportError> {
        match self.word()? {
            0 => Ok(false),
            1 => Ok(true),
            _ => Err(TransportError::Malformed),
        }
    }
}

pub(crate) fn decode(bytes: &[u8]) -> Result<LedgerEvent, TransportError> {
    if bytes.len() > MAX_TRANSPORT {
        return Err(TransportError::Malformed);
    }
    let mut r = Reader(bytes);
    let event = match r.word()? {
        0 => LedgerEvent::Decision(EpisodeDecision {
            record_id: r.id()?,
            episode_id: r.id()?,
            objective_digest: Digest32::from_array(r.take()?),
            policy_id: r.id()?,
            candidate_ids: {
                let count = r.count()?;
                let mut values = Vec::new();
                for _ in 0..count {
                    values.push(r.id()?);
                }
                values
            },
            selected_candidate_id: r.id()?,
            selected_propensity: ProbabilityQ32::from_raw(r.word()?)
                .map_err(|_| TransportError::Malformed)?,
            completeness: match r.word()? {
                0 => CandidateSetCompleteness::Complete,
                1 => CandidateSetCompleteness::Incomplete,
                _ => return Err(TransportError::Malformed),
            },
            support_digest: Digest32::from_array(r.take()?),
        }),
        1 => LedgerEvent::Outcome(OutcomeObservation {
            record_id: r.id()?,
            outcome_id: r.id()?,
            episode_id: r.id()?,
            observer_id: r.id()?,
            value: FixedQ32::from_raw(r.word()? as i64),
            finality: match r.word()? {
                0 => OutcomeFinality::Intermediate,
                1 => OutcomeFinality::Terminal,
                _ => return Err(TransportError::Malformed),
            },
            support_digest: Digest32::from_array(r.take()?),
        }),
        2 => LedgerEvent::Credit(CreditAssignment {
            record_id: r.id()?,
            credit_id: r.id()?,
            episode_id: r.id()?,
            outcome_id: r.id()?,
            target_artifact_id: r.id()?,
            allocator_id: r.id()?,
            credit: FixedQ32::from_raw(r.word()? as i64),
            support_digest: Digest32::from_array(r.take()?),
        }),
        3 => LedgerEvent::Revocation(Revocation {
            record_id: r.id()?,
            target_record_id: r.id()?,
            authority_id: r.id()?,
            reason_digest: Digest32::from_array(r.take()?),
        }),
        4 => LedgerEvent::AuthenticatedOutcomeV2(AuthenticatedOutcomeRecordV2 {
            record_id: r.id()?,
            outcome_id: r.id()?,
            episode_id: r.id()?,
            observer_id: r.id()?,
            observer_controller_id: r.id()?,
            observer_credential_chain_digest: Digest32::from_array(r.take()?),
            observer_signing_key_digest: Digest32::from_array(r.take()?),
            observer_scope_digest: Digest32::from_array(r.take()?),
            observer_authority_epoch: r.word()?,
            observed_at: if r.boolean()? { Some(r.word()?) } else { None },
            value: if r.boolean()? {
                Some(FixedQ32::from_raw(r.word()? as i64))
            } else {
                None
            },
            unit_profile_digest: Digest32::from_array(r.take()?),
            support_digest: Digest32::from_array(r.take()?),
            latest_observable_at: r.word()?,
            expected_delay_profile_digest: Digest32::from_array(r.take()?),
            terminality: match r.word()? {
                0 => AuthenticatedOutcomeTerminality::Pending,
                1 => AuthenticatedOutcomeTerminality::Censored,
                2 => AuthenticatedOutcomeTerminality::Terminal,
                _ => return Err(TransportError::Malformed),
            },
            censoring_reason: if r.boolean()? { Some(r.id()?) } else { None },
            correction_predecessor: if r.boolean()? { Some(r.id()?) } else { None },
            finalized_at: if r.boolean()? { Some(r.word()?) } else { None },
            authentication_digest: Digest32::from_array(r.take()?),
        }),
        5 => LedgerEvent::CreditBatchV2(CreditAllocationBatchRecordV2 {
            record_id: r.id()?,
            batch_id: r.id()?,
            episode_id: r.id()?,
            outcome_id: r.id()?,
            allocator_id: r.id()?,
            allocator_controller_id: r.id()?,
            allocator_credential_chain_digest: Digest32::from_array(r.take()?),
            allocator_signing_key_digest: Digest32::from_array(r.take()?),
            allocator_scope_digest: Digest32::from_array(r.take()?),
            allocator_authority_epoch: r.word()?,
            terminal_outcome: FixedQ32::from_raw(r.word()? as i64),
            allocations: {
                let count = r.count()?;
                let mut values = Vec::new();
                for _ in 0..count {
                    values.push(CreditAllocationRecordV2 {
                        target_artifact_id: r.id()?,
                        credit: FixedQ32::from_raw(r.word()? as i64),
                    });
                }
                values
            },
            conservation_residual: FixedQ32::from_raw(r.word()? as i64),
            support_digest: Digest32::from_array(r.take()?),
            authentication_digest: Digest32::from_array(r.take()?),
        }),
        6 => LedgerEvent::UnlearningLineageV1(UnlearningLineageEventV1 {
            record_id: r.id()?,
            lineage_id: r.id()?,
            source_record_id: r.id()?,
            source_event_digest: Digest32::from_array(r.take()?),
            dataset_snapshot_id: r.id()?,
            dataset_digest: Digest32::from_array(r.take()?),
            artifact_id: r.id()?,
            authority_id: r.id()?,
            reason_digest: Digest32::from_array(r.take()?),
            authentication_digest: Digest32::from_array(r.take()?),
        }),
        7 => LedgerEvent::AuthenticatedDecisionV2(AuthenticatedDecisionRecordV2 {
            record_id: r.id()?,
            episode_id: r.id()?,
            run_snapshot_digest: Digest32::from_array(r.take()?),
            objective_digest: Digest32::from_array(r.take()?),
            policy_digest: Digest32::from_array(r.take()?),
            generator_id: r.id()?,
            generator_controller_id: r.id()?,
            generator_credential_chain_digest: Digest32::from_array(r.take()?),
            generator_signing_key_digest: Digest32::from_array(r.take()?),
            generator_scope_digest: Digest32::from_array(r.take()?),
            generator_authority_epoch: r.word()?,
            candidate_ids: {
                let count = r.count()?;
                let mut values = Vec::new();
                for _ in 0..count {
                    values.push(r.id()?);
                }
                values
            },
            selected_candidate_id: r.id()?,
            selected_propensity: ProbabilityQ32::from_raw(r.word()?)
                .map_err(|_| TransportError::Malformed)?,
            candidate_completeness_digest: Digest32::from_array(r.take()?),
            support_digest: Digest32::from_array(r.take()?),
            authentication_digest: Digest32::from_array(r.take()?),
        }),
        8 => LedgerEvent::PromptDelivery(PromptDeliveryObservation {
            record_id: r.id()?,
            episode_id: r.id()?,
            compilation_id: r.id()?,
            observer_id: r.id()?,
            portfolio_receipt_digest: Digest32::from_array(r.take()?),
            provider_request_digest: Digest32::from_array(r.take()?),
            delivered: r.boolean()?,
            rejected_reason_digest: if r.boolean()? {
                Some(Digest32::from_array(r.take()?))
            } else {
                None
            },
            observed_token_positions_digest: if r.boolean()? {
                Some(Digest32::from_array(r.take()?))
            } else {
                None
            },
            truncation_observed: r.boolean()?,
            context_delivery_observation_digest: Digest32::from_array(r.take()?),
            support_digest: Digest32::from_array(r.take()?),
        }),
        9 => LedgerEvent::RetrievalAssignment(RetrievalAssignmentFact {
            record_id: r.id()?,
            episode_id: r.id()?,
            cue_digest: Digest32::from_array(r.take()?),
            policy_digest: Digest32::from_array(r.take()?),
            source_completeness_digest: Digest32::from_array(r.take()?),
            candidate_union_digest: Digest32::from_array(r.take()?),
            recall_packet_digest: Digest32::from_array(r.take()?),
            enumerated_candidate_digests: {
                let count = r.count()?;
                let mut values = Vec::new();
                for _ in 0..count {
                    values.push(Digest32::from_array(r.take()?));
                }
                values
            },
            legal_candidate_indices: {
                let count = r.count()?;
                let mut values = Vec::new();
                for _ in 0..count {
                    values.push(u32::try_from(r.word()?).map_err(|_| TransportError::Malformed)?);
                }
                values
            },
            selected_candidate_indices: {
                let count = r.count()?;
                let mut values = Vec::new();
                for _ in 0..count {
                    values.push(u32::try_from(r.word()?).map_err(|_| TransportError::Malformed)?);
                }
                values
            },
            delivered_candidate_indices: {
                let count = r.count()?;
                let mut values = Vec::new();
                for _ in 0..count {
                    values.push(u32::try_from(r.word()?).map_err(|_| TransportError::Malformed)?);
                }
                values
            },
            context_exposed: r.boolean()?,
            published_context_digest: if r.boolean()? {
                Some(Digest32::from_array(r.take()?))
            } else {
                None
            },
            omitted_by_policy_limits: u32::try_from(r.word()?)
                .map_err(|_| TransportError::Malformed)?,
            assignment_propensity: ProbabilityQ32::from_raw(r.word()?)
                .map_err(|_| TransportError::Malformed)?,
            downstream_policy_digest: if r.boolean()? {
                Some(Digest32::from_array(r.take()?))
            } else {
                None
            },
            delivery_propensity: ProbabilityQ32::from_raw(r.word()?)
                .map_err(|_| TransportError::Malformed)?,
            completeness: match r.word()? {
                0 => CandidateSetCompleteness::Complete,
                1 => CandidateSetCompleteness::Incomplete,
                _ => return Err(TransportError::Malformed),
            },
            support_digest: Digest32::from_array(r.take()?),
        }),
        _ => return Err(TransportError::Malformed),
    };
    if !r.0.is_empty() {
        return Err(TransportError::Malformed);
    }
    Ok(event)
}
