//! Scheduler tests only; no simulated model or qualification success.

use super::*;
use std::sync::Arc;
use std::sync::Mutex;

struct BlockingProvider {
    started: Mutex<Option<tokio::sync::oneshot::Sender<()>>>,
    finish: Mutex<std::sync::mpsc::Receiver<()>>,
}

impl crate::AgentdIntelligenceInvocationProviderV1 for BlockingProvider {
    fn build(
        &self,
        _: &crate::AgentdIdentity,
        _: &codex_hepta_learning_ledger::RunStartRecordV1,
    ) -> Result<crate::AgentdIntelligenceInvocationV1, crate::AgentdError> {
        self.started
            .lock()
            .unwrap()
            .take()
            .unwrap()
            .send(())
            .unwrap();
        self.finish.lock().unwrap().recv().unwrap();
        Err(crate::AgentdError::Invalid(
            "bounded scheduling probe; no model result".into(),
        ))
    }
}

#[tokio::test]
async fn canonical_provider_deadline_keeps_original_worker_budget_and_async_responsiveness() {
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path();
    let fleet = codex_hepta_paths::HeptaFleetRoot::parse(root.join("fleet")).unwrap();
    let agent_id =
        codex_hepta_contracts::AgentId::parse("00000000-0000-4000-8000-000000000078").unwrap();
    let layout = fleet.layout().agent(&agent_id);
    let identity = crate::AgentdIdentity {
        agent_id,
        spawn_generation: 1,
        home_root: layout.home_root().to_owned(),
        run_root: layout.run_root().to_owned(),
        fleet_root: root.join("fleet"),
        workspace: root.join("work"),
        control_socket: root.join("control.sock"),
        app_server_socket: root.join("app.sock"),
        resources: codex_hepta_fleet::ResourceBudget::local_default(),
        layout,
    };
    let runner = Arc::new(
        AgentdIntelligenceProductRunnerV1::new(root.join("authority.json"), authority_verifier())
            .unwrap(),
    );
    let mut record = crate::objective_runtime::test_run_start_record(
        "provider-scheduling-only",
        /*sequence*/ 1,
        codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled,
    );
    record.admission.deadline_unix_micros = (wall_clock_ms().unwrap() + 500) * 1000;
    let (started, ready) = tokio::sync::oneshot::channel();
    let (release, finish) = std::sync::mpsc::sync_channel(/*bound*/ 1);
    let provider = Arc::new(BlockingProvider {
        started: Mutex::new(Some(started)),
        finish: Mutex::new(finish),
    });
    let worker_runner = Arc::clone(&runner);
    let task = tokio::spawn(async move {
        worker_runner
            .build_invocation(provider, identity, record)
            .await
    });
    timeout(Duration::from_secs(5), ready)
        .await
        .unwrap()
        .unwrap();
    let result = timeout(Duration::from_secs(5), task)
        .await
        .unwrap()
        .unwrap();
    assert!(
        matches!(result, Err(crate::AgentdError::Protocol(message)) if message.contains("provider timed out"))
    );
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS - 1
    );
    release.send(()).unwrap();
    timeout(Duration::from_secs(5), async {
        while runner.worker_slots.available_permits() != MAX_CANONICAL_OWNER_WORKERS {
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
}
