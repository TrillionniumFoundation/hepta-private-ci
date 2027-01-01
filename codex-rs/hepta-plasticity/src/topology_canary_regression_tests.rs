//! History-sensitive regression accounting for structural canaries.

use super::*;

fn plan() -> StructuralCanaryPlanV1 {
    StructuralCanaryPlanV1 {
        topology_admission_digest: Digest32::of_bytes(b"admission"),
        durable_registry_sequence: 1,
        durable_registry_frame_digest: Digest32::of_bytes(b"durable-frame"),
        candidate_id: StableId::new("topology:candidate:history").expect("valid id"),
        rollback_plan_digest: Digest32::of_bytes(b"rollback"),
        writer_handoff_set_digest: Digest32::of_bytes(b"handoffs"),
        baseline_health_digest: Digest32::of_bytes(b"baseline"),
        maximum_steps: 4,
        maximum_regressions: 1,
        minimum_successful_steps: 3,
    }
}

fn observation(sequence: u32, regression_count: u32) -> StructuralCanaryObservationV1 {
    StructuralCanaryObservationV1 {
        sequence,
        health_digest: Digest32::of_bytes(format!("health-{sequence}").as_bytes()),
        evidence_digest: Digest32::of_bytes(format!("evidence-{sequence}").as_bytes()),
        regression_count,
        safety_violation: false,
        lineage_mismatch: false,
        rollback_verified: true,
    }
}

#[test]
fn cumulative_regressions_cannot_be_erased_before_finish() {
    let mut controller = StructuralCanaryControllerV1::new(plan()).expect("controller");
    let first = controller
        .observe(observation(
            /*sequence*/ 1, /*regression_count*/ 1,
        ))
        .expect("first regression is within budget");

    assert_eq!(
        controller.observe(observation(
            /*sequence*/ 2, /*regression_count*/ 0
        )),
        Err(StructuralCanaryErrorV1::Sequence)
    );
    assert_eq!(controller.receipt(), first);
    // A second inconsistent report also fails, proving the hidden count survived.
    assert_eq!(
        controller.observe(observation(
            /*sequence*/ 2, /*regression_count*/ 0
        )),
        Err(StructuralCanaryErrorV1::Sequence)
    );
    assert_eq!(controller.receipt(), first);
    assert_eq!(
        controller.finish(),
        Err(StructuralCanaryErrorV1::InsufficientEvidence)
    );

    // The rejected report did not consume its sequence or alter the digest chain.
    controller
        .observe(observation(
            /*sequence*/ 2, /*regression_count*/ 1,
        ))
        .expect("corrected cumulative report");
    let third = controller
        .observe(observation(
            /*sequence*/ 3, /*regression_count*/ 1,
        ))
        .expect("no additional regression");
    let accepted = controller.finish().expect("explicit finish");
    assert_eq!(accepted.state, StructuralCanaryStateV1::Accepted);
    assert_eq!(accepted.observed_steps, 3);
    assert_eq!(accepted.successful_steps, 3);
    assert_eq!(
        accepted.observation_chain_digest,
        third.observation_chain_digest
    );
    assert_eq!(controller.finish(), Ok(accepted));
}

#[test]
fn delayed_findings_within_budget_preserve_the_existing_success_semantics() {
    let mut configured = plan();
    configured.maximum_regressions = 2;
    let mut controller = StructuralCanaryControllerV1::new(configured).expect("controller");
    controller
        .observe(observation(
            /*sequence*/ 1, /*regression_count*/ 0,
        ))
        .expect("initial observation");
    controller
        .observe(observation(
            /*sequence*/ 2, /*regression_count*/ 2,
        ))
        .expect("two delayed findings within budget");
    controller
        .observe(observation(
            /*sequence*/ 3, /*regression_count*/ 2,
        ))
        .expect("cumulative count remains constant");
    let accepted = controller.finish().expect("enough admitted observations");
    assert_eq!(accepted.state, StructuralCanaryStateV1::Accepted);
    assert_eq!(accepted.successful_steps, 3);
}

#[test]
fn invalid_evidence_cannot_poison_the_cumulative_regression_frontier() {
    let mut configured = plan();
    configured.maximum_regressions = 2;
    let mut controller = StructuralCanaryControllerV1::new(configured).expect("controller");
    let first = controller
        .observe(observation(
            /*sequence*/ 1, /*regression_count*/ 1,
        ))
        .expect("initial observation");
    let mut invalid = observation(/*sequence*/ 2, /*regression_count*/ 2);
    invalid.evidence_digest = Digest32::ZERO;
    assert_eq!(
        controller.observe(invalid),
        Err(StructuralCanaryErrorV1::Observation)
    );
    assert_eq!(controller.receipt(), first);
    controller
        .observe(observation(
            /*sequence*/ 2, /*regression_count*/ 1,
        ))
        .expect("valid replacement of rejected observation");
}

#[test]
fn delayed_regressions_count_toward_the_original_budget_and_abort_terminally() {
    let mut configured = plan();
    configured.maximum_regressions = 2;
    let mut controller = StructuralCanaryControllerV1::new(configured).expect("controller");
    for sequence in 1..=2 {
        controller
            .observe(observation(sequence, /*regression_count*/ 0))
            .expect("provisional observations");
    }
    // Multiple old steps may be classified late; a jump larger than one is valid.
    let aborted = controller
        .observe(observation(
            /*sequence*/ 3, /*regression_count*/ 3,
        ))
        .expect("delayed findings exceed the original budget");
    assert_eq!(aborted.state, StructuralCanaryStateV1::Aborted);
    assert_eq!(aborted.observed_steps, 3);
    assert_eq!(aborted.successful_steps, 2);
    assert_eq!(controller.finish(), Ok(aborted.clone()));
    assert_eq!(
        controller.observe(observation(
            /*sequence*/ 4, /*regression_count*/ 0
        )),
        Err(StructuralCanaryErrorV1::Terminal)
    );
    assert_eq!(controller.receipt(), aborted);
}
