use codex_hepta_contracts::Sha256Digest;

use super::MAX_SHARED_EXPERIENCE_READBACK_BYTES_V1;
use super::SharedExperienceReadbackV1;
use super::now;
use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::CognitiveStoreError;
use crate::FederationConsumerAccess;
use crate::MemoryDraft;
use crate::SharedExperienceGrantV1;
use crate::SharedExperiencePurposeV1;
use crate::SharedExperienceUseV1;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::memory_revision;
use crate::cognitive_test_support::source;
use crate::cognitive_test_support::workspace;
use pretty_assertions::assert_eq;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

async fn replay_fixture() -> TestResult<(
    tempfile::TempDir,
    CognitiveStore,
    CognitiveAccess,
    SharedExperienceGrantV1,
    SharedExperienceUseV1,
)> {
    let temp = tempfile::tempdir()?;
    let owner = agent_id(/*suffix*/ 41);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await?;
    let access = CognitiveAccess::agent_private(owner);
    let citation = store
        .append_source(
            &access,
            &source(
                CognitiveScope::AgentPrivate,
                "readback.source",
                "original evidence",
            ),
        )
        .await?;
    let memory = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "readback.memory".into(),
                revision: memory_revision(
                    CognitiveScope::AgentPrivate,
                    "private source text must not enter the readback",
                    citation,
                ),
            },
        )
        .await?;
    let request = SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id,
        memory_revision: 1,
        consumer: FederationConsumerAccess::new(
            agent_id(/*suffix*/ 42),
            workspace("readback.consumer"),
        ),
        purpose: SharedExperiencePurposeV1::Replay {
            parameter_scope: "cell.action-head".into(),
            artifact_consumer: agent_id(/*suffix*/ 42),
        },
        expires_at_unix_seconds: now()? + 3600,
    };
    let receipt = store
        .grant_shared_experience(&access, &request, /*expected_revision*/ 0)
        .await?;
    Ok((temp, store, access, request, receipt))
}

#[tokio::test]
async fn pinned_readback_reopens_original_owner_and_preserves_exact_receipt() -> TestResult {
    let (temp, store, access, request, receipt) = replay_fixture().await?;
    let pin = receipt.readback().unwrap();
    let bytes = pin.to_bytes().unwrap();
    assert!(
        !String::from_utf8(bytes.clone())
            .unwrap()
            .contains(&receipt.memory().content)
    );
    let decoded = SharedExperienceReadbackV1::from_bytes(&bytes).unwrap();
    assert_eq!(decoded, pin);
    store.pool.close().await;
    drop(store);
    let reopened = CognitiveStore::open(&layout(&temp, access.agent_id()))
        .await
        .unwrap();
    let current = reopened
        .read_shared_experience_pinned(&request.consumer, &request.purpose, &decoded)
        .await
        .unwrap();
    assert_eq!(current, receipt);
    reopened
        .revalidate_shared_experience(&current)
        .await
        .unwrap();

    let original: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
    let mut unknown = original.clone();
    unknown["authorized"] = serde_json::json!(true);
    let mut other_version = original.clone();
    other_version["schema_version"] = serde_json::json!(2);
    let mut zero_revision = original.clone();
    zero_revision["policy_revision"] = serde_json::json!(0);
    let mut invalid_owner = original.clone();
    invalid_owner["owner_id"] = serde_json::json!("not-an-agent-id");
    let mut invalid_digest = original;
    invalid_digest["observed_use_sha256"] = serde_json::json!("not-a-digest");
    for value in [
        unknown,
        other_version,
        zero_revision,
        invalid_owner,
        invalid_digest,
    ] {
        assert!(
            SharedExperienceReadbackV1::from_bytes(&serde_json::to_vec(&value).unwrap()).is_err()
        );
    }
    let duplicate = format!(
        "{{\"schema_version\":1,{}",
        std::str::from_utf8(&bytes).unwrap().trim_start_matches('{')
    );
    assert!(SharedExperienceReadbackV1::from_bytes(duplicate.as_bytes()).is_err());
    let mut trailing = bytes;
    trailing.extend_from_slice(b"{}");
    assert!(SharedExperienceReadbackV1::from_bytes(&trailing).is_err());
    assert!(
        SharedExperienceReadbackV1::from_bytes(
            &[b' '; MAX_SHARED_EXPERIENCE_READBACK_BYTES_V1 + 1]
        )
        .is_err()
    );
    Ok(())
}

#[tokio::test]
async fn pinned_readback_refuses_context_changes_and_stale_authority() -> TestResult {
    let (temp, store, access, mut request, receipt) = replay_fixture().await?;
    let pin = receipt.readback().unwrap();
    let other_owner = CognitiveStore::open(&layout(&temp, &agent_id(/*suffix*/ 43)))
        .await
        .unwrap();
    assert!(matches!(
        other_owner.read_shared_experience_pinned(&request.consumer, &request.purpose, &pin).await,
        Err(CognitiveStoreError::AccessDenied(message)) if message == "wrong shared source owner"
    ));
    for consumer in [
        FederationConsumerAccess::new(
            agent_id(/*suffix*/ 44),
            request.consumer.workspace_sha256().clone(),
        ),
        FederationConsumerAccess::new(agent_id(/*suffix*/ 42), workspace("other.workspace")),
    ] {
        assert!(matches!(
            store
                .read_shared_experience_pinned(&consumer, &request.purpose, &pin)
                .await,
            Err(CognitiveStoreError::AccessDenied(_))
        ));
    }
    for purpose in [
        SharedExperiencePurposeV1::Recall,
        SharedExperiencePurposeV1::Replay {
            parameter_scope: "other.head".into(),
            artifact_consumer: agent_id(/*suffix*/ 42),
        },
        SharedExperiencePurposeV1::Replay {
            parameter_scope: "cell.action-head".into(),
            artifact_consumer: agent_id(/*suffix*/ 44),
        },
    ] {
        assert!(matches!(
            store
                .read_shared_experience_pinned(&request.consumer, &purpose, &pin)
                .await,
            Err(CognitiveStoreError::AccessDenied(_))
        ));
    }
    let mut recall_request = request.clone();
    recall_request.purpose = SharedExperiencePurposeV1::Recall;
    let recall = store
        .grant_shared_experience(&access, &recall_request, /*expected_revision*/ 0)
        .await
        .unwrap();
    assert!(matches!(
        store
            .read_shared_experience_pinned(
                &request.consumer,
                &request.purpose,
                &recall.readback().unwrap()
            )
            .await,
        Err(CognitiveStoreError::AccessDenied(_))
    ));
    let mut forged = serde_json::to_value(&pin.0).unwrap();
    forged["observed_use_sha256"] =
        serde_json::json!(Sha256Digest::for_bytes(b"different observation"));
    let forged =
        SharedExperienceReadbackV1::from_bytes(&serde_json::to_vec(&forged).unwrap()).unwrap();
    assert!(matches!(
        store.read_shared_experience_pinned(&request.consumer, &request.purpose, &forged).await,
        Err(CognitiveStoreError::Conflict(message)) if message == "shared use binding changed"
    ));
    request.expires_at_unix_seconds += 1;
    let renewed = store
        .grant_shared_experience(&access, &request, /*expected_revision*/ 1)
        .await
        .unwrap();
    assert!(matches!(
        store
            .read_shared_experience_pinned(&request.consumer, &request.purpose, &pin)
            .await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    assert!(matches!(
        store.revalidate_shared_experience(&receipt).await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    let renewed_pin = renewed.readback().unwrap();
    assert_eq!(
        store
            .read_shared_experience_pinned(&request.consumer, &request.purpose, &renewed_pin)
            .await
            .unwrap(),
        renewed
    );
    store
        .revoke_shared_experience(&access, &renewed)
        .await
        .unwrap();
    assert!(matches!(
        store
            .read_shared_experience_pinned(&request.consumer, &request.purpose, &renewed_pin)
            .await,
        Err(CognitiveStoreError::AccessDenied(_))
    ));
    store.pool.close().await;
    drop(store);
    let reopened = CognitiveStore::open(&layout(&temp, access.agent_id()))
        .await
        .unwrap();
    assert!(matches!(
        reopened
            .read_shared_experience_pinned(&request.consumer, &request.purpose, &renewed_pin)
            .await,
        Err(CognitiveStoreError::AccessDenied(_))
    ));
    Ok(())
}

#[tokio::test]
async fn pinned_readback_binds_full_memory_and_refuses_memory_successor() -> TestResult {
    let (_temp, store, access, request, receipt) = replay_fixture().await?;
    let pin = receipt.readback().unwrap();
    // The support digest deliberately excludes these observation fields. A
    // historical readback must still bind them, preserving full receipt equality.
    for changed in [
        {
            let mut value = receipt.clone();
            value.memory.valid_to_unix_seconds = Some(now().unwrap() + 60);
            value
        },
        {
            let mut value = receipt.clone();
            value.memory.citations.clear();
            value
        },
        {
            let mut value = receipt.clone();
            value.expires_at_unix_seconds += 1;
            value
        },
    ] {
        assert_eq!(
            changed.source_support_digest(),
            receipt.source_support_digest()
        );
        assert_ne!(changed.readback().unwrap(), pin);
        assert!(matches!(
            store
                .read_shared_experience_pinned(
                    &request.consumer,
                    &request.purpose,
                    &changed.readback().unwrap()
                )
                .await,
            Err(CognitiveStoreError::Conflict(_))
        ));
        assert!(matches!(
            store.revalidate_shared_experience(&changed).await,
            Err(CognitiveStoreError::Conflict(_))
        ));
    }
    store
        .correct_memory(
            &access,
            &receipt.memory.id.memory_id,
            /*expected_revision*/ 1,
            &memory_revision(
                CognitiveScope::AgentPrivate,
                "corrected original evidence",
                receipt.memory.citations[0].clone(),
            ),
        )
        .await
        .unwrap();
    assert!(
        matches!(store.read_shared_experience_pinned(&request.consumer, &request.purpose, &pin).await,
        Err(CognitiveStoreError::Conflict(message)) if message == "shared source changed or withdrawn")
    );
    assert!(matches!(store.revalidate_shared_experience(&receipt).await,
        Err(CognitiveStoreError::Conflict(message)) if message == "shared source changed or withdrawn"));
    Ok(())
}
