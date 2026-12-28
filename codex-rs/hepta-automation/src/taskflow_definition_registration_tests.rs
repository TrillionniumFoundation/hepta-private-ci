use super::*;

const OWNER: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";

fn definition() -> TaskFlowDefinition {
    TaskFlowDefinition::new(
        "registration",
        1,
        "work",
        vec![
            TaskFlowNodeSpec::new("work", TaskFlowNodeKind::Activity),
            TaskFlowNodeSpec::new("success", TaskFlowNodeKind::TerminalSuccess),
            TaskFlowNodeSpec::new("failure", TaskFlowNodeKind::TerminalFailure),
        ],
        vec![
            TaskFlowEdgeSpec::new("work", "success"),
            TaskFlowEdgeSpec::new("work", "failure"),
        ],
        Vec::new(),
        Sha256Digest::for_bytes(b"registration-policy"),
    )
    .expect("valid definition")
}

fn fence(owner: &AgentId, generation: u64) -> TaskFlowFence {
    TaskFlowFence::new(
        owner.clone(),
        "registration-owner",
        1,
        generation,
        "registration-fence",
    )
    .expect("valid fence")
}

#[tokio::test]
async fn registration_rejects_noncanonical_digest_before_writing_and_reopens() {
    for digest in [
        Sha256Digest::for_bytes(b"uncomputed-taskflow-definition"),
        Sha256Digest::for_bytes(b"different-definition"),
    ] {
        let temp = tempfile::tempdir().expect("temp root");
        let root = temp
            .path()
            .canonicalize()
            .expect("canonical root")
            .join("automation");
        let owner = AgentId::parse(OWNER).expect("owner");
        let store = AutomationStore::open_root(root.clone(), owner.clone())
            .await
            .expect("open store");
        let valid = definition();
        let mut rejected = valid.clone();
        rejected.definition_digest = digest;
        let fence = fence(&owner, 1);
        assert!(matches!(
            store
                .register_taskflow_definition(&rejected, &fence, 10)
                .await,
            Err(TaskFlowError::Corrupt(_))
        ));
        let retained: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM taskflow_definitions")
            .fetch_one(store.taskflow_pool())
            .await
            .expect("read definition count");
        assert_eq!(retained, 0);
        assert_eq!(
            store
                .taskflow_definition(&valid.workflow_id, valid.version)
                .await
                .expect("read rejected version"),
            None
        );
        let registered = store
            .register_taskflow_definition(&valid, &fence, 11)
            .await
            .expect("register valid version");
        assert!(registered.inserted);
        assert_eq!(registered.definition_digest, valid.definition_digest);
        let run = store
            .create_taskflow_run(
                "registration-run",
                &valid.workflow_id,
                valid.version,
                valid.definition_digest(),
                "registration-thread",
                12,
            )
            .await
            .expect("create valid run");
        store.close().await;
        let reopened = AutomationStore::open_root(root, owner)
            .await
            .expect("reopen after rejected registration");
        assert_eq!(
            reopened
                .taskflow_definition(&valid.workflow_id, valid.version)
                .await
                .expect("read canonical definition"),
            Some(valid)
        );
        assert_eq!(
            reopened
                .taskflow_run(&run.run_id)
                .await
                .expect("read retained run"),
            Some(run)
        );
        reopened.close().await;
    }
}

#[tokio::test]
async fn canonical_definition_registration_replay_preserves_original_record() {
    let temp = tempfile::tempdir().expect("temp root");
    let root = temp
        .path()
        .canonicalize()
        .expect("canonical root")
        .join("automation");
    let owner = AgentId::parse(OWNER).expect("owner");
    let store = AutomationStore::open_root(root.clone(), owner.clone())
        .await
        .expect("open store");
    let definition = definition();
    let first = store
        .register_taskflow_definition(&definition, &fence(&owner, 1), 10)
        .await
        .expect("register definition");
    let replay = store
        .register_taskflow_definition(&definition, &fence(&owner, 2), 20)
        .await
        .expect("replay exact definition");
    assert!(first.inserted);
    assert!(!replay.inserted);
    assert_eq!(replay.definition_digest, first.definition_digest);
    assert_eq!(replay.registered_generation, first.registered_generation);
    let retained: (i64, i64, i64) = sqlx::query_as("SELECT COUNT(*), MIN(registered_generation), MIN(registered_at_ms) FROM taskflow_definitions")
        .fetch_one(store.taskflow_pool()).await.expect("read original registration");
    assert_eq!(retained, (1, 1, 10));
    store.close().await;
    let reopened = AutomationStore::open_root(root, owner)
        .await
        .expect("reopen canonical replay");
    assert_eq!(
        reopened
            .taskflow_definition(&definition.workflow_id, definition.version)
            .await
            .expect("read exact definition"),
        Some(definition)
    );
    reopened.close().await;
}
