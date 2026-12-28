use super::super::support::WitnessMode;
use super::super::support::digest;
use super::super::support::id;
use super::super::support::learning;
use super::data;
use super::fixture::Consumer;
use super::fixture::EndRuntime;
use super::fixture::Selection;
use super::fixture::Setup;
use super::fixture::add_source;
use super::pair;
use super::pair::TestResult;
use crate::AgentdDirectPairTaskRequestV1;
use crate::AgentdDirectPairTrustOwnerV1;
use crate::AgentdIntuitionPolicyError;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_intelligence_eval::DirectPairErrorV1;
use codex_hepta_intelligence_eval::DirectPairTrustOwnerV1;
use codex_hepta_memory::CognitiveAccess;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::sync::Arc;
use std::sync::TryLockError;

#[tokio::test]
async fn o05_actual_memory_revocation_fences_input_and_final_readback() -> TestResult<()> {
    let mut setup = Setup::new("O05", Selection::Configured).await?;
    let host = setup.open().await?;
    let (plan, original, signed) = data(&mut setup, &host)?;
    let compared = pair::compare(&host, &plan, &original, &signed)?;
    let exported = host.input_for_task(&id("owner-task")).await?;
    setup.trace.record(
        "source-revoke-request",
        json!({"policy":setup.source.policy_id().as_str()}),
    )?;
    setup
        .fixture
        .source
        .revoke_shared_experience(
            &CognitiveAccess::agent_private(setup.fixture.source.owner_agent_id().clone()),
            &setup.source,
        )
        .await?;
    let input = host.input_for_task(&id("owner-task")).await;
    let final_read = host.revalidate_after_comparison(&compared).await;
    assert!(input.is_err() && final_read.is_err());
    assert_eq!(exported, setup.source.memory().content.as_bytes());
    setup.trace.record(
        "source-revoke-return",
        json!({
            "input_error":input.err().map(|error|error.to_string()),
            "final_error":final_read.err().map(|error|error.to_string()),
            "already_exported_bytes_are_not_recalled":true,
        }),
    )?;
    setup.stop().await
}

#[tokio::test]
async fn o06_actual_foreign_consumer_workspace_and_absent_policy_are_refused() -> TestResult<()> {
    let mut setup = Setup::new("O06", Selection::Configured).await?;
    for (name, consumer) in [
        ("foreign-agent", Consumer::ForeignAgent),
        ("foreign-workspace", Consumer::ForeignWorkspace),
    ] {
        let source = add_source(&setup.fixture, &mut setup.trace, name, consumer).await?;
        let result = setup
            .fixture
            .handle
            .call(Request::OpenDirectPair {
                tasks: vec![AgentdDirectPairTaskRequestV1 {
                    task_id: id(name),
                    policy_id: source.policy_id().clone(),
                }],
            })
            .await;
        assert!(matches!(
            result,
            Err(Error::Cell(crate::SharedTerminalCellError::Source(_)))
        ));
        setup.trace.record(
            "foreign-source-refused",
            json!({"name":name,"policy":source.policy_id().as_str()}),
        )?;
    }
    let absent = Sha256Digest::parse(digest("no-such-source-policy").to_string().as_str())?;
    let result = setup
        .fixture
        .handle
        .call(Request::OpenDirectPair {
            tasks: vec![AgentdDirectPairTaskRequestV1 {
                task_id: id("absent"),
                policy_id: absent,
            }],
        })
        .await;
    assert!(matches!(
        result,
        Err(Error::Cell(crate::SharedTerminalCellError::Source(_)))
    ));
    setup
        .trace
        .record("absent-source-refused", json!({"no_new_grant":true}))?;
    setup.stop().await
}

#[tokio::test]
async fn o07_actual_fleet_generation_fences_a_retained_host() -> TestResult<()> {
    let mut setup = Setup::new("O07", Selection::Configured).await?;
    let host = setup.open().await?;
    let (plan, original, signed) = data(&mut setup, &host)?;
    let compared = pair::compare(&host, &plan, &original, &signed)?;
    for next in [
        AgentLifecycle::Draining,
        AgentLifecycle::Stopped,
        AgentLifecycle::Starting,
        AgentLifecycle::Running,
    ] {
        let generation = setup
            .fixture
            .registry
            .load_agent(&setup.fixture.identity.agent_id)?
            .lifecycle
            .generation;
        setup.trace.record(
            "fleet-transition-request",
            json!({"generation":generation,"next":format!("{next:?}")}),
        )?;
        setup.fixture.registry.compare_and_transition(
            &setup.fixture.identity.agent_id,
            generation,
            next,
        )?;
    }
    assert!(host.input_for_task(&id("owner-task")).await.is_err());
    assert!(host.revalidate_after_comparison(&compared).await.is_err());
    setup.trace.record(
        "retained-generation-refused",
        json!({"new_actual_fleet_generation":
        setup.fixture.registry.load_agent(&setup.fixture.identity.agent_id)?.lifecycle.generation}),
    )?;
    setup.stop().await
}

#[tokio::test]
async fn o08_ended_actual_runtime_cannot_leave_a_live_capability() -> TestResult<()> {
    let mut setup = Setup::new("O08", Selection::Configured).await?;
    let host = setup.open().await?;
    let (plan, original, signed) = data(&mut setup, &host)?;
    let compared = pair::compare(&host, &plan, &original, &signed)?;
    assert!(Arc::strong_count(&setup.retained_identity.model_namespace) > 1);
    assert!(setup.retained_identity.owner_lifetime.upgrade().is_some());
    setup.end_runtime(EndRuntime::AbortOwnedTask).await?;
    assert_eq!(
        Arc::strong_count(&setup.retained_identity.model_namespace),
        1
    );
    assert!(setup.retained_identity.owner_lifetime.upgrade().is_none());
    assert!(!setup.fixture.cancellation.is_cancelled());
    assert!(setup.fixture.state.automation_admission_ready()?);
    assert!(host.input_for_task(&id("owner-task")).await.is_err());
    assert!(host.revalidate_after_comparison(&compared).await.is_err());
    setup.trace.record(
        "ended-runtime-refused",
        json!({
            "actual_task_join":"cancelled","Agentd_state_and_writer_still_owned":true,
            "runtime_liveness_weak_reference_ended":true,
            "old_model_namespace_still_strongly_retained":true,
            "retention_probe":"test-only actual namespace reference, not a loaded model",
            "new_model_calls":0,
        }),
    )?;
    setup.stop().await
}

#[tokio::test]
async fn o09_actual_writer_identity_borrow_scope_and_busy_refusal() -> TestResult<()> {
    let mut setup = Setup::new("O09", Selection::Configured).await?;
    let host = setup.open().await?;
    let (plan, original, signed) = data(&mut setup, &host)?;
    let busy = setup
        .fixture
        .learning
        .with_writer(|_| pair::compare(&host, &plan, &original, &signed))?;
    assert!(matches!(
        busy,
        Err(DirectPairErrorV1::Binding("actual Agentd writer busy"))
    ));
    let (other, _) = learning(
        &setup.fixture.root.path().join("other-learning"),
        WitnessMode::Writable,
        setup.fixture.signing.now,
    );
    assert_eq!(
        other.trust_digest()?,
        setup.fixture.learning.trust_digest()?
    );
    let lifetime = Arc::new(());
    let wrong = AgentdDirectPairTrustOwnerV1::from_running_runtime(
        &setup.fixture.state,
        &other,
        Arc::downgrade(&lifetime),
        &setup.fixture.cancellation,
    );
    assert!(matches!(
        wrong,
        Err(Error::LearningOwner(
            AgentdIntuitionPolicyError::PreparedOwnerMismatch
        ))
    ));
    // This subcheck borrows the real selected writer through the crate-private
    // constructor. Its local liveness token is a labelled unit fixture; O01/O08
    // separately exercise the actual runtime-produced capability and lifetime.
    let owner = AgentdDirectPairTrustOwnerV1::from_running_runtime(
        &setup.fixture.state,
        &setup.fixture.learning,
        Arc::downgrade(&lifetime),
        &setup.fixture.cancellation,
    )?;
    let before = crate::authbus_ingress::now_ms()?;
    let (observed, evidence) = owner.with_current_trust(|trust, time| {
        assert!(matches!(
            setup.fixture.learning.writer.try_lock(),
            Err(TryLockError::WouldBlock)
        ));
        assert!(!trust.distribution_digest().is_zero());
        Ok((time.observation_unix_seconds(), time.evidence_at()))
    })?;
    let after = crate::authbus_ingress::now_ms()?;
    assert!(before <= evidence && evidence <= after);
    assert_eq!(observed, evidence / 1_000);
    assert!(setup.fixture.learning.writer.try_lock().is_ok());
    setup.trace.record(
        "writer-checks",
        json!({
            "same_trust_digest_other_writer":"refused","recursive_try_lock":"busy",
            "guard_present_inside_callback":true,"guard_released_after_callback":true,
            "clock_before_ms":before,"actual_evidence_ms":evidence,"clock_after_ms":after,
            "same_sample_observation_seconds":observed,
        }),
    )?;
    setup.stop().await
}

#[tokio::test]
async fn o10_poisoned_actual_writer_refuses_without_ledger_mutation() -> TestResult<()> {
    let mut setup = Setup::new("O10", Selection::Configured).await?;
    let host = setup.open().await?;
    let originals = || -> TestResult<Vec<Vec<u8>>> {
        ["ledger", "witness"]
            .iter()
            .map(|name| {
                Ok(std::fs::read(
                    setup.fixture.root.path().join("learning").join(name),
                )?)
            })
            .collect()
    };
    let before = originals()?;
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        let _ = setup
            .fixture
            .learning
            .with_writer(|_| panic!("intentional owner-control writer poison"));
    }));
    assert!(result.is_err());
    let input = host.input_for_task(&id("owner-task")).await;
    assert!(matches!(
        input,
        Err(DirectPairErrorV1::Binding("actual Agentd writer poisoned"))
    ));
    assert_eq!(originals()?, before);
    setup.trace.record(
        "poison-refused",
        json!({"intentional_panic_caught":true,"ledger_and_witness_raw_bytes_unchanged":true}),
    )?;
    setup.stop().await
}

#[tokio::test]
async fn o11_absent_selection_and_prequeue_cohort_bounds_refuse() -> TestResult<()> {
    let mut setup = Setup::new("O11", Selection::Absent).await?;
    let request = || AgentdDirectPairTaskRequestV1 {
        task_id: id("owner-task"),
        policy_id: setup.source.policy_id().clone(),
    };
    let absent = setup
        .fixture
        .handle
        .call(Request::OpenDirectPair {
            tasks: vec![request()],
        })
        .await;
    assert!(matches!(
        absent,
        Err(Error::Binding(
            "direct pair requires actual selected policy owner"
        ))
    ));
    for tasks in [Vec::new(), (0..256).map(|_| request()).collect()] {
        assert!(matches!(
            setup
                .fixture
                .handle
                .call(Request::OpenDirectPair { tasks })
                .await,
            Err(Error::Binding("direct pair source cohort bound"))
        ));
    }
    assert!(matches!(
        setup
            .fixture
            .handle
            .call(Request::OpenDirectPair {
                tasks: vec![request(), request()]
            })
            .await,
        Err(Error::Binding("duplicate direct pair source/task"))
    ));
    let mut second = request();
    second.task_id = id("another-task");
    assert!(matches!(
        setup
            .fixture
            .handle
            .call(Request::OpenDirectPair {
                tasks: vec![request(), second]
            })
            .await,
        Err(Error::Binding("duplicate direct pair source/task"))
    ));
    setup.trace.record(
        "prequeue-refusals",
        json!({
            "selected_owner_absent":true,"empty_cohort":true,"cohort_256":true,
            "duplicate_task":true,"duplicate_policy":true,"no_source_right_created":true,
        }),
    )?;
    setup.stop().await
}
