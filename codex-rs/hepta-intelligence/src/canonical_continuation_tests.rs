use super::*;
use std::time::Duration;
use std::time::Instant;

#[path = "canonical_neural_current_tests.rs"]
mod neural_current;

fn bounded_request() -> CanonicalIntelligenceRunRequestV1 {
    let mut req = request();
    req.budget.neural_micros = 1_000_000;
    req.budget.total_micros = 2_000_000;
    req
}

#[test]
fn resume_preserves_seven_outputs_and_never_repeats_the_prefix() {
    let req = bounded_request();
    let mut oracle = Oracle::new(&req.snapshot);
    let mut ports = Ports::new();
    let expected =
        prepare_intelligence_run(req.clone(), &mut ports, &mut oracle).expect("original");
    let expected_stages = ports.calls.clone();
    let mut oracle = Oracle::new(&req.snapshot);
    let mut ports = Ports::new();
    let prefix = suspend_after_ndu(
        req,
        &mut ports,
        &mut oracle,
        Instant::now() + Duration::from_secs(10),
    )
    .expect("prefix");
    let input = prefix.neural_input().expect("original cutoff");
    assert_eq!(
        input.predecessor_digest,
        digest("utility.ndu:UtilityEvaluated")
    );
    assert_eq!(prefix.resume().expect("resume"), expected);
    assert_eq!(ports.calls, expected_stages);
}

#[test]
fn pause_expires_original_neural_window_before_neural_contact() {
    let mut req = bounded_request();
    req.budget.neural_micros = 20_000;
    let mut oracle = Oracle::new(&req.snapshot);
    let mut ports = Ports::new();
    let prefix = suspend_after_ndu(
        req,
        &mut ports,
        &mut oracle,
        Instant::now() + Duration::from_secs(10),
    )
    .expect("prefix");
    std::thread::sleep(
        prefix
            .neural_deadline()
            .saturating_duration_since(Instant::now())
            + Duration::from_millis(2),
    );
    assert_eq!(
        prefix.resume(),
        Err(CanonicalIntelligenceError::ContinuationDeadline(
            CanonicalStageV1::NeuralSignalCollected
        ))
    );
    assert_eq!(
        ports.calls,
        vec![
            CanonicalStageV1::ObjectiveValidated,
            CanonicalStageV1::UtilityEvaluated
        ]
    );
}

#[test]
fn neural_abstention_remains_a_failure_at_the_same_boundary() {
    let req = bounded_request();
    let mut oracle = Oracle::new(&req.snapshot);
    let mut ports = Ports::new();
    ports.neural_abstain = true;
    let prefix = suspend_after_ndu(
        req,
        &mut ports,
        &mut oracle,
        Instant::now() + Duration::from_secs(10),
    )
    .expect("prefix");
    assert_eq!(
        prefix.resume(),
        Err(CanonicalIntelligenceError::UnexpectedDecision)
    );
    assert_eq!(
        ports.calls,
        vec![
            CanonicalStageV1::ObjectiveValidated,
            CanonicalStageV1::UtilityEvaluated,
            CanonicalStageV1::NeuralSignalCollected
        ]
    );
}
