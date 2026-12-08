//! Real SQLite owner changes at the final gate, with an in-process call counter.
//! These tests do not launch a provider, a Chain node, or an App Server.
use super::super::pon_packet::now_ms;
use super::super::tests::Fixture;
use super::super::tests::effect_intent;
use super::super::tests::prepare_effect_with_lease;
use super::ProviderContactGuard;
use super::ProviderDispatchBudget;
use super::ProviderDispatchOwner;
use anyhow::Context;
use codex_hepta_automation::AuthorizedEffectDriverError;
use codex_hepta_automation::TaskFlowCommand;
use codex_hepta_automation::TaskFlowFence;
use codex_hepta_automation::TaskFlowRunState;
use codex_hepta_automation::TaskFlowTransition;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_memory::CognitiveStore;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;

#[derive(Clone, Copy)]
enum BeforeCall {
    Unchanged,
    Cancel,
    ReplaceOwner,
    ExpireLease,
}

async fn ready_state(fixture: &Fixture) -> anyhow::Result<crate::AgentdState> {
    fixture.registry.compare_and_transition(
        &fixture.identity.agent_id,
        0,
        AgentLifecycle::Starting,
    )?;
    let state = crate::AgentdState::new(fixture.identity.clone(), fixture.registry.clone(), 16)?;
    state.attach_cognitive_store(Arc::new(
        CognitiveStore::open(&fixture.identity.layout).await?,
    ))?;
    state.attach_automation_store(fixture.store.clone())?;
    fixture.registry.compare_and_transition(
        &fixture.identity.agent_id,
        fixture.identity.spawn_generation,
        AgentLifecycle::Running,
    )?;
    state.refresh_generation()?;
    state.mark_runtime_prerequisites_ready()?;
    // Explicit local readiness represents the surrounding runtime fixture.
    // No App Server process or control socket is started by this test.
    state.mark_app_server_ready()?;
    state.require_effect_ready()?;
    Ok(state)
}

async fn verify_final_call(mutation: BeforeCall) -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let state = ready_state(&fixture).await?;
    let intent = effect_intent(&Sha256Digest::for_bytes(b"packet-call-owner"));
    let lease_ms = if matches!(mutation, BeforeCall::ExpireLease) {
        1_000
    } else {
        60_000
    };
    let fence = prepare_effect_with_lease(&fixture, now_ms()?, &intent, lease_ms).await?;
    let admitted = fixture
        .store
        .taskflow_run(&intent.run_id)
        .await?
        .context("admitted run")?;
    let owner = ProviderDispatchOwner {
        state: &state,
        store: &fixture.store,
        run: &admitted,
    };
    owner.require_entry()?;
    let guard = ProviderContactGuard {
        owner,
        budget: ProviderDispatchBudget::ControlDeadline(Instant::now() + Duration::from_secs(30)),
        timeout: Duration::from_millis(10),
        spawn_gate: None,
    };

    match mutation {
        BeforeCall::Unchanged => {}
        BeforeCall::Cancel => {
            fixture
                .store
                .apply_taskflow_command(&TaskFlowCommand::new(
                    &intent.run_id,
                    "cancel-before-final-call",
                    fence,
                    admitted.revision,
                    TaskFlowTransition::Cancel {
                        reason: "owner-cancel".to_string(),
                    },
                    now_ms()?,
                )?)
                .await?;
            let cancelled = fixture
                .store
                .taskflow_run(&intent.run_id)
                .await?
                .context("cancelled run")?;
            assert_eq!(cancelled.state, TaskFlowRunState::Cancelled);
            assert!(cancelled.cancel_requested);
            assert_eq!(cancelled.lease_expires_at_ms, None);
            // A TaskFlow cancellation does not close Agentd admission. The
            // copied lease is also still live, so neither can hide a stale run.
            state.require_effect_ready()?;
            assert!(admitted.lease_expires_at_ms.context("original lease")? > now_ms()?);
        }
        BeforeCall::ReplaceOwner => {
            let replacement = TaskFlowFence::new(
                fixture.identity.agent_id.clone(),
                "replacement-owner",
                2,
                2,
                "replacement-fence",
            )?;
            // The owner API takes its scheduler timestamp explicitly. Advance
            // that timestamp for a legitimate takeover while the old copied
            // lease is still live on this test's wall clock. This isolates
            // exact owner identity from the separate natural-expiry regression.
            let takeover_at = admitted.lease_expires_at_ms.context("original lease")? + 1;
            let replaced = fixture
                .store
                .claim_taskflow_run(&intent.run_id, &replacement, takeover_at, 60_000)
                .await?;
            assert_eq!(replaced.owner_id.as_deref(), Some("replacement-owner"));
            assert_eq!(replaced.generation, Some(2));
            state.require_effect_ready()?;
            assert!(admitted.lease_expires_at_ms.context("original lease")? > now_ms()?);
        }
        BeforeCall::ExpireLease => {
            let expires = admitted.lease_expires_at_ms.context("original lease")?;
            tokio::time::sleep(Duration::from_millis(
                expires.saturating_sub(now_ms()?) + 25,
            ))
            .await;
            assert!(now_ms()? >= expires);
            state.require_effect_ready()?;
        }
    }

    let before = fixture.store.taskflow_run(&intent.run_id).await?;
    let calls = AtomicUsize::new(0);
    let result = guard
        .call_with_current_owner(|| calls.fetch_add(1, Ordering::SeqCst))
        .await;
    if matches!(mutation, BeforeCall::Unchanged) {
        assert_eq!(result, Ok(0));
        assert_eq!(calls.load(Ordering::SeqCst), 1);
    } else {
        assert_eq!(
            result,
            Err(AuthorizedEffectDriverError::BeforeProviderContact)
        );
        assert_eq!(calls.load(Ordering::SeqCst), 0);
    }
    // Gate validation itself is read-only; it cannot repair or requeue a run.
    assert_eq!(fixture.store.taskflow_run(&intent.run_id).await?, before);
    assert_eq!(
        fixture
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt,)
            .await?,
        None
    );
    fixture.store.close().await;
    Ok(())
}

#[tokio::test]
async fn current_owner_calls_downstream_exactly_once() -> anyhow::Result<()> {
    verify_final_call(BeforeCall::Unchanged).await
}

#[tokio::test]
async fn cancelled_taskflow_does_not_call_downstream() -> anyhow::Result<()> {
    verify_final_call(BeforeCall::Cancel).await
}

#[tokio::test]
async fn replaced_taskflow_owner_does_not_call_downstream() -> anyhow::Result<()> {
    verify_final_call(BeforeCall::ReplaceOwner).await
}

#[tokio::test]
async fn naturally_expired_taskflow_lease_does_not_call_downstream() -> anyhow::Result<()> {
    verify_final_call(BeforeCall::ExpireLease).await
}
