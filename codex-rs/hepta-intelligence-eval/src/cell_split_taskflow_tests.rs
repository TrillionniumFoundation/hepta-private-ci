use super::*;

fn role_replay() -> CellRoleQualificationReplayV1 {
    use codex_hepta_cell_roles::RoleIndependentEvaluatorDispositionV1;
    use codex_hepta_cell_roles::RoleIndependentEvaluatorReceiptV1;
    use codex_hepta_cell_roles::RoleQualificationEvidenceOriginV1;
    use codex_hepta_cell_roles::RoleQualificationReceiptV1;
    use codex_hepta_types::AuthorityPosture;
    use codex_hepta_types::CellRoleV1;
    let mut qualification = RoleQualificationReceiptV1 {
        cell_id: id("memory-read-cell"),
        generation: Generation::new(/*value*/ 1).expect("generation"),
        role: CellRoleV1::MemoryRead,
        definition_digest: Digest32::of_bytes(b"definition"),
        artifact_receipt_digest: Digest32::of_bytes(b"artifact"),
        step_receipt_digest: Digest32::of_bytes(b"step"),
        metric_receipt_digest: Digest32::of_bytes(b"metric"),
        fault_receipt_digest: Digest32::of_bytes(b"fault"),
        evaluator_receipt_digest: Digest32::ZERO,
        origin: RoleQualificationEvidenceOriginV1::RepositoryQualification,
        authority: AuthorityPosture::DENY_ALL,
    };
    // Construct the original pre-evaluator protocol from its five records.
    // Keep the fixture independent of the new receipt accessor.
    let mut evidence = b"hepta.cell-role.qualification.evidence-bundle.v1".to_vec();
    for part in [
        qualification.definition_digest,
        qualification.artifact_receipt_digest,
        qualification.step_receipt_digest,
        qualification.metric_receipt_digest,
        qualification.fault_receipt_digest,
    ] {
        evidence.extend_from_slice(&(part.as_array().len() as u64).to_be_bytes());
        evidence.extend_from_slice(part.as_array());
    }
    let evaluator = RoleIndependentEvaluatorReceiptV1 {
        cell_id: id("memory-read-cell"),
        generation: Generation::new(/*value*/ 1).expect("generation"),
        role: CellRoleV1::MemoryRead,
        evaluator_id: id("independent-evaluator"),
        proposer_id: id("role-proposer"),
        evaluated_receipt_digest: Digest32::of_bytes(&evidence),
        disposition: RoleIndependentEvaluatorDispositionV1::InsufficientEvidence,
        evidence_digest: Digest32::of_bytes(b"evaluator-evidence"),
        authority: AuthorityPosture::DENY_ALL,
    };
    qualification.evaluator_receipt_digest = evaluator.content_digest();
    CellRoleQualificationReplayV1 {
        qualification,
        evaluator,
    }
}
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn invalid_journal_and_oversized_payload_leave_taskflow_untouched() {
    let fixture = TaskFlowFixture::new();
    let store = AutomationStore::open(&fixture.layout).await.expect("store");
    let owner = CellSplitTaskFlowEvidenceJournalOwnerV1::new(
        store.clone(),
        taskflow_fence(/*generation*/ 1),
        /*lease_duration_ms*/ 100,
    )
    .expect("owner");
    let split = split();
    let mut journal = CellSplitLifecycleJournalV1::proposed(&split).expect("journal");
    journal
        .record_proposal(digest(/*seed*/ 150))
        .expect("proposal");
    let mut broken = journal.clone();
    broken.head_digest = digest(/*seed*/ 240);
    assert!(owner.commit_async(&broken, /*now_ms*/ 10).await.is_err());
    let oversized = vec![1; MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES + 1];
    assert!(
        owner
            .commit_async_with_role_qualification_payload(&journal, &oversized, /*now_ms*/ 10,)
            .await
            .is_err()
    );
    assert!(
        store
            .taskflow_run(&cell_split_run_id(&split.split_id))
            .await
            .expect("run")
            .is_none()
    );
    assert!(
        store
            .taskflow_definition(CELL_SPLIT_TASKFLOW_ID_V1, CELL_SPLIT_TASKFLOW_VERSION_V1,)
            .await
            .expect("definition")
            .is_none()
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn complete_role_payload_replays_and_retries_bind_the_last_record_including_empty() {
    let fixture = TaskFlowFixture::new();
    let store = AutomationStore::open(&fixture.layout).await.expect("store");
    let owner = CellSplitTaskFlowEvidenceJournalOwnerV1::new(
        store.clone(),
        taskflow_fence(/*generation*/ 1),
        /*lease_duration_ms*/ 100,
    )
    .expect("owner");
    let split = split();
    let mut journal = CellSplitLifecycleJournalV1::proposed(&split).expect("journal");
    journal
        .record_proposal(digest(/*seed*/ 150))
        .expect("proposal");
    let evidence = role_replay();
    let payload = evidence.encode_bounded().expect("typed payload");
    assert!(
        payload.len() > 256,
        "complete evidence exceeds the wait token budget"
    );
    owner
        .commit_async_with_role_qualification(&journal, &evidence, /*now_ms*/ 10)
        .await
        .expect("typed commit");
    let run_id = cell_split_run_id(&split.split_id);
    let first = store
        .taskflow_run(&run_id)
        .await
        .expect("run")
        .expect("present");
    assert_eq!(
        owner.load_async(&split.split_id).await.expect("load"),
        Some(journal.clone())
    );
    assert_eq!(
        owner
            .role_qualification_payloads_async(&split.split_id)
            .await
            .expect("payloads"),
        vec![payload.clone()]
    );
    assert!(owner.commit_async(&journal, /*now_ms*/ 10).await.is_err());
    assert_eq!(
        store.taskflow_run(&run_id).await.expect("run"),
        Some(first.clone())
    );
    owner
        .commit_async_with_role_qualification(&journal, &evidence, /*now_ms*/ 10)
        .await
        .expect("exact retry");
    journal
        .record_proposal(digest(/*seed*/ 151))
        .expect("next transition");
    owner
        .commit_async(&journal, /*now_ms*/ 10)
        .await
        .expect("empty next payload");
    let second = store
        .taskflow_run(&run_id)
        .await
        .expect("run")
        .expect("present");
    assert!(
        owner
            .commit_async_with_role_qualification(&journal, &evidence, /*now_ms*/ 10)
            .await
            .is_err()
    );
    assert_eq!(
        store.taskflow_run(&run_id).await.expect("run"),
        Some(second.clone())
    );
    owner
        .commit_async(&journal, /*now_ms*/ 10)
        .await
        .expect("exact empty retry");
    assert!(
        owner
            .read_lifecycle_snapshot(&split.split_id, &first, /*retain_payloads*/ false)
            .await
            .is_err()
    );
    assert_eq!(
        store.taskflow_run(&run_id).await.expect("run"),
        Some(second)
    );
    drop(owner);
    let reopened = CellSplitTaskFlowEvidenceJournalOwnerV1::new(
        store,
        taskflow_fence(/*generation*/ 2),
        /*lease_duration_ms*/ 100,
    )
    .expect("reopened owner");
    assert_eq!(
        reopened.load_async(&split.split_id).await.expect("replay"),
        Some(journal)
    );
    assert_eq!(
        reopened
            .role_qualification_payloads_async(&split.split_id)
            .await
            .expect("payload replay"),
        vec![payload]
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn lifecycle_replay_consumes_every_verified_page() {
    let fixture = TaskFlowFixture::new();
    let store = AutomationStore::open(&fixture.layout).await.expect("store");
    let owner = CellSplitTaskFlowEvidenceJournalOwnerV1::new(
        store.clone(),
        taskflow_fence(/*generation*/ 1),
        /*lease_duration_ms*/ 100,
    )
    .expect("owner");
    let split = split();
    let mut journal = CellSplitLifecycleJournalV1::proposed(&split).expect("journal");
    // Each lifecycle record creates Wait and Resume events; cross the
    // engine's 256-row page with one fixed, verified run snapshot.
    for sequence in 0_u64..130 {
        journal
            .record_proposal(Digest32::of_bytes(&sequence.to_be_bytes()))
            .expect("proposal");
    }
    owner
        .commit_async(&journal, /*now_ms*/ 10)
        .await
        .expect("multi-page commit");
    let first = store
        .taskflow_event_page(&cell_split_run_id(&split.split_id), /*cursor*/ None)
        .await
        .expect("first page");
    assert!(first.next_cursor.is_some());
    assert_eq!(
        owner.load_async(&split.split_id).await.expect("all pages"),
        Some(journal)
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn terminal_retry_completes_wait_and_resume_crash_boundaries_once() {
    for resume_before_crash in [false, true] {
        let fixture = TaskFlowFixture::new();
        let store = AutomationStore::open(&fixture.layout).await.expect("store");
        let owner = CellSplitTaskFlowEvidenceJournalOwnerV1::new(
            store.clone(),
            taskflow_fence(/*generation*/ 1),
            /*lease_duration_ms*/ 1,
        )
        .expect("owner");
        let split = split();
        let mut journal = CellSplitLifecycleJournalV1::proposed(&split).expect("journal");
        journal
            .record_proposal(digest(/*seed*/ 150))
            .expect("proposal");
        owner
            .commit_async(&journal, /*now_ms*/ 10)
            .await
            .expect("initial commit");
        journal
            .quarantine(digest(/*seed*/ 151))
            .expect("terminal lifecycle");
        let event = journal.events.last().expect("last");
        let token = encode_lifecycle_event(event, /*payload*/ None);
        let run_id = cell_split_run_id(&split.split_id);
        let mut run = store
            .taskflow_run(&run_id)
            .await
            .expect("run")
            .expect("present");
        let wait = TaskFlowCommand::new(
            run_id.clone(),
            format!("{run_id}:event:{}:wait", event.sequence),
            taskflow_fence(/*generation*/ 1),
            run.revision,
            TaskFlowTransition::Wait {
                token: token.clone(),
                resume_node: Some(lifecycle_node(event.to).to_string()),
            },
            /*now_ms*/ 10,
        )
        .expect("wait");
        store
            .apply_taskflow_command(&wait)
            .await
            .expect("persist wait");
        if resume_before_crash {
            run = store
                .taskflow_run(&run_id)
                .await
                .expect("run")
                .expect("present");
            let resume = TaskFlowCommand::new(
                run_id.clone(),
                format!("{run_id}:event:{}:resume", event.sequence),
                taskflow_fence(/*generation*/ 1),
                run.revision,
                TaskFlowTransition::Resume { token },
                /*now_ms*/ 10,
            )
            .expect("resume");
            store
                .apply_taskflow_command(&resume)
                .await
                .expect("persist resume");
        }
        drop(owner);
        let reopened = CellSplitTaskFlowEvidenceJournalOwnerV1::new(
            store.clone(),
            taskflow_fence(/*generation*/ 2),
            /*lease_duration_ms*/ 100,
        )
        .expect("reopen");
        reopened
            .commit_async(&journal, /*now_ms*/ 20)
            .await
            .expect("finish suffix");
        let terminal = store
            .taskflow_run(&run_id)
            .await
            .expect("run")
            .expect("present");
        assert_eq!(terminal.state, TaskFlowRunState::Failed);
        assert_eq!(
            reopened.load_async(&split.split_id).await.expect("load"),
            Some(journal.clone())
        );
        assert_eq!(journal.events.len(), 2);
        reopened
            .commit_async(&journal, /*now_ms*/ 20)
            .await
            .expect("terminal retry");
        assert_eq!(
            store.taskflow_run(&run_id).await.expect("run"),
            Some(terminal)
        );
    }
}

#[test]
fn legacy_payload_decode_checks_capacity_before_allocation() {
    let encoded = "00".repeat(MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES + 1);
    assert!(hex_decode(&encoded).is_err());
    assert_eq!(hex_decode("00ff").expect("legacy bytes"), vec![0, 255]);
}
