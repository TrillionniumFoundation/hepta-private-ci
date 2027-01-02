use super::*;

use codex_hepta_memory_retrieval::RetrievalAssignmentCompletenessV1;
use codex_hepta_memory_retrieval::RetrievalAssignmentObservationV1;
use codex_hepta_memory_retrieval::RetrievalCandidateIdentityV1;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;

use crate::AppendDisposition;
use crate::CandidateSetCompleteness;
use crate::LearningLedger;
use crate::RetrievalAssignmentFact;
use crate::ledger::encode_event;

#[track_caller]
fn must<T, E: std::fmt::Debug>(result: Result<T, E>, context: &str) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("{context}: {error:?}"),
    }
}

fn id(value: &str) -> StableId {
    must(StableId::new(value), "valid id")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn candidate(number: u64) -> RetrievalCandidateIdentityV1 {
    RetrievalCandidateIdentityV1 {
        record_id: id(&format!("memory:{number:04}")),
        record_revision: must(Revision::new(/*value*/ 1), "revision"),
        record_digest: digest(&format!("record:{number:04}")),
    }
}

fn observation(count: usize, complete: bool) -> RetrievalAssignmentObservationV1 {
    let mut enumerated_candidates = (0..count)
        .map(|index| candidate(must(u64::try_from(index), "index")))
        .collect::<Vec<_>>();
    enumerated_candidates.sort();
    let legal_candidates = enumerated_candidates.clone();
    let selected_candidates = legal_candidates.iter().take(16).cloned().collect();
    let mut value = RetrievalAssignmentObservationV1 {
        cue_digest: digest("cue"),
        policy_digest: digest("policy"),
        source_completeness_digest: digest("source-completeness"),
        candidate_union_digest: digest("union"),
        recall_packet_digest: digest("packet"),
        enumerated_candidates,
        legal_candidates,
        selected_candidates,
        omitted_by_policy_limits: 0,
        completeness: if complete {
            RetrievalAssignmentCompletenessV1::Complete
        } else {
            RetrievalAssignmentCompletenessV1::GeneratorRelativeIncomplete
        },
        assignment_propensity: ProbabilityQ32::ONE,
        observation_digest: Digest32::ZERO,
        authority: codex_hepta_types::AuthorityPosture::DENY_ALL,
    };
    value.observation_digest = value.compute_observation_digest();
    must(value.validate(), "observation");
    value
}

#[test]
fn bridge_preserves_complete_and_incomplete_assignment_facts() {
    for (complete, expected) in [
        (true, CandidateSetCompleteness::Complete),
        (false, CandidateSetCompleteness::Incomplete),
    ] {
        let event = match retrieval_assignment_event(
            id(if complete {
                "record:complete"
            } else {
                "record:incomplete"
            }),
            id("episode:retrieval"),
            &observation(/*count*/ 3, complete),
        ) {
            Ok(value) => value,
            Err(error) => panic!("bridge: {error:?}"),
        };
        let LedgerEvent::RetrievalAssignment(fact) = &event else {
            panic!("retrieval assignment event");
        };
        assert_eq!(fact.completeness, expected);
        assert_eq!(fact.enumerated_candidate_digests.len(), 3);
        assert_eq!(fact.legal_candidate_indices, vec![0, 1, 2]);
        assert_eq!(fact.selected_candidate_indices, vec![0, 1, 2]);
        assert!(fact.delivered_candidate_indices.is_empty());
        assert!(!fact.context_exposed);
        assert_eq!(fact.published_context_digest, None);
        assert_eq!(fact.downstream_policy_digest, None);
        assert_eq!(fact.delivery_propensity, ProbabilityQ32::ONE);

        let mut ledger = LearningLedger::new();
        let first = must(ledger.append(event.clone()), "append");
        let replay = must(ledger.append(event), "idempotent");
        assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
        assert_eq!(replay.event_digest, first.event_digest);
    }
}

#[test]
fn maximum_retrieval_assignment_fits_existing_bounded_event_frame() {
    let event = must(
        retrieval_assignment_event(
            id("record:max"),
            id("episode:max"),
            &observation(/*count*/ 512, /*complete*/ true),
        ),
        "bridge",
    );
    let encoded = encode_event(&event);
    assert!(encoded.len() <= crate::durable_codec::MAX_EVENT);
    let LedgerEvent::RetrievalAssignment(fact) = event else {
        panic!("retrieval assignment");
    };
    assert_eq!(fact.enumerated_candidate_digests.len(), 512);
    assert_eq!(fact.legal_candidate_indices.len(), 512);
    assert_eq!(fact.selected_candidate_indices.len(), 16);
    assert!(fact.delivered_candidate_indices.is_empty());
    assert!(!fact.context_exposed);
    assert_eq!(fact.published_context_digest, None);
}

#[test]
fn delivery_aware_bridge_binds_only_the_final_exposed_subset() {
    let observation = observation(/*count*/ 20, /*complete*/ true);
    let delivered = vec![observation.selected_candidates[3].clone()];
    let event = must(
        retrieval_assignment_event_with_delivery(
            id("record:delivery"),
            id("episode:delivery"),
            &observation,
            &delivered,
            /*context_exposed*/ true,
            Some(digest("published-context")),
        ),
        "delivery-aware bridge",
    );
    let LedgerEvent::RetrievalAssignment(fact) = event else {
        panic!("retrieval assignment");
    };
    assert_eq!(fact.delivered_candidate_indices.len(), 1);
    assert!(fact.selected_candidate_indices.len() > fact.delivered_candidate_indices.len());
    assert!(fact.context_exposed);

    let no_exposure = must(
        retrieval_assignment_event_with_delivery(
            id("record:no-exposure"),
            id("episode:no-exposure"),
            &observation,
            &[],
            /*context_exposed*/ false,
            /*published_context_digest*/ None,
        ),
        "no exposure",
    );
    let LedgerEvent::RetrievalAssignment(fact) = no_exposure else {
        panic!("retrieval assignment");
    };
    assert!(fact.delivered_candidate_indices.is_empty());
    assert!(!fact.context_exposed);

    assert_eq!(
        retrieval_assignment_event_with_delivery(
            id("record:invalid-exposure"),
            id("episode:invalid-exposure"),
            &observation,
            &[observation.legal_candidates[19].clone()],
            /*context_exposed*/ true,
            Some(digest("published-context")),
        ),
        Err(RetrievalAssignmentBridgeError::DeliveredCandidateOutsideSelection)
    );
}

#[test]
fn downstream_policy_and_delivery_propensity_are_bound_separately() {
    let observation = observation(/*count*/ 20, /*complete*/ true);
    let delivered = vec![observation.selected_candidates[0].clone()];
    let policy_digest = digest("learned-ranker-policy");
    let event = must(
        retrieval_assignment_event_with_delivery_policy(
            id("record:learned-delivery"),
            id("episode:learned-delivery"),
            &observation,
            &delivered,
            /*context_exposed*/ true,
            Some(digest("published-context")),
            Some(policy_digest),
            ProbabilityQ32::ONE,
        ),
        "learned delivery bridge",
    );
    let LedgerEvent::RetrievalAssignment(fact) = event else {
        panic!("retrieval assignment");
    };
    assert_eq!(fact.assignment_propensity, ProbabilityQ32::ONE);
    assert_eq!(
        fact.published_context_digest,
        Some(digest("published-context"))
    );
    assert_eq!(fact.downstream_policy_digest, Some(policy_digest));
    assert_eq!(fact.delivery_propensity, ProbabilityQ32::ONE);
    assert_eq!(fact.delivered_candidate_indices.len(), 1);

    assert_eq!(
        retrieval_assignment_event_with_delivery_policy(
            id("record:zero-delivery"),
            id("episode:zero-delivery"),
            &observation,
            &delivered,
            /*context_exposed*/ true,
            Some(digest("published-context")),
            Some(policy_digest),
            ProbabilityQ32::ZERO,
        ),
        Err(RetrievalAssignmentBridgeError::ZeroDeliveryPropensity)
    );
}

#[test]
fn owner_bridge_uses_canonical_digest_indices_not_input_positions() {
    let mut noncanonical = observation(/*count*/ 3, /*complete*/ true);
    noncanonical.enumerated_candidates.reverse();
    noncanonical.legal_candidates.reverse();
    noncanonical.selected_candidates.reverse();
    noncanonical.observation_digest = noncanonical.compute_observation_digest();
    assert!(noncanonical.validate().is_err());

    let canonical = observation(/*count*/ 3, /*complete*/ true);
    let event = must(
        retrieval_assignment_event(id("record:canonical"), id("episode:canonical"), &canonical),
        "bridge",
    );
    let LedgerEvent::RetrievalAssignment(RetrievalAssignmentFact {
        enumerated_candidate_digests,
        legal_candidate_indices,
        ..
    }) = event
    else {
        panic!("retrieval assignment");
    };
    assert!(
        enumerated_candidate_digests
            .windows(2)
            .all(|pair| pair[0] < pair[1])
    );
    assert_eq!(legal_candidate_indices, vec![0, 1, 2]);
}

#[test]
fn normalization_preserves_selected_and_delivered_candidate_identity() {
    let mut event = must(
        retrieval_assignment_event(
            id("record:remapped"),
            id("episode:remapped"),
            &observation(/*count*/ 3, /*complete*/ true),
        ),
        "bridge",
    );
    let LedgerEvent::RetrievalAssignment(fact) = &mut event else {
        panic!("retrieval assignment");
    };
    fact.enumerated_candidate_digests.reverse();
    let selected_identity = fact.enumerated_candidate_digests[0];
    fact.selected_candidate_indices = vec![0];
    fact.delivered_candidate_indices = vec![0];
    fact.context_exposed = true;
    fact.published_context_digest = Some(digest("published-context"));
    let mut ledger = LearningLedger::new();
    must(ledger.append(event), "normalized append");
    let LedgerEvent::RetrievalAssignment(fact) = &ledger.records()[0].event else {
        panic!("retrieval assignment");
    };
    assert_eq!(fact.selected_candidate_indices, vec![2]);
    assert_eq!(fact.delivered_candidate_indices, vec![2]);
    assert_eq!(fact.enumerated_candidate_digests[2], selected_identity);
    assert!(
        fact.enumerated_candidate_digests
            .windows(2)
            .all(|pair| pair[0] < pair[1])
    );
    let reopened = must(LearningLedger::from_snapshot(ledger.snapshot()), "replay");
    assert_eq!(reopened.records(), ledger.records());
}

#[test]
fn selected_set_exceeding_decoder_capacity_is_rejected_atomically() {
    let mut event = must(
        retrieval_assignment_event(
            id("record:oversized-selection"),
            id("episode:oversized-selection"),
            &observation(/*count*/ 17, /*complete*/ true),
        ),
        "bridge",
    );
    let LedgerEvent::RetrievalAssignment(fact) = &mut event else {
        panic!("retrieval assignment");
    };
    fact.selected_candidate_indices = (0..17).collect();
    let mut ledger = LearningLedger::new();
    let before = ledger.snapshot();
    assert_eq!(
        ledger.append(event),
        Err(crate::LedgerError::RetrievalCandidateLimitExceeded)
    );
    assert_eq!(ledger.snapshot(), before);
}

#[test]
fn retrieval_encoding_has_a_distinct_tag_and_bounded_roundtrip() {
    let event = must(
        retrieval_assignment_event(
            id("record:codec-nine"),
            id("episode:codec-nine"),
            &observation(/*count*/ 512, /*complete*/ true),
        ),
        "bridge",
    );
    let encoded = encode_event(&event);
    let tag_offset = b"hepta.learning-ledger.event.v1".len();
    assert_eq!(encoded[tag_offset], 9);
    assert_eq!(
        must(crate::durable_codec::decode_event(&encoded), "decode"),
        event
    );
    // The retired retrieval-only branch reused canonical outcome tag 4. Such
    // branch-private bytes must not be guessed into the current event lineage.
    let mut ambiguous_old_encoding = encoded;
    ambiguous_old_encoding[tag_offset] = 4;
    assert!(crate::durable_codec::decode_event(&ambiguous_old_encoding).is_err());
}

#[test]
fn new_preparation_preserves_response_order_while_legacy_assignment_stays_canonical() {
    let observation = observation(/*count*/ 3, /*complete*/ true);
    let mut prepared_candidates = observation.selected_candidates.clone();
    prepared_candidates.sort_by_key(candidate_identity_digest);
    prepared_candidates.reverse();
    let expected_order = prepared_candidates
        .iter()
        .map(candidate_identity_digest)
        .collect::<Vec<_>>();
    let record_id = id("record:prepared-order");
    let event = must(
        crate::retrieval_preparation_event_v1(
            record_id.clone(),
            id("episode:prepared-order"),
            &observation,
            &prepared_candidates,
            Some(digest("exact-prepared-context")),
            None,
            ProbabilityQ32::ONE,
        ),
        "preparation bridge",
    );
    let LedgerEvent::RetrievalPrepared(preparation) = &event else {
        panic!("preparation event kind");
    };
    let ordered = |value: &crate::RetrievalPreparationFactV1| {
        value
            .prepared_candidate_indices
            .iter()
            .map(|index| value.assignment.enumerated_candidate_digests[*index as usize])
            .collect::<Vec<_>>()
    };
    assert_eq!(ordered(preparation), expected_order);
    assert!(!preparation.assignment.context_exposed);
    let mut ledger = LearningLedger::new();
    must(ledger.append(event), "append preparation");
    let LedgerEvent::RetrievalPrepared(stored) = &ledger.records()[0].event else {
        panic!("stored preparation event kind");
    };
    assert_eq!(ordered(stored), expected_order);
    let checkpoint = must(
        crate::build_ledger_index_checkpoint(&ledger.snapshot()),
        "preparation checkpoint",
    );
    assert_eq!(
        checkpoint
            .lookup(&record_id)
            .map(|entry| (entry.event_kind, entry.active)),
        Some((12, true))
    );
    let legacy = must(
        retrieval_assignment_event_with_delivery_policy(
            id("record:legacy-order"),
            id("episode:legacy-order"),
            &observation,
            &prepared_candidates,
            true,
            Some(digest("legacy-context")),
            None,
            ProbabilityQ32::ONE,
        ),
        "legacy bridge",
    );
    let LedgerEvent::RetrievalAssignment(assignment) = &legacy else {
        panic!("legacy assignment event kind");
    };
    assert!(
        assignment
            .delivered_candidate_indices
            .windows(2)
            .all(|pair| pair[0] < pair[1])
    );
    let encoded = encode_event(&legacy);
    assert_eq!(encoded[b"hepta.learning-ledger.event.v1".len()], 9);
    assert_eq!(
        must(crate::durable_codec::decode_event(&encoded), "legacy codec"),
        legacy
    );
}
