use super::*;
use crate::Digest32;
use crate::FixedQ32;
use crate::PromptCandidate;
use crate::StableId;
use crate::optimize;
use pretty_assertions::assert_eq;

mod original {
    use crate::AuthorityPosture;
    use crate::CandidateDecision;
    use crate::CandidateDisposition;
    use crate::Digest32;
    use crate::Error;
    use crate::FixedQ32;
    use crate::OptimizationRequest;
    use crate::PromptPortfolioReceipt;
    use crate::StableId;
    use std::collections::BTreeSet;

    include!("../../../hia/tests/fixtures/prompt_request_admission/original_constants.rs.txt");
    include!("../../../hia/tests/fixtures/prompt_request_admission/original_optimizer.rs.txt");

    pub(super) fn validate(request: &OptimizationRequest) -> Result<(), Error> {
        validate_request(request)
    }
}

fn request(candidate_count: usize) -> OptimizationRequest {
    let registry = Digest32::from_array([2; 32]);
    OptimizationRequest {
        decision_id: StableId::new("request.admission").expect("decision"),
        objective_digest: Digest32::from_array([1; 32]),
        registry_snapshot_digest: registry,
        budget: 10,
        maximum_selected: 2,
        candidates: (0..candidate_count)
            .map(|index| PromptCandidate {
                candidate_id: StableId::new(format!("candidate.{index}")).expect("candidate"),
                factor_id: StableId::new(format!("factor.{index}")).expect("factor"),
                realization_id: StableId::new(format!("realization.{index}")).expect("realization"),
                admitted: true,
                legal: true,
                expected_gain: FixedQ32::ONE,
                cost: 1,
                registry_digest: registry,
                support_digest: Digest32::from_array([3; 32]),
            })
            .collect(),
    }
}

#[test]
fn real_vec_request_boundaries_match_original_validator() {
    for count in [0, 1, 4_095, 4_096, 4_097] {
        let mut value = request(count);
        for selected in [0, 1, 127, 128, 129, usize::MAX] {
            value.maximum_selected = selected;
            for budget in [0, 1, 999_999, 1_000_000, 1_000_001, u64::MAX] {
                value.budget = budget;
                for presence in 0..4 {
                    value.objective_digest =
                        Digest32::from_array([u8::from(presence & 1 != 0); 32]);
                    value.registry_snapshot_digest =
                        Digest32::from_array([u8::from(presence & 2 != 0); 32]);
                    assert_eq!(
                        crate::validate_request(&value),
                        original::validate(&value),
                        "count={count}, selected={selected}, budget={budget}, presence={presence}"
                    );
                }
            }
        }
    }
}

#[test]
fn every_digest_bit_is_preserved_and_admitted() {
    let mut value = request(/* candidate_count */ 0);
    for index in 0..32 {
        for bit in 0..8 {
            let mut digest = [0; 32];
            digest[index] = 1 << bit;
            value.objective_digest = Digest32::from_array(digest);
            value.registry_snapshot_digest = Digest32::from_array([1; 32]);
            assert_eq!(crate::validate_request(&value), original::validate(&value));
            value.objective_digest = Digest32::from_array([1; 32]);
            value.registry_snapshot_digest = Digest32::from_array(digest);
            assert_eq!(crate::validate_request(&value), original::validate(&value));
        }
    }
}

#[test]
fn public_optimizer_preserves_header_error_priority_before_candidate_scan() {
    let base = request(/* candidate_count */ 1);
    let mut values = Vec::new();
    let mut candidate_limit = base.clone();
    candidate_limit.candidates = vec![base.candidates[0].clone(); 4_097];
    candidate_limit.maximum_selected = 0;
    candidate_limit.budget = u64::MAX;
    candidate_limit.objective_digest = Digest32::ZERO;
    candidate_limit.registry_snapshot_digest = Digest32::ZERO;
    values.push(candidate_limit);
    for index in 0..4 {
        let mut value = base.clone();
        value.candidates[0].registry_digest = Digest32::ZERO;
        value.candidates[0].support_digest = Digest32::ZERO;
        value.candidates[0].cost = 0;
        match index {
            0 => {
                value.maximum_selected = 0;
                value.budget = u64::MAX;
                value.objective_digest = Digest32::ZERO;
                value.registry_snapshot_digest = Digest32::ZERO;
            }
            1 => {
                value.budget = u64::MAX;
                value.objective_digest = Digest32::ZERO;
                value.registry_snapshot_digest = Digest32::ZERO;
            }
            2 => {
                value.objective_digest = Digest32::ZERO;
                value.registry_snapshot_digest = Digest32::ZERO;
            }
            3 => value.registry_snapshot_digest = Digest32::ZERO,
            _ => unreachable!(),
        }
        values.push(value);
    }
    let expected = [
        Error::CandidateLimitExceeded,
        Error::SelectionLimitExceeded,
        Error::BudgetLimitExceeded,
        Error::EmptyDigest("objective"),
        Error::EmptyDigest("registry snapshot"),
    ];
    for (value, error) in values.into_iter().zip(expected) {
        let actual = optimize(value.clone());
        assert_eq!(actual, original::optimize(value));
        assert_eq!(actual, Err(error));
    }
}

#[test]
fn public_optimizer_keeps_complete_original_receipts_and_candidate_errors() {
    for count in [0, 1, 3] {
        for budget in [0, 1, 10, 1_000_000] {
            for maximum in [1, 2, 128] {
                let mut value = request(count);
                value.budget = budget;
                value.maximum_selected = maximum;
                assert_eq!(optimize(value.clone()), original::optimize(value));
            }
        }
    }
    for defect in 0..4 {
        let mut value = request(/* candidate_count */ 2);
        match defect {
            0 => value.candidates[1].candidate_id = value.candidates[0].candidate_id.clone(),
            1 => value.candidates[0].registry_digest = Digest32::ZERO,
            2 => value.candidates[0].support_digest = Digest32::ZERO,
            3 => value.candidates[0].cost = 0,
            _ => unreachable!(),
        }
        assert_eq!(optimize(value.clone()), original::optimize(value));
    }
}

fn canonical_reply(source: &[u8; SOURCE_BYTES], status: u64) -> [u8; REPLY_BYTES] {
    let mut reply = [0; REPLY_BYTES];
    put(&mut reply, /* index */ 0, /* value */ 1);
    put(&mut reply, /* index */ 1, /* value */ 1);
    put(&mut reply, /* index */ 2, status);
    reply[48..176].copy_from_slice(source);
    reply
}

#[test]
fn reply_decoder_rejects_wrong_size_tags_echo_reserved_and_unknown_status() {
    let source = encode(&request(/* candidate_count */ 0));
    let canonical = canonical_reply(&source, /* status */ 0);
    assert_eq!(decode(&source, /* written */ 192, &canonical), Ok(()));
    for written in [0, 191, 193, u32::MAX - 1, u32::MAX] {
        assert!(std::panic::catch_unwind(|| decode(&source, written, &canonical)).is_err());
    }
    for index in (0..16).chain(24..REPLY_BYTES) {
        let mut reply = canonical;
        reply[index] ^= 1;
        assert!(
            std::panic::catch_unwind(|| decode(&source, /* written */ 192, &reply)).is_err(),
            "reply byte {index}"
        );
    }
    for status in [6, 256, u64::MAX] {
        let reply = canonical_reply(&source, status);
        assert!(std::panic::catch_unwind(|| decode(&source, /* written */ 192, &reply)).is_err());
    }
}

#[cfg(feature = "hia-native")]
thread_local! {
    static REPLY_FAULT: std::cell::Cell<Option<usize>> = const { std::cell::Cell::new(None) };
}

#[cfg(feature = "hia-native")]
pub(super) fn corrupt_reply(written: u32, reply: &mut [u8; REPLY_BYTES]) -> u32 {
    REPLY_FAULT.with(|slot| match slot.take() {
        Some(REPLY_BYTES) => u32::MAX,
        Some(16) => {
            put(reply, /* index */ 2, /* value */ u64::MAX);
            written
        }
        Some(offset) => {
            reply[offset] ^= 1;
            written
        }
        None => written,
    })
}

#[cfg(feature = "hia-native")]
#[test]
fn malformed_native_replies_panic_before_public_optimizer_returns() {
    for fault in [0, 8, 16, 24, 40, 48, 175, 176, 191, REPLY_BYTES] {
        let value = request(/* candidate_count */ 1);
        REPLY_FAULT.with(|slot| slot.set(Some(fault)));
        let result = std::panic::catch_unwind(|| optimize(value));
        assert!(result.is_err(), "fault {fault} became a domain result");
        REPLY_FAULT.with(|slot| assert_eq!(slot.get(), None));
    }
}
