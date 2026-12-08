//! Completed receipts authorize observation without reopening execution leases.
use super::pon_host_tests::local_host;
use super::pon_host_tests::now_ms;
use super::tests::Fixture;
use super::tests::WIRE;
use super::tests::effect_intent;
use super::tests::prepare_effect;
use super::tests::signed_final_use;
use super::*;
use anyhow::Context;
use codex_hepta_automation::TaskFlowCommand;
use codex_hepta_automation::TaskFlowReconcileOutcome;
use codex_hepta_automation::TaskFlowRunState;
use codex_hepta_automation::TaskFlowTransition;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn terminal_chain_read_keeps_exact_receipt_and_does_not_restore_execution_authority()
-> anyhow::Result<()> {
    for outcome in [
        AuthorizedEffectOutcome::Succeeded,
        AuthorizedEffectOutcome::Failed,
    ] {
        let fixture = Fixture::new().await?;
        let now = now_ms()?;
        let scope = Sha256Digest::for_bytes(b"pon-terminal-scope");
        let intent = effect_intent(&scope);
        let fence = prepare_effect(&fixture, now, &intent).await?;
        let local = local_host(&fixture, &scope)?;
        let grant = signed_final_use(&intent, now, &local.final_use_signer)?;
        local
            .host
            .execute(
                &fixture.store,
                &intent,
                WIRE,
                &grant,
                "pon-command",
                now + 5,
            )
            .await?;
        let recovered = fixture
            .store
            .recover_authorized_taskflow_effect(
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
                &fence,
                AuthorizedEffectRecovery::Observed(AuthorizedEffectProviderReceipt {
                    outcome,
                    receipt_digest: Sha256Digest::for_bytes(b"fixture-terminal-evidence"),
                }),
                now + 6,
            )
            .await?;
        let AuthorizedEffectRecoveryResult::Observed(receipt) = recovered else {
            anyhow::bail!("expected terminal fixture receipt");
        };
        let run = fixture
            .store
            .taskflow_run(&intent.run_id)
            .await?
            .context("terminal run")?;
        assert_eq!(run.lease_expires_at_ms, None);
        assert_eq!(run.owner_id, None);
        assert_eq!(
            run.state,
            match outcome {
                AuthorizedEffectOutcome::Succeeded => TaskFlowRunState::Succeeded,
                AuthorizedEffectOutcome::Failed => TaskFlowRunState::Failed,
                AuthorizedEffectOutcome::Indeterminate => unreachable!(),
            }
        );
        let pending = fixture
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
            .await?
            .context("terminal attempt")?;
        let read_receipt = fixture
            .store
            .read_terminal_authorized_taskflow_effect_receipt(
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
            )
            .await?;
        assert_eq!(read_receipt, Some(receipt.clone()));
        // The old execution lease has expired and completion cleared it. The
        // query may read the bound terminal evidence but may not renew authority.
        let snapshot = local
            .host
            .observe_chain_v1(
                &fixture.store,
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
                now + 60_002,
            )
            .await?;
        assert_eq!(snapshot.observation, None);
        assert_eq!(
            fixture.store.taskflow_run(&intent.run_id).await?,
            Some(run.clone())
        );
        assert_eq!(fixture.store.authorized_taskflow_effect_attempt(
            &intent.run_id, &intent.step_id, intent.attempt,
        ).await?, Some(pending));
        assert_eq!(
            fixture
                .store
                .read_terminal_authorized_taskflow_effect_receipt(
                    &intent.run_id,
                    &intent.step_id,
                    intent.attempt,
                )
                .await?,
            Some(receipt)
        );
        assert!(local.host.current_fence(&run, now + 60_002).is_err());
        assert!(
            local
                .host
                .reconcile(
                    &fixture.store,
                    &intent.run_id,
                    &intent.step_id,
                    intent.attempt,
                    now + 60_002,
                )
                .await
                .is_err()
        );
        assert!(
            local
                .host
                .execute(
                    &fixture.store,
                    &intent,
                    WIRE,
                    &grant,
                    "different-command",
                    now + 60_002,
                )
                .await
                .is_err()
        );

        let mut wrong_destination = local.host.clone();
        wrong_destination.destination_id = "provider:other".to_string();
        let mut wrong_provider = local.host.clone();
        wrong_provider.provider_scope = "provider/other".to_string();
        let mut wrong_owner = local.host.clone();
        wrong_owner.agent_id =
            codex_hepta_contracts::AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c99")?;
        for invalid in [wrong_destination, wrong_provider, wrong_owner] {
            assert!(matches!(
                invalid
                    .observe_chain_v1(
                        &fixture.store,
                        &intent.run_id,
                        &intent.step_id,
                        intent.attempt,
                        now + 60_002,
                    )
                    .await,
                Err(AgentdError::GenerationFenced(_))
            ));
        }
        assert!(
            local
                .host
                .observe_chain_v1(
                    &fixture.store,
                    &intent.run_id,
                    &intent.step_id,
                    intent.attempt + 1,
                    now + 60_002,
                )
                .await
                .is_err()
        );
        fixture.store.close().await;
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn terminal_run_without_matching_provider_receipt_cannot_query_chain() -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let now = now_ms()?;
    let scope = Sha256Digest::for_bytes(b"pon-no-terminal-evidence");
    let intent = effect_intent(&scope);
    let fence = prepare_effect(&fixture, now, &intent).await?;
    let local = local_host(&fixture, &scope)?;
    let grant = signed_final_use(&intent, now, &local.final_use_signer)?;
    local
        .host
        .execute(
            &fixture.store,
            &intent,
            WIRE,
            &grant,
            "pon-command",
            now + 5,
        )
        .await?;
    let run = fixture
        .store
        .taskflow_run(&intent.run_id)
        .await?
        .context("uncertain run")?;
    fixture
        .store
        .apply_taskflow_command(&TaskFlowCommand::new(
            &intent.run_id,
            "external-run-reconciliation",
            fence,
            run.revision,
            TaskFlowTransition::Reconcile {
                receipt_digest: Sha256Digest::for_bytes(b"run-only-reconciliation"),
                outcome: TaskFlowReconcileOutcome::Succeeded,
            },
            now + 6,
        )?)
        .await?;
    assert_eq!(
        fixture
            .store
            .read_terminal_authorized_taskflow_effect_receipt(
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
            )
            .await?,
        None
    );
    assert!(matches!(
        local
            .host
            .observe_chain_v1(
                &fixture.store,
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
                now + 7,
            )
            .await,
        Err(AgentdError::GenerationFenced(_))
    ));
    fixture.store.close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn chain_query_rejects_owner_state_change_during_native_observation() -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let now = now_ms()?;
    let scope = Sha256Digest::for_bytes(b"pon-in-flight-state-change");
    let intent = effect_intent(&scope);
    let fence = prepare_effect(&fixture, now, &intent).await?;
    let local = local_host(&fixture, &scope)?;
    let grant = signed_final_use(&intent, now, &local.final_use_signer)?;
    local
        .host
        .execute(
            &fixture.store,
            &intent,
            WIRE,
            &grant,
            "pon-command",
            now + 5,
        )
        .await?;
    let pending = fixture
        .store
        .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
        .await?;
    let AgentdProviderEffectAdapter::Pon(adapter) = &local.host.adapter else {
        anyhow::bail!("expected native fixture");
    };
    fs::write(adapter.store.join("query.gated"), b"")?;
    let query = local.host.observe_chain_v1(
        &fixture.store,
        &intent.run_id,
        &intent.step_id,
        intent.attempt,
        now + 6,
    );
    let mutate = async {
        tokio::time::timeout(Duration::from_secs(2), async {
            while !adapter.store.join("query.started").exists() {
                tokio::time::sleep(Duration::from_millis(1)).await;
            }
        })
        .await
        .context("native query did not enter its gate")?;
        let run = fixture
            .store
            .taskflow_run(&intent.run_id)
            .await?
            .context("active run")?;
        let command = TaskFlowCommand::new(
            &intent.run_id,
            "cancel-during-chain-query",
            fence,
            run.revision,
            TaskFlowTransition::Cancel {
                reason: "owner-cancel".to_string(),
            },
            now + 7,
        )?;
        let result = fixture.store.apply_taskflow_command(&command).await;
        fs::write(adapter.store.join("query.release"), b"")?;
        result?;
        anyhow::Ok(())
    };
    let (observed, mutated) = tokio::join!(query, mutate);
    mutated?;
    assert!(matches!(observed, Err(AgentdError::GenerationFenced(_))));
    assert_eq!(
        fixture
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt,)
            .await?,
        pending
    );
    fixture.store.close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn chain_rpc_rejects_generation_that_loses_admission_during_native_query()
-> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let now = now_ms()?;
    let scope = Sha256Digest::for_bytes(b"pon-rpc-generation-change");
    let intent = effect_intent(&scope);
    prepare_effect(&fixture, now, &intent).await?;
    let local = local_host(&fixture, &scope)?;
    let grant = signed_final_use(&intent, now, &local.final_use_signer)?;
    local
        .host
        .execute(
            &fixture.store,
            &intent,
            WIRE,
            &grant,
            "pon-command",
            now + 5,
        )
        .await?;
    let control =
        super::pon_rpc_test_support::ControlHarness::start(&fixture, local.host.clone()).await?;
    let AgentdProviderEffectAdapter::Pon(adapter) = &local.host.adapter else {
        anyhow::bail!("expected native fixture");
    };
    fs::write(adapter.store.join("query.gated"), b"")?;
    let query = control.client.automation_observe_effect_chain_v1(
        intent.run_id.clone(),
        intent.step_id.clone(),
        intent.attempt,
    );
    let drain = async {
        tokio::time::timeout(Duration::from_secs(2), async {
            while !adapter.store.join("query.started").exists() {
                tokio::time::sleep(Duration::from_millis(1)).await;
            }
        })
        .await
        .context("RPC native query did not enter its gate")?;
        let transition = fixture.registry.compare_and_transition(
            &fixture.identity.agent_id,
            fixture.identity.spawn_generation + 1,
            codex_hepta_fleet::AgentLifecycle::Draining,
        );
        fs::write(adapter.store.join("query.release"), b"")?;
        transition?;
        anyhow::Ok(())
    };
    let (observed, drained) = tokio::join!(query, drain);
    drained?;
    let error = observed.expect_err("a drained generation must not publish Chain observations");
    assert!(matches!(error, AgentdError::Protocol(message)
        if message.contains("automation control is unavailable until")));
    control.shutdown().await?;
    fixture.store.close().await;
    Ok(())
}
