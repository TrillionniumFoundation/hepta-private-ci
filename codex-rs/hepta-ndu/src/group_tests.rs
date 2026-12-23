use std::fmt::Debug;

use pretty_assertions::assert_eq;

use super::*;

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn digest(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

fn subject() -> GroupNduSubjectV1 {
    GroupNduSubjectV1 {
        subject_id: "domain:demo".to_owned(),
        subject_class: GroupSubjectClassV1::Domain,
        group_id: "group:demo".to_owned(),
        generation: 1,
        objective_digest: digest("objective"),
        encoder_digest: digest("encoder"),
        utility_profile_digest: digest("utility"),
        resource_ceiling_micros: 100,
    }
}

fn candidate_fixtures() -> Vec<GroupContinuationCandidateV1> {
    vec![
        GroupContinuationCandidateV1 {
            candidate_id: "continue".to_owned(),
            current_value_q32: 10,
            continuation_value_q32: 30,
            cost_q32: 2,
            risk_q32: 1,
            legal: true,
            abstain: false,
        },
        GroupContinuationCandidateV1 {
            candidate_id: "abstain".to_owned(),
            current_value_q32: 10,
            continuation_value_q32: 10,
            cost_q32: 0,
            risk_q32: 0,
            legal: true,
            abstain: true,
        },
    ]
}

fn make_trace(
    subject: &GroupNduSubjectV1,
    candidates: &[GroupContinuationCandidateV1],
) -> GroupDecisionTraceV1 {
    GroupDecisionTraceV1 {
        run_id: "run:demo".to_owned(),
        subject_id: subject.subject_id.clone(),
        input_digest: digest("input"),
        generation: subject.generation,
        route_digest: digest("route"),
        complete_candidate_set_digest: must(canonical_group_candidate_set_digest_v1(candidates)),
        behavior_digest: digest("behavior"),
        terminal_outcome_digest: digest("terminal"),
        cells: vec![GroupCellObservationV1 {
            cell_id: "cell:0".to_owned(),
            head_digest: digest("head"),
            action_digest: digest("action"),
            evidence_digest: digest("evidence"),
            value_q32: 20,
            cost_micros: 5,
            uncertainty_q32: 1,
            abstain: false,
        }],
    }
}

#[test]
fn positive_continuation_is_selected() {
    let subject = subject();
    let candidates = candidate_fixtures();
    let result = must(decide_group_continuation_v1(
        &subject,
        &make_trace(&subject, &candidates),
        &candidates,
    ));
    assert_eq!(result.selected_candidate_id, "continue");
    assert_eq!(result.net_value_q32, 17);
    assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
}

#[test]
fn non_positive_continuation_abstains() {
    let subject = subject();
    let mut candidates = candidate_fixtures();
    candidates[0].continuation_value_q32 = 10;
    let result = must(decide_group_continuation_v1(
        &subject,
        &make_trace(&subject, &candidates),
        &candidates,
    ));
    assert_eq!(result.selected_candidate_id, "abstain");
}

#[test]
fn candidate_set_digest_is_bound_and_deterministic() {
    let subject = subject();
    let candidates = candidate_fixtures();
    let first = make_trace(&subject, &candidates);
    let second = make_trace(&subject, &candidates);
    assert_eq!(
        must(decide_group_continuation_v1(&subject, &first, &candidates)).trace_digest,
        must(decide_group_continuation_v1(&subject, &second, &candidates)).trace_digest
    );
    let mut reordered = candidates.clone();
    reordered.reverse();
    assert_ne!(
        must(canonical_group_candidate_set_digest_v1(&candidates)),
        must(canonical_group_candidate_set_digest_v1(&reordered))
    );
}

#[test]
fn missing_abstain_and_zero_digest_fail_closed() {
    let subject = subject();
    let mut candidates = candidate_fixtures();
    candidates.pop();
    let missing_trace = make_trace(&subject, &candidates);
    assert_eq!(
        decide_group_continuation_v1(&subject, &missing_trace, &candidates),
        Err(GroupSystem2Error::MissingAbstainCandidate)
    );

    let mut invalid_subject = subject;
    invalid_subject.encoder_digest = Digest32::ZERO;
    let candidates = candidate_fixtures();
    assert_eq!(
        decide_group_continuation_v1(
            &invalid_subject,
            &make_trace(&invalid_subject, &candidates),
            &candidates
        ),
        Err(GroupSystem2Error::ZeroDigest("encoder_digest"))
    );
}

#[test]
fn duplicate_cell_observations_fail_closed() {
    let subject = subject();
    let candidates = candidate_fixtures();
    let mut trace = make_trace(&subject, &candidates);
    trace.cells.push(trace.cells[0].clone());

    assert_eq!(
        decide_group_continuation_v1(&subject, &trace, &candidates),
        Err(GroupSystem2Error::DuplicateCellId("cell:0".to_owned()))
    );
}

#[test]
fn trace_identity_and_generation_mismatch_fail_closed() {
    let subject = subject();
    let candidates = candidate_fixtures();
    let mut trace = make_trace(&subject, &candidates);

    trace.subject_id = "domain:other".to_owned();
    assert_eq!(
        decide_group_continuation_v1(&subject, &trace, &candidates),
        Err(GroupSystem2Error::TraceBindingMismatch("subject_id"))
    );

    trace.subject_id = subject.subject_id.clone();
    trace.generation += 1;
    assert_eq!(
        decide_group_continuation_v1(&subject, &trace, &candidates),
        Err(GroupSystem2Error::TraceBindingMismatch("generation"))
    );
}

#[test]
fn legal_abstain_with_higher_net_prevents_worse_positive_continuation() {
    let subject = subject();
    let mut candidates = candidate_fixtures();
    // Continuation has +17, but legal abstention has +40 in this
    // candidate set. Positive net alone must not override abstention.
    candidates[1].continuation_value_q32 = 50;
    let result = must(decide_group_continuation_v1(
        &subject,
        &make_trace(&subject, &candidates),
        &candidates,
    ));
    assert_eq!(result.selected_candidate_id, "abstain");
    assert_eq!(result.net_value_q32, 40);
    assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
}

#[test]
fn equal_net_preference_fails_closed_to_abstain() {
    let subject = subject();
    let mut candidates = candidate_fixtures();
    candidates[1].continuation_value_q32 = 27;
    let result = must(decide_group_continuation_v1(
        &subject,
        &make_trace(&subject, &candidates),
        &candidates,
    ));
    assert_eq!(result.selected_candidate_id, "abstain");
    assert_eq!(result.net_value_q32, 17);
}

#[test]
fn malformed_abstain_net_cannot_hide_behind_positive_continuation() {
    let subject = subject();
    let mut candidates = candidate_fixtures();
    // This i128 net cannot be represented in the Q32 i64 contract.
    // Old selection did not evaluate abstain when continuation won.
    candidates[1].current_value_q32 = i64::MIN;
    candidates[1].continuation_value_q32 = i64::MAX;
    assert_eq!(
        decide_group_continuation_v1(&subject, &make_trace(&subject, &candidates), &candidates,),
        Err(GroupSystem2Error::ArithmeticOverflow)
    );
}

#[test]
fn stable_group_ids_reject_control_and_noncanonical_tokens() {
    for invalid in [
        "bad\nline",
        "bad\tfield",
        "bad/route",
        "bad id",
        "bad\u{202e}",
    ] {
        let candidates = candidate_fixtures();

        let mut invalid_subject = subject();
        invalid_subject.subject_id = invalid.to_owned();
        assert_eq!(
            decide_group_continuation_v1(
                &invalid_subject,
                &make_trace(&invalid_subject, &candidates),
                &candidates,
            ),
            Err(GroupSystem2Error::InvalidId("subject_id"))
        );

        let mut invalid_subject = subject();
        invalid_subject.group_id = invalid.to_owned();
        assert_eq!(
            decide_group_continuation_v1(
                &invalid_subject,
                &make_trace(&invalid_subject, &candidates),
                &candidates,
            ),
            Err(GroupSystem2Error::InvalidId("group_id"))
        );

        let valid_subject = subject();
        let mut invalid_trace = make_trace(&valid_subject, &candidates);
        invalid_trace.run_id = invalid.to_owned();
        assert_eq!(
            decide_group_continuation_v1(&valid_subject, &invalid_trace, &candidates),
            Err(GroupSystem2Error::InvalidId("run_id"))
        );

        let mut invalid_trace = make_trace(&valid_subject, &candidates);
        invalid_trace.cells[0].cell_id = invalid.to_owned();
        assert_eq!(
            decide_group_continuation_v1(&valid_subject, &invalid_trace, &candidates),
            Err(GroupSystem2Error::InvalidId("cell_id"))
        );

        let mut invalid_candidates = candidates.clone();
        invalid_candidates[0].candidate_id = invalid.to_owned();
        assert_eq!(
            decide_group_continuation_v1(
                &valid_subject,
                &make_trace(&valid_subject, &candidates),
                &invalid_candidates,
            ),
            Err(GroupSystem2Error::InvalidId("candidate_id"))
        );
    }
}

#[test]
fn owner_bound_advisory_preserves_the_existing_v1_receipt() {
    let subject = subject();
    let candidates = candidate_fixtures();
    let trace = make_trace(&subject, &candidates);
    let binding = canonical_group_subject_binding_digest_v1(&subject);
    let decision = must(decide_bound_group_continuation_v1(
        &subject,
        &trace,
        &candidates,
        binding,
    ));
    assert_eq!(
        decision,
        must(decide_group_continuation_v1(&subject, &trace, &candidates))
    );
    assert_eq!(decision.selected_candidate_id, "continue");
    assert_eq!(decision.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        decision.trace_digest.to_string(),
        "fe32985026f53efc66c750617319a32820343e44ac32a7c367030a30f7053fbd"
    );
}

#[test]
fn owner_bound_advisory_rejects_different_owner_fields() {
    let subject = subject();
    let candidates = candidate_fixtures();
    let trace = make_trace(&subject, &candidates);
    let binding = canonical_group_subject_binding_digest_v1(&subject);
    for alternate in [
        GroupNduSubjectV1 {
            group_id: "other.group".into(),
            ..subject.clone()
        },
        GroupNduSubjectV1 {
            objective_digest: digest("other objective"),
            ..subject.clone()
        },
        GroupNduSubjectV1 {
            encoder_digest: digest("other encoder"),
            ..subject.clone()
        },
        GroupNduSubjectV1 {
            utility_profile_digest: digest("other profile"),
            ..subject.clone()
        },
        GroupNduSubjectV1 {
            resource_ceiling_micros: subject.resource_ceiling_micros + 1,
            ..subject
        },
    ] {
        assert_eq!(
            decide_bound_group_continuation_v1(&alternate, &trace, &candidates, binding),
            Err(GroupSystem2Error::TraceBindingMismatch(
                "subject_binding_digest"
            ))
        );
    }
}

#[test]
fn existing_resource_use_at_the_ceiling_only_advises_abstention() {
    let subject = subject();
    let candidates = candidate_fixtures();
    let mut trace = make_trace(&subject, &candidates);
    assert_eq!(trace.cells.len(), 1);
    let ceiling = subject.resource_ceiling_micros;
    trace.cells[0].cost_micros = ceiling - 1;
    assert_eq!(
        must(decide_group_continuation_v1(&subject, &trace, &candidates)).selected_candidate_id,
        "continue",
    );
    trace.cells[0].cost_micros = ceiling;
    let binding = canonical_group_subject_binding_digest_v1(&subject);
    let decision = must(decide_bound_group_continuation_v1(
        &subject,
        &trace,
        &candidates,
        binding,
    ));
    assert_eq!(decision.selected_candidate_id, "abstain");
    assert_eq!(decision.authority, AuthorityPosture::DENY_ALL);
    trace.cells[0].cost_micros = ceiling + 1;
    assert_eq!(
        decide_group_continuation_v1(&subject, &trace, &candidates),
        Err(GroupSystem2Error::ResourceCeilingExceeded {
            used: ceiling + 1,
            ceiling
        }),
    );
}

#[test]
fn bound_preflight_accepts_only_a_positive_fitting_continuation_quote() {
    let subject = subject();
    let candidates = candidate_fixtures();
    let binding = canonical_group_subject_binding_digest_v1(&subject);
    let mut trace = make_trace(&subject, &candidates);
    trace.cells[0].cost_micros = subject.resource_ceiling_micros - 2;
    let decision = must(decide_bound_group_continuation_v1(
        &subject,
        &trace,
        &candidates,
        binding,
    ));
    let preflight = |micros| {
        preflight_bound_group_future_cost_v1(
            &subject,
            &trace,
            &candidates,
            binding,
            &decision,
            micros,
        )
    };
    let fitting = must(preflight(2));
    assert_eq!(fitting, must(preflight(2)));
    assert_ne!(
        fitting.preflight_digest,
        must(preflight(1)).preflight_digest
    );
    assert_eq!(fitting.remaining_micros, 2);
    assert_eq!(fitting.requested_future_micros, 2);
    assert_eq!(fitting.selected_candidate_id, "continue");
    assert_eq!(fitting.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        preflight(0),
        Err(GroupBudgetPreflightErrorV1::ZeroContinuationQuote)
    );
    assert_eq!(
        preflight(3),
        Err(GroupBudgetPreflightErrorV1::QuoteExceedsRemaining {
            requested: 3,
            remaining: 2
        })
    );
}

#[test]
fn bound_preflight_at_the_ceiling_accepts_only_zero_cost_abstention() {
    let subject = subject();
    let candidates = candidate_fixtures();
    let binding = canonical_group_subject_binding_digest_v1(&subject);
    let mut trace = make_trace(&subject, &candidates);
    trace.cells[0].cost_micros = subject.resource_ceiling_micros;
    let decision = must(decide_bound_group_continuation_v1(
        &subject,
        &trace,
        &candidates,
        binding,
    ));
    let preflight = |micros| {
        preflight_bound_group_future_cost_v1(
            &subject,
            &trace,
            &candidates,
            binding,
            &decision,
            micros,
        )
    };
    let fitting = must(preflight(0));
    assert_eq!(fitting.selected_candidate_id, "abstain");
    assert_eq!(fitting.remaining_micros, 0);
    assert_eq!(fitting.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        preflight(1),
        Err(GroupBudgetPreflightErrorV1::UnexpectedAbstentionQuote)
    );
}

#[test]
fn bound_preflight_rejects_mismatched_current_owner_or_decision() {
    let subject = subject();
    let candidates = candidate_fixtures();
    let binding = canonical_group_subject_binding_digest_v1(&subject);
    let trace = make_trace(&subject, &candidates);
    let decision = must(decide_bound_group_continuation_v1(
        &subject,
        &trace,
        &candidates,
        binding,
    ));
    let mut forged = decision.clone();
    forged.net_value_q32 += 1;
    assert_eq!(
        preflight_bound_group_future_cost_v1(
            &subject,
            &trace,
            &candidates,
            binding,
            &forged,
            /*requested_future_micros*/ 1
        ),
        Err(GroupBudgetPreflightErrorV1::DecisionMismatch),
    );
    let mut different_trace = trace.clone();
    different_trace.input_digest = digest("different input receipt");
    assert_eq!(
        preflight_bound_group_future_cost_v1(
            &subject,
            &different_trace,
            &candidates,
            binding,
            &decision,
            /*requested_future_micros*/ 1
        ),
        Err(GroupBudgetPreflightErrorV1::DecisionMismatch),
    );
    let another_owner = GroupNduSubjectV1 {
        group_id: "group:other".to_owned(),
        ..subject
    };
    assert_eq!(
        preflight_bound_group_future_cost_v1(
            &another_owner,
            &trace,
            &candidates,
            binding,
            &decision,
            /*requested_future_micros*/ 1
        ),
        Err(GroupBudgetPreflightErrorV1::InvalidDecisionInput(
            GroupSystem2Error::TraceBindingMismatch("subject_binding_digest")
        )),
    );
}

#[test]
fn exhausted_budget_is_aggregated_across_distinct_cells() {
    let subject = subject();
    let candidates = candidate_fixtures();
    let mut trace = make_trace(&subject, &candidates);
    trace.cells[0].cost_micros = 80;
    let mut second = trace.cells[0].clone();
    second.cell_id = "cell:1".to_owned();
    second.cost_micros = 20;
    trace.cells.push(second);

    let decision = must(decide_group_continuation_v1(&subject, &trace, &candidates));
    assert_eq!(decision.selected_candidate_id, "abstain");
    assert_eq!(decision.authority, AuthorityPosture::DENY_ALL);
}
