//! Additional checks through the real CURRENT-fenced rank owner.
//! Existing storage, socket, revocation and complete product-path tests remain.
use super::*;
use pretty_assertions::assert_eq;

fn repeated_items(values: &[CognitiveContextItem], count: usize) -> Vec<CognitiveContextItem> {
    (0..count)
        .map(|i| values[i % values.len()].clone())
        .collect()
}

#[test]
fn real_rank_owner_preserves1024_candidates_negative_scores_and_stable_ties() {
    let originals = (0..128)
        .map(|i| item(&format!("grid-item-{i:03}")))
        .collect::<Vec<_>>();
    let scores = (0..128).map(|i| i64::from(i % 5) - 2).collect::<Vec<_>>();
    let fixture = fixture(&originals, &scores);
    let payload = fixture.directory.path().join("payload");
    let snapshot = fixture.directory.path().join("snapshot");
    let before = (
        std::fs::read(&payload).unwrap(),
        std::fs::read(&snapshot).unwrap(),
    );
    let mut items = repeated_items(&originals, 1024);
    let mut positions = (0..items.len()).collect::<Vec<_>>();
    positions.sort_by(|a, b| {
        scores[*b % 128]
            .cmp(&scores[*a % 128])
            .then_with(|| a.cmp(b))
    });
    let expected = positions
        .iter()
        .map(|i| items[*i].clone())
        .collect::<Vec<_>>();
    let observation = fixture
        .ranker
        .rank(&owner(), 1, "lemon", &mut items)
        .unwrap();
    assert!(observation.applied);
    assert_eq!(observation.propensity, ProbabilityQ32::ONE);
    assert_eq!(items, expected);
    assert_eq!(
        fixture.ranker.metrics(),
        CognitiveRankerMetricsV1 {
            rankings_applied: 1,
            ..CognitiveRankerMetricsV1::default()
        }
    );
    assert_eq!(
        (
            std::fs::read(payload).unwrap(),
            std::fs::read(snapshot).unwrap()
        ),
        before
    );
}

#[test]
fn second_window_unsupported_cell_abstains_without_partial_order_and_retains_current() {
    let originals = (0..128)
        .map(|i| item(&format!("grid-item-{i:03}")))
        .collect::<Vec<_>>();
    let scores = (0..128).map(i64::from).collect::<Vec<_>>();
    let fixture = fixture(&originals, &scores);
    let mut missing = repeated_items(&originals, 1024);
    missing[700].revision += 1;
    let before = missing.clone();
    let observation = fixture
        .ranker
        .rank(&owner(), 1, "lemon", &mut missing)
        .unwrap();
    assert!(!observation.applied);
    assert_eq!(observation.propensity, ProbabilityQ32::ONE);
    assert_eq!(missing, before);
    assert_eq!(
        fixture.ranker.metrics(),
        CognitiveRankerMetricsV1 {
            unsupported_abstentions: 1,
            ..CognitiveRankerMetricsV1::default()
        }
    );
    let mut supported = repeated_items(&originals, 1024);
    assert!(
        fixture
            .ranker
            .rank(&owner(), 1, "lemon", &mut supported)
            .unwrap()
            .applied
    );
    assert_eq!(
        fixture.ranker.metrics(),
        CognitiveRankerMetricsV1 {
            rankings_applied: 1,
            unsupported_abstentions: 1,
            ..CognitiveRankerMetricsV1::default()
        }
    );
}

#[test]
fn real_owner_rejects1025_before_consuming_current_and_accepts_next_valid_rank() {
    let originals = vec![item("one"), item("two")];
    let fixture = fixture(&originals, &[0, 10]);
    let mut too_many = repeated_items(&originals, 1025);
    let before = too_many.clone();
    assert_eq!(
        fixture.ranker.rank(&owner(), 1, "lemon", &mut too_many),
        Err("ranking candidates exceed cognitive read bound".to_owned())
    );
    assert_eq!(too_many, before);
    assert_eq!(
        fixture.ranker.metrics(),
        CognitiveRankerMetricsV1 {
            input_rejections: 1,
            ..CognitiveRankerMetricsV1::default()
        }
    );
    let mut supported = originals.clone();
    assert!(
        fixture
            .ranker
            .rank(&owner(), 1, "lemon", &mut supported)
            .unwrap()
            .applied
    );
    assert_eq!(supported, vec![originals[1].clone(), originals[0].clone()]);
    assert_eq!(
        fixture.ranker.metrics(),
        CognitiveRankerMetricsV1 {
            rankings_applied: 1,
            input_rejections: 1,
            ..CognitiveRankerMetricsV1::default()
        }
    );
}
