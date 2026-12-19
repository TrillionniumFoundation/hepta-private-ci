use super::IterationCandidateStateV1;
use super::IterationCandidateV1;
use super::IterationEnvelopeV1;
use super::validate_iteration_transition;
use crate::test_support::FixtureValue;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

fn original_transition(
    from: IterationCandidateStateV1,
    to: IterationCandidateStateV1,
) -> Result<(), String> {
    if from.is_terminal() {
        return Err("terminal iteration candidate cannot transition".to_string());
    }
    let valid = matches!(
        (from, to),
        (
            IterationCandidateStateV1::Drafted,
            IterationCandidateStateV1::StaticallyValidated
        ) | (
            IterationCandidateStateV1::StaticallyValidated,
            IterationCandidateStateV1::SandboxTested,
        ) | (
            IterationCandidateStateV1::SandboxTested,
            IterationCandidateStateV1::IndependentlyEvaluated,
        ) | (
            IterationCandidateStateV1::IndependentlyEvaluated,
            IterationCandidateStateV1::ReviewRequested,
        ) | (
            IterationCandidateStateV1::ReviewRequested,
            IterationCandidateStateV1::AcceptedCandidate,
        ) | (
            IterationCandidateStateV1::AcceptedCandidate,
            IterationCandidateStateV1::Selected,
        ) | (
            IterationCandidateStateV1::Selected,
            IterationCandidateStateV1::Promoted
        ) | (
            IterationCandidateStateV1::Promoted,
            IterationCandidateStateV1::Released
        ) | (_, IterationCandidateStateV1::Rejected)
            | (_, IterationCandidateStateV1::Quarantined)
            | (_, IterationCandidateStateV1::Superseded)
    );
    valid
        .then_some(())
        .ok_or_else(|| "invalid iteration candidate transition".to_string())
}

#[test]
fn iteration_native_matches_every_original_state_pair() {
    use IterationCandidateStateV1 as State;
    let states = [
        State::Drafted,
        State::StaticallyValidated,
        State::SandboxTested,
        State::IndependentlyEvaluated,
        State::ReviewRequested,
        State::AcceptedCandidate,
        State::Selected,
        State::Promoted,
        State::Released,
        State::Rejected,
        State::Quarantined,
        State::Superseded,
    ];
    for prior in states {
        for next in states {
            assert_eq!(
                validate_iteration_transition(prior, next),
                original_transition(prior, next)
            );
        }
    }
}

fn id(value: &str) -> StableId {
    StableId::new(value).fixture("valid iteration identity")
}

#[test]
fn iteration_native_keeps_candidate_rollback_validation_and_failed_transition_atomicity() {
    use IterationCandidateStateV1 as State;
    let envelope = IterationEnvelopeV1 {
        envelope_id: id("envelope"),
        base_commit: Digest32::from_array([1; 32]),
        base_tree: Digest32::from_array([2; 32]),
        objective_digest: Digest32::from_array([3; 32]),
        grammar_digest: Digest32::from_array([4; 32]),
        maximum_files: 10,
        maximum_diff_bytes: 1024,
        maximum_candidates: 4,
        maximum_parallel_sandboxes: 2,
        expiry_unix_seconds: 1,
    };
    let mut candidate = IterationCandidateV1 {
        candidate_id: id("candidate"),
        envelope_id: id("envelope"),
        generator_identity: id("generator"),
        semantic_diff_digest: Digest32::from_array([5; 32]),
        test_plan_digest: Digest32::from_array([6; 32]),
        rollback_digest: Digest32::from_array([7; 32]),
        predecessor: None,
        state: State::Drafted,
    };
    let before = candidate.clone();
    assert_eq!(
        candidate.transition(&envelope, State::StaticallyValidated),
        Err("candidate state requires an exact rollback predecessor".to_owned())
    );
    assert_eq!(candidate, before);
    candidate.predecessor = Some(id("prior-candidate"));
    let before = candidate.clone();
    assert_eq!(
        candidate.transition(&envelope, State::Released),
        Err("invalid iteration candidate transition".to_owned())
    );
    assert_eq!(candidate, before);
    candidate
        .transition(&envelope, State::StaticallyValidated)
        .fixture("valid first transition");
    let expected = IterationCandidateV1 {
        state: State::StaticallyValidated,
        ..before
    };
    assert_eq!(candidate, expected);
    let mut invalid = envelope.clone();
    invalid.maximum_files = 0;
    assert_eq!(
        candidate.transition(&invalid, State::SandboxTested),
        Err("iteration file budget is outside the bounded range".to_owned())
    );
    assert_eq!(candidate, expected);
}
