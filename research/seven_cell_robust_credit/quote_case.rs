// Inserted in the existing unit-test module with its original provider registration.
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn quote_authorized_readback() -> anyhow::Result<()> {
    let port: u16 = std::env::var("HEPTA_QUOTE_PORT")?.parse()?;
    let directory = std::path::PathBuf::from(std::env::var("HEPTA_QUOTE_OUTPUT")?);
    let provider = format!("http://127.0.0.1:{port}");
    let mut correct = 0;
    for (i, (row, expected)) in [(0, 13), (3, 43), (3, 13), (7, 19)].into_iter().enumerate() {
        let mut fixture = Fixture::new().await?;
        let now_ms = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
        let scope = Sha256Digest::for_bytes(b"provider-fixture-scope");
        let wire = serde_json::to_vec(&serde_json::json!({
            "id": i, "jsonrpc": "2.0", "method": "tools/call",
            "params": {"name":"quote", "arguments":{"row":row}}
        }))?;
        let intent = AuthorizedEffectIntent {
            run_id: format!("quote-catalogue-{i}"),
            payload_digest: Sha256Digest::for_bytes(&wire),
            ..effect_intent(&scope)
        };
        prepare_effect(&fixture, now_ms, &intent).await?;
        let key = ProviderEffectKey::for_operation(
            "provider/fixture-v1",
            &intent.run_id,
            &intent.step_id,
        )
        .map_err(|e| anyhow::anyhow!("quote key: {e:?}"))?;
        // REGISTER_PROVIDER
        let grant = signed_final_use(&intent, now_ms, &final_use_signer)?;
        let cmd = format!("quote-call-{i}");
        let first = host
            .execute(&fixture.store, &intent, &wire, &grant, &cmd, now_ms + 5)
            .await
            .context("authorized quote")?;
        let lost = i == 1 || i == 3;
        let expected_observation = if lost {
            TaskFlowStepObservation::Indeterminate
        } else {
            TaskFlowStepObservation::Succeeded
        };
        assert_eq!(first.observation, Some(expected_observation));
        drop(host);
        drop(fixture.store);
        fixture.store = AutomationStore::open(&fixture.identity.layout).await?;
        let reopened = AgentdAutomationEffectHost::open(&fixture.identity, &host_file)?;
        let settled = if lost {
            if i == 3 {
                let still = reopened
                    .reconcile(
                        &fixture.store,
                        &intent.run_id,
                        &intent.step_id,
                        intent.attempt,
                        now_ms + 6,
                    )
                    .await?;
                assert!(matches!(
                    still,
                    AgentdAutomationEffectReconcileOutcome::Indeterminate
                ));
            }
            let status = reopened
                .reconcile(
                    &fixture.store,
                    &intent.run_id,
                    &intent.step_id,
                    intent.attempt,
                    now_ms + 7,
                )
                .await
                .context("quote reconciliation")?;
            let AgentdAutomationEffectReconcileOutcome::Observed(done) = status else {
                anyhow::bail!("quote did not settle");
            };
            assert_eq!(
                done.final_outcome,
                Some(codex_hepta_automation::TaskFlowReconcileOutcome::Succeeded)
            );
            *done
        } else {
            first
        };
        let observed = fs::read(directory.join(format!("result-{i}")))?;
        let answer: serde_json::Value = serde_json::from_slice(&observed)?;
        assert_eq!(answer["key"], key.as_str());
        assert_eq!(answer["payload"], intent.payload_digest.as_str());
        let actual = answer["units"].as_i64().context("quote units")?;
        let ack = ProviderEffectAck::new(
            key,
            intent.payload_digest.clone(),
            Sha256Digest::for_bytes(&observed),
            ProviderEffectAckStatus::Completed,
        );
        let required = if lost {
            terminal_receipt_from_ack(&ack).context("missing lookup receipt")?
        } else {
            receipt_from_dispatch(&ProviderEffectDispatch::Ack(ack))
        };
        assert_eq!(
            settled.receipt_digest.as_ref(),
            Some(&required.receipt_digest)
        );
        assert_eq!(settled.payload_digest, intent.payload_digest);
        let replay = reopened
            .execute(&fixture.store, &intent, &wire, &grant, &cmd, now_ms + 8)
            .await
            .context("terminal safe read")?;
        assert_eq!(replay.receipt_digest, settled.receipt_digest);
        assert_eq!(replay.event_seq, settled.event_seq);
        assert_eq!(reopened.authority.capacity()?.used_nonces, 1);
        correct += usize::from(actual == expected);
        assert_eq!(actual == expected, i != 2);
    }
    assert_eq!(correct, 3);
    Ok(())
}
