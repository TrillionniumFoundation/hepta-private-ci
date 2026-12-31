use super::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_utils_hia_native::NativeBuffer;
use pretty_assertions::assert_eq;

use crate::AuthenticatedOutcomeTerminality;
use crate::CreditAllocationRecordV2;
use crate::LedgerEvent;
use crate::validation_native_test_support as fixture;

#[path = "validation_native_reference.rs"]
mod reference;

#[test]
fn native_typed_outcome_matches_original_presence_and_full_u64_time_order() {
    let times = [0, 1, 1_u64 << 63, u64::MAX - 1, u64::MAX];
    let mut count = 0;
    let base = fixture::authenticated_outcome(
        "outcome-record",
        "outcome",
        /*predecessor*/ None,
        /*value*/ 1,
    );
    for terminality in [
        AuthenticatedOutcomeTerminality::Pending,
        AuthenticatedOutcomeTerminality::Censored,
        AuthenticatedOutcomeTerminality::Terminal,
    ] {
        for epoch in [0, 1, u64::MAX] {
            for flags in 0..32 {
                for observed in times {
                    for finalized in times {
                        for latest in times {
                            let mut value = base.clone();
                            value.terminality = terminality;
                            value.observer_authority_epoch = epoch;
                            value.observed_at = (flags & 1 != 0).then_some(observed);
                            value.value = (flags & 2 != 0).then_some(FixedQ32::ONE);
                            value.finalized_at = (flags & 4 != 0).then_some(finalized);
                            value.censoring_reason =
                                (flags & 8 != 0).then(|| fixture::id("censored"));
                            value.correction_predecessor =
                                (flags & 16 != 0).then(|| fixture::id("predecessor"));
                            value.latest_observable_at = latest;
                            assert_eq!(outcome_state(&value), reference::outcome_state(&value));
                            count += 1;
                        }
                    }
                }
            }
        }
    }
    assert_eq!(count, 36_000);
}

#[test]
fn native_typed_retrieval_preserves_original_limit_and_error_order() {
    let LedgerEvent::RetrievalAssignment(base) = fixture::retrieval_assignment() else {
        panic!("retrieval fixture");
    };
    let sets = [vec![], vec![0], vec![1], vec![0, 1], vec![2], vec![0; 17]];
    let propensities = [
        fixture::must(ProbabilityQ32::from_raw(/*raw*/ 0)),
        ProbabilityQ32::ONE,
    ];
    let mut count = 0;
    for candidates in [0, 1, 2, 512, 513] {
        for legal in &sets[..5] {
            for selected in &sets {
                for delivered in &sets {
                    for assignment_propensity in propensities {
                        for delivery_propensity in propensities {
                            for exposed in [false, true] {
                                for published in [false, true] {
                                    let mut value = base.clone();
                                    value.enumerated_candidate_digests =
                                        vec![Digest32::of_bytes(b"candidate"); candidates];
                                    value.legal_candidate_indices = legal.clone();
                                    value.selected_candidate_indices = selected.clone();
                                    value.delivered_candidate_indices = delivered.clone();
                                    value.assignment_propensity = assignment_propensity;
                                    value.delivery_propensity = delivery_propensity;
                                    value.context_exposed = exposed;
                                    value.published_context_digest =
                                        published.then(|| Digest32::of_bytes(b"published-context"));
                                    assert_eq!(
                                        retrieval_assignment(&value),
                                        reference::retrieval_assignment(&value),
                                    );
                                    count += 1;
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    assert_eq!(count, 14_400);
}

#[test]
fn native_typed_credit_uses_full_i128_conservation_without_wrapped_matches() {
    let mut batches = vec![
        vec![],
        vec![i64::MIN],
        vec![i64::MAX],
        vec![i64::MIN, i64::MAX],
        vec![i64::MAX, i64::MAX],
        vec![i64::MIN, i64::MIN],
        vec![i64::MAX; 256],
        vec![i64::MIN; 256],
    ];
    batches.push(
        (0..256)
            .map(|i| if i % 2 == 0 { i64::MIN } else { i64::MAX })
            .collect(),
    );
    for credits in batches {
        for residual in [i64::MIN, -1, 0, 1, 2, i64::MAX] {
            for terminal in [i64::MIN, -1, 0, 1, i64::MAX] {
                let mut value = fixture::atomic_credit_batch("outcome", /*terminal*/ 120);
                value.allocations = credits
                    .iter()
                    .enumerate()
                    .map(|(index, &raw)| CreditAllocationRecordV2 {
                        target_artifact_id: fixture::id(&format!("artifact-{index}")),
                        credit: FixedQ32::from_raw(raw),
                    })
                    .collect();
                value.conservation_residual = FixedQ32::from_raw(residual);
                value.terminal_outcome = FixedQ32::from_raw(terminal);
                assert_eq!(
                    credit_conservation(&value),
                    reference::credit_conservation(&value),
                );
            }
        }
    }
}

#[test]
fn native_reply_rejects_transport_failures_and_invalid_shape() {
    for domain in [Domain::Outcome, Domain::Retrieval, Domain::Credit] {
        for error in [
            NativeAbiError::InvalidRequest,
            NativeAbiError::InsufficientBuffer,
            NativeAbiError::InvalidResult(u64::MAX),
            NativeAbiError::BufferTooLarge {
                buffer: NativeBuffer::Source,
                actual: 1_048_577,
            },
        ] {
            assert_eq!(
                execute_with(domain, &[], |_, _, _| Err(error)),
                Err(LedgerError::NativeBoundary),
            );
        }
        for written in [0, 8, 15, 17, u32::MAX] {
            assert_eq!(
                execute_with(domain, &[], |_, output, _| {
                    output[..8].copy_from_slice(&1_u64.to_le_bytes());
                    output[8..].copy_from_slice(&0_u64.to_le_bytes());
                    Ok(written)
                }),
                Err(LedgerError::NativeBoundary),
            );
        }
        for version in [0_u64, 2, u64::MAX] {
            assert_eq!(
                execute_with(domain, &[], |_, output, _| {
                    output[..8].copy_from_slice(&version.to_le_bytes());
                    output[8..].copy_from_slice(&0_u64.to_le_bytes());
                    Ok(16)
                }),
                Err(LedgerError::NativeBoundary),
            );
        }
        assert_eq!(
            execute_with(domain, &[], |_, _, _| Ok(16)),
            Err(LedgerError::NativeBoundary),
        );
    }
}

#[test]
fn native_reply_rejects_status_from_another_domain() {
    for domain in [Domain::Outcome, Domain::Retrieval, Domain::Credit] {
        for status in 0_u64..=11 {
            let expected = match (domain, status) {
                (_, 0) => Ok(()),
                (Domain::Outcome, 1) => Err(LedgerError::InvalidAuthorityEpoch),
                (Domain::Outcome, 2) => Err(LedgerError::OutcomeStateMismatch),
                (Domain::Retrieval, 3) => Err(LedgerError::RetrievalCandidateLimitExceeded),
                (Domain::Retrieval, 4) => Err(LedgerError::ZeroSelectedPropensity),
                (Domain::Retrieval, 5) => Err(LedgerError::ZeroDeliveryPropensity),
                (Domain::Retrieval, 6) => Err(LedgerError::RetrievalIndexOutOfRange),
                (Domain::Retrieval, 7) => Err(LedgerError::RetrievalSelectionOutsideLegal),
                (Domain::Retrieval, 8) => Err(LedgerError::RetrievalDeliveryOutsideSelection),
                (Domain::Retrieval, 9) => Err(LedgerError::RetrievalExposureStateMismatch),
                (Domain::Credit, 10) => Err(LedgerError::CreditConservation),
                _ => Err(LedgerError::NativeBoundary),
            };
            assert_eq!(
                execute_with(domain, &[], |_, output, _| {
                    output[..8].copy_from_slice(&1_u64.to_le_bytes());
                    output[8..].copy_from_slice(&status.to_le_bytes());
                    Ok(16)
                }),
                expected
            );
        }
    }
}

#[test]
fn native_transport_fault_scope_restores_on_unwind_and_does_not_cross_threads() {
    let panic = std::panic::catch_unwind(|| {
        fixture::with_unavailable(|| {
            assert_eq!(fixture::check_transport(), Err(LedgerError::NativeBoundary));
            let other = std::thread::spawn(fixture::check_transport);
            assert_eq!(fixture::must(other.join()), Ok(()));
            panic!("restore the caller-local transport fault");
        })
    });
    assert!(panic.is_err());
    assert_eq!(fixture::check_transport(), Ok(()));
    assert_eq!(LedgerError::NativeBoundary.code(), "LRN-E013");
}
