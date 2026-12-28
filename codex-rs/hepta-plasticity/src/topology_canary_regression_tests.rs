use super::*;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn plan(maximum_regressions: u32) -> Result<StructuralCanaryPlanV1, Box<dyn std::error::Error>> {
    Ok(StructuralCanaryPlanV1 {
        topology_admission_digest: Digest32::of_bytes(b"admission"),
        durable_registry_scope_digest: Digest32::of_bytes(b"registry-scope"),
        durable_registry_writer_fence: 1,
        durable_registry_sequence: 1,
        durable_registry_frame_digest: Digest32::of_bytes(b"durable-frame"),
        candidate_id: StableId::new("topology:candidate:regression")?,
        rollback_plan_digest: Digest32::of_bytes(b"rollback"),
        writer_handoff_set_digest: Digest32::of_bytes(b"handoffs"),
        baseline_health_digest: Digest32::of_bytes(b"baseline"),
        maximum_steps: 4,
        maximum_regressions,
        minimum_successful_steps: 2,
    })
}

fn observation(sequence: u32, regression_count: u32) -> StructuralCanaryObservationV1 {
    StructuralCanaryObservationV1 {
        sequence,
        health_digest: Digest32::of_bytes(&sequence.to_be_bytes()),
        evidence_digest: Digest32::of_bytes(
            &[sequence.to_be_bytes(), regression_count.to_be_bytes()].concat(),
        ),
        regression_count,
        safety_violation: false,
        lineage_mismatch: false,
        rollback_verified: true,
    }
}

#[test]
fn regression_counter_cannot_rewind_or_change_committed_history() -> TestResult {
    let mut controller = StructuralCanaryControllerV1::new(plan(/*maximum_regressions*/ 1)?)?;
    let before = controller.observe(observation(
        /*sequence*/ 1, /*regression_count*/ 1,
    ))?;

    assert_eq!(
        controller.observe(observation(
            /*sequence*/ 2, /*regression_count*/ 0
        )),
        Err(StructuralCanaryErrorV1::Sequence)
    );
    assert_eq!(controller.receipt(), before);
    let continued = controller.observe(observation(
        /*sequence*/ 2, /*regression_count*/ 1,
    ))?;
    assert_eq!(continued.successful_steps, 1);
    Ok(())
}

#[test]
fn delayed_regression_count_is_accepted_and_revises_successful_steps() -> TestResult {
    let mut controller = StructuralCanaryControllerV1::new(plan(/*maximum_regressions*/ 3)?)?;
    let before = controller.observe(observation(
        /*sequence*/ 1, /*regression_count*/ 0,
    ))?;
    assert_eq!(before.successful_steps, 1);

    let updated = controller.observe(observation(
        /*sequence*/ 2, /*regression_count*/ 2,
    ))?;
    assert_eq!(updated.successful_steps, 0);
    assert_eq!(updated.state, StructuralCanaryStateV1::Running);
    assert_eq!(
        controller.finish(),
        Err(StructuralCanaryErrorV1::InsufficientEvidence)
    );
    Ok(())
}

#[test]
fn tolerated_regression_does_not_satisfy_the_success_requirement() -> TestResult {
    let mut controller = StructuralCanaryControllerV1::new(plan(/*maximum_regressions*/ 1)?)?;
    let regressed = controller.observe(observation(
        /*sequence*/ 1, /*regression_count*/ 1,
    ))?;
    assert_eq!(regressed.successful_steps, 0);
    controller.observe(observation(
        /*sequence*/ 2, /*regression_count*/ 1,
    ))?;

    assert_eq!(
        controller.finish(),
        Err(StructuralCanaryErrorV1::InsufficientEvidence)
    );
    assert_eq!(controller.state(), StructuralCanaryStateV1::Running);
    Ok(())
}

#[test]
fn allowed_regression_then_enough_healthy_steps_can_finish() -> TestResult {
    let mut controller = StructuralCanaryControllerV1::new(plan(/*maximum_regressions*/ 1)?)?;
    controller.observe(observation(
        /*sequence*/ 1, /*regression_count*/ 1,
    ))?;
    controller.observe(observation(
        /*sequence*/ 2, /*regression_count*/ 1,
    ))?;
    let before = controller.observe(observation(
        /*sequence*/ 3, /*regression_count*/ 1,
    ))?;
    assert_eq!(before.successful_steps, 2);
    let accepted = controller.finish()?;
    assert_eq!(accepted.state, StructuralCanaryStateV1::Accepted);
    assert_eq!(accepted.observed_steps, 3);
    assert_eq!(accepted.successful_steps, 2);
    assert_eq!(controller.finish()?, accepted);
    Ok(())
}

#[test]
fn delayed_regressions_exhaust_the_budget_and_reconcile_abort_counts() -> TestResult {
    let mut controller = StructuralCanaryControllerV1::new(plan(/*maximum_regressions*/ 1)?)?;
    let before = controller.observe(observation(
        /*sequence*/ 1, /*regression_count*/ 0,
    ))?;
    assert_eq!(before.successful_steps, 1);
    let aborted = controller.observe(observation(
        /*sequence*/ 2, /*regression_count*/ 2,
    ))?;
    assert_eq!(aborted.state, StructuralCanaryStateV1::Aborted);
    assert_eq!(aborted.successful_steps, 0);
    assert_eq!(controller.finish()?, aborted);
    assert_eq!(
        controller.observe(observation(
            /*sequence*/ 3, /*regression_count*/ 2
        )),
        Err(StructuralCanaryErrorV1::Terminal)
    );
    Ok(())
}

#[test]
fn terminal_fault_does_not_earn_success_or_keep_reclassified_successes() -> TestResult {
    let mut controller = StructuralCanaryControllerV1::new(plan(/*maximum_regressions*/ 3)?)?;
    controller.observe(observation(
        /*sequence*/ 1, /*regression_count*/ 0,
    ))?;
    let mut fault = observation(/*sequence*/ 2, /*regression_count*/ 1);
    fault.safety_violation = true;
    let aborted = controller.observe(fault)?;
    assert_eq!(aborted.state, StructuralCanaryStateV1::Aborted);
    assert_eq!(aborted.successful_steps, 0);
    assert_eq!(controller.finish()?, aborted);
    Ok(())
}

#[test]
fn canary_receipt_binds_registry_scope_and_writer_epoch() -> TestResult {
    let base = StructuralCanaryControllerV1::new(plan(/*maximum_regressions*/ 1)?)?.receipt();
    let mut other_scope = plan(/*maximum_regressions*/ 1)?;
    other_scope.durable_registry_scope_digest = Digest32::of_bytes(b"other-registry");
    let mut next_writer = plan(/*maximum_regressions*/ 1)?;
    next_writer.durable_registry_writer_fence = 2;
    for changed in [other_scope, next_writer] {
        let receipt = StructuralCanaryControllerV1::new(changed)?.receipt();
        assert_ne!(receipt.plan_digest, base.plan_digest);
    }
    let mut missing = plan(/*maximum_regressions*/ 1)?;
    missing.durable_registry_writer_fence = 0;
    assert!(matches!(
        StructuralCanaryControllerV1::new(missing),
        Err(StructuralCanaryErrorV1::InvalidPlan)
    ));
    Ok(())
}
