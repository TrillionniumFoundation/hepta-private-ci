use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::collections::VecDeque;

use pretty_assertions::assert_eq;

use super::LocalLeaseOutboxError;
use super::LocalOutcomeState;
use super::advance_outcome_state;
use super::corrupt;
use super::retirement_ack;

// This is the complete original replay implementation, retained as an
// independent oracle for the compact representation below. Production callers
// propagate the first error, so only accepted prefixes are extended.
fn original_advance_outcome_state(
    states: &mut BTreeMap<String, LocalOutcomeState>,
    seen_kinds: &mut BTreeMap<String, Vec<String>>,
    occurrence_key: &str,
    kind: &str,
) -> Result<(), LocalLeaseOutboxError> {
    let inserted = if let Some(kinds) = seen_kinds.get_mut(occurrence_key) {
        if kinds.iter().any(|seen| seen == kind) {
            false
        } else {
            kinds.push(kind.to_string());
            true
        }
    } else {
        let mut kinds = Vec::with_capacity(/*capacity*/ 4);
        kinds.push(kind.to_string());
        seen_kinds.insert(occurrence_key.to_string(), kinds);
        true
    };
    if !inserted {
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
        (Some(LocalOutcomeState::Indeterminate), "notes_fence_excluded") => {
            LocalOutcomeState::Rejected
        }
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
        (Some(LocalOutcomeState::Committed), retirement_ack::RETIREMENT_ACK_KIND) => {
            LocalOutcomeState::Committed
        }
        (Some(state), _) => {
            return Err(corrupt(format!(
                "occurrence {occurrence_key} has invalid {kind} transition from {}",
                state.as_str()
            )));
        }
    };
    if let Some(state) = states.get_mut(occurrence_key) {
        *state = next;
    } else {
        states.insert(occurrence_key.to_string(), next);
    }
    Ok(())
}

#[test]
fn compact_outcome_replay_preserves_every_reachable_transition_and_first_error() {
    let kinds = [
        "admitted",
        "indeterminate",
        "reconcile_committed",
        "reconcile_rejected",
        "notes_fence_excluded",
        "reconcile_still_indeterminate",
        "rolled_back",
        retirement_ack::RETIREMENT_ACK_KIND,
        "unknown-kind",
        "",
        "not-a-kind-λ",
    ];
    let mut pending = VecDeque::from([(BTreeMap::new(), BTreeMap::new(), BTreeMap::new())]);
    let mut visited = BTreeSet::new();
    let mut reached_states = BTreeSet::new();
    while let Some((original_states, original_seen, selected_states)) = pending.pop_front() {
        for kind in kinds {
            let mut original_states = original_states.clone();
            let mut original_seen = original_seen.clone();
            let mut selected_states = selected_states.clone();
            let expected = original_advance_outcome_state(
                &mut original_states,
                &mut original_seen,
                "capacity-operation",
                kind,
            )
            .map_err(|error| error.to_string());
            let actual = advance_outcome_state(&mut selected_states, "capacity-operation", kind)
                .map_err(|error| error.to_string());
            assert_eq!(actual, expected, "next event kind {kind:?}");
            assert_eq!(
                selected_states
                    .get("capacity-operation")
                    .map(|replay| replay.state),
                original_states.get("capacity-operation").copied(),
                "visible state after event kind {kind:?}",
            );
            if expected.is_ok() {
                let state = original_states["capacity-operation"];
                let mut seen = original_seen["capacity-operation"].clone();
                seen.sort();
                reached_states.insert(state.as_str());
                if visited.insert((state.as_str(), seen)) {
                    pending.push_back((original_states, original_seen, selected_states));
                }
            }
        }
    }
    assert_eq!(
        reached_states,
        BTreeSet::from([
            "queued",
            "indeterminate",
            "committed",
            "rejected",
            "rolled_back",
        ]),
    );
}

#[test]
fn compact_outcome_replay_keeps_interleaved_occurrences_and_duplicate_precedence() {
    let mut original_states = BTreeMap::new();
    let mut original_seen = BTreeMap::new();
    let mut selected_states = BTreeMap::new();
    for (occurrence, kind) in [
        ("a", "admitted"),
        ("b", "admitted"),
        ("a", "indeterminate"),
        ("b", "reconcile_committed"),
        ("a", "reconcile_still_indeterminate"),
        ("b", retirement_ack::RETIREMENT_ACK_KIND),
        ("a", "notes_fence_excluded"),
    ] {
        original_advance_outcome_state(&mut original_states, &mut original_seen, occurrence, kind)
            .expect("the original interleaved history is valid");
        advance_outcome_state(&mut selected_states, occurrence, kind)
            .expect("the compact replay accepts the same interleaved history");
    }
    assert_eq!(
        selected_states
            .iter()
            .map(|(occurrence, replay)| (occurrence.as_str(), replay.state))
            .collect::<BTreeMap<_, _>>(),
        BTreeMap::from([
            ("a", LocalOutcomeState::Rejected),
            ("b", LocalOutcomeState::Committed),
        ]),
    );
    for (occurrence, kind) in [
        ("a", "reconcile_still_indeterminate"),
        ("b", "admitted"),
        ("b", retirement_ack::RETIREMENT_ACK_KIND),
        ("b", "indeterminate"),
        ("a", "unknown-kind"),
        ("never-admitted", "indeterminate"),
    ] {
        // Each rejected suffix starts from the same accepted history. Like
        // every real caller, this comparison never continues after an error.
        let mut original_states = original_states.clone();
        let mut original_seen = original_seen.clone();
        let mut selected_states = selected_states.clone();
        let expected = original_advance_outcome_state(
            &mut original_states,
            &mut original_seen,
            occurrence,
            kind,
        )
        .expect_err("the original replay rejects the suffix")
        .to_string();
        let actual = advance_outcome_state(&mut selected_states, occurrence, kind)
            .expect_err("the compact replay rejects the same suffix")
            .to_string();
        assert_eq!(
            actual, expected,
            "occurrence {occurrence}, next kind {kind}"
        );
    }
}
