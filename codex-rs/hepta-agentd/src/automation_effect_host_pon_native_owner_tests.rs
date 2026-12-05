//! Native Chain qualification through the signed current Agentd effect owner.
use super::super::super::AgentdAutomationEffectHost;
use super::super::super::pon_host_tests::configured_host_with_packet_root;
use super::super::super::pon_host_tests::now_ms;
use super::super::super::pon_rpc_test_support::ControlHarness;
use super::super::super::tests::Fixture;
use super::super::super::tests::effect_intent;
use super::super::super::tests::prepare_effect;
use super::super::super::tests::signed_final_use;
use super::*;
use anyhow::Context;
use codex_hepta_agent_protocol::AutomationEffectChainObservationV3;
use codex_hepta_agent_protocol::AutomationEffectObservation;
use codex_hepta_automation::AuthorizedEffectIntent;
use codex_hepta_automation::AuthorizedEffectPending;
use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::TaskFlowRun;
use codex_hepta_automation::TaskFlowRunState;
use codex_hepta_automation::TaskFlowStepObservation;
use codex_hepta_automation::TaskFlowStepReceipt;

async fn read_without_changing_terminal_state(
    client: &crate::AgentdClient,
    fixture: &Fixture,
    intent: &AuthorizedEffectIntent,
    expected_run: &TaskFlowRun,
    expected_pending: &AuthorizedEffectPending,
    expected_receipt: &TaskFlowStepReceipt,
) -> anyhow::Result<AutomationEffectChainObservationV3> {
    let snapshot = client
        .automation_observe_effect_chain_v1(
            intent.run_id.clone(),
            intent.step_id.clone(),
            intent.attempt,
        )
        .await?;
    assert_eq!(snapshot.run_id, intent.run_id);
    assert_eq!(snapshot.step_id, intent.step_id);
    assert_eq!(snapshot.attempt, intent.attempt);
    assert_eq!(
        fixture.store.taskflow_run(&intent.run_id).await?,
        Some(expected_run.clone())
    );
    assert_eq!(
        fixture
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt,)
            .await?,
        Some(expected_pending.clone())
    );
    assert_eq!(
        fixture
            .store
            .read_terminal_authorized_taskflow_effect_receipt(
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
            )
            .await?,
        Some(expected_receipt.clone())
    );
    snapshot
        .observation
        .context("missing native owner Chain observation")
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires the exact Chain release binary; mandatory in the paired native CI lane"]
async fn real_chain_current_owner_recovers_terminal_read_and_tracks_confirm_reorg()
-> anyhow::Result<()> {
    run_current_owner_pair(ChainSourceSet::Delivery).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires an audited context/environment Chain release binary; mandatory in paired native CI"]
async fn real_chain_current_owner_context_environment_pair() -> anyhow::Result<()> {
    run_current_owner_pair(ChainSourceSet::ContextEnvironment).await
}

async fn run_current_owner_pair(source_set: ChainSourceSet) -> anyhow::Result<()> {
    let source = std::env::var("HEPTA_PON_CHAIN_SOURCE")?;
    source_set.require_source(&source)?;
    let binary = PathBuf::from(std::env::var("HEPTA_PON_CHAIN_BINARY")?).canonicalize()?;
    let digest = Sha256Digest::parse(std::env::var("HEPTA_PON_CHAIN_SHA256")?)
        .map_err(anyhow::Error::msg)?;
    anyhow::ensure!(
        Sha256Digest::for_bytes(&fs::read(&binary)?) == digest,
        "exact Chain binary hash mismatch"
    );
    let genesis_time = SystemTime::now()
        .duration_since(UNIX_EPOCH)?
        .as_secs()
        .checked_sub(3600)
        .context("fixture clock")?;
    for backend in ["legacy-v2", "authenticated-v1"] {
        let temp = tempfile::tempdir()?;
        let root = temp.path().canonicalize()?;
        let receiver = root.join("owner-receiver");
        let alternate = root.join("alternate");
        let chain = Chain {
            binary: binary.clone(),
            digest: digest.clone(),
            genesis_time,
            backend,
        };
        chain.call("status", &receiver, &[]).await?;
        chain.call("status", &alternate, &[]).await?;
        let wire = chain
            .packet(
                "make",
                &receiver,
                &root.join("owner.packet"),
                genesis_time + 10,
            )
            .await?;
        let mut fixture = Fixture::new().await?;
        let scope = Sha256Digest::for_bytes(b"native-owner-pair-scope");
        let mut intent = effect_intent(&scope);
        intent.payload_digest = Sha256Digest::for_bytes(&wire);
        let now = now_ms()?;
        prepare_effect(&fixture, now, &intent).await?;
        let configured = configured_host_with_packet_root(
            &fixture,
            &scope,
            chain.adapter(receiver.clone()),
            /*native*/ None,
            Some(&root),
        )?;
        let grant = signed_final_use(&intent, now, &configured.final_use_signer)?;
        let control = ControlHarness::start(&fixture, configured.host.clone()).await?;
        assert!(wire.len() > crate::MAX_AUTOMATION_EFFECT_WIRE_BYTES);
        assert!(
            control
                .client
                .automation_execute_effect(
                    intent.clone(),
                    &wire,
                    grant.clone(),
                    "native-owner-submit".to_string(),
                )
                .await
                .is_err()
        );
        let rpc_result = control
            .client
            .automation_resume_pon_packet_v1(
                intent.clone(),
                crate::AutomationPonPacketV1 {
                    relative_path: "owner.packet".to_string(),
                    byte_length: wire.len() as u64,
                    payload_sha256: intent.payload_digest.clone(),
                },
                grant.clone(),
                "native-owner-submit".to_string(),
            )
            .await?;
        assert_eq!(
            rpc_result.state,
            crate::AutomationEffectReconcileState::Terminal
        );
        let rpc_receipt = rpc_result
            .effect
            .context("terminal native packet receipt")?;
        assert_eq!(
            rpc_receipt.observation,
            AutomationEffectObservation::Succeeded
        );
        let receipt = fixture
            .store
            .read_terminal_authorized_taskflow_effect_receipt(
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
            )
            .await?
            .context("terminal provider receipt after RPC dispatch")?;
        assert_eq!(rpc_receipt.receipt_digest, receipt.receipt_digest);
        assert_eq!(rpc_receipt.event_seq, receipt.event_seq);
        assert_eq!(
            receipt.observation,
            Some(TaskFlowStepObservation::Succeeded)
        );
        let terminal_run = fixture
            .store
            .taskflow_run(&intent.run_id)
            .await?
            .context("terminal run")?;
        assert_eq!(terminal_run.state, TaskFlowRunState::Succeeded);
        assert_eq!(terminal_run.lease_expires_at_ms, None);
        assert_eq!(terminal_run.owner_id, None);
        let terminal_pending = fixture
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
            .await?
            .context("durable native attempt")?;
        assert_eq!(
            terminal_pending.wire_payload.as_deref(),
            Some(wire.as_slice())
        );
        let key = ProviderEffectKey::for_operation(
            "provider/fixture-v1",
            &intent.run_id,
            &intent.step_id,
        )
        .map_err(|error| anyhow::anyhow!("{error:?}"))?;
        assert_eq!(terminal_pending.provider_effect_key.as_ref(), Some(&key));
        let provider_intent = ProviderEffectIntent::new(key, intent.payload_digest.clone());

        // Reopen both actual owners. Only the persisted packet is available to
        // the Chain query; the RPC input contains no payload or executable.
        let config_file = configured.config_file.clone();
        control.shutdown().await?;
        fs::remove_file(root.join("owner.packet"))?;
        drop(configured);
        fixture.store.close().await;
        fixture.store = AutomationStore::open(&fixture.identity.layout).await?;
        let host = AgentdAutomationEffectHost::open(&fixture.identity, &config_file)?;
        let query_at_ms = now + 60_002;
        assert!(host.current_fence(&terminal_run, query_at_ms).is_err());
        let control = ControlHarness::start(&fixture, host.clone()).await?;
        let stale = crate::AgentdClient::new(
            fixture.identity.control_socket.clone(),
            fixture.identity.agent_id.clone(),
            fixture.identity.spawn_generation + 1,
        )?;
        assert!(
            stale
                .automation_observe_effect_chain_v1(
                    intent.run_id.clone(),
                    intent.step_id.clone(),
                    intent.attempt,
                )
                .await
                .is_err()
        );
        assert!(
            control
                .client
                .automation_observe_effect_chain_v1(
                    intent.run_id.clone(),
                    intent.step_id.clone(),
                    intent.attempt + 1,
                )
                .await
                .is_err()
        );
        let included = read_without_changing_terminal_state(
            &control.client,
            &fixture,
            &intent,
            &terminal_run,
            &terminal_pending,
            &receipt,
        )
        .await?;
        assert!(included.stored_exact && included.active_chain_member);
        assert_eq!(included.active_depth, Some(0));
        assert!(!included.confirmation_policy_satisfied);
        assert_eq!(included.provider_effect_key, provider_intent.key);
        assert_eq!(included.payload_sha256, provider_intent.payload_sha256);

        chain
            .packet(
                "mine",
                &receiver,
                &root.join("owner-second.packet"),
                genesis_time + 20,
            )
            .await?;
        let confirmed = read_without_changing_terminal_state(
            &control.client,
            &fixture,
            &intent,
            &terminal_run,
            &terminal_pending,
            &receipt,
        )
        .await?;
        assert_eq!(confirmed.active_depth, Some(1));
        assert!(confirmed.confirmation_policy_satisfied);
        assert!(!confirmed.finality_authority && !confirmed.execution_authority);
        assert!(confirmed.owner_generation > included.owner_generation);

        let adapter = chain.adapter(receiver);
        for height in 1..=3u64 {
            let wire = chain
                .packet(
                    "mine",
                    &alternate,
                    &root.join(format!("owner-fork-{height}.packet")),
                    genesis_time + height * 10 + 1,
                )
                .await?;
            let key = ProviderEffectKey::for_operation(
                "pon-native-owner-fork",
                backend,
                &format!("block-{height}"),
            )
            .map_err(|error| anyhow::anyhow!("{error:?}"))?;
            let intent = ProviderEffectIntent::new(key, Sha256Digest::for_bytes(&wire));
            let adapter = adapter.clone();
            let dispatched =
                tokio::task::spawn_blocking(move || adapter.dispatch_blocking(intent, wire))
                    .await?;
            assert!(matches!(dispatched, ProviderEffectDispatch::Ack(_)));
        }
        let orphaned = read_without_changing_terminal_state(
            &control.client,
            &fixture,
            &intent,
            &terminal_run,
            &terminal_pending,
            &receipt,
        )
        .await?;
        assert!(orphaned.stored_exact && !orphaned.active_chain_member);
        assert_eq!(orphaned.active_depth, None);
        assert_eq!(orphaned.active_work_depth_hex, None);
        assert!(!orphaned.confirmation_policy_satisfied);
        assert!(orphaned.owner_generation > confirmed.owner_generation);
        let recovered =
            tokio::task::spawn_blocking(move || adapter.lookup_blocking(provider_intent, wire))
                .await?;
        assert!(matches!(recovered, ProviderEffectLookup::Ack(_)));
        assert!(
            host.reconcile(
                &fixture.store,
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
                query_at_ms,
            )
            .await
            .is_err()
        );
        assert!(
            host.execute(
                &fixture.store,
                &intent,
                terminal_pending.wire_payload.as_deref().context("wire")?,
                &grant,
                "new-command-after-completion",
                query_at_ms,
            )
            .await
            .is_err()
        );
        control.close_admission()?;
        assert!(
            control
                .client
                .automation_observe_effect_chain_v1(
                    intent.run_id.clone(),
                    intent.step_id.clone(),
                    intent.attempt,
                )
                .await
                .is_err()
        );
        control.shutdown().await?;
        println!(
            "PON_NATIVE_OWNER_PAIR {}",
            serde_json::json!({
                "chain_source":source, "binary_sha256":digest.as_str(), "backend":backend,
                "included":included, "confirmed":confirmed, "orphaned":orphaned,
                "signed_current_owner_dispatch":true, "private_store_reopened":true,
                "actual_control_rpc":true, "app_server_startup_qualified":false,
                "terminal_receipt_unchanged":true, "execution_lease_not_restored":true,
                "actual_model_installation_verified":false, "independent_operators":false,
                "production_activation":false,
            })
        );
        fixture.store.close().await;
    }
    Ok(())
}
