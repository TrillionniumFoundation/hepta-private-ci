use super::*;

fn invoke(rows: &[(i64, u64)], score: i64, ood: u64) -> Result<Vec<u64>, RecallErrorV1> {
    masks_with(
        rows,
        score,
        ood,
        codex_utils_hia_native::memory_candidate_admission,
    )
}

#[test]
fn native_inclusion_preserves_order_and_both_populations() -> Result<(), RecallErrorV1> {
    // Equal scores remain in their original positions. OOD rejection cannot
    // be collapsed into score rejection, which has a different abstention.
    let rows = [(10, 8), (9, 0), (10, 7), (11, 7), (10, 8)];
    assert_eq!(invoke(&rows, 10, 7)?, vec![1, 0, 3, 3, 1]);
    assert_eq!(invoke(&[], 0, 0)?, Vec::<u64>::new());
    assert_eq!(invoke(&rows, 12, u64::MAX)?, vec![0; rows.len()]);
    assert_eq!(invoke(&[(0, 1), (0, 2)], 0, 0)?, vec![1, 1]);
    Ok(())
}

#[test]
fn native_inclusion_matches_signed_and_unsigned_extremes() -> Result<(), RecallErrorV1> {
    let scores = [i64::MIN, i64::MIN + 1, -1, 0, 1, i64::MAX - 1, i64::MAX];
    let risks = [0, 1, (1_u64 << 32) - 1, 1_u64 << 32, 1_u64 << 63, u64::MAX];
    let rows = scores
        .iter()
        .flat_map(|score| risks.iter().map(move |risk| (*score, *risk)))
        .collect::<Vec<_>>();
    for minimum in scores {
        for maximum in risks {
            let expected = rows
                .iter()
                .map(|(score, risk)| {
                    if *score < minimum {
                        0
                    } else if *risk > maximum {
                        1
                    } else {
                        3
                    }
                })
                .collect::<Vec<_>>();
            assert_eq!(invoke(&rows, minimum, maximum)?, expected);
        }
    }
    Ok(())
}

#[test]
fn native_inclusion_retains_exact_512_candidate_budget() -> Result<(), RecallErrorV1> {
    let rows = vec![(0, 0); MAX_GENERATION_BOUND_CANDIDATES];
    assert_eq!(invoke(&rows, 0, 0)?, vec![3; rows.len()]);
    let oversized = vec![(0, 0); MAX_GENERATION_BOUND_CANDIDATES + 1];
    let called = std::cell::Cell::new(false);
    let result = masks_with(&oversized, 0, 0, |_, _, _| {
        called.set(true);
        Err(NativeAbiError::InvalidRequest)
    });
    assert_eq!(result, Err(RecallErrorV1::CandidateLimitExceeded));
    assert!(!called.get());
    Ok(())
}

#[test]
fn native_transport_errors_never_evaluate_a_fallback() {
    let calls = std::cell::Cell::new(0);
    for error in [
        NativeAbiError::InvalidRequest,
        NativeAbiError::InsufficientBuffer,
        NativeAbiError::InvalidResult(u64::MAX),
    ] {
        let result = masks_with(&[(0, 0)], 0, 0, |_, _, _| {
            calls.set(calls.get() + 1);
            Err(error)
        });
        assert_eq!(result, Err(RecallErrorV1::NativeBoundary));
    }
    assert_eq!(calls.get(), 3);
}

#[test]
fn native_malformed_reply_is_not_a_selection() {
    let original = [1_u64, 2, 2, 1, 1, 3];
    let changes = [
        (0, 2),
        (1, 3),
        (2, 3),
        (2, 1),
        (3, 3),
        (3, 0),
        (4, 2),
        (5, 4),
    ];
    for (index, value) in changes {
        let mut words = original;
        words[index] = value;
        let result = masks_with(&[(0, 0), (0, 0)], 0, 0, |_, output, workspace| {
            assert!(workspace.is_empty());
            for (value, row) in words.iter().zip(output.chunks_exact_mut(8)) {
                row.copy_from_slice(&value.to_le_bytes());
            }
            Ok(output.len() as u32)
        });
        assert_eq!(result, Err(RecallErrorV1::NativeBoundary), "field {index}");
    }
    let result = masks_with(&[(0, 0), (0, 0)], 0, 0, |_, _, _| Ok(40));
    assert_eq!(result, Err(RecallErrorV1::NativeBoundary));
}
