use super::*;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

struct Provider<F>(Mutex<Option<F>>);

impl<F> AgentdIntelligenceInvocationProviderV1 for Provider<F>
where
    F: FnOnce(
            &AgentdIdentity,
            &RunStartRecordV1,
        ) -> Result<AgentdIntelligenceInvocationV1, AgentdError>
        + Send,
{
    fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let call = self
            .0
            .lock()
            .map_err(|_| AgentdError::Protocol("fixture provider lock".to_owned()))?
            .take()
            .ok_or_else(|| AgentdError::Protocol("provider called twice".to_owned()))?;
        call(identity, record)
    }
}

fn provider<F>(call: F) -> Arc<dyn AgentdIntelligenceInvocationProviderV1>
where
    F: FnOnce(
            &AgentdIdentity,
            &RunStartRecordV1,
        ) -> Result<AgentdIntelligenceInvocationV1, AgentdError>
        + Send
        + 'static,
{
    Arc::new(Provider(Mutex::new(Some(call))))
}

fn invocation_fixture(
    budget_micros: u64,
) -> (
    crate::intelligence_authority_test_support::AuthorityDirectory,
    AgentdIntelligenceProductRunnerV1,
    AgentdIdentity,
    RunStartRecordV1,
    AgentdIntelligenceInvocationV1,
) {
    let fixture = fixture();
    let temp = authority_test_directory().expect("temporary host root");
    let root = temp.path().canonicalize().expect("absolute host root");
    let fleet = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet");
    let agent_id = AgentId::parse("00000000-0000-4000-8000-000000000032").expect("agent");
    let layout = fleet.layout().agent(&agent_id);
    let generation = fixture.request.snapshot.body_generation().get();
    let identity = AgentdIdentity {
        agent_id,
        spawn_generation: generation.checked_sub(1).expect("spawn predecessor"),
        home_root: layout.home_root().to_owned(),
        run_root: layout.run_root().to_owned(),
        fleet_root: root.join("fleet"),
        workspace: root.join("work"),
        control_socket: root.join("control.sock"),
        app_server_socket: root.join("app.sock"),
        resources: ResourceBudget::local_default(),
        layout,
    };
    let mut record = crate::objective_runtime::test_run_start_record(
        fixture.request.run_id.as_str(),
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    record.snapshot.objective_digest = fixture.request.snapshot.objective_digest();
    record.snapshot.authority_epoch = fixture.request.snapshot.authority_epoch();
    record.snapshot.generation = generation;
    record.snapshot.fence_digest =
        Digest32::from_str(&crate::state::objective_run_fence(&identity, generation))
            .expect("original fence");
    let now = crate::intelligence_run_start::wall_clock_micros().expect("clock");
    record.admission.observed_at_unix_micros = now;
    record.admission.deadline_unix_micros = now.checked_add(budget_micros).expect("deadline");
    record.authentication.expires_at_ms = record.admission.deadline_unix_micros.div_ceil(1_000);
    let runner = fixture_runner(root.join("authority.json"), authority_verifier()).expect("runner");
    (
        temp,
        runner,
        identity,
        record,
        AgentdIntelligenceInvocationV1 {
            request: fixture.request,
            inputs: fixture.inputs,
            intuition_product: None,
        },
    )
}

#[tokio::test(flavor = "current_thread")]
async fn blocked_invocation_keeps_event_loop_live_and_permit_until_real_completion() {
    let (_temp, runner, identity, record, invocation) =
        invocation_fixture(/*budget_micros*/ 2_000_000);
    let (started, ready) = tokio::sync::oneshot::channel();
    let (release, finish) = std::sync::mpsc::sync_channel::<()>(1);
    let finished = Arc::new(AtomicBool::new(false));
    let worker_finished = Arc::clone(&finished);
    let blocking = provider(move |_, _| {
        started
            .send(())
            .map_err(|_| AgentdError::Protocol("start receiver closed".to_owned()))?;
        finish
            .recv_timeout(Duration::from_secs(5))
            .map_err(|_| AgentdError::Protocol("test did not release provider".to_owned()))?;
        worker_finished.store(true, Ordering::Release);
        Ok(invocation)
    });
    let runner = Arc::new(runner);
    let worker_runner = Arc::clone(&runner);
    let worker_identity = identity.clone();
    let worker_record = record.clone();
    let started_at = Instant::now();
    let task = tokio::spawn(async move {
        worker_runner
            .build_host_invocation(blocking, worker_identity, worker_record)
            .await
    });
    timeout(Duration::from_secs(3), ready)
        .await
        .expect("provider starts")
        .expect("start acknowledgement");
    tokio::time::sleep(Duration::from_millis(10)).await;
    assert!(
        started_at.elapsed() < Duration::from_secs(1),
        "current-thread timer must run while provider blocks"
    );
    assert!(!finished.load(Ordering::Acquire));
    let outcome = timeout(Duration::from_secs(3), task)
        .await
        .expect("original deadline is enforced")
        .expect("task joins");
    assert!(matches!(outcome, Err(AgentdError::Protocol(message))
        if message == "canonical intelligence invocation failed: TimedOut"));
    assert!(!finished.load(Ordering::Acquire));
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS - 1
    );
    release.send(()).expect("release real provider");
    timeout(Duration::from_secs(3), async {
        while runner.worker_slots.available_permits() != MAX_CANONICAL_OWNER_WORKERS {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("actual completion releases permit");
    assert!(finished.load(Ordering::Acquire));
}

#[tokio::test(flavor = "current_thread")]
async fn expired_original_invocation_never_calls_provider() {
    for expired_authentication in [false, true] {
        let (_temp, runner, identity, mut record, _) =
            invocation_fixture(/*budget_micros*/ 2_000_000);
        // The same no-dispatch property must hold independently of which
        // window is exhausted. A live admission cannot revive authentication.
        if expired_authentication {
            record.authentication.expires_at_ms = record.admission.observed_at_unix_micros / 1_000;
        } else {
            let now = crate::intelligence_run_start::wall_clock_micros().expect("clock");
            record.admission.observed_at_unix_micros =
                now.checked_sub(2_000).expect("earlier observation");
            record.admission.deadline_unix_micros =
                now.checked_sub(1).expect("expired microsecond");
        }
        let called = Arc::new(AtomicBool::new(false));
        let worker_called = Arc::clone(&called);
        let outcome = runner
            .build_host_invocation(
                provider(move |_, _| {
                    worker_called.store(true, Ordering::Release);
                    Err(AgentdError::Protocol("expired provider entered".to_owned()))
                }),
                identity,
                record,
            )
            .await;
        assert!(matches!(outcome, Err(AgentdError::Protocol(message))
        if message == "canonical intelligence invocation failed: TimedOut"));
        assert!(!called.load(Ordering::Acquire));
        assert_eq!(
            runner.worker_slots.available_permits(),
            MAX_CANONICAL_OWNER_WORKERS
        );
    }
}

#[tokio::test(flavor = "current_thread")]
async fn invocation_preserves_live_provider_error_and_releases_capacity() {
    let (_temp, runner, identity, record, _) = invocation_fixture(/*budget_micros*/ 2_000_000);
    let outcome = runner
        .build_host_invocation(
            provider(|_, _| Err(AgentdError::Protocol("original provider error".to_owned()))),
            identity,
            record,
        )
        .await;
    assert!(matches!(outcome, Err(AgentdError::Protocol(message))
        if message == "original provider error"));
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
}

#[tokio::test(flavor = "current_thread")]
async fn invocation_success_preserves_original_identity_and_validation() {
    let (_temp, runner, identity, record, invocation) =
        invocation_fixture(/*budget_micros*/ 2_000_000);
    let expected_record = record.clone();
    let expected_identity = identity.clone();
    let expected_digest =
        crate::intelligence_ingress::canonical_intelligence_request_digest_v1(&invocation.request)
            .expect("original request digest");
    let built = runner
        .build_host_invocation(
            provider(move |actual_identity, actual_record| {
                assert_eq!(actual_identity, &expected_identity);
                assert_eq!(actual_record, &expected_record);
                Ok(invocation)
            }),
            identity.clone(),
            record.clone(),
        )
        .await
        .expect("host invocation succeeds");
    built
        .validate(&identity, &record)
        .expect("same original durable binding");
    assert_eq!(
        crate::intelligence_ingress::canonical_intelligence_request_digest_v1(&built.request)
            .expect("returned request digest"),
        expected_digest,
    );
    let mut stale = record;
    stale.snapshot.fence_digest = digest("foreign provider fence");
    assert!(built.validate(&identity, &stale).is_err());
}

struct ContextProvider<F>(Mutex<Option<F>>);

impl<F> AgentdIntelligenceInvocationProviderV1 for ContextProvider<F>
where
    F: FnOnce(
            &AgentdIdentity,
            &RunStartRecordV1,
            &crate::AgentdIntelligenceInvocationContextV1,
        ) -> Result<crate::AgentdContextualQualifiedInvocationV1, AgentdError>
        + Send,
{
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        Err(AgentdError::Protocol("legacy provider was entered".into()))
    }

    fn build_product_qualified_in_context(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        context: &crate::AgentdIntelligenceInvocationContextV1,
    ) -> Result<crate::AgentdContextualQualifiedInvocationV1, AgentdError> {
        let call = self
            .0
            .lock()
            .map_err(|_| AgentdError::Protocol("context provider lock".into()))?
            .take()
            .ok_or_else(|| AgentdError::Protocol("context provider called twice".into()))?;
        call(identity, record, context)
    }
}

#[tokio::test(flavor = "current_thread")]
async fn contextual_provider_preserves_typed_failure_without_legacy_fallback() {
    let (_temporary, runner, identity, record, _) =
        invocation_fixture(/*budget_micros*/ 2_000_000);
    let expected = record.clone();
    let provider: Arc<dyn AgentdIntelligenceInvocationProviderV1> =
        Arc::new(ContextProvider(Mutex::new(Some(
            move |_: &AgentdIdentity,
                  actual: &RunStartRecordV1,
                  context: &crate::AgentdIntelligenceInvocationContextV1| {
                assert_eq!(actual, &expected);
                context.require_record(actual)?;
                Err(AgentdError::Protocol("original contextual error".into()))
            },
        ))));
    let outcome = runner
        .build_host_contextual_invocation(provider, identity, record, /*writer*/ None)
        .await;
    assert!(matches!(outcome, Err(AgentdError::Protocol(message))
        if message == "original contextual error"));
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
}

#[cfg(unix)]
#[tokio::test(flavor = "current_thread")]
async fn contextual_timeout_keeps_original_file_until_actual_provider_completion() {
    use std::os::unix::fs::OpenOptionsExt;
    let (temporary, runner, identity, record, _) =
        invocation_fixture(/*budget_micros*/ 2_000_000);
    let writer = Arc::new(
        std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open(temporary.path().join("context-writer.lock"))
            .expect("original writer"),
    );
    let weak = Arc::downgrade(&writer);
    let expected_writer = weak.clone();
    let (started, ready) = tokio::sync::oneshot::channel();
    let (release, finish) = std::sync::mpsc::sync_channel::<()>(1);
    let provider: Arc<dyn AgentdIntelligenceInvocationProviderV1> =
        Arc::new(ContextProvider(Mutex::new(Some(
            move |_: &AgentdIdentity,
                  record: &RunStartRecordV1,
                  context: &crate::AgentdIntelligenceInvocationContextV1| {
                context.require_record(record)?;
                assert!(Arc::ptr_eq(
                    context.require_writer()?,
                    &expected_writer.upgrade().expect("same live original"),
                ));
                started
                    .send(())
                    .map_err(|_| AgentdError::Protocol("start receiver".into()))?;
                finish
                    .recv_timeout(Duration::from_secs(5))
                    .map_err(|_| AgentdError::Protocol("release receiver".into()))?;
                Err(AgentdError::Protocol(
                    "completed after caller timeout".into(),
                ))
            },
        ))));
    let runner = Arc::new(runner);
    let worker = Arc::clone(&runner);
    let task = tokio::spawn(async move {
        worker
            .build_host_contextual_invocation(provider, identity, record, Some(writer))
            .await
    });
    timeout(Duration::from_secs(3), ready)
        .await
        .expect("provider starts")
        .expect("start");
    let outcome = timeout(Duration::from_secs(3), task)
        .await
        .expect("deadline")
        .expect("join");
    assert!(matches!(outcome, Err(AgentdError::Protocol(message))
        if message == "canonical intelligence invocation failed: TimedOut"));
    assert!(weak.upgrade().is_some());
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS - 1
    );
    release.send(()).expect("release original provider");
    timeout(Duration::from_secs(3), async {
        while runner.worker_slots.available_permits() != MAX_CANONICAL_OWNER_WORKERS {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("actual provider completion");
    assert!(weak.upgrade().is_none());
}

#[cfg(unix)]
#[tokio::test(flavor = "current_thread")]
async fn contextual_qualified_success_preserves_original_request_and_cutoff() {
    let (temporary, _unused_runner, mut identity, mut record, _) =
        invocation_fixture(/*budget_micros*/ 20_000_000);
    let (runner, qualified) =
        product_qualified::objective_start_fixture(temporary.path(), generation(/*value*/ 7));
    record.snapshot.run_id = qualified.invocation.request.run_id.clone();
    record.snapshot.objective_digest = qualified.invocation.request.snapshot.objective_digest();
    record.snapshot.authority_epoch = qualified.invocation.request.snapshot.authority_epoch();
    record.snapshot.generation = qualified
        .invocation
        .request
        .snapshot
        .body_generation()
        .get();
    identity.spawn_generation = record
        .snapshot
        .generation
        .checked_sub(1)
        .expect("predecessor");
    record.snapshot.fence_digest = Digest32::from_str(&crate::state::objective_run_fence(
        &identity,
        record.snapshot.generation,
    ))
    .expect("original fence");
    let expected = record.clone();
    let expected_digest = crate::intelligence_ingress::canonical_intelligence_request_digest_v1(
        &qualified.invocation.request,
    )
    .expect("request digest");
    let (deadline_tx, deadline_rx) = tokio::sync::oneshot::channel();
    let provider: Arc<dyn AgentdIntelligenceInvocationProviderV1> =
        Arc::new(ContextProvider(Mutex::new(Some(
            move |_: &AgentdIdentity,
                  actual: &RunStartRecordV1,
                  context: &crate::AgentdIntelligenceInvocationContextV1| {
                assert_eq!(actual, &expected);
                deadline_tx
                    .send(context.deadline())
                    .map_err(|_| AgentdError::Protocol("deadline receiver".into()))?;
                Ok(crate::AgentdContextualQualifiedInvocationV1::without_semantics(qualified))
            },
        ))));
    let (built, context) = runner
        .build_host_contextual_invocation(
            provider,
            identity.clone(),
            record.clone(),
            /*writer*/ None,
        )
        .await
        .expect("qualified original invocation");
    built
        .qualified
        .invocation
        .validate(&identity, &record)
        .expect("same binding");
    assert_eq!(
        context.deadline(),
        deadline_rx.await.expect("original deadline")
    );
    assert_eq!(
        crate::intelligence_ingress::canonical_intelligence_request_digest_v1(
            &built.qualified.invocation.request,
        )
        .expect("actual request digest"),
        expected_digest,
    );
    assert!(built.prediction.is_none());
}
