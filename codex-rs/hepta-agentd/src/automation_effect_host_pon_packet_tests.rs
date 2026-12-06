//! Real private RPC, signed root, SQLite, FinalUse and sealed fixture coverage.
use super::super::pon_rpc_test_support::ControlHarness;
use super::super::tests::Fixture;
use super::super::tests::effect_intent;
use super::super::tests::hex;
use super::super::tests::prepare_effect;
use super::super::tests::signed_final_use;
use super::*;
use anyhow::Context;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::fs::symlink;

#[path = "automation_effect_host_pon_packet_test_support.rs"]
pub(in crate::automation_effect_host) mod support;
use support::PacketFixture;
use support::confirmed_observation;
use support::rejected_raw;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn packet_rpc_refuses_changed_material_and_keeps_inline_limit_before_final_use()
-> anyhow::Result<()> {
    let fixture = PacketFixture::new().await?;
    let control = fixture.start().await?;
    assert!(
        control
            .client
            .automation_execute_effect(
                fixture.intent.clone(),
                &fixture.bytes,
                fixture.grant.clone(),
                "packet-command".to_string(),
            )
            .await
            .is_err()
    );
    rejected_raw(
        &control,
        crate::AgentdRequest::automation_execute_effect(
            701,
            fixture.base.identity.spawn_generation,
            fixture.intent.clone(),
            hex(&vec![0xa5; crate::MAX_AUTOMATION_EFFECT_WIRE_BYTES + 1]),
            fixture.grant.clone(),
            "packet-command".to_string(),
        ),
    )
    .await?;
    for path in [
        "/accept.packet",
        "../accept.packet",
        "sub/../accept.packet",
        "./accept.packet",
    ] {
        let mut wrong = fixture.packet.clone();
        wrong.relative_path = path.to_string();
        rejected_raw(
            &control,
            crate::AgentdRequest::automation_resume_pon_packet_v1(
                702,
                fixture.base.identity.spawn_generation,
                fixture.intent.clone(),
                wrong,
                fixture.grant.clone(),
                "packet-command".to_string(),
            ),
        )
        .await?;
    }
    for length in [
        0,
        fixture.packet.byte_length - 1,
        codex_hepta_automation::MAX_EFFECT_RECONCILIATION_PAYLOAD_BYTES as u64 + 1,
    ] {
        let mut wrong = fixture.packet.clone();
        wrong.byte_length = length;
        assert!(fixture.resume(&control, wrong).await.is_err());
    }
    let mut wrong = fixture.packet.clone();
    wrong.payload_sha256 = Sha256Digest::for_bytes(b"wrong");
    assert!(fixture.resume(&control, wrong).await.is_err());
    let path = fixture.root.join(&fixture.packet.relative_path);
    let alias = fixture.root.join("alias");
    symlink(&path, &alias)?;
    wrong = fixture.packet.clone();
    wrong.relative_path = "alias".to_string();
    assert!(fixture.resume(&control, wrong).await.is_err());
    fs::remove_file(&alias)?;
    fs::hard_link(&path, &alias)?;
    assert!(
        fixture
            .resume(&control, fixture.packet.clone())
            .await
            .is_err()
    );
    fs::remove_file(alias)?;
    fs::write(&path, vec![0xa4; fixture.bytes.len()])?;
    assert!(
        fixture
            .resume(&control, fixture.packet.clone())
            .await
            .is_err()
    );
    fs::write(
        &path,
        vec![0xa5; codex_hepta_automation::MAX_EFFECT_RECONCILIATION_PAYLOAD_BYTES + 1],
    )?;
    assert!(
        fixture
            .resume(&control, fixture.packet.clone())
            .await
            .is_err()
    );
    fs::write(&path, &fixture.bytes)?;
    let mut foreign = fixture.intent.clone();
    foreign.subject_id.push_str("-other");
    assert!(
        control
            .client
            .automation_resume_pon_packet_v1(
                foreign,
                fixture.packet.clone(),
                fixture.grant.clone(),
                "packet-command".to_string(),
            )
            .await
            .is_err()
    );
    let mut bad_grant = fixture.grant.clone();
    bad_grant.signature[0] ^= 1;
    assert!(
        control
            .client
            .automation_resume_pon_packet_v1(
                fixture.intent.clone(),
                fixture.packet.clone(),
                bad_grant,
                "packet-command".to_string(),
            )
            .await
            .is_err()
    );
    let stale = crate::AgentdClient::new(
        fixture.base.identity.control_socket.clone(),
        fixture.base.identity.agent_id.clone(),
        fixture.base.identity.spawn_generation + 1,
    )?;
    assert!(
        stale
            .automation_resume_pon_packet_v1(
                fixture.intent.clone(),
                fixture.packet.clone(),
                fixture.grant.clone(),
                "packet-command".to_string(),
            )
            .await
            .is_err()
    );
    fixture.no_dispatch().await?;
    let result = fixture.resume(&control, fixture.packet.clone()).await?;
    assert_eq!(
        result.state,
        crate::AutomationEffectReconcileState::Indeterminate
    );
    assert_eq!(fs::read(fixture.root.join("last-payload"))?, fixture.bytes);
    assert_eq!(fs::read(fixture.root.join("dispatches"))?, b"x");
    assert_eq!(fixture.local.host.authority.capacity()?.used_nonces, 1);
    control.shutdown().await?;
    fixture.base.store.close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn packet_rpc_reopens_without_file_and_never_redispatches_original_attempt()
-> anyhow::Result<()> {
    let mut fixture = PacketFixture::new().await?;
    let control = fixture.start().await?;
    let first = fixture.resume(&control, fixture.packet.clone()).await?;
    assert_eq!(
        first.state,
        crate::AutomationEffectReconcileState::Indeterminate
    );
    let before = fixture
        .base
        .store
        .authorized_taskflow_effect_attempt(
            &fixture.intent.run_id,
            &fixture.intent.step_id,
            fixture.intent.attempt,
        )
        .await?
        .context("durable original attempt")?;
    assert_eq!(
        before.wire_payload.as_deref(),
        Some(fixture.bytes.as_slice())
    );
    assert!(before.provider_effect_key.is_some());
    control.shutdown().await?;
    fs::remove_file(fixture.root.join(&fixture.packet.relative_path))?;
    fixture.base.store.close().await;
    fixture.base.store = AutomationStore::open(&fixture.base.identity.layout).await?;
    assert!(matches!(
        AgentdAutomationEffectHost::open(&fixture.base.identity, &fixture.local.config_file),
        Err(AgentdError::Protocol(message)) if message.ends_with(": StateLocked")
    ));
    // The old owner must release its real authority lock before cold reopen.
    drop(fixture.local.host);
    fixture.local.host =
        AgentdAutomationEffectHost::open(&fixture.base.identity, &fixture.local.config_file)?;
    let control = fixture.start().await?;
    assert_eq!(
        fixture.resume(&control, fixture.packet.clone()).await?,
        first
    );
    let lookups = fs::read(fixture.root.join("lookups"))?;
    assert_eq!(lookups, b"x");
    assert!(
        control
            .client
            .automation_resume_pon_packet_v1(
                fixture.intent.clone(),
                fixture.packet.clone(),
                fixture.grant.clone(),
                "wrong-command".to_string(),
            )
            .await
            .is_err()
    );
    let mut wrong = fixture.packet.clone();
    wrong.byte_length -= 1;
    assert!(fixture.resume(&control, wrong).await.is_err());
    assert_eq!(fs::read(fixture.root.join("lookups"))?, lookups);
    fs::write(
        fixture.root.join("observation.json"),
        serde_json::to_vec(&confirmed_observation())?,
    )?;
    let terminal = fixture.resume(&control, fixture.packet.clone()).await?;
    assert_eq!(
        terminal.state,
        crate::AutomationEffectReconcileState::Terminal
    );
    assert_eq!(
        terminal
            .effect
            .as_ref()
            .context("terminal receipt")?
            .observation,
        crate::AutomationEffectObservation::Succeeded
    );
    let durable_terminal = fixture
        .base
        .store
        .read_authorized_taskflow_effect_receipt(&fixture.intent, "packet-command")
        .await?
        .context("verified terminal history")?;
    assert_eq!(
        (durable_terminal.observation, durable_terminal.final_outcome),
        (
            Some(TaskFlowStepObservation::Indeterminate),
            Some(codex_hepta_automation::TaskFlowReconcileOutcome::Succeeded),
        )
    );
    let run = fixture
        .base
        .store
        .taskflow_run(&fixture.intent.run_id)
        .await?;
    assert_eq!(
        run.as_ref().context("terminal run")?.lease_expires_at_ms,
        None
    );
    let lookups = fs::read(fixture.root.join("lookups"))?;
    assert_eq!(
        fixture.resume(&control, fixture.packet.clone()).await?,
        terminal
    );
    assert_eq!(
        fixture
            .base
            .store
            .taskflow_run(&fixture.intent.run_id)
            .await?,
        run
    );
    assert_eq!(
        fixture
            .base
            .store
            .authorized_taskflow_effect_attempt(
                &fixture.intent.run_id,
                &fixture.intent.step_id,
                fixture.intent.attempt,
            )
            .await?,
        Some(before)
    );
    assert_eq!(fs::read(fixture.root.join("lookups"))?, lookups);
    assert_eq!(fs::read(fixture.root.join("dispatches"))?, b"x");
    assert_eq!(fs::read(fixture.root.join("last-payload"))?, fixture.bytes);
    assert_eq!(fixture.local.host.authority.capacity()?.used_nonces, 1);
    control.close_admission()?;
    assert!(
        fixture
            .resume(&control, fixture.packet.clone())
            .await
            .is_err()
    );
    assert_eq!(fs::read(fixture.root.join("lookups"))?, lookups);
    control.shutdown().await?;
    fixture.base.store.close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn packet_rpc_root_requires_signature_opt_in_and_an_unaliased_host_namespace()
-> anyhow::Result<()> {
    let mut fixture = PacketFixture::new().await?;
    let original = fixture.config()?;
    for path in [
        &fixture.base.identity.home_root,
        &fixture.base.identity.run_root,
        &fixture.base.identity.workspace,
    ] {
        let mut changed = original.clone();
        changed["pon_packet_root"] = serde_json::json!(path);
        fixture.write_signed_config(changed)?;
        assert!(matches!(
            AgentdAutomationEffectHost::open(&fixture.base.identity, &fixture.local.config_file),
            Err(AgentdError::Invalid(message))
                if message == "PoN packet root is not canonical or overlaps an Agent namespace"
        ));
    }
    let mut tampered = original.clone();
    tampered["pon_packet_root"] = serde_json::Value::Null;
    fs::write(&fixture.local.config_file, serde_json::to_vec(&tampered)?)?;
    assert!(matches!(
        AgentdAutomationEffectHost::open(&fixture.base.identity, &fixture.local.config_file),
        Err(AgentdError::Invalid(message)) if message == "PoN provider contract digest mismatch"
    ));
    let mut legacy = original;
    legacy
        .as_object_mut()
        .context("host object")?
        .remove("pon_packet_root");
    fixture.write_signed_config(legacy)?;
    drop(fixture.local.host);
    fixture.local.host =
        AgentdAutomationEffectHost::open(&fixture.base.identity, &fixture.local.config_file)?;
    let control = fixture.start().await?;
    assert!(
        !control
            .client
            .capabilities()
            .await?
            .capabilities
            .iter()
            .any(|capability| {
                capability.id == crate::AGENTD_CAPABILITY_AUTOMATION_PON_PACKET_V1
            })
    );
    assert!(
        fixture
            .resume(&control, fixture.packet.clone())
            .await
            .is_err()
    );
    rejected_raw(
        &control,
        crate::AgentdRequest::automation_resume_pon_packet_v1(
            703,
            fixture.base.identity.spawn_generation,
            fixture.intent.clone(),
            fixture.packet.clone(),
            fixture.grant.clone(),
            "packet-command".to_string(),
        ),
    )
    .await?;
    fixture.no_dispatch().await?;
    control.shutdown().await?;
    fixture.base.store.close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn packet_operation_budget_does_not_shorten_native_work_or_bypass_precontact_admission()
-> anyhow::Result<()> {
    let fixture = PacketFixture::new().await?;
    let control = fixture.start().await?;
    assert!(
        fixture
            .local
            .host
            .resume_pon_packet_v1(
                &fixture.base.store,
                &control.state,
                AgentdPonPacketExecutionV1 {
                    intent: &fixture.intent,
                    packet: &fixture.packet,
                    signed_grant: &fixture.grant,
                    command_id: "packet-command",
                    deadline: Instant::now() + Duration::from_secs(1),
                },
            )
            .await
            .is_err()
    );
    fixture.no_dispatch().await?;
    fs::write(fixture.root.join("submit.gated"), b"gate")?;
    let release = async {
        tokio::time::timeout(Duration::from_secs(2), async {
            while !fixture.root.join("dispatches").try_exists()? {
                tokio::time::sleep(Duration::from_millis(2)).await;
            }
            Ok::<(), std::io::Error>(())
        })
        .await??;
        // The original 2s frame bound must not cancel a correctly admitted
        // provider operation. The provider's own original 5s bound still holds.
        tokio::time::sleep(Duration::from_millis(2100)).await;
        fs::write(fixture.root.join("submit.release"), b"release")?;
        Ok::<(), anyhow::Error>(())
    };
    let (result, released) =
        tokio::join!(fixture.resume(&control, fixture.packet.clone()), release);
    released?;
    assert_eq!(
        result?.state,
        crate::AutomationEffectReconcileState::Indeterminate
    );
    assert_eq!(fs::read(fixture.root.join("dispatches"))?, b"x");
    control.shutdown().await?;
    fixture.base.store.close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn packet_reference_cannot_bypass_a_revoked_final_use_grant() -> anyhow::Result<()> {
    let fixture = PacketFixture::new().await?;
    let config = fixture.config()?;
    let revocations = PathBuf::from(
        config["final_use_revocations_file"]
            .as_str()
            .context("revocation path")?,
    );
    let mut head: FinalUseRevocations = serde_json::from_slice(&fs::read(&revocations)?)?;
    head.revision += 1;
    head.revoked_grant_ids
        .insert(fixture.grant.grant.grant_id.clone());
    fs::write(revocations, serde_json::to_vec(&head)?)?;
    let control = fixture.start().await?;
    assert!(
        fixture
            .resume(&control, fixture.packet.clone())
            .await
            .is_err()
    );
    fixture.no_dispatch().await?;
    control.shutdown().await?;
    fixture.base.store.close().await;
    Ok(())
}
