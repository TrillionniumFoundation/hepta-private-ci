use super::objective_product_fixtures::FROZEN_TEST_PROFILE;
use super::objective_product_fixtures::FROZEN_TEST_SOURCE;
use super::*;
use codex_hepta_agentd::AgentdMethod;
use codex_hepta_agentd::AgentdPayload;
use codex_hepta_agentd::AgentdRequest;
use codex_hepta_agentd::AgentdResponse;
use codex_hepta_agentd::AuthBusObjectiveBody;
use codex_hepta_agentd::AuthBusObjectiveIngress;
use codex_hepta_agentd::MAX_CONTROL_FRAME_BYTES;
use codex_hepta_agentd::ObjectiveAdmissionOutcome;
use codex_hepta_agentd::ObjectiveAdmissionQuery;
use codex_hepta_agentd::ObjectiveJournalAnchor;
use codex_hepta_agentd::ObjectivePublicationOutcome;
use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_objective::canonical_objective_intent_digest_v1;
use codex_hepta_objective::decode_source_envelope_json_v1;
use codex_hepta_supervisor::AgentCommand;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::time::Instant;
use support::fleet::AgentFixture;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::io::BufReader;

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn signed_objective_history_survives_owner_restart_and_lost_responses() -> Result<()> {
    let mut fleet = FleetHarness::new()?;
    let agent = fleet.register(AGENT_ID, "objective-history-product")?;
    let model = responses::start_mock_server().await;
    MockResponsesConfig::new(&model.uri()).write(agent.layout.home_root())?;
    let key = SigningKey::from_bytes(&[94; 32]);
    let home = agent.layout.home_root();
    std::fs::set_permissions(home, std::fs::Permissions::from_mode(0o700))?;
    let trust = home.join("objective-trust.json");
    write_trust(&trust, &agent.agent_id, &key, &[], false)?;
    let protected = tempfile::tempdir()?;
    std::fs::set_permissions(protected.path(), std::fs::Permissions::from_mode(0o700))?;
    let checkpoint = protected.path().join("checkpoint.json");
    let evidence = HeptaEvidenceStore::open(&SqliteConfig::from_sqlite_home(
        AbsolutePathBuf::from_absolute_path(home)?,
    ))
    .await?;
    let frontier = evidence.authbus_replay_frontier_digest().await?;
    drop(evidence);
    write_checkpoint(&checkpoint, &agent.agent_id, 1, frontier)?;
    let profile = home.join("objective-profile.json");
    std::fs::write(&profile, FROZEN_TEST_PROFILE)?;
    std::fs::set_permissions(&profile, std::fs::Permissions::from_mode(0o600))?;
    // Reuse the signed ObjectiveStart product fixture's explicit development
    // host. No production configuration, authority or test-only route is added.
    let command = AgentCommand::new(
        "/usr/bin/env",
        vec![
            "HEPTA_INTUITION_PROFILE=development".into(),
            support::fleet::agentd_binary()?.into_os_string(),
            "--authbus-trust-file".into(),
            trust.into_os_string(),
            "--authbus-checkpoint-file".into(),
            checkpoint.into_os_string(),
            "--objective-profile-file".into(),
            profile.into_os_string(),
        ],
    )?;
    fleet
        .supervisor
        .start(&agent.agent_id, command, Instant::now())?;
    let (control, initial_health) = fleet.wait_ready(&agent, 1).await?;
    let request = signed_objective(&agent.agent_id, &key)?;

    // The real daemon publishes and replies, but the public client sees EOF.
    // The relay observes the owner response solely to prove the loss boundary.
    let proxy = ReplyDropProxy::start(&agent, 1)?;
    let lost_start = proxy.client.objective_start(request.clone()).await;
    let (forwarded, reply) = proxy.finish().await?;
    assert_eq!(
        forwarded.method,
        AgentdMethod::ObjectiveStart {
            request: request.clone()
        }
    );
    assert_lost_response(lost_start)?;
    let AgentdPayload::ObjectiveRun(admitted) = reply.payload else {
        anyhow::bail!(
            "real signed ObjectiveStart did not publish: {:?}",
            reply.payload
        );
    };
    ensure!(!admitted.idempotent && admitted.disposition == "compiled");
    let journal = home.join("objective-run-start-v1/journal.bin");
    let published_bytes = std::fs::read(&journal)?;
    let operations = effect_counts(&agent).await?;
    assert_eq!(operations, (0, 0, 0));
    let live_before = control.run_status(request.body.run_id.clone()).await?;
    ensure!(
        live_before.is_some(),
        "real ObjectiveStart did not expose its run"
    );
    let mut query = ObjectiveAdmissionQuery {
        request: request.clone(),
        anchor: None,
    };
    let ObjectiveAdmissionOutcome::Published { publication } =
        control.objective_admission(query.clone()).await?
    else {
        anyhow::bail!("lost admission response must remain recoverable as retained history");
    };
    assert_eq!(publication.run_id, admitted.run_id);
    assert_eq!(publication.publication_digest, admitted.publication_digest);
    assert_eq!(publication.chain_digest, admitted.chain_digest);
    assert_eq!(
        publication.original_spawn_generation,
        request.body.spawn_generation
    );
    assert_eq!(
        publication.signed_body_digest,
        Digest32::of_bytes(&serde_json::to_vec(&request.body)?).to_string()
    );
    assert_eq!(
        publication.outcome,
        ObjectivePublicationOutcome::Compiled {
            objective_digest: admitted.objective_digest,
            hard_constraint_digest: admitted.hard_constraint_digest,
        }
    );
    query.anchor = Some(ObjectiveJournalAnchor {
        sequence: publication.publication_sequence,
        chain_digest: publication.chain_digest.clone(),
    });
    let expected = ObjectiveAdmissionOutcome::Published { publication };
    assert_eq!(control.objective_admission(query.clone()).await?, expected);
    assert_eq!(
        control.run_status(request.body.run_id.clone()).await?,
        live_before
    );
    assert_eq!(std::fs::read(&journal)?, published_bytes);
    assert_eq!(effect_counts(&agent).await?, operations);
    ensure!(physical_send_count(&model).await == 0);

    fleet.supervisor.restart(&agent.agent_id, Instant::now())?;
    let (restarted, health) = fleet.wait_new_spawn(&agent, 1).await?;
    ensure!(
        health.process_id != initial_health.process_id,
        "owner process was not replaced"
    );
    let generation = fleet
        .supervisor
        .snapshot(&agent.agent_id)
        .and_then(|snapshot| snapshot.spawn_generation)
        .context("restarted owner has no spawn generation")?;
    ensure!(generation > request.body.spawn_generation);
    // A retained publication is independent of the new owner's live run state.
    assert_eq!(
        restarted.run_status(request.body.run_id.clone()).await?,
        None
    );
    assert_eq!(
        restarted.objective_admission(query.clone()).await?,
        expected
    );
    ensure!(
        control.objective_admission(query.clone()).await.is_err(),
        "old outer generation must remain fenced"
    );

    let proxy = ReplyDropProxy::start(&agent, generation)?;
    let lost_history = proxy.client.objective_admission(query.clone()).await;
    let (forwarded, reply) = proxy.finish().await?;
    assert_eq!(forwarded.spawn_generation, generation);
    assert_eq!(
        forwarded.method,
        AgentdMethod::ObjectiveAdmission {
            query: query.clone()
        }
    );
    assert_eq!(
        reply.payload,
        AgentdPayload::ObjectiveAdmission {
            outcome: expected.clone()
        }
    );
    assert_lost_response(lost_history)?;
    assert_eq!(restarted.objective_admission(query).await?, expected);
    assert_eq!(restarted.run_status(request.body.run_id).await?, None);
    assert_eq!(std::fs::read(&journal)?, published_bytes);
    assert_eq!(effect_counts(&agent).await?, operations);
    ensure!(physical_send_count(&model).await == 0);
    drop(fleet);
    ensure!(physical_send_count(&model).await == 0);
    Ok(())
}

fn signed_objective(agent_id: &AgentId, key: &SigningKey) -> Result<AuthBusObjectiveIngress> {
    let source = decode_source_envelope_json_v1(FROZEN_TEST_SOURCE.as_bytes())?;
    let mut value: serde_json::Value = serde_json::from_str(FROZEN_TEST_SOURCE)?;
    value["intentDigest"] = canonical_objective_intent_digest_v1(&source)?
        .to_string()
        .into();
    let body = AuthBusObjectiveBody {
        spawn_generation: 1,
        run_id: "run.history.native".to_string(),
        objective_revision: 1,
        source_envelope_json: serde_json::to_string(&value)?,
        runtime_body_digest: Digest32::of_bytes(b"runtime").to_string(),
        preference_state_digest: Digest32::of_bytes(b"preference").to_string(),
        model_tuple_digest: Digest32::of_bytes(b"model").to_string(),
        prompt_registry_digest: Digest32::of_bytes(b"prompts").to_string(),
        artifact_set_digest: Digest32::of_bytes(b"artifacts").to_string(),
        authority_epoch: 1,
        frozen_credit_v1: None,
    };
    let now = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
    let mut scope = b"hepta:agentd:signed-objective:v1\0".to_vec();
    scope.extend_from_slice(agent_id.as_str().as_bytes());
    let claims = SignedMessageClaims {
        issuer_id: StableId::new(ISSUER_ID)?,
        key_epoch: Generation::new(1)?,
        message_id: StableId::new("message.history.native")?,
        subject_id: StableId::new(agent_id.as_str())?,
        scope_digest: Digest32::of_bytes(&scope),
        payload_digest: Digest32::of_bytes(&serde_json::to_vec(&body)?),
        sequence: 1,
        expires_at_ms: now + 200_000,
    };
    Ok(AuthBusObjectiveIngress {
        issuer_id: ISSUER_ID.to_string(),
        key_epoch: 1,
        message_id: claims.message_id.to_string(),
        sequence: 1,
        expires_at_ms: claims.expires_at_ms,
        signature_hex: hex(&key.sign(&claims.signing_bytes()).to_bytes()),
        body,
    })
}

fn assert_lost_response<T: std::fmt::Debug>(result: Result<T, AgentdError>) -> Result<()> {
    ensure!(
        matches!(&result,
        Err(AgentdError::Protocol(message)) if message == "agentd returned an invalid bounded response frame"),
        "a discarded owner reply must remain a transport error, never non-admission: {result:?}"
    );
    Ok(())
}

async fn effect_counts(agent: &AgentFixture) -> Result<(i64, i64, i64)> {
    let root = agent.layout.cognitive_root();
    let pool = SqliteConfig::from_sqlite_home(AbsolutePathBuf::from_absolute_path(root)?)
        .open_read_only_pool(&root.join("cognitive_1.sqlite3"))
        .await?;
    let counts = sqlx::query_as(
        "SELECT (SELECT COUNT(*) FROM cognitive_operation_ledger),
                (SELECT COUNT(*) FROM cognitive_local_outbox),
                (SELECT COUNT(*) FROM cognitive_operation_dispatch_claims)",
    )
    .fetch_one(&pool)
    .await;
    pool.close().await;
    Ok(counts?)
}

struct ReplyDropProxy {
    client: AgentdClient,
    relay: tokio::task::JoinHandle<Result<(AgentdRequest, AgentdResponse)>>,
    _root: tempfile::TempDir,
}

impl ReplyDropProxy {
    fn start(agent: &AgentFixture, generation: u64) -> Result<Self> {
        let root = tempfile::tempdir()?;
        std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700))?;
        let path = root.path().join("drop.sock");
        let listener = tokio::net::UnixListener::bind(&path)?;
        std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o600))?;
        let client = AgentdClient::new(path, agent.agent_id.clone(), generation)?;
        let owner_socket = agent.layout.agentd_control_socket().to_path_buf();
        let agent_id = agent.agent_id.clone();
        let relay = tokio::spawn(async move {
            timeout(WAIT_TIMEOUT, async {
                let (peer, _) = listener.accept().await?;
                let mut peer = BufReader::new(peer).take(MAX_CONTROL_FRAME_BYTES + 1);
                let mut request_bytes = Vec::new();
                let count = peer.read_until(b'\n', &mut request_bytes).await?;
                ensure!(
                    count > 0
                        && count as u64 <= MAX_CONTROL_FRAME_BYTES
                        && request_bytes.ends_with(b"\n")
                );
                let request: AgentdRequest = serde_json::from_slice(&request_bytes)?;
                ensure!(request.spawn_generation == generation);
                let mut owner = codex_uds::UnixStream::connect(owner_socket).await?;
                owner.write_all(&request_bytes).await?;
                let mut owner = BufReader::new(owner).take(MAX_CONTROL_FRAME_BYTES + 1);
                let mut response_bytes = Vec::new();
                let count = owner.read_until(b'\n', &mut response_bytes).await?;
                ensure!(
                    count > 0
                        && count as u64 <= MAX_CONTROL_FRAME_BYTES
                        && response_bytes.ends_with(b"\n")
                );
                let response: AgentdResponse = serde_json::from_slice(&response_bytes)?;
                ensure!(
                    response.request_id == request.request_id
                        && response.schema_version == request.schema_version
                        && response.agent_id == agent_id
                        && response.spawn_generation == generation
                );
                // A complete real owner reply exists; no byte is sent to the client.
                drop(peer);
                Ok((request, response))
            })
            .await
            .context("bounded reply-loss relay did not complete")?
        });
        Ok(Self {
            client,
            relay,
            _root: root,
        })
    }

    async fn finish(self) -> Result<(AgentdRequest, AgentdResponse)> {
        self.relay
            .await
            .context("reply-loss relay failed to join")?
    }
}
