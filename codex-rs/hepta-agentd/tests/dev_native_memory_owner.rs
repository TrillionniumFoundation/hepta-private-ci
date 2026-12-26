#![cfg(any(target_os = "linux", target_os = "macos"))]

// Inputs are explicitly synthetic records. This suite does not create a live
// observation or prove external-user permission, teacher truth, Replay or cost.
#[path = "support/dev_memory_failure_observation.rs"]
mod failure_observation;
#[path = "support/dev_native_memory_owner_fixture.rs"]
mod owner_fixture;
#[path = "../src/dev_memory_owner_protocol.rs"]
mod protocol;
#[path = "support/dev_native_record_input.rs"]
mod record_input;
mod support;

use pretty_assertions::assert_eq;
use std::time::Duration;
use std::time::Instant;

use anyhow::Context;
use codex_hepta_agentd::MemoryFederationCapabilityId;
use codex_hepta_agentd::MemoryFederationScopeKind;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveRecoveryAnchor;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::StableMemoryId;
use codex_hepta_supervisor::AgentCommand;
use owner_fixture::OwnerFixture;
use protocol::Mutation;
use protocol::Phase;
use serde_json::Value;
use support::fleet::AgentFixture;
use support::fleet::FleetHarness;
use support::fleet::agentd_binary;

async fn initial_cut(agent: &AgentFixture) -> anyhow::Result<CognitiveRecoveryAnchor> {
    let store = CognitiveStore::open(&agent.layout).await?;
    let cut = store.recovery_anchor().await?;
    store.close().await;
    Ok(cut)
}

fn stop_agent(fleet: &mut FleetHarness, agent: &AgentFixture) -> anyhow::Result<()> {
    if fleet
        .supervisor
        .snapshot(&agent.agent_id)
        .is_none_or(|value| !value.active)
    {
        return Ok(());
    }
    fleet.supervisor.kill(&agent.agent_id)?;
    let deadline = Instant::now() + Duration::from_secs(5);
    loop {
        fleet.supervisor.tick(Instant::now());
        if fleet
            .supervisor
            .snapshot(&agent.agent_id)
            .is_none_or(|value| !value.active)
        {
            return Ok(());
        }
        anyhow::ensure!(Instant::now() < deadline, "actual Agentd did not stop");
        std::thread::sleep(Duration::from_millis(10));
    }
}

fn start_owned(
    fleet: &mut FleetHarness,
    agent: &AgentFixture,
    owner: &OwnerFixture,
) -> anyhow::Result<()> {
    let command = AgentCommand::new(
        agentd_binary()?,
        vec![
            "--dev-memory-owner-file".into(),
            owner.descriptor.as_os_str().to_owned(),
        ],
    )?;
    fleet
        .supervisor
        .start(&agent.agent_id, command, Instant::now())?;
    Ok(())
}

#[tokio::test]
async fn dev_native_memory_default_off_keeps_original_store() -> anyhow::Result<()> {
    let mut fleet = FleetHarness::new()?;
    let agent = fleet.register("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c21", "default-off")?;
    let before = initial_cut(&agent).await?;
    fleet.start(&agent)?;
    let (client, _) = fleet.wait_ready(&agent, /*generation*/ 1).await?;
    assert!(
        client
            .remember_dev_native_record(record_input::record(&agent.agent_id, "default-off")?)
            .await
            .is_err()
    );
    assert!(client.health().await?.ready);
    stop_agent(&mut fleet, &agent)?;
    let store = CognitiveStore::open(&agent.layout).await?;
    assert_eq!(store.recovery_anchor().await?, before);
    store.close().await;
    Ok(())
}

fn require_stored(
    record: &Value,
    expected: &str,
    agent: &AgentId,
) -> anyhow::Result<StableMemoryId> {
    assert_eq!(
        record["profile"],
        "hepta.dev.owner-approved-native-record.v1"
    );
    let mutation = &record["mutation"];
    let memory = &mutation["write"]["memory"];
    assert_eq!(memory["content"], expected);
    assert_eq!(
        memory["content_sha256"],
        Sha256Digest::for_bytes(expected.as_bytes()).as_str()
    );
    assert_eq!(memory["verification"], "provisional");
    assert_eq!(memory["scope"]["scope"], "agent_private");
    assert_eq!(memory["id"]["revision"], 1);
    assert_eq!(
        memory["citations"]
            .as_array()
            .context("actual citations")?
            .len(),
        1
    );
    assert_eq!(mutation["owner_agent_id"], agent.as_str());
    assert_eq!(mutation["generation"], 1);
    assert_eq!(mutation["external_effect"], false);
    assert_eq!(mutation["write"]["projection"]["entity_count"], 0);
    assert_eq!(mutation["write"]["projection"]["relation_count"], 0);
    StableMemoryId::parse(
        memory["id"]["memory_id"]
            .as_str()
            .context("actual memory id")?,
    )
    .map_err(anyhow::Error::msg)
}

#[tokio::test]
#[ignore = "explicit hosted root-owner/ordinary-client fixture; execute once from the frozen test binary"]
async fn dev_native_memory_real_owner_serializes_writes_and_revokes() -> anyhow::Result<()> {
    let mut fleet = FleetHarness::new()?;
    let agent = fleet.register("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c22", "owned-memory")?;
    let before = initial_cut(&agent).await?;
    let mut owner = OwnerFixture::start(&agent.agent_id, &before)?;
    for name in ["signing.key", "owner.json", "current.json"] {
        let error = std::fs::read(owner.private_root.join(name))
            .err()
            .context("private owner bytes were readable")?;
        assert_eq!(error.kind(), std::io::ErrorKind::PermissionDenied);
    }
    start_owned(&mut fleet, &agent, &owner)?;
    let (client, _) = fleet.wait_ready(&agent, /*generation*/ 1).await?;
    let boot = owner.current().await?;
    assert_eq!(boot.phase, Phase::Ready);
    assert_eq!(boot.revision, 3);
    assert_eq!(
        boot.last_ack
            .as_ref()
            .context("bootstrap Ack")?
            .pending
            .kind,
        Mutation::Bootstrap
    );
    if let Ok(extra) = CognitiveStore::open(&agent.layout).await {
        extra.close().await;
        anyhow::bail!("other same-database writer was admitted while exclusive owner is live");
    }
    let other = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c23")?;
    let grant = client
        .memory_federation_grant(
            other,
            MemoryFederationScopeKind::AgentPrivate,
            /*lifetime_seconds*/ 60,
        )
        .await;
    let revoke = client
        .memory_federation_revoke(
            MemoryFederationCapabilityId::parse(format!("federation:v1:{}", "11".repeat(32)))
                .map_err(anyhow::Error::msg)?,
        )
        .await;
    for result in [grant, revoke] {
        assert!(
            result
                .err()
                .context("federation writer bypass accepted")?
                .to_string()
                .contains("federation mutation is unavailable with the dev native Memory owner")
        );
    }
    assert_eq!(owner.current().await?, boot);
    let first = record_input::record(&agent.agent_id, "first")?;
    let second = record_input::record(&agent.agent_id, "second")?;
    let (first_result, second_result) = tokio::join!(
        client.remember_dev_native_record(first.clone()),
        client.remember_dev_native_record(second.clone())
    );
    if first_result.is_err() || second_result.is_err() {
        failure_observation::retain(
            &mut fleet,
            &agent,
            &mut owner,
            [&first_result, &second_result],
            [&first, &second],
        )
        .await;
    }
    let stored = [first_result?, second_result?];
    let ids = [
        require_stored(&stored[0], &first, &agent.agent_id)?,
        require_stored(&stored[1], &second, &agent.agent_id)?,
    ];
    assert_ne!(ids[0], ids[1]);
    let current = owner.current().await?;
    assert_eq!(current.phase, Phase::Ready);
    assert_eq!(current.revision, 7);
    let last = current.last_ack.as_ref().context("actual write Ack")?;
    assert_eq!(last.pending.kind, Mutation::RememberNativeRecord);
    let acknowledged = last
        .mutation_receipt_digest
        .as_ref()
        .context("write receipt digest missing")?;
    let cut_value = serde_json::to_value(&current.cut)?;
    assert!(
        stored
            .iter()
            .any(|value| value["mutation"]["receipt_sha256"] == acknowledged.as_str())
    );
    assert!(stored.iter().any(|value| value["cut"] == cut_value));
    client
        .cognitive_context("Synthetic".to_string(), /*limit*/ 4)
        .await?;
    assert_eq!(owner.current().await?, current);
    let revoked = owner.revoke(current.clone())?;
    assert_eq!(revoked.phase, Phase::Revoked { interrupted: None });
    assert!(
        client
            .remember_dev_native_record(record_input::record(&agent.agent_id, "after-revoke")?)
            .await
            .is_err()
    );
    assert_eq!(owner.current().await?, revoked);
    stop_agent(&mut fleet, &agent)?;
    let store = CognitiveStore::open(&agent.layout).await?;
    assert_eq!(store.recovery_anchor().await?, current.cut);
    for (id, expected) in ids.iter().zip([first, second]) {
        let memory = store
            .latest_memory(&CognitiveAccess::agent_private(agent.agent_id.clone()), id)
            .await?;
        assert_eq!(memory.content, expected);
        assert_eq!(memory.verification, MemoryVerification::Provisional);
    }
    store.close().await;
    owner.stop()?;
    Ok(())
}

#[tokio::test]
#[ignore = "explicit hosted root-owner/ordinary-client fixture; execute once from the frozen test binary"]
async fn dev_native_memory_wrong_initial_cut_stays_pending_without_write() -> anyhow::Result<()> {
    let mut fleet = FleetHarness::new()?;
    let agent = fleet.register("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c24", "wrong-cut")?;
    let before = initial_cut(&agent).await?;
    let mut wrong = before.clone();
    wrong.state_digest = Sha256Digest::for_bytes(b"deliberately wrong operator cut");
    let mut owner = OwnerFixture::start(&agent.agent_id, &wrong)?;
    start_owned(&mut fleet, &agent, &owner)?;
    assert!(
        fleet.wait_ready(&agent, /*generation*/ 1).await.is_err(),
        "stale operator cut reached readiness"
    );
    let pending = owner.current().await?;
    assert_eq!(pending.revision, 2);
    assert!(matches!(pending.phase,Phase::Pending(ref value) if value.kind==Mutation::Bootstrap));
    assert!(pending.last_ack.is_none());
    stop_agent(&mut fleet, &agent)?;
    let store = CognitiveStore::open(&agent.layout).await?;
    assert_eq!(store.recovery_anchor().await?, before);
    store.close().await;
    owner.stop()?;
    Ok(())
}

#[tokio::test]
#[ignore = "explicit hosted root-owner/ordinary-client fixture; execute once from the frozen test binary"]
async fn dev_native_memory_shutdown_interrupts_incomplete_request() -> anyhow::Result<()> {
    let mut fleet = FleetHarness::new()?;
    let agent = fleet.register("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c25", "shutdown")?;
    let before = initial_cut(&agent).await?;
    let mut owner = OwnerFixture::start(&agent.agent_id, &before)?;
    let _incomplete = owner.start_incomplete_request().await?;
    // The serialized owner cannot serve the second request while its first
    // accepted connection is waiting for the body.
    assert!(
        tokio::time::timeout(Duration::from_millis(250), owner.current())
            .await
            .is_err()
    );
    let shutdown = Instant::now();
    owner.stop()?;
    assert!(
        shutdown.elapsed() < Duration::from_secs(2),
        "owner waited for the incomplete request instead of honoring shutdown"
    );
    Ok(())
}
