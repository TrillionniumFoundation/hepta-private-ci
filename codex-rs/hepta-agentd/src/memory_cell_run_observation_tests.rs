//! Host-descriptor controls only; arbitrary test bytes are not opaque provenance.
use super::*;
use crate::AgentdMemoryCellClockV1;
use crate::AgentdMemoryCellHostObservationV1;

fn bind_host(
    value: &Fixture,
    case: &Case,
    observation: AgentdMemoryCellHostObservationV1,
) -> AgentdMemoryCellRunBindingV1 {
    let mut plans = case.plans.clone();
    for plan in &mut plans {
        plan.input.observation = observation.bytes().to_vec();
    }
    let frontier = AgentdMemoryCellRunBindingV1::source_frontier_with_host_observation(
        &case.record,
        &id(TEST_AGENT),
        value.request.snapshot.digest(),
        case.stage.candidate_set_digest,
        case.clock.epoch(),
        &plans,
        &observation,
    )
    .expect("complete host input frontier");
    for plan in &mut plans {
        plan.input.source_frontier = frontier;
    }
    AgentdMemoryCellRunBindingV1::new_with_host_observation(
        case.record.clone(),
        id(TEST_AGENT),
        value.request.snapshot.digest(),
        case.stage.candidate_set_digest,
        case.clock.epoch(),
        plans,
        observation,
    )
    .expect("bound host descriptor")
}

#[test]
fn explicit_host_profile_preserves_original_objective_contract_and_rejects_old_selection() {
    let value = fresh_fixture();
    let mut case = Case::new(
        &value,
        "host-profile",
        /*version*/ 1,
        /*count*/ 1,
        /*invalid*/ None,
    );
    let legacy = case.binding.clone();
    let unchanged = AgentdMemoryCellRunBindingV1::new(
        case.record.clone(),
        id(TEST_AGENT),
        value.request.snapshot.digest(),
        case.stage.candidate_set_digest,
        case.clock.epoch(),
        case.plans.clone(),
    )
    .expect("original objective input");
    assert_eq!(unchanged, legacy);
    assert!(legacy.host_observation().is_none());
    let declared = AgentdMemoryCellHostObservationV1::new(
        digest("declared-test-profile"),
        digest("declared-test-source"),
        case.record.objective_function_v1_bytes.clone(),
    )
    .expect("even identical bytes have a different declared meaning");
    let bound = bind_host(&value, &case, declared.clone());
    assert_eq!(bound.host_observation(), Some(&declared));
    assert_ne!(bound.support_digest(), legacy.support_digest());
    assert_ne!(bound.table_digest(), legacy.table_digest());
    assert!(
        AgentdMemoryCellRunBindingV1::new_with_host_observation(
            case.record.clone(),
            id(TEST_AGENT),
            value.request.snapshot.digest(),
            case.stage.candidate_set_digest,
            case.clock.epoch(),
            case.plans.clone(),
            declared,
        )
        .is_err(),
        "original objective frontier cannot be relabeled"
    );
    let original_record = case.record.clone();
    case.binding = bound;
    assert!(
        case.open()
            .err()
            .expect("original selection must reject changed support")
            .to_string()
            .contains("independent selection")
    );
    assert_eq!(case.calls[0].load(Ordering::SeqCst), 0);
    assert_eq!(case.record, original_record);
}

#[test]
fn host_profile_binds_source_profile_and_complete_body_without_relaxing_legacy_input() {
    let value = fresh_fixture();
    let case = Case::new(
        &value,
        "host-bindings",
        /*version*/ 1,
        /*count*/ 1,
        /*invalid*/ None,
    );
    let mut digests = std::collections::BTreeSet::new();
    for (profile, source, body) in [
        ("p", "s", b"history".to_vec()),
        ("different-p", "s", b"history".to_vec()),
        ("p", "different-s", b"history".to_vec()),
        ("p", "s", b"history\0".to_vec()),
    ] {
        let declared =
            AgentdMemoryCellHostObservationV1::new(digest(profile), digest(source), body)
                .expect("bounded declaration");
        let bound = bind_host(&value, &case, declared);
        assert!(digests.insert(bound.support_digest().to_string()));
    }
    let mut plans = case.plans.clone();
    plans[0].input.observation = b"history".to_vec();
    let frontier = AgentdMemoryCellRunBindingV1::source_frontier(
        &case.record,
        &id(TEST_AGENT),
        value.request.snapshot.digest(),
        case.stage.candidate_set_digest,
        case.clock.epoch(),
        &plans,
    )
    .expect("commitment utility does not admit the input");
    plans[0].input.source_frontier = frontier;
    assert!(
        AgentdMemoryCellRunBindingV1::new(
            case.record.clone(),
            id(TEST_AGENT),
            value.request.snapshot.digest(),
            case.stage.candidate_set_digest,
            case.clock.epoch(),
            plans,
        )
        .is_err()
    );
}

#[test]
fn host_observation_declaration_rejects_empty_zero_and_over_bound_inputs() {
    for (profile, source, bytes) in [
        (Digest32::ZERO, digest("s"), vec![1]),
        (digest("p"), Digest32::ZERO, vec![1]),
        (digest("p"), digest("s"), Vec::new()),
        (digest("p"), digest("s"), vec![0; 65_537]),
    ] {
        assert!(AgentdMemoryCellHostObservationV1::new(profile, source, bytes).is_err());
    }
    let exact = AgentdMemoryCellHostObservationV1::new(digest("p"), digest("s"), vec![0; 65_536])
        .expect("inclusive byte bound");
    assert_eq!(exact.bytes().len(), 65_536);
}
