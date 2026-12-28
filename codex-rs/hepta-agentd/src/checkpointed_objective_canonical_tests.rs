use super::*;
use crate::checkpointed_objective_host as objective_host;
use crate::intelligence_product::checkpointed_host_fixture;
use pretty_assertions::assert_eq;
use std::collections::VecDeque;
use std::sync::Mutex;
use std::time::Duration;

#[path = "checkpointed_objective_canonical_test_support.rs"]
mod support;
use support::HostFixture;

#[path = "checkpointed_objective_startup_tests.rs"]
mod startup;

struct QueuedProvider {
    invocations: Mutex<VecDeque<AgentdProductQualifiedInvocationV1>>,
    contexts: Mutex<Vec<AgentdCheckpointedIntelligenceInvocationContextV1>>,
}
impl AgentdCheckpointedIntelligenceInvocationProviderV1 for QueuedProvider {
    fn build_checkpointed_product_qualified(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        context: &AgentdCheckpointedIntelligenceInvocationContextV1,
    ) -> Result<AgentdProductQualifiedInvocationV1, AgentdError> {
        context.require_record(record)?;
        context.require_host(identity)?;
        self.contexts
            .lock()
            .expect("contexts")
            .push(context.clone());
        self.invocations
            .lock()
            .expect("invocations")
            .pop_front()
            .ok_or_else(|| invalid("unexpected extra provider call"))
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_checkpointed_host_preserves_canonical_binding_and_exact_authenticated_replay() {
    let f = HostFixture::open(crate::intelligence_product::test_objective_profile()).await;
    let observed = crate::authbus_ingress::now_ms().expect("clock") * 1_000;
    let cutoff = observed + 120_000_999;
    let (runner, first) = checkpointed_host_fixture(
        f.authority.path(),
        observed,
        cutoff,
        /*body_generation*/ 2,
    );
    let (_, mut replay) = checkpointed_host_fixture(
        f.authority.path(),
        observed,
        cutoff,
        /*body_generation*/ 2,
    );
    // Reuse the same independent evaluator's immutable qualification and
    // attestation. No production trust or seal is minted by the provider.
    replay.evaluation = first.evaluation.clone();
    replay.invocation.inputs.objective_context.now_unix_micros += 600_000_000;
    let request = f.request(&first);
    let provider = Arc::new(QueuedProvider {
        invocations: Mutex::new(VecDeque::from([first, replay])),
        contexts: Mutex::new(Vec::new()),
    });
    let runner = Arc::new(runner);
    f.state
        .install_checkpointed_canonical_intelligence(runner.clone(), provider.clone())
        .expect("explicit in-process installation");
    assert!(!f.state.canonical_intelligence_enabled());
    let objective_host::ObjectiveStartResult::Admitted(first) = f
        .host
        .submit(&f.state, request.clone(), /*current_generation*/ 2)
        .await
        .expect("real canonical host submission")
    else {
        panic!("compiled fixture must be admitted");
    };
    let record = f.record();
    assert_eq!(first.admission.disposition, "compiled");
    assert!(!first.admission.idempotent);
    assert_eq!(
        first.execution,
        objective_host::objective_execution_binding(&record, "compiled")
    );
    assert_eq!(
        first.execution.as_ref().expect("execution").deadline_ms,
        cutoff / 1_000
    );
    assert_eq!(f.state.active_run_count().expect("runs"), 1);
    assert_eq!(runner.telemetry().snapshot().tracked_run_dwell, 1);

    let objective_host::ObjectiveStartResult::Admitted(replayed) = f
        .host
        .submit(&f.state, request.clone(), /*current_generation*/ 2)
        .await
        .expect("exact authenticated replay")
    else {
        panic!("exact replay must retain its publication");
    };
    assert!(replayed.admission.idempotent);
    assert_eq!(replayed.execution, first.execution);
    assert_eq!(
        replayed.admission.publication_digest,
        first.admission.publication_digest
    );
    assert_eq!(f.record(), record);
    assert_eq!(f.state.active_run_count().expect("same run"), 1);
    assert_eq!(runner.telemetry().snapshot().tracked_run_dwell, 1);
    let retained = {
        let contexts = provider.contexts.lock().expect("contexts");
        assert_eq!(contexts.len(), 2);
        assert!(!contexts[0].authenticated_replay());
        assert!(contexts[1].authenticated_replay());
        assert_eq!(contexts[0].original, contexts[1].original);
        assert!(Arc::ptr_eq(&contexts[0].root, &f.host.owned_root));
        assert!(Arc::ptr_eq(&contexts[1].root, &f.host.owned_root));
        contexts[0].clone()
    };
    let mut changed = record.clone();
    changed.snapshot.fence_digest = support::digest("substituted-fence");
    assert!(retained.require_record(&changed).is_err());
    assert!(
        f.state
            .install_checkpointed_canonical_intelligence(runner, provider.clone())
            .is_err()
    );

    f.revoke();
    assert!(
        f.host
            .submit(&f.state, request, /*current_generation*/ 2)
            .await
            .is_err()
    );
    assert_eq!(
        provider
            .contexts
            .lock()
            .expect("no unauthorized call")
            .len(),
        2
    );
    let root_path = f.host.owned_root.path().to_path_buf();
    let moved = root_path.with_extension("retained-original");
    std::fs::rename(&root_path, &moved)
        .expect("replace path while retaining the original descriptor");
    std::fs::create_dir(&root_path).expect("different directory at the old path");
    assert!(retained.require_live().is_err());
}

struct BlockingProvider {
    entered: Mutex<Option<tokio::sync::oneshot::Sender<()>>>,
    release: Mutex<std::sync::mpsc::Receiver<()>>,
}
impl AgentdCheckpointedIntelligenceInvocationProviderV1 for BlockingProvider {
    fn build_checkpointed_product_qualified(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        context: &AgentdCheckpointedIntelligenceInvocationContextV1,
    ) -> Result<AgentdProductQualifiedInvocationV1, AgentdError> {
        context.require_record(record)?;
        context.require_host(identity)?;
        self.entered
            .lock()
            .expect("entered")
            .take()
            .expect("one provider call")
            .send(())
            .expect("test observer");
        self.release
            .lock()
            .expect("release")
            .recv_timeout(Duration::from_secs(/*secs*/ 10))
            .map_err(|_| invalid("test provider release deadline"))?;
        Err(invalid("provider released without an invocation"))
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn cancelling_host_wait_retains_the_original_root_until_provider_work_finishes() {
    let f = HostFixture::open(crate::intelligence_product::test_objective_profile()).await;
    let observed = crate::authbus_ingress::now_ms().expect("clock") * 1_000;
    let (runner, invocation) = checkpointed_host_fixture(
        f.authority.path(),
        observed,
        observed + 120_000_000,
        /*body_generation*/ 2,
    );
    let request = f.request(&invocation);
    let (entered_sender, entered) = tokio::sync::oneshot::channel();
    let (release, blocked) = std::sync::mpsc::channel();
    let provider = Arc::new(BlockingProvider {
        entered: Mutex::new(Some(entered_sender)),
        release: Mutex::new(blocked),
    });
    f.state
        .install_checkpointed_canonical_intelligence(Arc::new(runner), provider)
        .expect("explicit blocked provider");
    let original_root = Arc::downgrade(&f.host.owned_root);
    let state = Arc::clone(&f.state);
    let host = Arc::clone(&f.host);
    let task = tokio::spawn(async move {
        host.submit(&state, request, /*current_generation*/ 2).await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 10), entered)
        .await
        .expect("provider entered within its original window")
        .expect("provider entry signal");
    let record = f.record();
    assert_eq!(record.snapshot.generation, 2);
    assert_eq!(f.state.active_run_count().expect("not yet admitted"), 0);
    let HostFixture {
        state,
        host,
        owner,
        authority,
        registry,
        ..
    } = f;
    drop(state);
    drop(host);
    drop(registry);
    task.abort();
    match task.await {
        Err(error) => assert!(error.is_cancelled()),
        Ok(_) => panic!("waiter was not cancelled"),
    }
    assert!(
        original_root.upgrade().is_some(),
        "the blocked worker retains the original root"
    );
    release.send(()).expect("release the same worker");
    tokio::time::timeout(Duration::from_secs(/*secs*/ 10), async {
        while original_root.upgrade().is_some() {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("root released after the original worker finished");
    drop(authority);
    drop(owner);
}
