//! Real Agentd/SQLite/shared-writer retrieval followed by the explicit native
//! continuation boundary. These cases deliberately do not admit a RunStart or
//! start a provider; they must preserve the actual retrieval ACK on refusal.
use super::*;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeRetrievalExecutionErrorV1;
use codex_hepta_infer_worker_host::native_app_server::NativeRetrievalObservationV1;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use pretty_assertions::assert_eq;

async fn fresh(
    f: &SocketFixture,
    owner: &mut codex_hepta_infer_core::durable_control::DurableInferenceControl,
    deadline: Instant,
    parent: &CancellationToken,
) -> NativeRetrievalObservationV1 {
    let observed = f
        .driver
        .read_native_retrieval_v1(
            owner,
            NativeAdmission {
                request_id: "native.a".into(),
                maximum_in_flight: 8,
            },
            "original prompt",
            input(),
            deadline,
            parent,
        )
        .await
        .expect("actual Agentd/SQLite/original learning writer ACK");
    assert!(
        matches!(observed.reply(), NativeRetrievalReplyV1::Initial(reply)
        if matches!(reply.learning.evidence,
            wire::RetrievalCommitEvidenceV2::Committed { witness_acknowledged: true, .. }))
    );
    observed
}

fn reply_bytes(observed: &NativeRetrievalObservationV1) -> Vec<u8> {
    match observed.reply() {
        NativeRetrievalReplyV1::Initial(reply) => serde_json::to_vec(reply).unwrap(),
        NativeRetrievalReplyV1::History(reply) => serde_json::to_vec(reply).unwrap(),
    }
}

struct Cut {
    native: Vec<u8>,
    learning: [Vec<u8>; 2],
    calls: usize,
    reply: Vec<u8>,
}

impl Cut {
    fn new(f: &SocketFixture, observed: &NativeRetrievalObservationV1) -> Self {
        Self {
            native: std::fs::read(&f.journal).unwrap(),
            learning: learning_bytes(f.root.path()),
            calls: f.context.calls.load(Ordering::SeqCst),
            reply: reply_bytes(observed),
        }
    }
    fn unchanged(&self, f: &SocketFixture, failed: &NativeRetrievalExecutionErrorV1) {
        assert_eq!(reply_bytes(failed.observation()), self.reply);
        assert_eq!(std::fs::read(&f.journal).unwrap(), self.native);
        assert_eq!(learning_bytes(f.root.path()), self.learning);
        assert_eq!(f.context.calls.load(Ordering::SeqCst), self.calls);
        assert!(!failed.send_handoff_consumed());
        assert!(failed.native_acknowledged().is_none());
        assert!(failed.prepared().is_none());
        assert!(failed.agentd_dispatch_acknowledged().is_none());
        assert!(failed.agentd_latest_acknowledged().is_none());
        assert!(failed.created_thread_id().is_none());
        assert!(failed.observed_output().is_none());
    }
}

#[tokio::test]
async fn continuation_rejects_changed_original_prompt_before_any_native_prepare() {
    let mut f = SocketFixture::new(Mode::Normal).await;
    let mut owner = f.open();
    let parent = CancellationToken::new();
    let deadline = Instant::now() + Duration::from_secs(20);
    let observed = fresh(&f, &mut owner, deadline, &parent).await;
    let cut = Cut::new(&f, &observed);
    let failed = f
        .driver
        .continue_native_retrieval_v1(&mut owner, observed, "different original prompt".into())
        .await
        .expect_err("full native source digest must match before I/O");
    assert!(
        failed
            .to_string()
            .contains("complete original native request")
    );
    assert_eq!(failed.observation().original_deadline(), Some(deadline));
    cut.unchanged(&f, &failed);
    assert_eq!(
        owner.native_record("native.a").unwrap().state,
        NativeReservationState::Reserved
    );
    f.close().await;
}

#[tokio::test]
async fn continuation_rejects_changed_socket_binding_without_attempting_the_other_socket() {
    let mut f = SocketFixture::new(Mode::Normal).await;
    let mut owner = f.open();
    let parent = CancellationToken::new();
    let observed = fresh(
        &f,
        &mut owner,
        Instant::now() + Duration::from_secs(20),
        &parent,
    )
    .await;
    let request = observed.intent().request();
    let wrong = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: f
            .root
            .path()
            .canonicalize()
            .unwrap()
            .join("never-open.socket"),
        agent_id: f.config.identity().agent_id.clone(),
        generation: request.worker_generation,
        model: request.model.clone(),
        timeout: Duration::from_secs(10),
    })
    .unwrap();
    let cut = Cut::new(&f, &observed);
    let failed = wrong
        .continue_native_retrieval_v1(&mut owner, observed, "original prompt".into())
        .await
        .expect_err("original socket is part of the retained source digest");
    assert!(
        failed
            .to_string()
            .contains("complete original native request")
    );
    cut.unchanged(&f, &failed);
    f.close().await;
}

#[tokio::test]
async fn continuation_keeps_actual_retrieval_ack_when_original_parent_is_cancelled() {
    let mut f = SocketFixture::new(Mode::Normal).await;
    let mut owner = f.open();
    let parent = CancellationToken::new();
    let deadline = Instant::now() + Duration::from_secs(20);
    let observed = fresh(&f, &mut owner, deadline, &parent).await;
    let cut = Cut::new(&f, &observed);
    parent.cancel();
    let failed = f
        .driver
        .continue_native_retrieval_v1(&mut owner, observed, "original prompt".into())
        .await
        .expect_err("original parent, not a replacement token");
    assert!(failed.to_string().contains("Cancelled"));
    assert_eq!(failed.observation().original_deadline(), Some(deadline));
    cut.unchanged(&f, &failed);
    f.close().await;
}

#[tokio::test]
async fn continuation_cannot_restart_the_original_absolute_deadline() {
    let mut f = SocketFixture::new(Mode::Normal).await;
    let mut owner = f.open();
    let parent = CancellationToken::new();
    let deadline = Instant::now() + Duration::from_secs(10);
    let observed = fresh(&f, &mut owner, deadline, &parent).await;
    let cut = Cut::new(&f, &observed);
    tokio::time::sleep_until(deadline).await;
    let failed = f
        .driver
        .continue_native_retrieval_v1(&mut owner, observed, "original prompt".into())
        .await
        .expect_err("no fresh now-plus-configured-timeout window");
    assert!(failed.to_string().contains("TimedOut"));
    assert_eq!(failed.observation().original_deadline(), Some(deadline));
    cut.unchanged(&f, &failed);
    f.close().await;
}

#[tokio::test]
async fn continuation_rejects_cold_owner_and_new_history_window_without_losing_ack() {
    let mut f = SocketFixture::new(Mode::Normal).await;
    let mut owner = f.open();
    let parent = CancellationToken::new();
    let observed = fresh(
        &f,
        &mut owner,
        Instant::now() + Duration::from_secs(20),
        &parent,
    )
    .await;
    let original = owner
        .native_retrieval_exchange_v1("native.a", 1)
        .unwrap()
        .unwrap()
        .clone();
    let cut = Cut::new(&f, &observed);
    drop(owner);
    let mut cold = f.open();
    let failed = f
        .driver
        .continue_native_retrieval_v1(&mut cold, observed, "original prompt".into())
        .await
        .expect_err("a cold writer cannot reuse the previous Arc receipt");
    assert!(failed.to_string().contains("original retrieval custody"));
    cut.unchanged(&f, &failed);
    assert_eq!(
        cold.native_retrieval_exchange_v1("native.a", 1).unwrap(),
        Some(&original)
    );
    let history = f
        .driver
        .recover_native_retrieval_v1(
            &mut cold,
            "native.a",
            Instant::now() + Duration::from_secs(30),
            &parent,
        )
        .await
        .expect("same original writer's read-only Agentd history");
    assert!(matches!(
        history.reply(),
        NativeRetrievalReplyV1::History(_)
    ));
    assert_eq!(history.original_deadline(), None);
    let history_cut = Cut::new(&f, &history);
    let history_failed = f
        .driver
        .continue_native_retrieval_v1(&mut cold, history, "original prompt".into())
        .await
        .expect_err("a later status deadline cannot create a Context lease");
    history_cut.unchanged(&f, &history_failed);
    assert_eq!(f.context.calls.load(Ordering::SeqCst), cut.calls);
    assert_eq!(learning_bytes(f.root.path()), cut.learning);
    assert_eq!(
        cold.native_record("native.a").unwrap().state,
        NativeReservationState::Reserved
    );
    f.close().await;
}

#[tokio::test]
async fn original_assignment_and_matching_episode_claim_do_not_replace_real_runstart() {
    let mut f = SocketFixture::new(Mode::Normal).await;
    let mut owner = f.open();
    let parent = CancellationToken::new();
    let observed = fresh(
        &f,
        &mut owner,
        Instant::now() + Duration::from_secs(20),
        &parent,
    )
    .await;
    // inputs() has an original signed Decision, but this State has not admitted
    // the claimed RunStart or ContextAttached. The real control RPC must refuse.
    let cut = Cut::new(&f, &observed);
    let failed = f
        .driver
        .continue_native_retrieval_v1(&mut owner, observed, "original prompt".into())
        .await
        .expect_err("actual Agentd run status is required before provider preparation");
    assert!(
        failed.to_string().contains("not admitted in Agentd"),
        "{failed}"
    );
    cut.unchanged(&f, &failed);
    assert_ne!(
        match failed.observation().reply() {
            NativeRetrievalReplyV1::Initial(reply) => &reply.learning.key.episode_id,
            _ => panic!("original initial ACK"),
        },
        &failed.observation().intent().input().run_id,
    );
    f.close().await;
}
