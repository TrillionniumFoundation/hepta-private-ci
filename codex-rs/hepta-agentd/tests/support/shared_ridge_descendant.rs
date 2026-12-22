//! Real-owner descendant grants, exact members and cancellation regression.
use super::*;
use codex_hepta_agentd::CurrentPublishedRidgeParent;
use codex_hepta_agentd::DescendantRidgeReplayHostV2;
use codex_hepta_agentd::FixedAnchorRidgeStateV1;
use codex_hepta_agentd::PreparedDescendantRidgeInputV2;
use std::sync::atomic::Ordering;
use tracing::instrument::WithSubscriber;

async fn original(
    r: &Ready,
) -> (
    CurrentPublishedRidgeParent,
    FixedAnchorRidgeStateV1,
    DescendantRidgeReplayHostV2,
) {
    let mut p = r.parent().await;
    let state = r
        .host
        .prepare_fixed_anchor_ridge_state_v1(&mut p, &r.experiment.owner, &r.owner, &[], 50)
        .await
        .unwrap();
    let host = r
        .host
        .ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50)
        .await
        .unwrap();
    (p, state, host)
}
async fn grant(
    r: &Ready,
    source: &SharedExperienceUseV1,
    host: &DescendantRidgeReplayHostV2,
) -> SharedExperienceUseV1 {
    r.store
        .grant_shared_experience(
            &r.memory_owner,
            &SharedExperienceGrantV1 {
                memory_id: source.memory().id.memory_id.clone(),
                memory_revision: source.memory().id.revision,
                consumer: source.consumer().clone(),
                purpose: SharedExperiencePurposeV1::Replay {
                    parameter_scope: host.target().parameter_scope().to_owned(),
                    artifact_consumer: source.consumer().agent_id().clone(),
                },
                expires_at_unix_seconds: source.expires_at_unix_seconds(),
            },
            0,
        )
        .await
        .unwrap()
}
async fn authorized(
    r: &Ready,
) -> (
    CurrentPublishedRidgeParent,
    DescendantRidgeReplayHostV2,
    PreparedDescendantRidgeInputV2,
    SharedExperienceUseV1,
) {
    let (mut p, state, host) = original(r).await;
    let source = grant(r, &r.current, &host).await;
    let batch = r.batch(&source, r.experiment.dataset.clone());
    let prepared = host
        .prepare_descendant_ridge_sources_v2(
            state,
            &mut p,
            &r.experiment.owner,
            &r.owner,
            &[batch],
            50,
        )
        .await
        .unwrap();
    (p, host, prepared, source)
}

#[tokio::test]
async fn descendant_explicit_grants_preserve_exact_members_and_objective() {
    let r = Ready::new(500).await;
    let registry = r.owner.registry().snapshot();
    let records = r.experiment.owner.records().unwrap();
    let (mut p, state, host) = original(&r).await;
    let before = state.snapshot().unwrap().clone();
    let source = grant(&r, &r.current, &host).await;
    let mut prepared = host
        .prepare_descendant_ridge_sources_v2(
            state,
            &mut p,
            &r.experiment.owner,
            &r.owner,
            &[r.batch(&source, r.experiment.dataset.clone())],
            50,
        )
        .await
        .unwrap();
    assert_eq!(prepared.snapshot().unwrap(), &before);
    assert_eq!(prepared.summary().member_count, 2);
    assert_ne!(
        prepared.summary().training_closure_frontier,
        prepared.summary().running_g2_source_frontier
    );
    host.revalidate_descendant_ridge_sources_v2(
        &mut prepared,
        &mut p,
        &r.experiment.owner,
        &r.owner,
        50,
    )
    .await
    .unwrap();
    assert_eq!(prepared.snapshot().unwrap(), &before);
    assert_eq!(r.owner.registry().snapshot(), registry);
    assert_eq!(r.experiment.owner.records().unwrap(), records);
    assert_eq!(p.generation().get(), 2);
}

#[tokio::test]
async fn descendant_requires_new_relation_and_original_recipient() {
    let r = Ready::new(500).await;
    let wrong = AgentId::parse("00000000-0000-4000-8000-000000000099").unwrap();
    assert!(
        AgentdSharedReplayHostV1::new(
            r.store.clone(),
            r.current.consumer().clone(),
            fixture::profile().parameter_scope().unwrap(),
            wrong.clone()
        )
        .is_err()
    );
    let wrong_consumer = FederationConsumerAccess::new(
        wrong.clone(),
        r.current.consumer().workspace_sha256().clone(),
    );
    let other_host = AgentdSharedReplayHostV1::new(
        r.store.clone(),
        wrong_consumer,
        fixture::profile().parameter_scope().unwrap(),
        wrong,
    )
    .unwrap();
    let mut p = r.parent().await;
    assert!(
        other_host
            .ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50)
            .await
            .is_err()
    );
    assert!(
        r.host
            .ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50)
            .await
            .is_err()
    );
    for old_policy in [true, false] {
        let (mut p, state, host) = original(&r).await;
        let source = grant(&r, &r.current, &host).await;
        let mut batch = r.batch(&source, r.experiment.dataset.clone());
        if old_policy {
            batch.policy_id = r.current.policy_id().clone();
        } else {
            batch.relations = r.experiment.signed.clone();
        }
        assert!(
            host.prepare_descendant_ridge_sources_v2(
                state,
                &mut p,
                &r.experiment.owner,
                &r.owner,
                &[batch],
                50
            )
            .await
            .is_err()
        );
        assert!(
            r.host
                .ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50)
                .await
                .is_err()
        );
    }
}

#[tokio::test]
async fn descendant_wrapper_retries_deduplicate_missing_and_changed_members_fail() {
    let mut r = Ready::new(500).await;
    let (mut p, state, host) = original(&r).await;
    let source = grant(&r, &r.current, &host).await;
    let (wrapper, _) = r.wrapper("descendant-wrapper", &fixture::content()).await;
    let wrapper = grant(&r, &wrapper, &host).await;
    let batches = [
        r.batch(&source, r.experiment.dataset.clone()),
        r.batch(&wrapper, r.experiment.dataset.clone()),
    ];
    let first = host
        .prepare_descendant_ridge_sources_v2(
            state,
            &mut p,
            &r.experiment.owner,
            &r.owner,
            &batches,
            50,
        )
        .await
        .unwrap();
    let (mut p, state, _) = original(&r).await;
    let mut reversed = batches.to_vec();
    reversed.reverse();
    let second = host
        .prepare_descendant_ridge_sources_v2(
            state,
            &mut p,
            &r.experiment.owner,
            &r.owner,
            &reversed,
            50,
        )
        .await
        .unwrap();
    assert_eq!(first.summary(), second.summary());
    assert_eq!(first.snapshot().unwrap(), second.snapshot().unwrap());
    assert_eq!(first.summary().member_count, 2);
    let mut body = fixture::content();
    r.append_equal_decision("descendant-third", &mut body);
    let (third, _) = r.wrapper("descendant-third-wrapper", &body).await;
    let dataset = freeze(&r.experiment.owner, "descendant-all-three");
    let mut p = r.parent().await;
    let state = r
        .host
        .prepare_fixed_anchor_ridge_state_v1(
            &mut p,
            &r.experiment.owner,
            &r.owner,
            &[r.batch(&third, dataset.clone())],
            50,
        )
        .await
        .unwrap();
    assert_eq!(state.snapshot().unwrap().members.len(), 3);
    assert!(
        host.prepare_descendant_ridge_sources_v2(
            state,
            &mut p,
            &r.experiment.owner,
            &r.owner,
            &batches,
            50
        )
        .await
        .is_err()
    );
    let mut p = r.parent().await;
    let state = r
        .host
        .prepare_fixed_anchor_ridge_state_v1(
            &mut p,
            &r.experiment.owner,
            &r.owner,
            &[r.batch(&third, dataset.clone())],
            50,
        )
        .await
        .unwrap();
    let source = grant(&r, &third, &host).await;
    let full = host
        .prepare_descendant_ridge_sources_v2(
            state,
            &mut p,
            &r.experiment.owner,
            &r.owner,
            &[r.batch(&source, dataset)],
            50,
        )
        .await
        .unwrap();
    assert_eq!(full.summary().member_count, 3);
    let (mut p, state, _) = original(&r).await;
    let mut changed = fixture::content();
    changed["observations"][0]["features_q24"][0] = serde_json::json!(fixture::Q);
    let (changed, _) = r.wrapper("descendant-conflict", &changed).await;
    let changed = grant(&r, &changed, &host).await;
    assert!(
        host.prepare_descendant_ridge_sources_v2(
            state,
            &mut p,
            &r.experiment.owner,
            &r.owner,
            &[r.batch(&changed, r.experiment.dataset.clone())],
            50
        )
        .await
        .is_err()
    );
}

#[tokio::test]
async fn descendant_old_and_new_grants_remain_independent_live_obligations() {
    for revoke_old in [true, false] {
        let r = Ready::new(500).await;
        let (mut p, host, mut prepared, new_source) = authorized(&r).await;
        let (revoked, retained) = if revoke_old {
            (&r.current, &new_source)
        } else {
            (&new_source, &r.current)
        };
        r.store
            .revoke_shared_experience(&r.memory_owner, revoked)
            .await
            .unwrap();
        r.store
            .revalidate_shared_experience(retained)
            .await
            .unwrap();
        assert!(
            host.revalidate_descendant_ridge_sources_v2(
                &mut prepared,
                &mut p,
                &r.experiment.owner,
                &r.owner,
                50
            )
            .await
            .is_err()
        );
        assert!(prepared.snapshot().is_err());
        assert!(
            r.host
                .ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50)
                .await
                .is_err()
        );
    }
}

pub(super) async fn cloned_store(r: &Ready) -> (tempfile::TempDir, Arc<CognitiveStore>) {
    use sqlx::Connection;
    let root = tempfile::tempdir().unwrap();
    let destination = root.path().join(
        r.store
            .path()
            .canonicalize()
            .unwrap()
            .strip_prefix(r._root.path().canonicalize().unwrap())
            .unwrap(),
    );
    #[cfg(not(windows))]
    std::fs::create_dir_all(destination.parent().unwrap()).unwrap();
    #[cfg(windows)]
    {
        // Match the current owner fixture's private fleet ancestry. VACUUM
        // still copies the actual source database into a distinct real owner.
        let mut directory = root.path().to_path_buf();
        for component in destination
            .parent()
            .unwrap()
            .strip_prefix(root.path())
            .unwrap()
            .components()
        {
            let std::path::Component::Normal(name) = component else {
                panic!("clone directory must remain below the fresh root");
            };
            directory.push(name);
            drop(codex_utils_path::create_private_state_directory(&directory).unwrap());
        }
        let directory =
            codex_utils_path::open_existing_private_state_directory(destination.parent().unwrap())
                .unwrap();
        // SQLite accepts an existing empty VACUUM target; create it with the
        // same protected owner/DACL as the current production memory store.
        drop(
            codex_utils_path::create_private_state_child(
                &directory,
                destination.file_name().unwrap().to_str().unwrap(),
            )
            .unwrap(),
        );
    }
    let options = sqlx::sqlite::SqliteConnectOptions::new().filename(r.store.path());
    let mut connection = sqlx::SqliteConnection::connect_with(&options)
        .await
        .unwrap();
    sqlx::query("VACUUM main INTO ?")
        .bind(destination.to_str().unwrap())
        .execute(&mut connection)
        .await
        .unwrap();
    connection.close().await.unwrap();
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(&destination, std::fs::Permissions::from_mode(0o600)).unwrap();
    }
    let store = reopen(&root, &r.current).await;
    let actual = store
        .read_shared_experience(
            r.current.consumer(),
            r.current.policy_id(),
            r.current.purpose(),
        )
        .await
        .unwrap();
    assert_eq!(
        actual, r.current,
        "other real owner has byte-equal receipt values"
    );
    (root, store)
}

#[tokio::test]
async fn descendant_equal_receipts_in_another_real_memory_cannot_replace_composition() {
    let r = Ready::new(500).await;
    let (mut p, host_a, mut prepared, _) = authorized(&r).await;
    let (_other_root, store_b) = cloned_store(&r).await;
    let host_b = host(store_b, &r.current);
    assert!(
        host_b
            .ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50)
            .await
            .is_err()
    );
    let (snapshot, payload) = r.publication.parameter_files(&r.owner, &r.request);
    let mut p = host_b
        .read_current_published_ridge_parent(
            &r.pin,
            &r.experiment.owner,
            &r.owner,
            &r.request,
            snapshot,
            payload,
            50,
        )
        .await
        .unwrap();
    let descendant_b = host_b
        .ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50)
        .await
        .unwrap();
    assert_eq!(
        descendant_b.target(),
        host_a.target(),
        "descriptor equality is not owner authority"
    );
    assert!(
        descendant_b
            .revalidate_descendant_ridge_sources_v2(
                &mut prepared,
                &mut p,
                &r.experiment.owner,
                &r.owner,
                50
            )
            .await
            .is_err()
    );
    assert!(prepared.snapshot().is_err());
    assert!(
        host_b
            .ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50)
            .await
            .is_err()
    );
}

/// Observe an actual SQLx worker entering a production diagnostic phase span.
/// SQL statement logging remains disabled. All waiting is in this test-only
/// subscriber, and the release guard also runs during panic unwinding.
#[derive(Clone)]
pub(super) struct WorkerPhaseObserver {
    phase: &'static str,
    caller: std::thread::ThreadId,
    observed: Arc<std::sync::atomic::AtomicBool>,
    timed_out: Arc<std::sync::atomic::AtomicBool>,
    pub(super) notify: Arc<tokio::sync::Notify>,
    release: Arc<(std::sync::Mutex<bool>, std::sync::Condvar)>,
}
pub(super) struct WorkerPhaseRelease(Arc<(std::sync::Mutex<bool>, std::sync::Condvar)>);
impl Drop for WorkerPhaseRelease {
    fn drop(&mut self) {
        *self.0.0.lock().unwrap() = true;
        self.0.1.notify_all();
    }
}
impl WorkerPhaseObserver {
    pub(super) fn new(phase: &'static str) -> Self {
        Self {
            phase,
            caller: std::thread::current().id(),
            observed: Arc::new(std::sync::atomic::AtomicBool::new(false)),
            timed_out: Arc::new(std::sync::atomic::AtomicBool::new(false)),
            notify: Arc::new(tokio::sync::Notify::new()),
            release: Arc::new((std::sync::Mutex::new(false), std::sync::Condvar::new())),
        }
    }
    pub(super) fn subscriber(&self) -> impl tracing::Subscriber + Send + Sync + 'static {
        use tracing_subscriber::prelude::*;
        tracing_subscriber::registry().with(self.clone())
    }
    pub(super) fn release_guard(&self) -> WorkerPhaseRelease {
        WorkerPhaseRelease(self.release.clone())
    }
    pub(super) fn assert_observed(&self) {
        assert!(
            self.observed.load(Ordering::SeqCst),
            "actual worker must enter the named phase"
        );
        assert!(
            !self.timed_out.load(Ordering::SeqCst),
            "test must release the worker before its bounded timeout"
        );
    }
}
impl<S> tracing_subscriber::Layer<S> for WorkerPhaseObserver
where
    S: tracing::Subscriber + for<'a> tracing_subscriber::registry::LookupSpan<'a>,
{
    fn on_enter(&self, id: &tracing::span::Id, context: tracing_subscriber::layer::Context<'_, S>) {
        if std::thread::current().id() == self.caller
            || context
                .metadata(id)
                .is_none_or(|metadata| metadata.name() != self.phase)
            || self.observed.swap(true, Ordering::SeqCst)
        {
            return;
        }
        let released = self.release.0.lock().unwrap();
        self.notify.notify_one();
        let (released, _) = self
            .release
            .1
            .wait_timeout_while(released, std::time::Duration::from_secs(5), |released| {
                !*released
            })
            .unwrap();
        if !*released {
            self.timed_out.store(true, Ordering::SeqCst);
        }
    }
}

#[tokio::test]
async fn descendant_cancel_after_original_owner_recheck_closes_parent_and_prepared() {
    let r = Ready::new(500).await;
    let (mut p, state, host) = original(&r).await;
    let source = grant(&r, &r.current, &host).await;
    let batches = [r.batch(&source, r.experiment.dataset.clone())];
    let observer = WorkerPhaseObserver::new("hepta.ridge.descendant.authorized_source");
    let release = observer.release_guard();
    {
        let future = host
            .prepare_descendant_ridge_sources_v2(
                state,
                &mut p,
                &r.experiment.owner,
                &r.owner,
                &batches,
                50,
            )
            .with_subscriber(observer.subscriber());
        tokio::pin!(future);
        tokio::select! {
            biased;
            _ = observer.notify.notified() => {},
            result = &mut future => panic!("must cancel inside new-source reads, got success={}", result.is_ok()),
        }
    }
    observer.assert_observed();
    drop(release);
    assert!(
        r.host
            .ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50)
            .await
            .is_err()
    );
    let (mut p, host, mut prepared, _) = authorized(&r).await;
    let observer = WorkerPhaseObserver::new("hepta.ridge.descendant.authorized_source");
    let release = observer.release_guard();
    {
        let future = host
            .revalidate_descendant_ridge_sources_v2(
                &mut prepared,
                &mut p,
                &r.experiment.owner,
                &r.owner,
                50,
            )
            .with_subscriber(observer.subscriber());
        tokio::pin!(future);
        tokio::select! {
            biased;
            _ = observer.notify.notified() => {},
            result = &mut future => panic!("must cancel a new-source read, got success={}", result.is_ok()),
        }
    }
    observer.assert_observed();
    drop(release);
    assert!(prepared.snapshot().is_err());
    assert!(
        r.host
            .ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50)
            .await
            .is_err()
    );
}

#[tokio::test]
async fn descendant_ancestor_expiry_after_valid_preparation_closes_both_consumers() {
    let r = Ready::new(60).await;
    let (mut parent, host, mut prepared, _) = authorized(&r).await;
    assert_eq!(
        r.pin.artifact.numerical.parent_manifest.manifest.expires_at,
        60
    );
    assert_eq!(
        r.request.admission.validated_manifest.manifest.expires_at,
        500
    );
    // The original manifest contract includes the exact expiry endpoint.
    host.revalidate_descendant_ridge_sources_v2(
        &mut prepared,
        &mut parent,
        &r.experiment.owner,
        &r.owner,
        60,
    )
    .await
    .unwrap();
    assert!(matches!(
        host.revalidate_descendant_ridge_sources_v2(
            &mut prepared,
            &mut parent,
            &r.experiment.owner,
            &r.owner,
            70
        )
        .await,
        Err(SharedRidgeCellErrorV1::Manifest(_))
    ));
    assert!(prepared.snapshot().is_err());
    assert!(
        r.host
            .ridge_descendant_target_v2(&mut parent, &r.experiment.owner, &r.owner, 50)
            .await
            .is_err()
    );
}

#[tokio::test]
async fn descendant_enforces_union_bound_with_real_new_grants() {
    let r = Ready::new(500).await;
    let (mut p, state, host) = original(&r).await;
    let mut batches = Vec::new();
    for i in 0..63 {
        let (wrapper, _) = r
            .wrapper(&format!("bounded-descendant-{i}"), &fixture::content())
            .await;
        let source = grant(&r, &wrapper, &host).await;
        batches.push(r.batch(&source, r.experiment.dataset.clone()));
    }
    assert!(matches!(
        host.prepare_descendant_ridge_sources_v2(
            state,
            &mut p,
            &r.experiment.owner,
            &r.owner,
            &batches,
            50
        )
        .await,
        Err(SharedRidgeCellErrorV1::Binding(
            "descendant 64-source union"
        ))
    ));
    assert!(
        r.host
            .ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50)
            .await
            .is_err()
    );
}

#[path = "shared_ridge_readout_artifact_v3.rs"]
mod readout_artifact_v3;

#[path = "shared_ridge_readout_fit.rs"]
mod readout_fit;
