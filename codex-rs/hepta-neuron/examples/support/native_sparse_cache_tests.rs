use super::*;
use pretty_assertions::assert_eq;

fn episode(name: &str, query: i8, shift: i32) -> Episode {
    let mut row = Episode {
        episode_id: Digest32::of_bytes(name.as_bytes()).to_string(),
        query,
        ticks: vec![[[0; 2]; 7]; 40],
    };
    for (source, tick, value) in [
        (0, 0, Q as i32 / 3),
        (1, 7, -(Q as i32) / 2),
        (1, 38, Q as i32 / 4),
        (3, 39, Q as i32),
        (4, 4, -(Q as i32)),
        (4, 18, Q as i32 / 2),
        (4, 36, -(Q as i32) / 3),
        (5, 8, 0),
        (6, 31, -(Q as i32) / 5),
    ] {
        row.ticks[tick][source] = [value + shift, Q as i32];
    }
    row
}

#[test]
fn authenticated_cover_matches_all_pairs_with_repeated_and_deadline_events() -> Result<()> {
    for (index, shift) in [0, 173, -239].into_iter().enumerate() {
        let row = episode(&format!("cover-edge-{index}"), /*query*/ -1, shift);
        for policy in 0..4 {
            for fault in 0..3 {
                let (cached, actual) = CachedObservation::capture(&row, policy, fault)?;
                assert!(actual.sent > 0);
                for first in 0..7 {
                    for second in first + 1..7 {
                        let pair = [first, second];
                        let expected = transport::observe(&row, pair, policy, fault)?;
                        let reused = cached.pair(pair, policy)?;
                        assert_eq!(
                            (reused.values, Counts::from_wire(&reused.cost)),
                            (expected.values, Counts::from_wire(&expected.cost))
                        );
                        assert!(reused.packets.is_empty());
                    }
                }
            }
        }
    }
    Ok(())
}

fn request() -> FitRequest {
    let group = |stage: &str, law: u8| Labeled {
        source: Source {
            schema: SOURCE_SCHEMA.into(),
            task: "cache-parity".into(),
            law,
            episodes: [-1, 1]
                .into_iter()
                .enumerate()
                .map(|(i, query)| {
                    episode(&format!("cache-{stage}-{law}-{i}"), query, i as i32 * 317)
                })
                .collect(),
        },
        targets_q24: vec![-Q / 3, Q / 4],
    };
    FitRequest {
        schema: "hepta.native-sparse.fit.v1".into(),
        task: "cache-parity".into(),
        training: [group("training", 0), group("training", 1)],
        validation: [group("validation", 0), group("validation", 1)],
    }
}

fn remove_timing(value: &mut serde_json::Value) {
    match value {
        serde_json::Value::Object(map) => {
            for key in [
                "elapsed_nanos",
                "complete_fit_elapsed_nanos",
                "fit_elapsed_nanos",
                "solver_elapsed_nanos",
            ] {
                map.remove(key);
            }
            for value in map.values_mut() {
                remove_timing(value);
            }
        }
        serde_json::Value::Array(values) => {
            for value in values {
                remove_timing(value);
            }
        }
        _ => {}
    }
}

#[test]
fn actual_native_cached_search_preserves_every_candidate_and_separates_costs() -> Result<()> {
    let pin = Digest32::of_bytes(b"cache-parity-fixed-input");
    let original = learning::fit(request(), pin)?;
    let cached = fit(request(), pin)?;
    let mut expected = serde_json::to_value(&original)?;
    let mut actual = serde_json::to_value(&cached.model)?;
    actual["training_wire"] = serde_json::to_value(&cached.receipt.logical_training_wire)?;
    actual["validation_wire"] = serde_json::to_value(&cached.receipt.logical_validation_wire)?;
    remove_timing(&mut expected);
    remove_timing(&mut actual);
    assert_eq!(actual, expected);
    assert!(cached.model.training_wire.bytes < original.training_wire.bytes);
    assert!(cached.model.validation_wire.bytes < original.validation_wire.bytes);
    assert_eq!(
        cached.receipt.actual_transport_calls * 21,
        cached.receipt.logical_observation_calls * 4
    );
    assert_eq!(
        cached.receipt.duplicate_source_checks,
        cached.receipt.cache_entries
    );
    assert_eq!(cached.receipt.packet_domain_retyping, false);
    Ok(())
}
