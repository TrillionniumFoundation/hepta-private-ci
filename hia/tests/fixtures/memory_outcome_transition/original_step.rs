use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use sqlx::Row;
use sqlx::Sqlite;
use sqlx::Transaction;

use crate::local_lease_outbox::active_lease_fences;
use crate::local_lease_outbox::checked_event_row;
use crate::local_lease_outbox::digest_from_row;
use crate::local_lease_outbox::event_digest;
use crate::local_lease_outbox::parse_agent;
use crate::local_lease_outbox::read_u64;
use crate::local_lease_outbox::validate_text;
use crate::local_lease_outbox::EventRow;
use crate::local_lease_outbox::GENESIS_EVENT_SHA256;
use crate::local_lease_outbox::MAX_EVENT_ROWS;
use crate::LocalLeaseOutboxError;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum LocalOutcomeState {
    Queued,
    Indeterminate,
    Committed,
    Rejected,
    RolledBack,
}

impl LocalOutcomeState {
    fn as_str(self) -> &'static str {
        match self {
            Self::Queued => "queued",
            Self::Indeterminate => "indeterminate",
            Self::Committed => "committed",
            Self::Rejected => "rejected",
            Self::RolledBack => "rolled_back",
        }
    }
}

fn advance_outcome_state(
    states: &mut BTreeMap<String, LocalOutcomeState>,
    seen_kinds: &mut BTreeSet<(String, String)>,
    occurrence_key: &str,
    kind: &str,
) -> Result<(), LocalLeaseOutboxError> {
    if !seen_kinds.insert((occurrence_key.to_string(), kind.to_string())) {
        return Err(corrupt(format!(
            "occurrence {occurrence_key} contains duplicate {kind} transition"
        )));
    }

    let current = states.get(occurrence_key).copied();
    let next = match (current, kind) {
        (None, "admitted") => LocalOutcomeState::Queued,
        (None, _) => {
            return Err(corrupt(format!(
                "occurrence {occurrence_key} has {kind} transition before admission"
            )));
        }
        (Some(_), "admitted") => {
            return Err(corrupt(format!(
                "occurrence {occurrence_key} contains a late or duplicate admission"
            )));
        }
        (Some(LocalOutcomeState::Queued | LocalOutcomeState::Indeterminate), "indeterminate") => {
            LocalOutcomeState::Indeterminate
        }
        // Higher-level qualification sagas may learn that the target-side
        // write already committed while the local occurrence is still in its
        // durable Queued state.  They record that fact as a single
        // `reconcile_committed` event (the `apply` path).  Replay must accept
        // this direct terminal transition just as it accepts the usual
        // Indeterminate -> Committed recovery path.
        (
            Some(LocalOutcomeState::Queued | LocalOutcomeState::Indeterminate),
            "reconcile_committed",
        ) => LocalOutcomeState::Committed,
        // The corresponding `reject` path can also settle a still-queued
        // qualification without first manufacturing an indeterminate marker.
        // It is terminal and one-shot; later transitions remain rejected by
        // the terminal-state arm below (and duplicate kinds are rejected
        // above).
        (
            Some(LocalOutcomeState::Queued | LocalOutcomeState::Indeterminate),
            "reconcile_rejected",
        ) => LocalOutcomeState::Rejected,
        (Some(LocalOutcomeState::Indeterminate), "reconcile_still_indeterminate") => {
            LocalOutcomeState::Indeterminate
        }
        (
            Some(
                LocalOutcomeState::Queued
                | LocalOutcomeState::Indeterminate
                | LocalOutcomeState::RolledBack,
            ),
            "rolled_back",
        ) => LocalOutcomeState::RolledBack,
        (Some(state), _) => {
            return Err(corrupt(format!(
                "occurrence {occurrence_key} has invalid {kind} transition from {}",
                state.as_str()
            )));
        }
    };
    states.insert(occurrence_key.to_string(), next);
    Ok(())
}

fn corrupt(message: impl Into<String>) -> LocalLeaseOutboxError {
    LocalLeaseOutboxError::Corrupt(message.into())
}

async fn verify_event_chain(
    transaction: &mut Transaction<'_, Sqlite>,
    lease_id: &str,
    expected_owner: &AgentId,
) -> Result<Vec<EventRow>, LocalLeaseOutboxError> {
    let lease_fences = active_lease_fences(transaction, lease_id, expected_owner).await?;
    let rows = sqlx::query(
        "SELECT event_sequence, event_id, occurrence_key, owner_agent_id,
                generation, fencing_token, event_kind, payload_json,
                payload_sha256, previous_sha256, event_sha256
         FROM cognitive_local_events
         WHERE lease_id = ?
         ORDER BY event_sequence",
    )
    .bind(lease_id)
    .fetch_all(&mut **transaction)
    .await
    .map_err(crate::cognitive_store::unavailable)?;
    if rows.len() > MAX_EVENT_ROWS {
        return Err(corrupt(format!(
            "event journal exceeds {MAX_EVENT_ROWS} rows"
        )));
    }
    let mut previous = Sha256Digest::for_bytes(GENESIS_EVENT_SHA256);
    // Public append APIs enforce this state machine before writing a row, but
    // reopen-time verification must repeat the invariant for imported or
    // otherwise damaged stores.  Without it, a late
    // `reconcile_still_indeterminate` (or rollback) row could be appended
    // after a terminal outcome and `current_outcome` would silently downgrade
    // the occurrence back to a non-terminal/quarantined state.
    let mut outcome_states = BTreeMap::new();
    let mut seen_kinds = BTreeSet::new();
    let mut events = Vec::with_capacity(rows.len());
    for (index, row) in rows.iter().enumerate() {
        let sequence = read_u64(row, "event_sequence")?;
        if sequence != u64::try_from(index + 1).unwrap_or(u64::MAX) {
            return Err(corrupt("event sequence is not contiguous"));
        }
        let event_id: String = row
            .try_get("event_id")
            .map_err(crate::cognitive_store::unavailable)?;
        let occurrence_key: String = row
            .try_get("occurrence_key")
            .map_err(crate::cognitive_store::unavailable)?;
        let owner = parse_agent(row, "owner_agent_id")?;
        if owner != *expected_owner {
            return Err(corrupt("event journal contains a foreign owner"));
        }
        let generation = read_u64(row, "generation")?;
        let fencing_token: String = row
            .try_get("fencing_token")
            .map_err(crate::cognitive_store::unavailable)?;
        validate_text(
            &fencing_token,
            "event fencing token",
            /*max_bytes*/ 256,
        )?;
        if !lease_fences.contains(&(generation, fencing_token.clone())) {
            return Err(corrupt(
                "event row references a generation/fencing token never active in the lease history",
            ));
        }
        let kind: String = row
            .try_get("event_kind")
            .map_err(crate::cognitive_store::unavailable)?;
        let payload_json: String = row
            .try_get("payload_json")
            .map_err(crate::cognitive_store::unavailable)?;
        let payload_sha256 = digest_from_row(row, "payload_sha256")?;
        if Sha256Digest::for_bytes(payload_json.as_bytes()) != payload_sha256 {
            return Err(corrupt("event payload digest mismatch"));
        }
        let previous_sha256 = digest_from_row(row, "previous_sha256")?;
        if previous_sha256 != previous {
            return Err(corrupt("event previous digest mismatch"));
        }
        let event_sha256 = digest_from_row(row, "event_sha256")?;
        if event_sha256
            != event_digest(
                lease_id,
                sequence,
                &event_id,
                &occurrence_key,
                &owner,
                generation,
                &fencing_token,
                &kind,
                &payload_sha256,
                &previous,
            )
        {
            return Err(corrupt("event digest mismatch"));
        }
        advance_outcome_state(&mut outcome_states, &mut seen_kinds, &occurrence_key, &kind)?;
        previous = event_sha256.clone();
        events.push(EventRow {
            sequence,
            event_id,
            occurrence_key,
            owner_agent_id: owner,
            generation,
            fencing_token,
            kind,
            payload_json,
            payload_sha256,
            previous_sha256,
            event_sha256,
        });
    }
    Ok(events)
}

fn ensure_no_unresolved_outcomes_except(
    events: &[EventRow],
    generation: u64,
    fencing_token: &str,
    excluded_occurrence: Option<&str>,
) -> Result<(), LocalLeaseOutboxError> {
    let mut states = BTreeMap::new();
    let mut seen_kinds = BTreeSet::new();
    for event in events {
        // Historical generations remain part of the verified append-only
        // chain, but their unresolved outcomes are no longer writable by a
        // successor (the exact generation/fence is required for every
        // outcome append).  Only the handle's current generation may block a
        // normal release/rollback; expiry is the explicit quarantine path
        // for an older generation.
        if event.generation != generation || event.fencing_token != fencing_token {
            continue;
        }
        advance_outcome_state(
            &mut states,
            &mut seen_kinds,
            &event.occurrence_key,
            &event.kind,
        )?;
    }
    let unresolved = states
        .iter()
        .filter_map(|(occurrence_key, state)| {
            if excluded_occurrence.is_some_and(|excluded| excluded == occurrence_key) {
                return None;
            }
            matches!(
                state,
                LocalOutcomeState::Queued | LocalOutcomeState::Indeterminate
            )
            .then_some(occurrence_key.as_str())
        })
        .collect::<Vec<_>>();
    if unresolved.is_empty() {
        return Ok(());
    }
    Err(LocalLeaseOutboxError::IllegalTransition(format!(
        "cannot terminalize lease with unresolved local occurrences: {}",
        unresolved.join(", ")
    )))
}

async fn current_outcome(
    transaction: &mut Transaction<'_, Sqlite>,
    lease_id: &str,
    occurrence_key: &str,
    owner: &AgentId,
) -> Result<LocalOutcomeState, LocalLeaseOutboxError> {
    let rows = sqlx::query(
        "SELECT event_sequence, event_id, occurrence_key, owner_agent_id,
                generation, fencing_token, event_kind, payload_json,
                payload_sha256, previous_sha256, event_sha256
         FROM cognitive_local_events
         WHERE lease_id = ? AND occurrence_key = ?
         ORDER BY event_sequence",
    )
    .bind(lease_id)
    .bind(occurrence_key)
    .fetch_all(&mut **transaction)
    .await
    .map_err(crate::cognitive_store::unavailable)?;
    let mut states = BTreeMap::new();
    let mut seen_kinds = BTreeSet::new();
    for row in rows {
        let event = checked_event_row(lease_id, &row)?;
        if event.owner_agent_id != *owner {
            return Err(corrupt("occurrence event belongs to a foreign owner"));
        }
        advance_outcome_state(&mut states, &mut seen_kinds, occurrence_key, &event.kind)?;
    }
    Ok(states
        .get(occurrence_key)
        .copied()
        .unwrap_or(LocalOutcomeState::Queued))
}
