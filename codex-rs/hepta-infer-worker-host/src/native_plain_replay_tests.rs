//! Called by the real Agentd/App Server transport test after a physical turn.
//! The provider response is authored; these checks establish source/current-use
//! boundaries, not teacher quality, a signed dense row or useful-work credit.
use super::*;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryRevisionRecord;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SharedExperienceGrantV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_paths::HeptaAgentLayout;

fn now() -> Result<i64> {
    Ok(i64::try_from(
        SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs(),
    )?)
}

fn receiver() -> Result<FederationConsumerAccess> {
    Ok(FederationConsumerAccess::new(
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")?,
        Sha256Digest::for_bytes(b"plain-native-replay-workspace"),
    ))
}

fn purpose(scope: &str) -> Result<SharedExperiencePurposeV1> {
    Ok(SharedExperiencePurposeV1::Replay {
        parameter_scope: scope.into(),
        artifact_consumer: receiver()?.agent_id().clone(),
    })
}

async fn grant(
    store: &CognitiveStore,
    owner: &CognitiveAccess,
    memory: &MemoryRevisionRecord,
    purpose: SharedExperiencePurposeV1,
) -> Result<SharedExperienceUseV1> {
    Ok(store
        .grant_shared_experience(
            owner,
            &SharedExperienceGrantV1 {
                memory_id: memory.id.memory_id.clone(),
                memory_revision: memory.id.revision,
                consumer: receiver()?,
                purpose,
                expires_at_unix_seconds: now()? + 3600,
            },
            /*expected_revision*/ 0,
        )
        .await?)
}

pub(super) async fn exercise_current_replay(
    observed: &NativeObservedTurnV1,
    layout: &HeptaAgentLayout,
) -> Result<()> {
    let store = CognitiveStore::open(layout).await?;
    let access = CognitiveAccess::agent_private(observed.owner().clone());
    let receiver = receiver()?;
    let wrong_owner = CognitiveAccess::agent_private(receiver.agent_id().clone());
    assert!(
        observed
            .save_plain_for_replay(&store, &wrong_owner, now()?)
            .await
            .is_err()
    );
    let saved_at = now()?;
    let saved = observed
        .save_plain_for_replay(&store, &access, saved_at)
        .await?;
    // Real append_source returns the same ACK for exact content/time. The
    // original create-only remember_memory then refuses the existing identity.
    let duplicate = observed
        .save_plain_for_replay(&store, &access, saved_at)
        .await
        .expect_err("remember_memory remains create-only");
    let failure = duplicate
        .downcast_ref::<NativePlainTurnSaveFailureV1>()
        .ok_or("missing typed partial persistence failure")?;
    assert_eq!(
        failure.phase(),
        NativePlainTurnSavePhaseV1::MemoryNotAcknowledged
    );
    assert_eq!(
        failure.acknowledged_source(),
        saved.memory().citations.first()
    );
    assert_eq!(
        failure.stable_key(),
        format!(
            "native-plain-turn:{}",
            Digest32::of_bytes(saved.memory().content.as_bytes())
        )
    );
    assert_eq!(
        store
            .latest_memory(&access, &saved.memory().id.memory_id)
            .await?,
        *saved.memory()
    );
    assert_eq!(saved.observation_digest(), observed.digest());
    assert!(saved.memory().content.len() <= 64 * 1024);
    let document: serde_json::Value = serde_json::from_str(&saved.memory().content)?;
    assert_eq!(
        document["request_json"].as_str().unwrap().as_bytes(),
        observed.request_payload()
    );
    assert_eq!(
        document["terminal_json"].as_str().unwrap().as_bytes(),
        observed.terminal_payload()
    );
    assert_eq!(
        document["output_json"].as_str().unwrap().as_bytes(),
        observed.output_payload()
    );
    assert_eq!(
        document["teacher_message_json"]
            .as_str()
            .unwrap()
            .as_bytes(),
        observed.teacher_answer().unwrap().message_payload()
    );
    assert_eq!(document["teacher_action_id"], "read");
    assert_eq!(document["authority_mask"], 0);
    let permitted_purpose = purpose("native.plain.research")?;
    assert!(
        saved
            .admit_replay(
                &store,
                &receiver,
                &Sha256Digest::for_bytes(b"no-policy"),
                &permitted_purpose
            )
            .await
            .is_err()
    );
    let recall = grant(
        &store,
        &access,
        saved.memory(),
        SharedExperiencePurposeV1::Recall,
    )
    .await?;
    assert!(
        saved
            .admit_replay(
                &store,
                &receiver,
                recall.policy_id(),
                &SharedExperiencePurposeV1::Recall
            )
            .await
            .is_err()
    );
    let allowed = grant(&store, &access, saved.memory(), permitted_purpose.clone()).await?;

    // The same document at another Memory identity is not the privately retained
    // owner save receipt, even with an otherwise valid current Replay policy.
    let copy = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "caller-authored-native-copy".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: saved.memory().content.clone(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: now()?,
                    valid_to_unix_seconds: None,
                    citations: saved.memory().citations.clone(),
                },
            },
        )
        .await?;
    let copied_grant = grant(&store, &access, &copy, permitted_purpose.clone()).await?;
    assert!(
        saved
            .admit_replay(
                &store,
                &receiver,
                copied_grant.policy_id(),
                &permitted_purpose
            )
            .await
            .is_err()
    );
    store.close().await;
    let store = CognitiveStore::open(layout).await?;
    let other_workspace = FederationConsumerAccess::new(
        receiver.agent_id().clone(),
        Sha256Digest::for_bytes(b"another-native-workspace"),
    );
    assert!(
        saved
            .admit_replay(
                &store,
                &other_workspace,
                allowed.policy_id(),
                &permitted_purpose
            )
            .await
            .is_err()
    );
    assert!(
        saved
            .admit_replay(
                &store,
                &receiver,
                allowed.policy_id(),
                &purpose("wrong-parameter-scope")?
            )
            .await
            .is_err()
    );
    let shared = saved
        .admit_replay(&store, &receiver, allowed.policy_id(), &permitted_purpose)
        .await?;
    assert!(!shared.binding_digest().is_zero());
    assert_eq!(
        shared.source_support_digest(),
        allowed.source_support_digest()
    );
    assert_eq!(
        shared.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    let exported = shared.read_observation(&store).await?;
    assert_eq!(exported.digest(), observed.digest());
    assert_eq!(exported.request_payload(), observed.request_payload());
    assert_eq!(
        exported.teacher_answer().unwrap().digest(),
        observed.teacher_answer().unwrap().digest()
    );

    // A second independently scoped permission isolates Memory correction from
    // the first policy's explicit revocation, using the real source owner.
    let correction_purpose = purpose("native.plain.correction")?;
    let correction_grant =
        grant(&store, &access, saved.memory(), correction_purpose.clone()).await?;
    let correction_use = saved
        .admit_replay(
            &store,
            &receiver,
            correction_grant.policy_id(),
            &correction_purpose,
        )
        .await?;
    assert_ne!(correction_use.binding_digest(), shared.binding_digest());
    store.revoke_shared_experience(&access, &allowed).await?;
    assert!(
        saved
            .admit_replay(&store, &receiver, allowed.policy_id(), &permitted_purpose)
            .await
            .is_err()
    );
    assert!(shared.read_observation(&store).await.is_err());
    assert!(correction_use.read_observation(&store).await.is_ok());
    store
        .correct_memory(
            &access,
            &saved.memory().id.memory_id,
            saved.memory().id.revision,
            &MemoryRevisionDraft {
                scope: CognitiveScope::AgentPrivate,
                content: format!("{} ", saved.memory().content),
                verification: MemoryVerification::Verified,
                lifecycle: MemoryLifecycleState::Active,
                valid_from_unix_seconds: now()?,
                valid_to_unix_seconds: None,
                citations: saved.memory().citations.clone(),
            },
        )
        .await?;
    assert!(correction_use.read_observation(&store).await.is_err());
    assert!(
        saved
            .admit_replay(
                &store,
                &receiver,
                correction_grant.policy_id(),
                &correction_purpose
            )
            .await
            .is_err()
    );
    // Already exported bytes cannot be revoked; retaining them grants no fit.
    assert_eq!(exported.request_payload(), observed.request_payload());
    store.close().await;
    Ok(())
}
