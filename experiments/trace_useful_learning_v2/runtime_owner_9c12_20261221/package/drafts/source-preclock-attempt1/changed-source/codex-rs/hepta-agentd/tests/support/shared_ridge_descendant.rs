//! Real-owner descendant grants, exact members and cancellation regression.
use super::*;
use codex_hepta_agentd::{CurrentPublishedRidgeParent, DescendantRidgeReplayHostV2, FixedAnchorRidgeStateV1, PreparedDescendantRidgeInputV2};
use std::sync::atomic::{AtomicUsize, Ordering};
use tracing::instrument::WithSubscriber;

async fn original(r: &Ready) -> (CurrentPublishedRidgeParent, FixedAnchorRidgeStateV1, DescendantRidgeReplayHostV2) {
    let mut p = r.parent().await;
    let state = r.host.prepare_fixed_anchor_ridge_state_v1(&mut p, &r.experiment.owner, &r.owner, &[], 50).await.unwrap();
    let host = r.host.ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50).await.unwrap();
    (p, state, host)
}
async fn grant(r: &Ready, source: &SharedExperienceUseV1, host: &DescendantRidgeReplayHostV2) -> SharedExperienceUseV1 {
    r.store.grant_shared_experience(&r.memory_owner, &SharedExperienceGrantV1 {
        memory_id: source.memory().id.memory_id.clone(),
        memory_revision: source.memory().id.revision,
        consumer: source.consumer().clone(),
        purpose: SharedExperiencePurposeV1::Replay {
            parameter_scope: host.target().parameter_scope().to_owned(),
            artifact_consumer: source.consumer().agent_id().clone(),
        },
        expires_at_unix_seconds: source.expires_at_unix_seconds(),
    }, 0).await.unwrap()
}
async fn authorized(r: &Ready) -> (CurrentPublishedRidgeParent, DescendantRidgeReplayHostV2, PreparedDescendantRidgeInputV2, SharedExperienceUseV1) {
    let (mut p, state, host) = original(r).await;
    let source = grant(r, &r.current, &host).await;
    let batch = r.batch(&source, r.experiment.dataset.clone());
    let prepared = host.prepare_descendant_ridge_sources_v2(state, &mut p, &r.experiment.owner, &r.owner, &[batch], 50).await.unwrap();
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
    let mut prepared = host.prepare_descendant_ridge_sources_v2(state, &mut p, &r.experiment.owner, &r.owner,
        &[r.batch(&source, r.experiment.dataset.clone())], 50).await.unwrap();
    assert_eq!(prepared.snapshot().unwrap(), &before);
    assert_eq!(prepared.summary().member_count, 2);
    assert_ne!(prepared.summary().training_closure_frontier, prepared.summary().running_g2_source_frontier);
    host.revalidate_descendant_ridge_sources_v2(&mut prepared, &mut p, &r.experiment.owner, &r.owner, 50).await.unwrap();
    assert_eq!(prepared.snapshot().unwrap(), &before);
    assert_eq!(r.owner.registry().snapshot(), registry);
    assert_eq!(r.experiment.owner.records().unwrap(), records);
    assert_eq!(p.generation().get(), 2);
}

#[tokio::test]
async fn descendant_requires_new_relation_and_original_recipient() {
    let r = Ready::new(500).await;
    let wrong = AgentId::parse("00000000-0000-4000-8000-000000000099").unwrap();
    assert!(AgentdSharedReplayHostV1::new(r.store.clone(), r.current.consumer().clone(),
        fixture::profile().parameter_scope().unwrap(), wrong.clone()).is_err());
    let wrong_consumer = FederationConsumerAccess::new(wrong.clone(), r.current.consumer().workspace_sha256().clone());
    let other_host = AgentdSharedReplayHostV1::new(r.store.clone(), wrong_consumer,
        fixture::profile().parameter_scope().unwrap(), wrong).unwrap();
    let mut p = r.parent().await;
    assert!(other_host.ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50).await.is_err());
    assert!(r.host.ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50).await.is_err());
    for old_policy in [true, false] {
        let (mut p, state, host) = original(&r).await;
        let source = grant(&r, &r.current, &host).await;
        let mut batch = r.batch(&source, r.experiment.dataset.clone());
        if old_policy { batch.policy_id = r.current.policy_id().clone(); }
        else { batch.relations = r.experiment.signed.clone(); }
        assert!(host.prepare_descendant_ridge_sources_v2(state, &mut p, &r.experiment.owner, &r.owner, &[batch], 50).await.is_err());
        assert!(r.host.ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50).await.is_err());
    }
}

#[tokio::test]
async fn descendant_wrapper_retries_deduplicate_missing_and_changed_members_fail() {
    let mut r = Ready::new(500).await;
    let (mut p, state, host) = original(&r).await;
    let source = grant(&r, &r.current, &host).await;
    let (wrapper, _) = r.wrapper("descendant-wrapper", &fixture::content()).await;
    let wrapper = grant(&r, &wrapper, &host).await;
    let batches = [r.batch(&source, r.experiment.dataset.clone()), r.batch(&wrapper, r.experiment.dataset.clone())];
    let first = host.prepare_descendant_ridge_sources_v2(state, &mut p, &r.experiment.owner, &r.owner, &batches, 50).await.unwrap();
    let (mut p, state, _) = original(&r).await;
    let mut reversed = batches.to_vec(); reversed.reverse();
    let second = host.prepare_descendant_ridge_sources_v2(state, &mut p, &r.experiment.owner, &r.owner, &reversed, 50).await.unwrap();
    assert_eq!(first.summary(), second.summary());
    assert_eq!(first.snapshot().unwrap(), second.snapshot().unwrap());
    assert_eq!(first.summary().member_count, 2);
    let mut body = fixture::content();
    r.append_equal_decision("descendant-third", &mut body);
    let (third, _) = r.wrapper("descendant-third-wrapper", &body).await;
    let dataset = freeze(&r.experiment.owner, "descendant-all-three");
    let mut p = r.parent().await;
    let state = r.host.prepare_fixed_anchor_ridge_state_v1(&mut p, &r.experiment.owner, &r.owner,
        &[r.batch(&third, dataset.clone())], 50).await.unwrap();
    assert_eq!(state.snapshot().unwrap().members.len(), 3);
    assert!(host.prepare_descendant_ridge_sources_v2(state, &mut p, &r.experiment.owner, &r.owner, &batches, 50).await.is_err());
    let mut p = r.parent().await;
    let state = r.host.prepare_fixed_anchor_ridge_state_v1(&mut p, &r.experiment.owner, &r.owner,
        &[r.batch(&third, dataset.clone())], 50).await.unwrap();
    let source = grant(&r, &third, &host).await;
    let full = host.prepare_descendant_ridge_sources_v2(state, &mut p, &r.experiment.owner, &r.owner,
        &[r.batch(&source, dataset)], 50).await.unwrap();
    assert_eq!(full.summary().member_count, 3);
    let (mut p, state, _) = original(&r).await;
    let mut changed = fixture::content();
    changed["observations"][0]["features_q24"][0] = serde_json::json!(fixture::Q);
    let (changed, _) = r.wrapper("descendant-conflict", &changed).await;
    let changed = grant(&r, &changed, &host).await;
    assert!(host.prepare_descendant_ridge_sources_v2(state, &mut p, &r.experiment.owner, &r.owner,
        &[r.batch(&changed, r.experiment.dataset.clone())], 50).await.is_err());
}

#[tokio::test]
async fn descendant_old_and_new_grants_remain_independent_live_obligations() {
    for revoke_old in [true, false] {
        let r = Ready::new(500).await;
        let (mut p, host, mut prepared, new_source) = authorized(&r).await;
        let (revoked, retained) = if revoke_old { (&r.current, &new_source) } else { (&new_source, &r.current) };
        r.store.revoke_shared_experience(&r.memory_owner, revoked).await.unwrap();
        r.store.revalidate_shared_experience(retained).await.unwrap();
        assert!(host.revalidate_descendant_ridge_sources_v2(&mut prepared, &mut p, &r.experiment.owner, &r.owner, 50).await.is_err());
        assert!(prepared.snapshot().is_err());
        assert!(r.host.ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50).await.is_err());
    }
}

pub(super) async fn cloned_store(r: &Ready) -> (tempfile::TempDir, Arc<CognitiveStore>) {
    use sqlx::Connection;
    let root = tempfile::tempdir().unwrap();
    let destination = root.path().join(r.store.path().canonicalize().unwrap().strip_prefix(r._root.path().canonicalize().unwrap()).unwrap());
    std::fs::create_dir_all(destination.parent().unwrap()).unwrap();
    let options = sqlx::sqlite::SqliteConnectOptions::new().filename(r.store.path());
    let mut connection = sqlx::SqliteConnection::connect_with(&options).await.unwrap();
    sqlx::query("VACUUM main INTO ?").bind(destination.to_str().unwrap()).execute(&mut connection).await.unwrap();
    connection.close().await.unwrap();
    #[cfg(unix)] {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(&destination, std::fs::Permissions::from_mode(0o600)).unwrap();
    }
    let store = reopen(&root, &r.current).await;
    let actual = store.read_shared_experience(r.current.consumer(), r.current.policy_id(), r.current.purpose()).await.unwrap();
    assert_eq!(actual, r.current, "other real owner has byte-equal receipt values");
    (root, store)
}

#[tokio::test]
async fn descendant_equal_receipts_in_another_real_memory_cannot_replace_composition() {
    let r = Ready::new(500).await;
    let (mut p, host_a, mut prepared, _) = authorized(&r).await;
    let (_other_root, store_b) = cloned_store(&r).await;
    let host_b = host(store_b, &r.current);
    assert!(host_b.ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50).await.is_err());
    let (snapshot, payload) = r.publication.parameter_files(&r.owner, &r.request);
    let mut p = host_b.read_current_published_ridge_parent(&r.pin, &r.experiment.owner, &r.owner, &r.request, snapshot, payload, 50).await.unwrap();
    let descendant_b = host_b.ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50).await.unwrap();
    assert_eq!(descendant_b.target(), host_a.target(), "descriptor equality is not owner authority");
    assert!(descendant_b.revalidate_descendant_ridge_sources_v2(&mut prepared, &mut p, &r.experiment.owner, &r.owner, 50).await.is_err());
    assert!(prepared.snapshot().is_err());
    assert!(host_b.ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50).await.is_err());
}

/// Observe real SQLx completion events, without replacing an owner or query.
#[derive(Clone)]
pub(super) struct SourceQueryCounter {
    pub(super) count: Arc<AtomicUsize>,
    pub(super) stop_after: usize,
    pub(super) notify: Arc<tokio::sync::Notify>,
}
impl tracing::Subscriber for SourceQueryCounter {
    fn enabled(&self, _: &tracing::Metadata<'_>) -> bool { true }
    fn new_span(&self, _: &tracing::span::Attributes<'_>) -> tracing::span::Id { tracing::span::Id::from_u64(1) }
    fn record(&self, _: &tracing::span::Id, _: &tracing::span::Record<'_>) {}
    fn record_follows_from(&self, _: &tracing::span::Id, _: &tracing::span::Id) {}
    fn enter(&self, _: &tracing::span::Id) {}
    fn exit(&self, _: &tracing::span::Id) {}
    fn event(&self, event: &tracing::Event<'_>) {
        struct Query(bool);
        impl tracing::field::Visit for Query {
            fn record_debug(&mut self, _: &tracing::field::Field, value: &dyn std::fmt::Debug) {
                let text = format!("{value:?}");
                self.0 |= text.contains("SELECT") && text.contains("shared_experience_use_events");
            }
            fn record_str(&mut self, _: &tracing::field::Field, value: &str) {
                self.0 |= value.contains("SELECT") && value.contains("shared_experience_use_events");
            }
        }
        let mut query = Query(false); event.record(&mut query);
        if query.0 && self.count.fetch_add(1, Ordering::SeqCst) + 1 == self.stop_after { self.notify.notify_one(); }
    }
}
#[tokio::test]
async fn descendant_cancel_after_original_owner_recheck_closes_parent_and_prepared() {
    let r = Ready::new(500).await;
    let (mut p, state, host) = original(&r).await;
    let source = grant(&r, &r.current, &host).await;
    let batches = [r.batch(&source, r.experiment.dataset.clone())];
    let measure = SourceQueryCounter { count: Arc::new(AtomicUsize::new(0)), stop_after: usize::MAX, notify: Arc::new(tokio::sync::Notify::new()) };
    r.host.prepare_fixed_anchor_ridge_state_v1(&mut p, &r.experiment.owner, &r.owner, &[], 50).with_subscriber(measure.clone()).await.unwrap();
    let original_queries = measure.count.load(Ordering::SeqCst);
    assert!(original_queries > 0, "real SQLx completion events must be observed");
    let observer = SourceQueryCounter { count: Arc::new(AtomicUsize::new(0)), stop_after: original_queries + 1, notify: Arc::new(tokio::sync::Notify::new()) };
    {
        let future = host.prepare_descendant_ridge_sources_v2(state, &mut p, &r.experiment.owner, &r.owner, &batches, 50).with_subscriber(observer.clone());
        tokio::pin!(future);
        tokio::select! {
            biased;
            _ = observer.notify.notified() => {},
            result = &mut future => panic!("must cancel inside new-source reads, got success={}", result.is_ok()),
        }
    }
    assert!(observer.count.load(Ordering::SeqCst) > original_queries);
    assert!(r.host.ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50).await.is_err());
    let (mut p, host, mut prepared, _) = authorized(&r).await;
    let observer = SourceQueryCounter { count: Arc::new(AtomicUsize::new(0)), stop_after: original_queries + 1, notify: Arc::new(tokio::sync::Notify::new()) };
    {
        let future = host.revalidate_descendant_ridge_sources_v2(&mut prepared, &mut p, &r.experiment.owner, &r.owner, 50).with_subscriber(observer.clone());
        tokio::pin!(future);
        tokio::select! {
            biased;
            _ = observer.notify.notified() => {},
            result = &mut future => panic!("must cancel a new-source read, got success={}", result.is_ok()),
        }
    }
    assert!(prepared.snapshot().is_err());
    assert!(r.host.ridge_descendant_target_v2(&mut p, &r.experiment.owner, &r.owner, 50).await.is_err());
}

#[tokio::test]
async fn descendant_enforces_union_bound_with_real_new_grants() {
    let r=Ready::new(500).await;
    let (mut p,state,host)=original(&r).await;
    let mut batches=Vec::new();
    for i in 0..63 {
        let (wrapper,_)=r.wrapper(&format!("bounded-descendant-{i}"),&fixture::content()).await;
        let source=grant(&r,&wrapper,&host).await;
        batches.push(r.batch(&source,r.experiment.dataset.clone()));
    }
    assert!(matches!(host.prepare_descendant_ridge_sources_v2(
        state,&mut p,&r.experiment.owner,&r.owner,&batches,50).await,
        Err(SharedRidgeCellErrorV1::Binding("descendant 64-source union"))));
    assert!(r.host.ridge_descendant_target_v2(&mut p,&r.experiment.owner,&r.owner,50).await.is_err());
}
