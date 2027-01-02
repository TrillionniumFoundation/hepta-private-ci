//! HIA continuation in the original LocalLeaseOutbox and SQLx transaction.
//! SQLx, validators and hashes remain transition services. The typed SQLite C
//! bridge is not substituted here. There is no second writer or Rust policy fallback.
use std::num::NonZeroU64;

use sqlx::Sqlite;
use sqlx::Transaction;

use crate::cognitive_store::CognitiveWriteTransaction;

use super::EventInsert;
use super::EventRow;
use super::LocalLeaseOutbox;
use super::LocalLeaseOutboxError;
use super::LocalLeaseState;
use super::LocalOutcomeReceipt;
use super::LocalOutcomeState;
use super::LocalReconcileOutcome;
use super::OutboxRow;
use super::Sha256Digest;
use super::current_outcome;
use super::event_digest;
use super::event_head;
use super::find_admission;
use super::find_outbox;
use super::find_transition;
use super::insert_event;
use super::journal_row_id;
use super::latest_occurrence_event;
use super::load_lease_chain;
use super::now_unix_seconds;
use super::reconcile_continuation::ContinuationPolicy;
use super::reconcile_continuation::Frame;
use super::reconcile_continuation::protocol;
use super::reconcile_continuation::semantic_error;
use super::to_i64;
use super::validate_text;
use super::verify_occurrence_pair_incremental;

fn active_transaction(
    transaction: &mut Option<CognitiveWriteTransaction>,
) -> Result<&mut Transaction<'static, Sqlite>, LocalLeaseOutboxError> {
    transaction
        .as_mut()
        .map(CognitiveWriteTransaction::transaction)
        .ok_or_else(|| protocol("action requires the original live transaction"))
}

impl LocalLeaseOutbox {
    /// Calls one fixed admitted HIA entry without a Rust policy fallback.
    /// `owner_scope` only correlates the borrowed writer instance; it does not
    /// authorize resource effects or replace complete business identities.
    pub(super) async fn reconcile_with_payload_hia_continuation(
        &self,
        occurrence_key: String,
        outcome: LocalReconcileOutcome,
        payload: String,
        owner_scope: NonZeroU64,
        policy: &mut impl ContinuationPolicy,
    ) -> Result<LocalOutcomeReceipt, LocalLeaseOutboxError> {
        let mut transaction = None;
        let result = self
            .reconcile_with_payload_hia_transaction(
                occurrence_key,
                outcome,
                payload,
                owner_scope,
                policy,
                &mut transaction,
            )
            .await;
        // HIA still selects the original commit action. An early error must
        // retain that same transaction until its rollback is acknowledged.
        match transaction {
            Some(transaction) => {
                let error = result
                    .err()
                    .unwrap_or_else(|| protocol("receipt before original transaction settlement"));
                transaction.finish(Err(error)).await
            }
            None => result,
        }
    }

    async fn reconcile_with_payload_hia_transaction(
        &self,
        occurrence_key: String,
        outcome: LocalReconcileOutcome,
        payload: String,
        owner_scope: NonZeroU64,
        policy: &mut impl ContinuationPolicy,
        transaction: &mut Option<CognitiveWriteTransaction>,
    ) -> Result<LocalOutcomeReceipt, LocalLeaseOutboxError> {
        let (kind, resulting_state) = match outcome {
            LocalReconcileOutcome::Committed => {
                ("reconcile_committed", LocalOutcomeState::Committed)
            }
            LocalReconcileOutcome::Rejected => ("reconcile_rejected", LocalOutcomeState::Rejected),
            LocalReconcileOutcome::StillIndeterminate => (
                "reconcile_still_indeterminate",
                LocalOutcomeState::Indeterminate,
            ),
        };
        let mut frame = Frame::new(outcome, owner_scope.get());
        frame.words[5] = self.generation;
        frame.span(/*index*/ 0, self.owner_agent_id.as_str().as_bytes());
        frame.span(/*index*/ 2, self.fencing_token.as_bytes());
        frame.optional(/*presence*/ 15, self.authority_epoch);
        frame.optional(/*presence*/ 17, self.owner_epoch);
        frame.optional(/*presence*/ 19, self.lease_expires_at_unix_seconds);
        let mut payload_sha256: Option<Sha256Digest> = None;
        let mut admission: Option<EventRow> = None;
        let mut outbox: Option<OutboxRow> = None;
        let mut latest: Option<EventRow> = None;
        let mut existing: Option<EventRow> = None;
        let mut current = LocalOutcomeState::Queued;
        let mut predecessor: Option<String> = None;
        let mut previous: Option<Sha256Digest> = None;
        let mut new_event_id: Option<String> = None;
        let mut digest: Option<Sha256Digest> = None;
        let mut original_error: Option<LocalLeaseOutboxError> = None;
        loop {
            let decision = frame.next(policy)?;
            match decision.action {
                0 | 21 => {
                    if decision.error == 1 || decision.error == 17 {
                        // Preserve the exact original object, including SQLx
                        // Store/Clock/native errors; no replacement message.
                        return Err(original_error
                            .take()
                            .ok_or_else(|| protocol("missing original error object"))?);
                    }
                    return Err(semantic_error(
                        decision.error,
                        &occurrence_key,
                        current,
                        predecessor.as_deref(),
                    ));
                }
                20 => {
                    let event_id = match decision.receipt_mode {
                        1 => new_event_id
                            .take()
                            .ok_or_else(|| protocol("missing inserted event id"))?,
                        2 => existing
                            .as_ref()
                            .ok_or_else(|| protocol("missing replay event"))?
                            .event_id
                            .clone(),
                        _ => return Err(protocol("receipt without new/replay disposition")),
                    };
                    return Ok(LocalOutcomeReceipt {
                        lease_id: self.lease_id.clone(),
                        occurrence_key,
                        state: resulting_state,
                        event_id,
                        external_effect: false,
                    });
                }
                _ => {}
            }
            frame.words[33] = decision.sequence;
            let action = decision.action;
            let result: Result<(), LocalLeaseOutboxError> = async {
                match action {
                    1 => validate_text(&occurrence_key, "occurrence key", /*max_bytes*/ 512)?,
                    2 => validate_text(&payload, "reconciliation payload", /*max_bytes*/ 65_536)?,
                    3 => {
                        let sha = Sha256Digest::for_bytes(payload.as_bytes());
                        frame.span(/*index*/ 7, sha.as_str().as_bytes());
                        payload_sha256 = Some(sha);
                    }
                    4 => {
                        *transaction = Some(self.store.begin_write_transaction().await?);
                    }
                    5 => {
                        // Original helper fetches all 4097 sentinel rows first,
                        // then checks capacity, then decodes/checks the chain.
                        let (lease, _) = load_lease_chain(active_transaction(transaction)?,
                            &self.lease_id, &self.owner_agent_id).await?;
                        frame.words[6] = u64::from(lease.is_some());
                        if let Some(lease) = lease {
                            frame.words[7] = match lease.state {
                                LocalLeaseState::Active => 0, LocalLeaseState::Released => 1, LocalLeaseState::RolledBack => 2,
                            };
                            frame.words[8] = lease.generation;
                            frame.span(/*index*/ 1, lease.owner_agent_id.as_str().as_bytes());
                            frame.span(/*index*/ 3, lease.fencing_token.as_bytes());
                            frame.optional(/*presence*/ 9, lease.authority_epoch);
                            frame.optional(/*presence*/ 11, lease.owner_epoch);
                            frame.optional(/*presence*/ 13, lease.lease_expires_at_unix_seconds);
                        }
                    }
                    6 => frame.words[21] = u64::from_le_bytes(now_unix_seconds()?.to_le_bytes()),
                    7 => {
                        admission = find_admission(active_transaction(transaction)?, &self.lease_id,
                            &occurrence_key, &self.owner_agent_id).await?;
                        frame.words[22] = u64::from(admission.is_some());
                        if let Some(row) = &admission {
                            frame.words[23] = row.generation;
                            frame.span(/*index*/ 4, row.fencing_token.as_bytes());
                        }
                    }
                    8 => {
                        outbox = find_outbox(active_transaction(transaction)?, &self.lease_id,
                            &occurrence_key, &self.owner_agent_id).await?;
                        frame.words[24] = u64::from(outbox.is_some());
                        if let Some(row) = &outbox {
                            frame.words[25] = row.generation;
                            frame.span(/*index*/ 5, row.fencing_token.as_bytes());
                        }
                    }
                    9 => {
                        let outbox = outbox.as_ref().ok_or_else(|| protocol("pair without outbox"))?;
                        verify_occurrence_pair_incremental(
                            &self.lease_id,
                            &self.owner_agent_id,
                            admission.as_ref().ok_or_else(|| protocol("pair without admission"))?,
                            outbox,
                        )?;
                        // General observations cannot replace the source's typed
                        // application owner. Keep this original destination check
                        // in the same real transaction, before reading or writing
                        // the outcome, and return it through the existing HIA
                        // error edge and acknowledged rollback.
                        if !matches!(outcome, LocalReconcileOutcome::StillIndeterminate) {
                            let reason = if outbox.topic == crate::HOS2_INSTALL_TOPIC_V1 {
                                Some("HOS2 terminal settlement requires the native observation owner")
                            } else if crate::production_notes::is_notes_topic(&outbox.topic) {
                                Some("Notes terminal settlement requires the original observation owner")
                            } else if outbox.topic == crate::CALCULATOR_EVALUATE_TOPIC_V1 {
                                Some("Calculator terminal settlement requires the original observation owner")
                            } else {
                                None
                            };
                            if let Some(reason) = reason {
                                return Err(LocalLeaseOutboxError::AccessDenied(reason.to_string()));
                            }
                        }
                    }
                    10 => {
                        // Do not stream-decode SQL4 or duplicate outcome_native.
                        // Its fetch_all and native-before-duplicate-error order
                        // are the original complete implementation.
                        current = current_outcome(active_transaction(transaction)?, &self.lease_id,
                            &occurrence_key, &self.owner_agent_id).await?;
                        frame.words[26] = match current {
                            LocalOutcomeState::Queued => 0, LocalOutcomeState::Indeterminate => 1,
                            LocalOutcomeState::Committed => 2, LocalOutcomeState::Rejected => 3,
                            LocalOutcomeState::RolledBack => 4,
                        };
                    }
                    11 => {
                        latest = latest_occurrence_event(active_transaction(transaction)?, &self.lease_id,
                            &occurrence_key, &self.owner_agent_id).await?;
                        frame.words[27] = u64::from(latest.is_some());
                        if let Some(row) = &latest {
                            frame.words[28] = row.generation;
                            frame.span(/*index*/ 6, row.fencing_token.as_bytes());
                        }
                    }
                    12 => {
                        let row = latest.as_ref().ok_or_else(|| protocol("predecessor without latest"))?;
                        // Exact SQL6 and exact signed conversion before await.
                        // Only parse/terminal decision move to HIA.
                        predecessor = sqlx::query_scalar(
                            "SELECT state FROM cognitive_local_leases
         WHERE lease_id = ? AND generation = ? AND fencing_token = ?
         ORDER BY lease_sequence DESC LIMIT 1",
                        ).bind(&self.lease_id).bind(to_i64(row.generation, "lease generation")?)
                            .bind(&row.fencing_token).fetch_optional(&mut **active_transaction(transaction)?)
                            .await.map_err(crate::cognitive_store::unavailable)?;
                        frame.words[29] = u64::from(predecessor.is_some());
                        frame.span(/*index*/ 9, predecessor.as_deref().unwrap_or("").as_bytes());
                    }
                    13 => {
                        existing = find_transition(active_transaction(transaction)?, &self.lease_id,
                            &occurrence_key, kind, &self.owner_agent_id).await?;
                        frame.words[30] = u64::from(existing.is_some());
                        if let Some(row) = &existing {
                            frame.span(/*index*/ 8, row.payload_sha256.as_str().as_bytes());
                        }
                    }
                    14 => {
                        // Exact SQL8 optional i64; HIA owns signed/capacity/+1.
                        let value: Option<i64> = sqlx::query_scalar(
                            "SELECT MAX(event_sequence) FROM cognitive_local_events WHERE lease_id = ?",
                        ).bind(&self.lease_id).fetch_one(&mut **active_transaction(transaction)?)
                            .await.map_err(crate::cognitive_store::unavailable)?;
                        frame.words[31] = u64::from(value.is_some());
                        frame.words[32] = u64::from_le_bytes(value.unwrap_or(0).to_le_bytes());
                    }
                    15 => previous = Some(event_head(active_transaction(transaction)?, &self.lease_id).await?),
                    16 => {
                        let event_id = journal_row_id("event", &self.lease_id, decision.sequence);
                        digest = Some(event_digest(&self.lease_id, decision.sequence, &event_id, &occurrence_key,
                            &self.owner_agent_id, self.generation, &self.fencing_token, kind,
                            payload_sha256.as_ref().ok_or_else(|| protocol("missing payload SHA"))?,
                            previous.as_ref().ok_or_else(|| protocol("missing event head"))?));
                        new_event_id = Some(event_id);
                    }
                    17 => {
                        // Original helper preserves now() -> sequence i64 ->
                        // generation i64 -> execute. Affected rows is ignored.
                        insert_event(active_transaction(transaction)?, EventInsert {
                            lease_id: &self.lease_id, sequence: decision.sequence,
                            event_id: new_event_id.as_deref().ok_or_else(|| protocol("missing event id"))?,
                            occurrence_key: &occurrence_key, owner: &self.owner_agent_id,
                            generation: self.generation, fencing_token: &self.fencing_token, kind,
                            payload_json: &payload,
                            payload_sha256: payload_sha256.as_ref().ok_or_else(|| protocol("missing payload SHA"))?,
                            previous_sha256: previous.as_ref().ok_or_else(|| protocol("missing previous SHA"))?,
                            event_sha256: digest.as_ref().ok_or_else(|| protocol("missing event SHA"))?,
                        }).await?;
                    }
                    18 | 19 => transaction.take().ok_or_else(|| protocol("commit without original transaction"))?
                        .commit().await.map_err(crate::cognitive_store::unavailable)?,
                    _ => return Err(protocol("undefined effect action")),
                }
                Ok(())
            }.await;
            frame.complete(action, result.is_err());
            original_error = result.err();
            // No retry or second writer. The owned transaction retains
            // acquisition and settlement across cancellation. C transport
            // resource ACK25 remains independent of this SQLx owner.
        }
    }
}

pub(super) struct NativeContinuationPolicy;

impl ContinuationPolicy for NativeContinuationPolicy {
    fn call(&mut self, input: &[u8], output: &mut [u8]) -> Result<u32, LocalLeaseOutboxError> {
        let mut workspace = [0_u8; 1];
        codex_utils_hia_native::sqlite_reconcile_transaction(input, output, &mut workspace).map_err(
            |error| {
                LocalLeaseOutboxError::Store(crate::CognitiveStoreError::NativeBoundary(
                    error.to_string(),
                ))
            },
        )
    }
}
