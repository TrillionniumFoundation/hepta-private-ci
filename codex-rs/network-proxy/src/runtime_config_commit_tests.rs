use super::BlockedRequest;
use super::BlockedRequestArgs;
use super::ConfigReloader;
use super::ConfigReloaderFuture;
use super::ConfigState;
use super::NetworkProxyConfig;
use super::NetworkProxyConstraints;
use super::NetworkProxyState;
use super::NoopReloader;
use super::build_config_state;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;
use tokio::sync::oneshot;

pub(super) struct CommitGate {
    entered: oneshot::Sender<()>,
    resume: oneshot::Receiver<()>,
}

// One gate belongs to one shared state and is consumed before awaiting. Neither
// the gate mutex nor the configuration lock is held while the fixture pauses.
pub(super) async fn pause_before_commit(state: &NetworkProxyState) {
    let gate = state
        .config_commit_gate
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner)
        .take();
    if let Some(gate) = gate {
        gate.entered.send(()).expect("commit observation receiver");
        gate.resume.await.expect("commit release sender");
    }
}

fn hold_next_commit(state: &NetworkProxyState) -> (oneshot::Receiver<()>, oneshot::Sender<()>) {
    let (entered, observed) = oneshot::channel();
    let (release, resume) = oneshot::channel();
    let previous = state
        .config_commit_gate
        .lock()
        .unwrap()
        .replace(CommitGate { entered, resume });
    assert!(previous.is_none(), "only one pending fixture gate");
    (observed, release)
}

async fn observe_commit(observed: oneshot::Receiver<()>) {
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), observed)
        .await
        .expect("configuration did not reach the final commit")
        .expect("configuration task exited before the commit");
}

fn config_state() -> ConfigState {
    build_config_state(
        NetworkProxyConfig {
            enabled: true,
            credential_broker: false,
            ..NetworkProxyConfig::default()
        },
        NetworkProxyConstraints::default(),
    )
    .expect("fixture configuration")
}

fn blocked(host: &str) -> BlockedRequest {
    BlockedRequest::new(BlockedRequestArgs {
        host: host.to_string(),
        reason: "denied".to_string(),
        client: None,
        method: Some("GET".to_string()),
        mode: None,
        protocol: "http".to_string(),
        decision: None,
        source: None,
        port: Some(80),
    })
}

async fn assert_telemetry(state: &NetworkProxyState, expected: Vec<BlockedRequest>, total: u64) {
    assert_eq!(
        serde_json::to_value(state.blocked_snapshot().await.unwrap()).unwrap(),
        serde_json::to_value(expected).unwrap()
    );
    assert_eq!(state.state.read().await.blocked_total, total);
}

struct FixtureReloader {
    next: Mutex<Option<ConfigState>>,
    forced: ConfigState,
}

impl ConfigReloader for FixtureReloader {
    fn source_label(&self) -> String {
        "configuration commit fixture".to_string()
    }

    fn maybe_reload(&self) -> ConfigReloaderFuture<'_, Option<ConfigState>> {
        let next = self.next.lock().unwrap().take();
        Box::pin(async move { Ok(next) })
    }

    fn reload_now(&self) -> ConfigReloaderFuture<'_, ConfigState> {
        let state = self.forced.clone();
        Box::pin(async move { Ok(state) })
    }
}

#[tokio::test]
async fn forced_reload_preserves_total_after_buffer_drain() {
    let initial = config_state();
    let reloader = Arc::new(FixtureReloader {
        next: Mutex::new(None),
        forced: initial.clone(),
    });
    let state = NetworkProxyState::with_reloader(initial, reloader);
    let entry = blocked("old.example");
    state.record_blocked(entry.clone()).await.unwrap();
    assert_eq!(
        serde_json::to_value(state.drain_blocked().await.unwrap()).unwrap(),
        serde_json::to_value(vec![entry]).unwrap()
    );

    state.force_reload().await.unwrap();

    assert_telemetry(&state, Vec::new(), /*total*/ 1).await;
}

#[tokio::test]
async fn domain_commit_preserves_a_concurrently_recorded_request() {
    let state = NetworkProxyState::with_reloader(config_state(), Arc::new(NoopReloader));
    let first = blocked("first.example");
    let late = blocked("late.example");
    state.record_blocked(first.clone()).await.unwrap();
    let (observed, release) = hold_next_commit(&state);
    let updating_state = state.clone();
    let update = tokio::spawn(async move {
        updating_state.add_allowed_domain("approved.example").await
    });
    observe_commit(observed).await;

    state.record_blocked(late.clone()).await.unwrap();
    release.send(()).unwrap();
    update.await.unwrap().unwrap();

    assert_telemetry(&state, vec![first, late], /*total*/ 2).await;
    assert_eq!(
        state.current_patterns().await.unwrap().0,
        vec!["approved.example".to_string()]
    );
}

#[tokio::test]
async fn domain_commit_does_not_restore_entries_drained_during_compilation() {
    let state = NetworkProxyState::with_reloader(config_state(), Arc::new(NoopReloader));
    let entry = blocked("drained.example");
    state.record_blocked(entry.clone()).await.unwrap();
    let (observed, release) = hold_next_commit(&state);
    let updating_state = state.clone();
    let update = tokio::spawn(async move {
        updating_state.add_denied_domain("denied.example").await
    });
    observe_commit(observed).await;

    assert_eq!(
        serde_json::to_value(state.drain_blocked().await.unwrap()).unwrap(),
        serde_json::to_value(vec![entry]).unwrap()
    );
    release.send(()).unwrap();
    update.await.unwrap().unwrap();

    assert_telemetry(&state, Vec::new(), /*total*/ 1).await;
    assert_eq!(
        state.current_patterns().await.unwrap().1,
        vec!["denied.example".to_string()]
    );
}

#[tokio::test]
async fn lazy_reload_commits_current_telemetry_after_drain_and_new_record() {
    let initial = config_state();
    let mut reloaded_config = initial.config.clone();
    reloaded_config.set_allowed_domains(vec!["reloaded.example".to_string()]);
    let reloaded = build_config_state(
        reloaded_config.clone(),
        NetworkProxyConstraints::default(),
    )
    .unwrap();
    let reloader = Arc::new(FixtureReloader {
        next: Mutex::new(None),
        forced: reloaded.clone(),
    });
    let state = NetworkProxyState::with_reloader(initial, reloader.clone());
    let old = blocked("old.example");
    let late = blocked("late.example");
    state.record_blocked(old.clone()).await.unwrap();
    *reloader.next.lock().unwrap() = Some(reloaded);
    let (observed, release) = hold_next_commit(&state);
    let loading_state = state.clone();
    let reload = tokio::spawn(async move { loading_state.current_cfg().await });
    observe_commit(observed).await;

    assert_eq!(
        serde_json::to_value(state.drain_blocked().await.unwrap()).unwrap(),
        serde_json::to_value(vec![old]).unwrap()
    );
    state.record_blocked(late.clone()).await.unwrap();
    release.send(()).unwrap();
    assert_eq!(reload.await.unwrap().unwrap(), reloaded_config);

    assert_telemetry(&state, vec![late], /*total*/ 2).await;
}
