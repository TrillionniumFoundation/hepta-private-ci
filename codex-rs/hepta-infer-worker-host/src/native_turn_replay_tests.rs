//! Controlled provenance/Memory tests. Grants here are explicit test-owner acts.
use super::*;
use codex_app_server_protocol::AdditionalContextEntry;
use codex_app_server_protocol::AdditionalContextKind;
use codex_app_server_protocol::ByteRange;
use codex_app_server_protocol::TextElement;
use codex_hepta_agentd::shared_dense_parameter_scope_v1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::ForgetMemoryDraft;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::SharedExperienceGrantV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use std::collections::HashMap;

pub(super) enum FixtureInput {
    Plain,
    CognitiveBranchPlainPayload,
    FinalAnswerProjection,
    AdditionalContext,
    Attachment,
    TextElement,
    StickyEnvironment,
    ModelOverride,
    WireExpansionLimit,
    #[cfg(unix)]
    OwnerFrameLimit,
    RawByteLimit,
}

pub(super) fn fixture_observation(mode: FixtureInput) -> Result<NativeObservedTurnV1> {
    let (mut pending, mut output) = capture_tests::pending();
    let mut params: TurnStartParams = serde_json::from_slice(&pending.payload)?;
    params.environments = Some(Vec::new());
    pending.plain_without_cognitive_context = matches!(
        &mode,
        FixtureInput::Plain
            | FixtureInput::FinalAnswerProjection
            | FixtureInput::ModelOverride
            | FixtureInput::WireExpansionLimit
            | FixtureInput::RawByteLimit
    );
    #[cfg(unix)]
    if matches!(&mode, FixtureInput::OwnerFrameLimit) {
        pending.plain_without_cognitive_context = true;
    }
    let final_projection = matches!(&mode, FixtureInput::FinalAnswerProjection);
    match mode {
        FixtureInput::Plain
        | FixtureInput::CognitiveBranchPlainPayload
        | FixtureInput::FinalAnswerProjection => {}
        FixtureInput::AdditionalContext => {
            params.additional_context = Some(HashMap::from([(
                "other-source".into(),
                AdditionalContextEntry {
                    value: "inference permission is not Replay permission".into(),
                    kind: AdditionalContextKind::Untrusted,
                },
            )]));
        }
        FixtureInput::Attachment => {
            params.input = vec![UserInput::Mention {
                name: "external input".into(),
                path: "fixture-not-read".into(),
            }];
        }
        FixtureInput::TextElement => {
            params.input = vec![UserInput::Text {
                text: "attached content".into(),
                text_elements: vec![TextElement::new(
                    ByteRange { start: 0, end: 1 },
                    /*placeholder*/ Some("external".into()),
                )],
            }];
        }
        FixtureInput::StickyEnvironment => params.environments = None,
        FixtureInput::ModelOverride => params.model = Some("different".into()),
        FixtureInput::WireExpansionLimit => output.output = "x".repeat(24_000),
        #[cfg(unix)]
        FixtureInput::OwnerFrameLimit => output.output = "x".repeat(14_000),
        FixtureInput::RawByteLimit => output.output = "x".repeat(70 * 1024),
    }
    pending.payload = serde_json::to_vec(&params)?;
    pending.binding.intent.payload_digest = Digest32::of_bytes(&pending.payload);
    pending.binding.intent.lease_payload_digest = pending.binding.intent.payload_digest;
    pending
        .binding
        .intent
        .app_server_binding
        .as_mut()
        .ok_or("fixture binding")?
        .user_input_digest = Digest32::of_bytes(&serde_json::to_vec(&params.input)?);
    if final_projection {
        pending.messages = Some(final_answer_tests::stream(
            final_answer_tests::good_events(),
            &pending.binding,
        ));
        pending.event = observed(ServerNotification::TurnCompleted(
            final_answer_tests::completion(/*item*/ None),
        ));
    }
    let receipt = adapt_observed_event(
        &pending.binding.intent,
        &pending.binding.turn_id,
        &pending.event,
    )?
    .ok_or("fixture terminal receipt")?;
    output.codex_terminal_correlation_digest =
        receipt.correlation_digest.map(|value| value.to_string());
    let owner = capture_tests::owner(1024 * 1024);
    let owner = if final_projection {
        owner.with_final_answer_capture()
    } else {
        owner
    };
    owner.publish(&capture_tests::config(), "message-a", pending, &output)?;
    owner
        .get("message-a")?
        .ok_or_else(|| "fixture capture".into())
}

fn now_seconds() -> Result<i64> {
    Ok(i64::try_from(
        SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs(),
    )?)
}

#[tokio::test]
async fn native_turn_replay_rejects_context_external_inputs_and_expanded_memory() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let owner = capture_tests::config().agent_id;
    let fleet_root = directory.path().join("fleet");
    #[cfg(windows)]
    let _fleet_directory = codex_utils_path::open_private_state_directory(&fleet_root)?;
    #[cfg(not(windows))]
    std::fs::create_dir(&fleet_root)?;
    let layout = HeptaFleetRoot::parse(fleet_root.canonicalize()?)?
        .layout()
        .agent(&owner);
    let store = CognitiveStore::open(&layout).await?;
    let access = CognitiveAccess::agent_private(owner);
    for mode in [
        FixtureInput::CognitiveBranchPlainPayload,
        FixtureInput::AdditionalContext,
        FixtureInput::Attachment,
        FixtureInput::TextElement,
        FixtureInput::StickyEnvironment,
        FixtureInput::ModelOverride,
        FixtureInput::WireExpansionLimit,
        FixtureInput::RawByteLimit,
    ] {
        let observed = fixture_observation(mode)?;
        assert!(
            observed
                .save_for_replay(&store, &access, now_seconds()?)
                .await
                .is_err()
        );
    }
    let observed = fixture_observation(FixtureInput::Plain)?;
    let foreign =
        CognitiveAccess::agent_private(AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")?);
    assert!(
        observed
            .save_for_replay(&store, &foreign, now_seconds()?)
            .await
            .is_err()
    );
    assert!(
        observed
            .save_for_replay(&store, &access, /*saved_at_unix_seconds*/ 0)
            .await
            .is_err()
    );
    let saved = observed
        .save_for_replay(&store, &access, now_seconds()?)
        .await?;
    assert_eq!(saved.observation_digest(), observed.digest());
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn native_turn_replay_revalidates_exact_memory_cell_workspace_and_withdrawals() -> Result<()>
{
    let directory = tempfile::tempdir()?;
    let observed = fixture_observation(FixtureInput::Plain)?;
    let fleet_root = directory.path().join("fleet");
    #[cfg(windows)]
    let _fleet_directory = codex_utils_path::open_private_state_directory(&fleet_root)?;
    #[cfg(not(windows))]
    std::fs::create_dir(&fleet_root)?;
    let layout = HeptaFleetRoot::parse(fleet_root.canonicalize()?)?
        .layout()
        .agent(observed.owner());
    let store = CognitiveStore::open(&layout).await?;
    exercise_current_replay(&observed, &store).await?;
    store.close().await;
    Ok(())
}

pub(super) async fn exercise_current_replay(
    observed: &NativeObservedTurnV1,
    store: &CognitiveStore,
) -> Result<()> {
    let access = CognitiveAccess::agent_private(observed.owner().clone());
    let saved = observed
        .save_for_replay(store, &access, now_seconds()?)
        .await?;
    let consumer = FederationConsumerAccess::new(
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")?,
        Sha256Digest::for_bytes(b"isolated.native-replay.consumer"),
    );
    let cell = StableId::new("native-replay-cell")?;
    let grant = SharedExperienceGrantV1 {
        memory_id: saved.memory().id.memory_id.clone(),
        memory_revision: saved.memory().id.revision,
        consumer: consumer.clone(),
        purpose: SharedExperiencePurposeV1::Recall,
        expires_at_unix_seconds: now_seconds()? + 600,
    };
    assert!(
        saved
            .admit_replay(store, &consumer, &Sha256Digest::for_bytes(b"absent"), &cell)
            .await
            .is_err()
    );
    let recall = store
        .grant_shared_experience(&access, &grant, /*expected_revision*/ 0)
        .await?;
    assert!(
        saved
            .admit_replay(store, &consumer, recall.policy_id(), &cell)
            .await
            .is_err()
    );
    let mut grant = grant;
    grant.purpose = SharedExperiencePurposeV1::Replay {
        parameter_scope: shared_dense_parameter_scope_v1(&cell),
        artifact_consumer: consumer.agent_id().clone(),
    };
    let allowed = store
        .grant_shared_experience(&access, &grant, /*expected_revision*/ 0)
        .await?;
    assert!(
        saved
            .admit_replay(
                store,
                &consumer,
                allowed.policy_id(),
                &StableId::new("other-cell")?
            )
            .await
            .is_err()
    );
    let other_workspace = FederationConsumerAccess::new(
        consumer.agent_id().clone(),
        Sha256Digest::for_bytes(b"another.workspace"),
    );
    assert!(
        saved
            .admit_replay(store, &other_workspace, allowed.policy_id(), &cell)
            .await
            .is_err()
    );

    let copied = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "copied.native-turn-json".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: saved.memory().content.clone(),
                    verification: saved.memory().verification,
                    lifecycle: saved.memory().lifecycle.clone(),
                    valid_from_unix_seconds: now_seconds()?,
                    valid_to_unix_seconds: None,
                    citations: saved.memory().citations.clone(),
                },
            },
        )
        .await?;
    let mut copied_grant = grant.clone();
    copied_grant.memory_id = copied.id.memory_id;
    copied_grant.memory_revision = copied.id.revision;
    let copied_use = store
        .grant_shared_experience(&access, &copied_grant, /*expected_revision*/ 0)
        .await?;
    assert!(
        saved
            .admit_replay(store, &consumer, copied_use.policy_id(), &cell)
            .await
            .is_err()
    );

    let replay = saved
        .admit_replay(store, &consumer, allowed.policy_id(), &cell)
        .await?;
    let read = replay.read_observation(store).await?;
    assert_eq!(
        (
            read.owner(),
            read.generation(),
            read.binding(),
            read.digest()
        ),
        (
            observed.owner(),
            observed.generation(),
            observed.binding(),
            observed.digest()
        )
    );
    assert_eq!(
        (
            read.request_payload(),
            read.terminal_payload(),
            read.output_payload()
        ),
        (
            observed.request_payload(),
            observed.terminal_payload(),
            observed.output_payload()
        )
    );
    assert_eq!(
        replay.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert_eq!(replay.cell_id(), &cell);
    assert_eq!(
        replay.source_support_digest(),
        allowed.source_support_digest()
    );
    assert!(!replay.binding_digest().is_zero());

    grant.expires_at_unix_seconds += 1;
    let revised = store
        .grant_shared_experience(&access, &grant, allowed.policy_revision())
        .await?;
    assert!(replay.read_observation(store).await.is_err());
    let current = saved
        .admit_replay(store, &consumer, revised.policy_id(), &cell)
        .await?;
    current.read_observation(store).await?;
    store.revoke_shared_experience(&access, &revised).await?;
    assert!(current.read_observation(store).await.is_err());
    assert!(
        saved
            .admit_replay(store, &consumer, revised.policy_id(), &cell)
            .await
            .is_err()
    );

    let other_cell = StableId::new("native-replay-tombstone-cell")?;
    grant.purpose = SharedExperiencePurposeV1::Replay {
        parameter_scope: shared_dense_parameter_scope_v1(&other_cell),
        artifact_consumer: consumer.agent_id().clone(),
    };
    let for_memory = store
        .grant_shared_experience(&access, &grant, /*expected_revision*/ 0)
        .await?;
    let before_forget = saved
        .admit_replay(store, &consumer, for_memory.policy_id(), &other_cell)
        .await?;
    before_forget.read_observation(store).await?;
    store
        .forget_memory(
            &access,
            &saved.memory().id.memory_id,
            saved.memory().id.revision,
            &ForgetMemoryDraft {
                scope: CognitiveScope::AgentPrivate,
                reason: "explicit fixture owner withdrawal".into(),
                valid_from_unix_seconds: now_seconds()?,
                citations: saved.memory().citations.clone(),
            },
        )
        .await?;
    assert!(before_forget.read_observation(store).await.is_err());
    assert!(
        saved
            .admit_replay(store, &consumer, for_memory.policy_id(), &other_cell)
            .await
            .is_err()
    );
    // Already returned observations remain readable; withdrawal is not erasure.
    assert_eq!(read.digest(), observed.digest());
    Ok(())
}

#[tokio::test]
async fn native_v1_replay_cannot_carry_a_new_final_answer_projection() -> Result<()> {
    let observed = fixture_observation(FixtureInput::FinalAnswerProjection)?;
    assert!(observed.has_plain_visible_input_profile());
    let final_answer = observed
        .final_answer()
        .map_err(|_| "fixture final answer not captured")?;
    assert_eq!(final_answer.observed_turn_digest(), observed.digest());
    let directory = tempfile::tempdir()?;
    let fleet_root = directory.path().join("fleet");
    #[cfg(windows)]
    let _fleet_directory = codex_utils_path::open_private_state_directory(&fleet_root)?;
    #[cfg(not(windows))]
    std::fs::create_dir(&fleet_root)?;
    let layout = HeptaFleetRoot::parse(fleet_root.canonicalize()?)?
        .layout()
        .agent(observed.owner());
    let store = CognitiveStore::open(&layout).await?;
    let access = CognitiveAccess::agent_private(observed.owner().clone());
    let refusal = observed
        .save_for_replay(&store, &access, now_seconds()?)
        .await
        .expect_err("the old document cannot authorize a new retained projection");
    assert!(refusal.to_string().contains("unrepresented projections"));
    store.close().await;
    Ok(())
}
