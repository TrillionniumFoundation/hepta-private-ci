use pretty_assertions::assert_eq;

use super::*;
use crate::episode_work::EpisodeWorkAccountV1;
use codex_hepta_bellman_operator::WorkControlV1;

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}
pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(super) fn fixture_record(
    name: &str,
    duration: u8,
    mark: &str,
    public_next: &str,
    fee: i64,
    private_next: &str,
    outcome: i64,
) -> CohortRecordInputV2 {
    CohortRecordInputV2::new(
        id(name),
        digest(name),
        id("query"),
        id("action"),
        id(private_next),
        FixedQ32::from_raw(outcome),
        CohortCompletionInputV2::Complete {
            duration,
            mark: CohortPublicFieldInputV2::Public(id(mark)),
            public_next_state: CohortPublicFieldInputV2::Public(id(public_next)),
            paid_fee: CohortPublicFieldInputV2::Public(FixedQ32::from_raw(fee)),
        },
    )
}
pub(super) fn fixture_input(records: Vec<CohortRecordInputV2>) -> CohortSourceInputV2 {
    let origin = CohortOriginInputV2::new(
        id("source"),
        id("model"),
        digest("dataset"),
        digest("model-revision"),
        digest("disclosure"),
        digest("clock-cost-units"),
        digest("terminal-assessor"),
    );
    let public = CohortPublicBindingsInputV2::new(
        digest("public-history"),
        digest("pending"),
        digest("eligibility"),
        digest("preference"),
    );
    let context = CohortContextInputV2::new(
        id("query"),
        id("action"),
        public,
        0,
        3,
        FixedQ32::from_raw(Q / 4),
        [FixedQ32::from_raw(Q / 2), FixedQ32::from_raw(-Q / 2)],
    );
    CohortSourceInputV2::new(
        origin,
        context,
        CohortObservationProfileV2::CompletionOrSurvivalOnly,
        records,
    )
}
pub(super) fn fixture_three() -> CohortSourceInputV2 {
    fixture_input(vec![
        fixture_record("sample-a", 1, "done", "public-next", Q / 4, "hidden-a", -Q),
        fixture_record("sample-b", 1, "done", "public-next", Q / 4, "hidden-b", Q),
        fixture_record("sample-c", 3, "later", "later-next", Q / 2, "hidden-c", 0),
    ])
}
pub(super) fn fixture_account(limit: u64) -> EpisodeWorkAccountV1 {
    let (control, _) = WorkControlV1::new(60_000, limit).unwrap();
    EpisodeWorkAccountV1::new(control)
}

#[test]
fn cohort_same_source_partition_preserves_every_original_member() {
    let input = fixture_three();
    let account = fixture_account(1_000_000);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    let source_digest = episode.prepare(&input).unwrap().digest();
    let work_after_source = episode.local_spent_units();
    {
        let first = episode.next_partition().unwrap().unwrap();
        assert_eq!(first.source_digest(), source_digest);
        assert_eq!(first.current_count(), 3);
        assert_eq!(first.survivor_count(), 1);
        let groups: Vec<_> = first.done_groups().collect();
        assert_eq!(groups.len(), 1);
        assert_eq!(groups[0].count(), 2);
        let ids: Vec<_> = groups[0]
            .records()
            .map(|row| row.sample_id().as_str())
            .collect();
        assert_eq!(ids, ["sample-a", "sample-b"]);
    }
    assert!(episode.local_spent_units() > work_after_source);
    {
        let second = episode.next_partition().unwrap().unwrap();
        assert_eq!(
            (
                second.age(),
                second.current_count(),
                second.survivor_count()
            ),
            (1, 1, 1)
        );
        assert_eq!(second.done_groups().count(), 0);
    }
    {
        let third = episode.next_partition().unwrap().unwrap();
        assert_eq!(
            (third.age(), third.current_count(), third.survivor_count()),
            (2, 1, 0)
        );
        assert_eq!(third.done_groups().next().unwrap().count(), 1);
    }
    assert!(episode.next_partition().unwrap().is_none());
    assert_eq!(episode.partition_attempts().len(), 3);
    assert_eq!(episode.retained_source_references(), 10);
    assert_eq!(account.snapshot().issued_counters, 1);
    assert_eq!(account.snapshot().spent_units, episode.local_spent_units());
    assert!(
        episode
            .partition_attempts()
            .iter()
            .all(CohortPartitionAttemptV2::complete)
    );
    assert_eq!(
        episode.retained_source().unwrap().records(),
        input.records.as_slice()
    );
}

#[test]
fn cohort_hidden_outcome_and_private_join_state_do_not_split_done_keys() {
    let input = fixture_three();
    let account = fixture_account(1_000_000);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    episode.prepare(&input).unwrap();
    let first = episode.next_partition().unwrap().unwrap();
    let group = first.done_groups().next().unwrap();
    let rows: Vec<_> = group.records().collect();
    assert_ne!(rows[0].outcome(), rows[1].outcome());
    assert_ne!(
        rows[0].private_join_next_state(),
        rows[1].private_join_next_state()
    );
    assert_eq!(group.count(), 2);
    assert_eq!(group.key().public_next_state().as_str(), "public-next");
    assert_eq!(group.key().paid_fee().raw(), Q / 4);
    assert_eq!(group.key().accumulated_cost().raw(), Q / 2);
}

#[test]
fn cohort_public_fee_mark_and_next_state_each_remain_observable() {
    let input = fixture_input(vec![
        fixture_record("a", 1, "same", "public-a", 0, "hidden", 0),
        fixture_record("b", 1, "same", "public-a", Q / 4, "hidden", 0),
        fixture_record("c", 1, "other-mark", "public-a", 0, "hidden", 0),
        fixture_record("d", 1, "same", "public-b", 0, "hidden", 0),
    ]);
    let account = fixture_account(1_000_000);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    episode.prepare(&input).unwrap();
    let first = episode.next_partition().unwrap().unwrap();
    let groups: Vec<_> = first.done_groups().collect();
    assert_eq!(groups.len(), 4);
    assert!(groups.iter().all(|group| group.count() == 1));
    assert!(
        groups
            .iter()
            .all(|group| group.key().completion_clock() == 1)
    );
    assert_eq!(groups[0].key().accumulated_cost().raw(), Q / 4);
    assert_eq!(groups[1].key().accumulated_cost().raw(), Q / 2);
}

#[test]
fn cohort_public_history_is_derived_without_per_record_history_labels() {
    let mut input = fixture_three();
    let account_a = fixture_account(1_000_000);
    let account_b = fixture_account(1_000_000);
    let mut first = EpisodeCohortV2::new(&account_a).unwrap();
    let digest_a = first.prepare(&input).unwrap().digest();
    let key_a = first
        .next_partition()
        .unwrap()
        .unwrap()
        .done_groups()
        .next()
        .unwrap()
        .key()
        .clone();
    input.context.public.information = digest("different-public-history");
    let mut second = EpisodeCohortV2::new(&account_b).unwrap();
    let digest_b = second.prepare(&input).unwrap().digest();
    let key_b = second
        .next_partition()
        .unwrap()
        .unwrap()
        .done_groups()
        .next()
        .unwrap()
        .key()
        .clone();
    assert_ne!(digest_a, digest_b);
    assert_ne!(key_a, key_b);
    assert_eq!(key_a.action(), key_b.action());
    assert_eq!(key_a.public_mark(), key_b.public_mark());
}

#[test]
fn cohort_join_outcome_is_frozen_but_is_not_terminal_assessment() {
    let input = fixture_three();
    let account = fixture_account(1_000_000);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    let source = episode.prepare(&input).unwrap();
    assert_eq!(
        source.origin().terminal_assessor(),
        digest("terminal-assessor")
    );
    assert_eq!(source.records()[0].outcome().raw(), -Q);
    assert_eq!(source.records()[1].outcome().raw(), Q);
    assert!(source.synthetic());
    assert_eq!(source.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(
        source.digest(),
        Digest32::of_bytes(source.canonical_bytes())
    );
    assert_eq!(source.sample_count(), 3);
}

#[test]
fn cohort_empty_survival_suffix_has_no_view_or_numeric_zero() {
    let input = fixture_input(vec![fixture_record(
        "a", 1, "done", "public", 0, "private", 0,
    )]);
    let account = fixture_account(1_000_000);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    episode.prepare(&input).unwrap();
    assert!(episode.next_partition().unwrap().is_some());
    let retained = episode.retained_source_references();
    assert!(episode.next_partition().unwrap().is_none());
    assert_eq!(episode.retained_source_references(), retained);
    assert_eq!(episode.partition_attempts().len(), 1);
    assert_eq!(episode.first_error(), None);
}

#[test]
fn cohort_source_preparation_and_steps_use_the_same_counter() {
    let account = fixture_account(1_000_000);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    assert_eq!(account.snapshot().issued_counters, 1);
    episode.prepare(&fixture_three()).unwrap();
    let before = account.snapshot();
    episode.next_partition().unwrap();
    let after = account.snapshot();
    assert_eq!(after.issued_counters, before.issued_counters);
    assert!(after.spent_units > before.spent_units);
    assert_eq!(after.spent_units, episode.local_spent_units());
    assert_eq!(episode.first_error(), None);
}

#[test]
fn cohort_hidden_join_changes_source_identity_without_changing_public_done_key() {
    let mut input = fixture_three();
    let account_a = fixture_account(1_000_000);
    let account_b = fixture_account(1_000_000);
    let mut first = EpisodeCohortV2::new(&account_a).unwrap();
    let digest_a = first.prepare(&input).unwrap().digest();
    let key_a = first
        .next_partition()
        .unwrap()
        .unwrap()
        .done_groups()
        .next()
        .unwrap()
        .key()
        .clone();
    input.records[0].outcome = FixedQ32::from_raw(0);
    input.records[0].private_join_next_state = id("another-hidden-state");
    let mut second = EpisodeCohortV2::new(&account_b).unwrap();
    let digest_b = second.prepare(&input).unwrap().digest();
    let key_b = second
        .next_partition()
        .unwrap()
        .unwrap()
        .done_groups()
        .next()
        .unwrap()
        .key()
        .clone();
    assert_ne!(digest_a, digest_b);
    assert_eq!(key_a, key_b);
}
