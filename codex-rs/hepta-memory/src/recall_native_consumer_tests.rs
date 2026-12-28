use std::collections::BTreeSet;

use codex_hepta_contracts::MemoryId;
use codex_hepta_contracts::MemoryLifecycle;
use codex_hepta_contracts::MemorySourceKind;
use codex_hepta_contracts::RecallRequest;
use codex_hepta_contracts::RevisionStamp;
use pretty_assertions::assert_eq;
use sha2::Digest;
use sha2::Sha256;

use super::RecallCandidate;
use super::RecallObservationReason;
use super::native_test_support as support;
use super::shadow_recall;

#[allow(dead_code)]
mod original {
    include!("../../../hia/tests/fixtures/memory_recall_decision/recall_original.rs.txt");
}

const NOW: i64 = 100;

fn compare(
    label: &str,
    request: &RecallRequest,
    query: &str,
    items: &[support::Item],
    now: i64,
) -> RecallObservationReason {
    let current_inputs = items
        .iter()
        .map(|item| RecallCandidate::new(&item.revision, &item.summary, item.time, item.tokens))
        .collect::<Vec<_>>();
    let original_inputs = items
        .iter()
        .map(|item| {
            original::RecallCandidate::new(&item.revision, &item.summary, item.time, item.tokens)
        })
        .collect::<Vec<_>>();
    let expected = original::shadow_recall(request, query, &original_inputs, now);
    let actual = shadow_recall(request, query, &current_inputs, now);
    assert_eq!(
        serde_json::to_value(&actual).expect("current observation"),
        serde_json::to_value(expected).expect("original observation"),
        "{label}",
    );
    actual.reason
}

#[test]
fn full_original_recall_prefix_and_contracts_are_exact_source() {
    let full = include_str!("../../../hia/tests/fixtures/memory_recall_decision/recall.rs.txt");
    let prefix =
        include_str!("../../../hia/tests/fixtures/memory_recall_decision/recall_original.rs.txt");
    let contracts = include_bytes!(
        "../../../hia/tests/fixtures/memory_recall_decision/memory_contracts.rs.txt"
    );
    assert_eq!(
        full.split_once("#[cfg(test)]\nmod tests {")
            .expect("original tests")
            .0,
        prefix
    );
    assert_eq!(
        format!("{:x}", Sha256::digest(full.as_bytes())),
        "325d2c32764b20f85b4c939df07028f4ae4479c0f399511b0447751ff5eef2ed",
    );
    assert_eq!(
        format!("{:x}", Sha256::digest(contracts)),
        "45162ae4d2dae44981cc2f4d36ab5477d02914247d048aa8d29030fda4067ec3",
    );
}

#[test]
fn full_original_observation_keeps_preflight_filter_priority_and_all_reasons() {
    let limits = support::limits(
        /*items*/ 16, /*per_source*/ 16, /*tokens*/ 999,
    );
    let request = support::request("rust", limits.clone());
    let base = support::items(/*count*/ 1);
    let mut cases = vec![
        (
            "ranked".to_string(),
            request.clone(),
            "rust".to_string(),
            base.clone(),
        ),
        (
            "empty".to_string(),
            request.clone(),
            "  \u{2003} ".to_string(),
            base.clone(),
        ),
        (
            "query-budget".to_string(),
            request.clone(),
            "x".repeat(16_385),
            base.clone(),
        ),
        (
            "utf8-query-budget".to_string(),
            request.clone(),
            "é".repeat(8193),
            base.clone(),
        ),
        (
            "binding".to_string(),
            request.clone(),
            "else".to_string(),
            base.clone(),
        ),
        (
            "candidate-budget".to_string(),
            request.clone(),
            "rust".to_string(),
            support::items(/*count*/ 513),
        ),
        (
            "duplicate".to_string(),
            request.clone(),
            "rust".to_string(),
            vec![base[0].clone(), base[0].clone()],
        ),
        (
            "no-candidates".to_string(),
            request.clone(),
            "rust".to_string(),
            Vec::new(),
        ),
    ];
    let mut invalid = request.clone();
    invalid.schema_version += 1;
    cases.push((
        "invalid-request-before-query".to_string(),
        invalid,
        "".to_string(),
        base.clone(),
    ));
    for query in ["token=abcdefgh", "-----BEGIN PRIVATE KEY-----", "!!! ---"] {
        cases.push((
            query.to_string(),
            support::request(query, limits.clone()),
            query.to_string(),
            base.clone(),
        ));
    }
    cases.push((
        "no-lexical-match".to_string(),
        request.clone(),
        "rust".to_string(),
        vec![support::item(
            "unrelated cobalt",
            MemorySourceKind::ReviewedHeptaMemory,
        )],
    ));
    for variant in 0..13 {
        let mut values = base.clone();
        match variant {
            0 => {
                values[0].revision.schema_version += 1;
                values[0].revision.lifecycle = MemoryLifecycle::Tombstoned {
                    reason_code: "bad-schema-first".to_string(),
                };
                values[0].tokens = 0;
            }
            1 => {
                values[0].revision.lifecycle = MemoryLifecycle::Tombstoned {
                    reason_code: "inactive-first".to_string(),
                };
                values[0].revision.valid_until_unix_seconds = Some(NOW);
                values[0].tokens = 0;
            }
            2 => {
                values[0].revision.valid_until_unix_seconds = Some(NOW);
                values[0].revision.scope = support::scope("other-thread");
                values[0].tokens = 0;
            }
            3 => {
                values[0].revision.scope = support::scope("other-thread");
                values[0].tokens = 0;
            }
            4 => {
                values[0] = support::item(&"x".repeat(65_537), MemorySourceKind::LocalKgEpisode);
                values[0].tokens = 0;
            }
            5 => {
                values[0].tokens = 0;
                values[0].summary = "incorrect digest".to_string();
            }
            6 => {
                values[0].tokens = 1_000;
                values[0].summary = "incorrect digest".to_string();
            }
            7 => {
                values[0].summary = "wrong bytes with the old revision".to_string();
            }
            8 => {
                values[0].revision.memory_id =
                    MemoryId::for_content(&values[0].revision.scope, b"another identity");
            }
            9 => {
                values[0] =
                    support::item("rust token=abcdefgh", MemorySourceKind::ReviewedHeptaMemory);
            }
            10 => {
                values[0].revision.valid_until_unix_seconds = Some(NOW + 1);
            }
            11 => {
                values[0].revision.revision =
                    RevisionStamp::new(/*revision*/ 2, values[0].summary.as_bytes());
            }
            12 => {
                values[0].time = i64::MIN;
            }
            _ => unreachable!(),
        }
        cases.push((
            format!("ordered-filter-{variant}"),
            request.clone(),
            "rust".to_string(),
            values,
        ));
    }
    let mut reasons = BTreeSet::new();
    for (label, request, query, items) in &cases {
        let before = items.clone();
        let reason = compare(label, request, query, items, NOW);
        reasons.insert(serde_json::to_string(&reason).expect("reason"));
        assert_eq!(items, &before);
    }
    let expected: BTreeSet<String> = [
        RecallObservationReason::Ranked,
        RecallObservationReason::EmptyQuery,
        RecallObservationReason::SecretLikeQuery,
        RecallObservationReason::InvalidRequest,
        RecallObservationReason::QueryBudgetExceeded,
        RecallObservationReason::QueryBindingMismatch,
        RecallObservationReason::CandidateBudgetExceeded,
        RecallObservationReason::CandidateIdentityConflict,
        RecallObservationReason::NoEligibleCandidates,
        RecallObservationReason::NoLexicalMatch,
    ]
    .into_iter()
    .map(|reason| serde_json::to_string(&reason).expect("reason"))
    .collect();
    assert_eq!(reasons, expected);
    println!(
        "MEMORY_RECALL_PREFLIGHT original_current_cases={} original_reasons={}",
        cases.len(),
        reasons.len()
    );
}

#[test]
fn complete_original_counts_ranking_and_digest_match_at_every_budget_boundary() {
    let mut count = 0_usize;
    for n in [0, 1, 2, 3, 16, 17, 32, 128, 512] {
        let mut values = support::items(n);
        for (index, item) in values.iter_mut().enumerate() {
            item.time = [i64::MIN, -1, 0, 1, i64::MAX][index % 5];
            item.tokens = [1, 2, 998, 999][index % 4];
        }
        for (items, per_source, tokens) in [
            (1, 1, 1),
            (2, 1, 2),
            (3, 1, 999),
            (16, 1, 999),
            (16, 16, 999),
        ] {
            let limits = support::limits(items, per_source, tokens);
            for query in ["rust", "rust durability", "CAFÉ 東京 rust", "nonmatching"] {
                let request = support::request(query, limits.clone());
                compare("budget-source-time", &request, query, &values, NOW);
                count += 1;
                let mut reversed = values.clone();
                reversed.reverse();
                compare("same-input-reversed", &request, query, &reversed, NOW);
                count += 1;
            }
        }
    }
    for query in [
        "CAFÉ 東京 rust İSTANBUL",
        "e\u{301} é CAFÉ",
        "ß STRASSE rust",
        "a a b b c",
    ] {
        let mut values = vec![
            support::item(
                "café 東京 rust istanbul alpha",
                MemorySourceKind::CodexStage1Summary,
            ),
            support::item(
                "é e\u{301} café beta",
                MemorySourceKind::ReviewedHeptaMemory,
            ),
            support::item("ß strasse rust gamma", MemorySourceKind::LocalKgEpisode),
            support::item("a b c delta", MemorySourceKind::CodexStage1Summary),
        ];
        for (index, item) in values.iter_mut().enumerate() {
            item.time = [i64::MIN, i64::MAX, -1, 0][index];
            item.tokens = [999, 1, 2, 3][index];
        }
        let request = support::request(
            query,
            support::limits(/*items*/ 3, /*per_source*/ 1, /*tokens*/ 999),
        );
        compare(
            "unicode-normalization-and-skip-large",
            &request,
            query,
            &values,
            NOW,
        );
        count += 1;
    }
    assert_eq!(count, 364);
    println!(
        "MEMORY_RECALL_BUDGET original_current_cases={count} complete_observation_digest=true"
    );
}

#[test]
fn seeded_full_consumers_keep_filtering_order_and_native_identity_ties() {
    fn next(seed: &mut u64) -> u64 {
        *seed = seed
            .wrapping_mul(6_364_136_223_846_793_005)
            .wrapping_add(1_442_695_040_888_963_407);
        *seed
    }
    let mut seed = 0x008e_6586_04e8_u64;
    let mut count = 0_usize;
    for case in 0..192 {
        let n = [1, 2, 3, 8, 16, 32, 128, 512][case % 8];
        let mut values = support::items(n);
        for value in &mut values {
            value.time = next(&mut seed) as i64;
            value.tokens = 1 + (next(&mut seed) % 999) as u32;
            if next(&mut seed).is_multiple_of(9) {
                value.revision.valid_until_unix_seconds = Some(NOW);
            }
        }
        let items = 1 + (next(&mut seed) % 16) as u32;
        let per_source = 1 + (next(&mut seed) % u64::from(items)) as u32;
        let tokens = 1 + (next(&mut seed) % 999) as u32;
        let query = ["rust", "rust durability", "東京 rust", "nonmatching"][case % 4];
        let request = support::request(query, support::limits(items, per_source, tokens));
        compare("seeded-full-original", &request, query, &values, NOW);
        values.reverse();
        compare(
            "seeded-full-original-reversed",
            &request,
            query,
            &values,
            NOW,
        );
        count += 2;
    }
    assert_eq!(count, 384);
    println!("MEMORY_RECALL_SEEDED original_current_cases={count} source_bound=true");
}

#[cfg(feature = "hia-native")]
#[test]
fn a_real_native_reply_rejection_is_explicit_and_does_not_fall_back() {
    let items = support::items(/*count*/ 3);
    let request = support::request(
        "rust",
        support::limits(/*items*/ 3, /*per_source*/ 3, /*tokens*/ 999),
    );
    let inputs = items
        .iter()
        .map(|item| RecallCandidate::new(&item.revision, &item.summary, item.time, item.tokens))
        .collect::<Vec<_>>();
    let before = shadow_recall(&request, "rust", &inputs, NOW);
    assert_eq!(before.reason, RecallObservationReason::Ranked);
    let (rejected, calls) = super::native::tests::with_rejected_native_reply(|| {
        shadow_recall(&request, "rust", &inputs, NOW)
    });
    assert_eq!(calls, 1);
    assert_eq!(rejected.reason, RecallObservationReason::NativeBoundary);
    assert!(rejected.ranked.is_empty());
    assert_eq!(rejected.counts.selected, 0);
    assert_eq!(rejected.counts.scanned, 3);
    assert_eq!(rejected.counts.eligible, 3);
    assert_eq!(shadow_recall(&request, "rust", &inputs, NOW), before);
    let (preflight, calls) = super::native::tests::with_rejected_native_reply(|| {
        shadow_recall(&request, "rust", &[], NOW)
    });
    assert_eq!(calls, 0);
    assert_eq!(
        preflight.reason,
        RecallObservationReason::NoEligibleCandidates
    );
    println!(
        "MEMORY_RECALL_NATIVE_REJECTION actual_native_calls=1 preflight_native_calls=0 fallback=false"
    );
}
