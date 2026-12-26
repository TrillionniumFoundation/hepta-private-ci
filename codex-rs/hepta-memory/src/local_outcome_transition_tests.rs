//! Compare complete mutable replay state and exact errors with frozen original Rust.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::fmt::Debug;

use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;

use super::LocalLeaseOutboxError;
use super::LocalOutcomeState;
use super::advance_outcome_state;

mod original {
    include!("../../../hia/tests/fixtures/memory_outcome_transition/original_step.rs");

    pub(super) fn apply(
        states: &mut BTreeMap<String, LocalOutcomeState>,
        seen_kinds: &mut BTreeSet<(String, String)>,
        occurrence_key: &str,
        kind: &str,
    ) -> Result<(), LocalLeaseOutboxError> {
        advance_outcome_state(states, seen_kinds, occurrence_key, kind)
    }

    pub(super) async fn current(
        transaction: &mut Transaction<'_, Sqlite>,
        lease_id: &str,
        occurrence_key: &str,
        owner: &AgentId,
    ) -> Result<String, LocalLeaseOutboxError> {
        current_outcome(transaction, lease_id, occurrence_key, owner)
            .await
            .map(|state| format!("{state:?}"))
    }

    pub(super) async fn verify(
        transaction: &mut Transaction<'_, Sqlite>,
        lease_id: &str,
        owner: &AgentId,
    ) -> Result<(), LocalLeaseOutboxError> {
        verify_event_chain(transaction, lease_id, owner)
            .await
            .map(|_| ())
    }

    pub(super) fn unresolved(
        events: &[EventRow],
        generation: u64,
        fence: &str,
        excluded: Option<&str>,
    ) -> Result<(), LocalLeaseOutboxError> {
        ensure_no_unresolved_outcomes_except(events, generation, fence, excluded)
    }
}

const STATES: [Option<LocalOutcomeState>; 6] = [
    None,
    Some(LocalOutcomeState::Queued),
    Some(LocalOutcomeState::Indeterminate),
    Some(LocalOutcomeState::Committed),
    Some(LocalOutcomeState::Rejected),
    Some(LocalOutcomeState::RolledBack),
];

fn original_state(state: LocalOutcomeState) -> original::LocalOutcomeState {
    match state {
        LocalOutcomeState::Queued => original::LocalOutcomeState::Queued,
        LocalOutcomeState::Indeterminate => original::LocalOutcomeState::Indeterminate,
        LocalOutcomeState::Committed => original::LocalOutcomeState::Committed,
        LocalOutcomeState::Rejected => original::LocalOutcomeState::Rejected,
        LocalOutcomeState::RolledBack => original::LocalOutcomeState::RolledBack,
    }
}

fn snapshot<T: Debug>(states: &BTreeMap<String, T>) -> BTreeMap<String, String> {
    states
        .iter()
        .map(|(key, state)| (key.clone(), format!("{state:?}")))
        .collect()
}

fn observed<T>(result: Result<T, LocalLeaseOutboxError>) -> Result<T, (String, String)> {
    result.map_err(|error| (format!("{error:?}"), error.to_string()))
}

fn compare_step(
    current: &mut BTreeMap<String, LocalOutcomeState>,
    current_seen: &mut BTreeSet<(String, String)>,
    frozen: &mut BTreeMap<String, original::LocalOutcomeState>,
    frozen_seen: &mut BTreeSet<(String, String)>,
    key: &str,
    kind: &str,
) {
    let expected = observed(original::apply(frozen, frozen_seen, key, kind));
    let actual = observed(advance_outcome_state(current, current_seen, key, kind));
    assert_eq!(actual, expected, "key={key:?}, kind={kind:?}");
    assert_eq!(snapshot(current), snapshot(frozen));
    assert_eq!(&*current_seen, &*frozen_seen);
}

#[test]
fn frozen_original_blocks_match_exact_source() {
    let source = include_str!(
        "../../../hia/tests/fixtures/memory_outcome_transition/local_lease_outbox.rs.txt"
    );
    let selected =
        include_str!("../../../hia/tests/fixtures/memory_outcome_transition/original_step.rs");
    assert_eq!(
        Sha256Digest::for_bytes(source.as_bytes()).as_str(),
        "259da5a1511f832352a911c6e89e986574b7ab9afcc0921dc257c411ea47f75e"
    );
    for (start, end) in [
        (
            "pub enum LocalOutcomeState {",
            "\n\nimpl LocalOutcomeState {",
        ),
        (
            "impl LocalOutcomeState {",
            "\n\n#[derive(Clone, Debug, Eq, PartialEq)]\npub struct QueuedReceipt",
        ),
        (
            "fn advance_outcome_state(",
            "\n\n/// Reject a normal release/rollback",
        ),
        (
            "fn corrupt(message: impl Into<String>)",
            "\n\n/// Reopen-time integrity verification",
        ),
        (
            "async fn verify_event_chain(",
            "\n\npub(crate) async fn verify_event_chain_integrity(",
        ),
        (
            "fn ensure_no_unresolved_outcomes_except(",
            "\n\nasync fn verify_outbox_chain(",
        ),
        (
            "async fn current_outcome(",
            "\n\nasync fn next_event_sequence(",
        ),
    ] {
        assert_eq!(source.matches(start).count(), 1);
        let begin = source.find(start).expect("frozen fragment start");
        let finish = begin + source[begin..].find(end).expect("frozen fragment end");
        assert_eq!(selected.matches(&source[begin..finish]).count(), 1);
    }
}

#[test]
fn all_state_kind_key_and_duplicate_combinations_match_original() {
    let kinds = [
        "admitted",
        "indeterminate",
        "reconcile_committed",
        "reconcile_rejected",
        "reconcile_still_indeterminate",
        "rolled_back",
        "unknown",
        "",
        "Admitted",
        "rolled_back\0",
        "\0",
        "indeterminate ",
        "未知",
    ];
    let keys = ["a", "", "记忆", "é", "e\u{301}", "nul\0key", "a::kind"];
    let mut cases = 0;
    for state in STATES {
        for duplicate in [false, true] {
            for kind in kinds {
                for key in keys {
                    let mut current = BTreeMap::from([
                        ("untouched".to_string(), LocalOutcomeState::Committed),
                        ("untouched-2".to_string(), LocalOutcomeState::RolledBack),
                    ]);
                    if let Some(state) = state {
                        current.insert(key.to_string(), state);
                    }
                    let mut frozen = current
                        .iter()
                        .map(|(key, value)| (key.clone(), original_state(*value)))
                        .collect();
                    let mut current_seen = BTreeSet::from([
                        ("untouched".to_string(), kind.to_string()),
                        ("untouched-2".to_string(), "admitted".to_string()),
                    ]);
                    if duplicate {
                        current_seen.insert((key.to_string(), kind.to_string()));
                    }
                    let mut frozen_seen = current_seen.clone();
                    compare_step(
                        &mut current,
                        &mut current_seen,
                        &mut frozen,
                        &mut frozen_seen,
                        key,
                        kind,
                    );
                    cases += 1;
                }
            }
        }
    }
    assert_eq!(cases, 1092);
    eprintln!("MEMORY_OUTCOME_SINGLE_STEP original_current_cases={cases}");
}

#[test]
fn event_prefixes_keep_first_error_and_seen_mutations() {
    let kinds = [
        "admitted",
        "indeterminate",
        "reconcile_committed",
        "reconcile_rejected",
        "reconcile_still_indeterminate",
        "rolled_back",
        "unknown",
        "",
    ];
    let mut steps = 0;
    for encoded in 0_usize..4096 {
        for routing in 0..3 {
            let mut current = BTreeMap::new();
            let mut frozen = BTreeMap::new();
            let mut current_seen = BTreeSet::new();
            let mut frozen_seen = BTreeSet::new();
            let mut remaining = encoded;
            for index in 0..4 {
                let kind = kinds[remaining % 8];
                remaining /= 8;
                let key = match routing {
                    0 => "记忆",
                    1 if index % 2 == 0 => "记忆",
                    2 if index < 3 => "记忆",
                    _ => "记忆\0",
                };
                // Continue after a failed event deliberately: the original
                // seen insertion must affect the next duplicate decision.
                compare_step(
                    &mut current,
                    &mut current_seen,
                    &mut frozen,
                    &mut frozen_seen,
                    key,
                    kind,
                );
                steps += 1;
            }
        }
    }
    assert_eq!(steps, 49152);
    eprintln!("MEMORY_OUTCOME_PREFIX original_current_steps={steps}");
}

#[path = "local_outcome_transition_store_tests.rs"]
mod store_tests;
