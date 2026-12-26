use super::*;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SourceDraft;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

#[derive(Debug, Eq, PartialEq)]
pub(super) struct LeaseSnapshot {
    key: String,
    wire: String,
    authenticated: Digest32,
    request: Digest32,
    retrieval: Option<Digest32>,
    ranker: Option<Digest32>,
    expires: Instant,
}

pub(super) trait LeaseView {
    fn lease(&self) -> &ContextPlanLeaseV1;
}

impl LeaseView for ContextPlanLeaseV1 {
    fn lease(&self) -> &ContextPlanLeaseV1 {
        self
    }
}

impl LeaseView for super::publication::RegisteredContextPlanLease {
    fn lease(&self) -> &ContextPlanLeaseV1 {
        &self.lease
    }
}

pub(super) fn snapshot<T: LeaseView>(leases: &BTreeMap<String, T>) -> Vec<LeaseSnapshot> {
    leases
        .iter()
        .map(|(key, registered)| {
            let lease = registered.lease();
            LeaseSnapshot {
                key: key.clone(),
                wire: lease.wire_receipt_digest.clone(),
                authenticated: lease.authenticated_receipt_digest,
                request: lease.request_binding_digest,
                retrieval: lease.retrieval_context_digest,
                ranker: lease.ranker_policy_digest,
                expires: lease.expires_at,
            }
        })
        .collect()
}

pub(super) fn lease(expires_at: Instant) -> ContextPlanLeaseV1 {
    ContextPlanLeaseV1 {
        publication_id: Digest32::of_bytes(b"publication"),
        wire_receipt_digest: "wire".to_string(),
        authenticated_receipt_digest: Digest32::of_bytes(b"authenticated"),
        request_binding_digest: Digest32::of_bytes(b"request"),
        retrieval_context_digest: Some(Digest32::of_bytes(b"retrieval")),
        owner_engram_binding: None,
        ranker_policy_digest: Some(Digest32::of_bytes(b"ranker")),
        expires_at,
    }
}

fn registered(lease: ContextPlanLeaseV1) -> super::publication::RegisteredContextPlanLease {
    super::publication::RegisteredContextPlanLease {
        lease,
        publication: Arc::new(ContextPublication {
            published: std::sync::atomic::AtomicBool::new(true),
            learning: None,
        }),
    }
}

// Invoke the real non-learning publication path and finish its normal publish
// transition. The original97 tests retain all inputs, expectations and IDs.
fn register_plan_lease(
    host: &ContextPlanningHostV1,
    owner: &AgentId,
    generation: u64,
    response: &CognitiveContextSnapshot,
    lease: ContextPlanLeaseV1,
) -> Result<(), CognitiveContextError> {
    super::register_plan_lease(host, owner, generation, response, lease, None)?.publish();
    Ok(())
}

fn owner() -> AgentId {
    AgentId::parse("00000000-0000-4000-8000-000000000299").unwrap()
}

fn response() -> CognitiveContextSnapshot {
    CognitiveContextSnapshot {
        snapshot_digest: Digest32::of_bytes(b"snapshot").to_string(),
        read_digest: Digest32::of_bytes(b"read").to_string(),
        omitted_records: 0,
        items: vec![],
        plan: Some(CognitiveContextPlan {
            evaluated_context_digest: Digest32::of_bytes(b"context").to_string(),
            plan_receipt_digest: "wire".to_string(),
            read_allowed: true,
        }),
    }
}

fn message(error: CognitiveContextError) -> String {
    match error {
        CognitiveContextError::Store(CognitiveStoreError::Conflict(message)) => message,
        other => panic!("expected original conflict, got {other:?}"),
    }
}

#[test]
fn full_table_same_key_replacement_still_evicts_first_minimum_before_insert() {
    let host = ContextPlanningHostV1::default();
    let response = response();
    let plan = response.plan.as_ref().unwrap();
    let key = plan_lease_key(
        &owner(),
        1,
        &response.snapshot_digest,
        &response.read_digest,
        response.omitted_records,
        &response.items,
        plan,
    );
    let expiry = host.started + Duration::from_secs(3600);
    let mut before = BTreeMap::new();
    for index in 0..CONTEXT_PLAN_LEASE_CAPACITY - 1 {
        before.insert(format!("{index:064x}"), lease(expiry));
    }
    before.insert(key.clone(), lease(expiry));
    assert_eq!(before.len(), CONTEXT_PLAN_LEASE_CAPACITY);
    let oldest = before.keys().next().unwrap().clone();
    assert_ne!(oldest, key);
    let mut replacement = lease(expiry);
    replacement.wire_receipt_digest = "replacement".to_string();
    let mut expected = before.clone();
    expected.remove(&oldest);
    expected.insert(key.clone(), replacement.clone());
    *host.leases.lock().unwrap() = before
        .into_iter()
        .map(|(key, value)| (key, registered(value)))
        .collect();
    register_plan_lease(&host, &owner(), 1, &response, replacement).unwrap();
    assert_eq!(snapshot(&host.leases.lock().unwrap()), snapshot(&expected));
    assert_eq!(expected.len(), CONTEXT_PLAN_LEASE_CAPACITY - 1);

    // Expired rows are removed first. Their removal opens capacity, so the
    // same-key update must not evict another still-live plan.
    let mut leases = host.leases.lock().unwrap();
    for value in leases.values_mut().take(3) {
        value.lease.expires_at = host.started;
    }
    let mut expected: BTreeMap<_, _> = leases
        .iter()
        .map(|(key, value)| (key.clone(), value.lease.clone()))
        .collect();
    expected.retain(|_, value| value.expires_at > host.started);
    expected.insert(key, lease(expiry));
    drop(leases);
    register_plan_lease(&host, &owner(), 1, &response, lease(expiry)).unwrap();
    assert_eq!(snapshot(&host.leases.lock().unwrap()), snapshot(&expected));
}

#[test]
fn final_use_preserves_every_original_error_priority_and_does_not_mutate() {
    let host = ContextPlanningHostV1::default();
    let response = response();
    let plan = response.plan.as_ref().unwrap();
    let key = plan_lease_key(
        &owner(),
        1,
        &response.snapshot_digest,
        &response.read_digest,
        response.omitted_records,
        &response.items,
        plan,
    );
    let live = lease(host.started + Duration::from_secs(3600));
    let expected = [
        "context plan is unknown to this Agent generation",
        "context plan monotonic lease expired",
        "context plan receipt changed before final use",
        "context retrieval profile changed before final use",
        "context ranker policy changed before final use",
        "context plan lease lost its authenticated binding",
    ];
    for first_failure in 0..=6 {
        let mut value = live.clone();
        if first_failure <= 1 {
            value.expires_at = host.started;
        }
        if first_failure <= 2 {
            value.wire_receipt_digest = "changed".to_string();
        }
        if first_failure <= 5 {
            value.authenticated_receipt_digest = Digest32::ZERO;
            value.request_binding_digest = Digest32::ZERO;
        }
        let mut leases = host.leases.lock().unwrap();
        leases.clear();
        if first_failure != 0 {
            leases.insert(key.clone(), registered(value));
        }
        let before = snapshot(&leases);
        drop(leases);
        let result = validate_plan_lease(
            &host,
            &owner(),
            1,
            &response.snapshot_digest,
            &response.read_digest,
            response.omitted_records,
            &response.items,
            plan,
            if first_failure <= 3 {
                None
            } else {
                live.retrieval_context_digest
            },
            if first_failure <= 4 {
                None
            } else {
                live.ranker_policy_digest
            },
        );
        if first_failure == 6 {
            result.unwrap();
        } else {
            assert_eq!(message(result.unwrap_err()), expected[first_failure]);
        }
        assert_eq!(snapshot(&host.leases.lock().unwrap()), before);
    }
    assert!(host.leases.lock().unwrap().contains_key(&key));
    let result = validate_plan_lease(
        &host,
        &owner(),
        2,
        &response.snapshot_digest,
        &response.read_digest,
        response.omitted_records,
        &response.items,
        plan,
        live.retrieval_context_digest,
        live.ranker_policy_digest,
    );
    assert_eq!(message(result.unwrap_err()), expected[0]);
}

#[test]
fn registration_digest_and_plan_errors_still_precede_the_original_poison_error() {
    let host = ContextPlanningHostV1::default();
    let mut response = response();
    let expiry = host.started + Duration::from_secs(3600);
    let poisoned = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        let _guard = host.leases.lock().unwrap();
        panic!("intentional original mutex poisoning");
    }));
    assert!(poisoned.is_err());
    response.plan = None;
    let mut invalid = lease(expiry);
    invalid.authenticated_receipt_digest = Digest32::ZERO;
    assert_eq!(
        message(register_plan_lease(&host, &owner(), 1, &response, invalid).unwrap_err()),
        "authenticated context plan lease contains an empty digest"
    );
    assert_eq!(
        message(register_plan_lease(&host, &owner(), 1, &response, lease(expiry)).unwrap_err()),
        "canonical cognitive context response is missing its control plan"
    );
    response.plan = Some(CognitiveContextPlan {
        evaluated_context_digest: Digest32::of_bytes(b"context").to_string(),
        plan_receipt_digest: "wire".to_string(),
        read_allowed: true,
    });
    assert_eq!(
        message(register_plan_lease(&host, &owner(), 1, &response, lease(expiry)).unwrap_err()),
        "context plan lease registry lock poisoned"
    );
}

#[tokio::test]
async fn canonical_context_wrapper_uses_real_owner_then_rejects_substitution_and_recovers() {
    let temp = tempfile::tempdir().unwrap();
    let fleet = temp.path().join("fleet");
    std::fs::create_dir(&fleet).unwrap();
    let fleet = HeptaFleetRoot::parse(fleet.canonicalize().unwrap()).unwrap();
    let owner = owner();
    let layout = fleet.layout().agent(&owner);
    let store = CognitiveStore::open(&layout).await.unwrap();
    let access = CognitiveAccess::agent_private(owner.clone());
    let source = store
        .append_source(
            &access,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::ExplicitMemoryDirective,
                event_key: "context-lease-source".to_string(),
                content: b"verified lemon orchard".to_vec(),
                observed_at_unix_seconds: 100,
            },
        )
        .await
        .unwrap();
    store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "context-lease-memory".to_string(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: "verified lemon orchard".to_string(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: 100,
                    valid_to_unix_seconds: None,
                    citations: vec![source],
                },
            },
        )
        .await
        .unwrap();
    let host = ContextPlanningHostV1::default();
    let first = read_with_retrieval_context_and_learning(
        &host,
        &store,
        &owner,
        1,
        "lemon",
        4,
        None,
        None,
        None,
        Some(17),
    )
    .await
    .unwrap();
    assert_eq!(first.items.len(), 1);
    let plan = first.plan.as_ref().unwrap();
    let current = revalidate_with_retrieval_context(
        &host,
        &store,
        &owner,
        &first.snapshot_digest,
        &first.read_digest,
        first.omitted_records,
        &first.items,
        Some(plan),
        None,
        1,
        None,
    )
    .await
    .unwrap();
    assert_eq!(current.verified_item_count, 1);
    let before = snapshot(&host.leases.lock().unwrap());
    let mut substituted = plan.clone();
    substituted.plan_receipt_digest.push_str("-substituted");
    let error = revalidate_with_retrieval_context(
        &host,
        &store,
        &owner,
        &first.snapshot_digest,
        &first.read_digest,
        first.omitted_records,
        &first.items,
        Some(&substituted),
        None,
        1,
        None,
    )
    .await
    .unwrap_err();
    assert_eq!(
        message(error),
        "context plan receipt changed before final use"
    );
    assert_eq!(snapshot(&host.leases.lock().unwrap()), before);
    let error = revalidate_with_retrieval_context(
        &ContextPlanningHostV1::default(),
        &store,
        &owner,
        &first.snapshot_digest,
        &first.read_digest,
        first.omitted_records,
        &first.items,
        Some(plan),
        None,
        1,
        None,
    )
    .await
    .unwrap_err();
    assert_eq!(
        message(error),
        "context plan is unknown to this Agent generation"
    );
    for lease in host.leases.lock().unwrap().values_mut() {
        lease.lease.expires_at = host.started;
    }
    let error = revalidate_with_retrieval_context(
        &host,
        &store,
        &owner,
        &first.snapshot_digest,
        &first.read_digest,
        first.omitted_records,
        &first.items,
        Some(plan),
        None,
        1,
        None,
    )
    .await
    .unwrap_err();
    assert_eq!(message(error), "context plan monotonic lease expired");
    let next = read_with_retrieval_context_and_learning(
        &host,
        &store,
        &owner,
        1,
        "lemon",
        4,
        None,
        None,
        None,
        Some(18),
    )
    .await
    .unwrap();
    assert_eq!(next.snapshot_digest, first.snapshot_digest);
    assert_eq!(
        serde_json::to_value(&next.items).unwrap(),
        serde_json::to_value(&first.items).unwrap()
    );
    assert_eq!(host.leases.lock().unwrap().len(), 1);
    revalidate_with_retrieval_context(
        &host,
        &store,
        &owner,
        &next.snapshot_digest,
        &next.read_digest,
        next.omitted_records,
        &next.items,
        next.plan.as_ref(),
        None,
        1,
        None,
    )
    .await
    .unwrap();
}
