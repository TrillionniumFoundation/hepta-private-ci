//! Authored boundary fixtures plus reuse of the existing real App Server capture.
//! These are Memory/Replay checks, not user-transfer or model-training evidence.

use super::*;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::ForgetMemoryDraft;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryRevisionRecord;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SharedExperienceGrantV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_memory::SourceDraft;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

struct Fixture {
    _root: tempfile::TempDir,
    layout: HeptaAgentLayout,
    store: CognitiveStore,
    owner: CognitiveAccess,
}

impl Fixture {
    async fn new(owner: &AgentId) -> Self {
        let root = tempfile::tempdir().unwrap();
        #[cfg(windows)]
        let fleet_root = {
            let path = root.path().join("fleet");
            let _private_root = codex_utils_path::create_private_state_directory(&path).unwrap();
            path
        };
        #[cfg(not(windows))]
        let fleet_root = root.path().to_path_buf();
        let layout = HeptaFleetRoot::parse(fleet_root)
            .unwrap()
            .layout()
            .agent(owner);
        #[cfg(windows)]
        assert!(!layout.cognitive_root().exists());
        // The legacy API is deliberate in this authored fixture. It has no
        // independent rollback witness; the bridge does not supply one.
        let store = CognitiveStore::open(&layout).await.unwrap();
        Self {
            _root: root,
            layout,
            store,
            owner: CognitiveAccess::agent_private(owner.clone()),
        }
    }
}

fn now_seconds() -> i64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_secs() as i64
}

fn consumer() -> FederationConsumerAccess {
    FederationConsumerAccess::new(
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13").unwrap(),
        Sha256Digest::for_bytes(b"native-replay-workspace"),
    )
}

fn purpose() -> SharedExperiencePurposeV1 {
    SharedExperiencePurposeV1::Replay {
        parameter_scope: "native.turn.research".into(),
        artifact_consumer: consumer().agent_id().clone(),
    }
}

async fn grant(
    fixture: &Fixture,
    memory: &MemoryRevisionRecord,
    purpose: SharedExperiencePurposeV1,
) -> SharedExperienceUseV1 {
    fixture
        .store
        .grant_shared_experience(
            &fixture.owner,
            &SharedExperienceGrantV1 {
                memory_id: memory.id.memory_id.clone(),
                memory_revision: memory.id.revision,
                consumer: consumer(),
                purpose,
                expires_at_unix_seconds: now_seconds() + 3600,
            },
            /*expected_revision*/ 0,
        )
        .await
        .unwrap()
}

fn assert_payloads(stored: &NativeStoredTurnV1, observed: &NativeObservedTurnV1) {
    assert_eq!(stored.owner(), observed.owner());
    assert_eq!(stored.generation(), observed.generation());
    assert_eq!(stored.observation_digest(), observed.digest());
    assert_eq!(
        stored.request_digest(),
        codex_request_digest(observed.binding())
    );
    assert_eq!(stored.request_payload(), observed.request_payload());
    assert_eq!(stored.terminal_payload(), observed.terminal_payload());
    assert_eq!(stored.output_payload(), observed.output_payload());
    assert_eq!(
        stored.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
}

/// Called with the already captured ordinary physical turn in the existing
/// Agentd/App Server test. No second run, provider request or new observation.
pub(super) async fn assert_capture_memory_round_trip(
    observed: &NativeObservedTurnV1,
) -> Result<()> {
    let mut fixture = Fixture::new(observed.owner()).await;
    let saved = observed
        .save_for_replay(&fixture.store, &fixture.owner, now_seconds())
        .await?;
    assert_payloads(&saved, observed);
    assert!(saved.memory().content.len() <= MAX_NATIVE_MEMORY_DOCUMENT_BYTES_V1);
    let explanation = fixture
        .store
        .explain_memory_head(&fixture.owner, &saved.memory().id.memory_id)
        .await?;
    assert_eq!(explanation.memory, *saved.memory());
    assert_eq!(explanation.citations.len(), 1);
    assert_eq!(
        explanation.citations[0].content,
        saved.memory().content.as_bytes()
    );
    assert!(
        saved
            .admit_replay(
                &fixture.store,
                &consumer(),
                &Sha256Digest::for_bytes(b"absent-policy"),
                &purpose()
            )
            .await
            .is_err()
    );

    let allowed = grant(&fixture, saved.memory(), purpose()).await;
    fixture.store.close().await;
    fixture.store = CognitiveStore::open(&fixture.layout).await?;
    let cold =
        NativeStoredTurnV1::read_owner(&fixture.store, &fixture.owner, &saved.memory().id).await?;
    assert_payloads(&cold, observed);
    assert_eq!(cold.memory(), saved.memory());
    let replay = cold
        .admit_replay(&fixture.store, &consumer(), allowed.policy_id(), &purpose())
        .await?;
    assert_eq!(
        replay.source_support_digest(),
        allowed.source_support_digest()
    );
    assert!(!replay.binding_digest().is_zero());
    assert_eq!(
        replay.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    let exported = replay.read_stored_turn(&fixture.store).await?;
    assert_payloads(&exported, observed);
    // This is deliberately Stored, not a reconstructed NativeObservedTurnV1.
    let _: &NativeStoredTurnV1 = &exported;
    Ok(())
}

#[tokio::test]
async fn native_memory_preserves_full_input_terminal_output_and_cold_replay() -> Result<()> {
    let observed = capture_tests::captured_turn(
        "full input marker with a newline\nand exact tail",
        "full output marker including the final text tail",
    );
    assert_capture_memory_round_trip(&observed).await
}

#[tokio::test]
async fn native_replay_requires_exact_owner_consumer_scope_revision_and_current_grant() -> Result<()>
{
    let observed = capture_tests::captured_turn("input", "output");
    let fixture = Fixture::new(observed.owner()).await;
    let receiver = consumer();
    let wrong_access = CognitiveAccess::agent_private(receiver.agent_id().clone());
    let workspace_access = CognitiveAccess::workspace_private(
        observed.owner().clone(),
        receiver.workspace_sha256().clone(),
    );
    assert!(
        observed
            .save_for_replay(&fixture.store, &wrong_access, now_seconds())
            .await
            .is_err()
    );
    assert!(
        observed
            .save_for_replay(&fixture.store, &workspace_access, now_seconds())
            .await
            .is_err()
    );
    assert!(
        observed
            .save_for_replay(
                &fixture.store,
                &fixture.owner,
                /*saved_at_unix_seconds*/ 0
            )
            .await
            .is_err()
    );
    let saved = observed
        .save_for_replay(&fixture.store, &fixture.owner, now_seconds())
        .await?;
    let other = Fixture::new(receiver.agent_id()).await;
    assert!(
        NativeStoredTurnV1::read_owner(&other.store, &other.owner, &saved.memory().id)
            .await
            .is_err()
    );
    assert!(
        NativeStoredTurnV1::read_owner(&fixture.store, &wrong_access, &saved.memory().id)
            .await
            .is_err()
    );
    let mut wrong_revision = saved.memory().id.clone();
    wrong_revision.revision += 1;
    assert!(
        NativeStoredTurnV1::read_owner(&fixture.store, &fixture.owner, &wrong_revision)
            .await
            .is_err()
    );

    let recall = grant(&fixture, saved.memory(), SharedExperiencePurposeV1::Recall).await;
    assert!(
        saved
            .admit_replay(
                &fixture.store,
                &receiver,
                recall.policy_id(),
                &SharedExperiencePurposeV1::Recall
            )
            .await
            .is_err()
    );
    let allowed = grant(&fixture, saved.memory(), purpose()).await;
    let wrong_workspace = FederationConsumerAccess::new(
        receiver.agent_id().clone(),
        Sha256Digest::for_bytes(b"other-workspace"),
    );
    let wrong_scope = SharedExperiencePurposeV1::Replay {
        parameter_scope: "another.parameter.scope".into(),
        artifact_consumer: receiver.agent_id().clone(),
    };
    let wrong_consumer = FederationConsumerAccess::new(
        observed.owner().clone(),
        receiver.workspace_sha256().clone(),
    );
    assert!(
        saved
            .admit_replay(
                &fixture.store,
                &wrong_workspace,
                allowed.policy_id(),
                &purpose()
            )
            .await
            .is_err()
    );
    assert!(
        saved
            .admit_replay(
                &fixture.store,
                &wrong_consumer,
                allowed.policy_id(),
                &purpose()
            )
            .await
            .is_err()
    );
    assert!(
        saved
            .admit_replay(&fixture.store, &receiver, allowed.policy_id(), &wrong_scope)
            .await
            .is_err()
    );
    assert!(
        saved
            .admit_replay(&other.store, &receiver, allowed.policy_id(), &purpose())
            .await
            .is_err()
    );

    // Equal JSON at a different Memory identity is not this saved revision.
    let copied = fixture
        .store
        .remember_memory(
            &fixture.owner,
            &MemoryDraft {
                stable_key: "copied-native-document".into(),
                revision: MemoryRevisionDraft {
                    scope: saved.memory().scope.clone(),
                    content: saved.memory().content.clone(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: saved.memory().valid_from_unix_seconds,
                    valid_to_unix_seconds: None,
                    citations: saved.memory().citations.clone(),
                },
            },
        )
        .await?;
    let copied_grant = grant(&fixture, &copied, purpose()).await;
    assert!(
        saved
            .admit_replay(
                &fixture.store,
                &receiver,
                copied_grant.policy_id(),
                &purpose()
            )
            .await
            .is_err()
    );
    let replay = saved
        .admit_replay(&fixture.store, &receiver, allowed.policy_id(), &purpose())
        .await?;
    let exported = replay.read_stored_turn(&fixture.store).await?;
    assert!(replay.read_stored_turn(&other.store).await.is_err());
    fixture
        .store
        .revoke_shared_experience(&fixture.owner, &allowed)
        .await?;
    assert!(
        saved
            .admit_replay(&fixture.store, &receiver, allowed.policy_id(), &purpose())
            .await
            .is_err()
    );
    assert!(replay.read_stored_turn(&fixture.store).await.is_err());
    assert_payloads(&exported, &observed); // Revocation cannot erase an earlier export.
    Ok(())
}

async fn store_claim(
    fixture: &Fixture,
    key: &str,
    content: String,
    source_content: Vec<u8>,
) -> MemoryRevisionRecord {
    let time = now_seconds();
    let citation = fixture
        .store
        .append_source(
            &fixture.owner,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::PersistedToolResult,
                event_key: key.into(),
                content: source_content,
                observed_at_unix_seconds: time,
            },
        )
        .await
        .unwrap();
    fixture
        .store
        .remember_memory(
            &fixture.owner,
            &MemoryDraft {
                stable_key: key.into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content,
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: time,
                    valid_to_unix_seconds: None,
                    citations: vec![citation],
                },
            },
        )
        .await
        .unwrap()
}

#[tokio::test]
async fn cold_native_memory_rejects_self_consistent_wrong_owner_source_and_withdrawn_revision()
-> Result<()> {
    let observed = capture_tests::captured_turn("input", "output");
    let fixture = Fixture::new(observed.owner()).await;
    let saved = observed
        .save_for_replay(&fixture.store, &fixture.owner, now_seconds())
        .await?;

    // Preserve canonical field order, and recompute the public observation hash.
    // This reaches the actual owner check rather than just malformed-JSON refusal.
    let wrong_owner = consumer().agent_id().clone();
    let changed_digest = Digest32::of_parts(&[
        b"hepta.native.observed-turn.v1",
        wrong_owner.as_str().as_bytes(),
        &observed.generation().to_be_bytes(),
        codex_request_digest(observed.binding()).as_array(),
        observed.binding().payload_digest.as_array(),
        Digest32::of_bytes(observed.terminal_payload()).as_array(),
        Digest32::of_bytes(observed.output_payload()).as_array(),
    ]);
    let changed = saved
        .memory()
        .content
        .replace(
            &format!("\"owner\":\"{}\"", observed.owner().as_str()),
            &format!("\"owner\":\"{}\"", wrong_owner.as_str()),
        )
        .replace(
            &format!(
                "\"observation_digest\":{}",
                serde_json::to_string(&observed.digest().into_array())?
            ),
            &format!(
                "\"observation_digest\":{}",
                serde_json::to_string(&changed_digest.into_array())?
            ),
        );
    let wrong_owner_record = store_claim(
        &fixture,
        "wrong-owner-claim",
        changed.clone(),
        changed.into_bytes(),
    )
    .await;
    assert!(matches!(
        NativeStoredTurnV1::read_owner(&fixture.store, &fixture.owner, &wrong_owner_record.id)
            .await,
        Err(NativeTurnReplayErrorV1::Binding("document source owner"))
    ));

    let wrong_source = store_claim(
        &fixture,
        "wrong-source-claim",
        saved.memory().content.clone(),
        b"different original source bytes".to_vec(),
    )
    .await;
    assert!(matches!(
        NativeStoredTurnV1::read_owner(&fixture.store, &fixture.owner, &wrong_source.id).await,
        Err(NativeTurnReplayErrorV1::Binding(
            "complete original source citation"
        ))
    ));

    let replaced = saved.memory().content.replace(
        &format!(
            "\"request_payload\":{}",
            serde_json::to_string(observed.request_payload())?
        ),
        &format!(
            "\"request_payload\":{}",
            serde_json::to_string(b"substituted input".as_slice())?
        ),
    );
    let replaced_record = store_claim(
        &fixture,
        "replaced-input-claim",
        replaced.clone(),
        replaced.into_bytes(),
    )
    .await;
    assert!(matches!(
        NativeStoredTurnV1::read_owner(&fixture.store, &fixture.owner, &replaced_record.id).await,
        Err(NativeTurnReplayErrorV1::Binding(
            "stored observation content"
        ))
    ));

    let allowed = grant(&fixture, saved.memory(), purpose()).await;
    let replay = saved
        .admit_replay(&fixture.store, &consumer(), allowed.policy_id(), &purpose())
        .await?;
    let revised = fixture
        .store
        .correct_memory(
            &fixture.owner,
            &saved.memory().id.memory_id,
            saved.memory().id.revision,
            &MemoryRevisionDraft {
                scope: CognitiveScope::AgentPrivate,
                content: saved.memory().content.clone(),
                verification: MemoryVerification::Verified,
                lifecycle: MemoryLifecycleState::Active,
                valid_from_unix_seconds: saved.memory().valid_from_unix_seconds,
                valid_to_unix_seconds: None,
                citations: saved.memory().citations.clone(),
            },
        )
        .await?;
    assert!(replay.read_stored_turn(&fixture.store).await.is_err());
    assert!(
        NativeStoredTurnV1::read_owner(&fixture.store, &fixture.owner, &saved.memory().id)
            .await
            .is_err()
    );
    let current =
        NativeStoredTurnV1::read_owner(&fixture.store, &fixture.owner, &revised.id).await?;
    let new_grant = grant(&fixture, current.memory(), purpose()).await;
    let current_replay = current
        .admit_replay(
            &fixture.store,
            &consumer(),
            new_grant.policy_id(),
            &purpose(),
        )
        .await?;
    fixture
        .store
        .forget_memory(
            &fixture.owner,
            &revised.id.memory_id,
            revised.id.revision,
            &ForgetMemoryDraft {
                scope: CognitiveScope::AgentPrivate,
                reason: "explicit fixture withdrawal".into(),
                valid_from_unix_seconds: now_seconds(),
                citations: revised.citations.clone(),
            },
        )
        .await?;
    assert!(
        current_replay
            .read_stored_turn(&fixture.store)
            .await
            .is_err()
    );
    assert!(
        NativeStoredTurnV1::read_owner(&fixture.store, &fixture.owner, &revised.id)
            .await
            .is_err()
    );
    Ok(())
}

#[tokio::test]
async fn native_memory_whole_document_limit_precedes_both_persistent_appends() -> Result<()> {
    let text = "x".repeat(20 * 1024);
    let observed = capture_tests::captured_turn("bounded full input", &text);
    assert!(
        observed.request_payload().len()
            + observed.terminal_payload().len()
            + observed.output_payload().len()
            < MAX_NATIVE_MEMORY_DOCUMENT_BYTES_V1
    );
    assert!(
        serde_json::to_vec(&(
            observed.request_payload(),
            observed.terminal_payload(),
            observed.output_payload()
        ))?
        .len()
            > MAX_NATIVE_MEMORY_DOCUMENT_BYTES_V1
    );
    let fixture = Fixture::new(observed.owner()).await;
    let time = now_seconds();
    assert!(matches!(
        observed
            .save_for_replay(&fixture.store, &fixture.owner, time)
            .await,
        Err(NativeTurnReplayErrorV1::MemoryBound)
    ));

    // Different content under the exact keys must still be creatable: an
    // accidental earlier source/Memory append would make these writes conflict.
    let key = format!("native-turn:{}", observed.digest());
    let probe = fixture
        .store
        .append_source(
            &fixture.owner,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::PersistedToolResult,
                event_key: key.clone(),
                content: b"post-refusal source probe".to_vec(),
                observed_at_unix_seconds: time,
            },
        )
        .await?;
    fixture
        .store
        .remember_memory(
            &fixture.owner,
            &MemoryDraft {
                stable_key: key,
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: "post-refusal Memory probe".into(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: time,
                    valid_to_unix_seconds: None,
                    citations: vec![probe],
                },
            },
        )
        .await?;
    assert_eq!(
        serde_json::from_slice::<NativeRunOutput>(observed.output_payload())?.output,
        text
    );
    Ok(())
}

/// The current physical fixture also exercises the newer finite teacher domain.
/// Refusal must occur before either old Memory V1 append; no profile is stripped.
pub(super) async fn assert_teacher_profile_not_downgraded(
    observed: &NativeObservedTurnV1,
) -> Result<()> {
    assert!(observed.teacher_profile_digest().is_some());
    let fixture = Fixture::new(observed.owner()).await;
    assert!(matches!(
        observed
            .save_for_replay(&fixture.store, &fixture.owner, now_seconds())
            .await,
        Err(NativeTurnReplayErrorV1::Binding(
            "finite teacher profile is not Memory V1"
        ))
    ));
    // If refusal had mutated either original stable key, this different-content
    // source/Memory claim would conflict with that prior append.
    let content = "post-profile-refusal probe";
    let probe = store_claim(
        &fixture,
        &format!("native-turn:{}", observed.digest()),
        content.into(),
        content.as_bytes().to_vec(),
    )
    .await;
    assert_eq!(probe.content, content);
    fixture.store.close().await;
    Ok(())
}
