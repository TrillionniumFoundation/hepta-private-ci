use super::*;

use pretty_assertions::assert_eq;
use std::sync::OnceLock;
use std::sync::Weak;

use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_memory::sqlite_owner_cue_profile_digest;
use codex_hepta_memory::sqlite_owner_retrieval_policy_v1;
use codex_hepta_memory_retrieval::EngramDynamicsPolicyV1;
use codex_hepta_memory_retrieval::EngramSnapshotV1;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;

struct AuthorityFixture {
    context: RwLock<Result<RetrievalExecutionContextV1, String>>,
}

impl CurrentMemoryRetrievalContext for AuthorityFixture {
    fn current(
        &self,
        requested_owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if requested_owner != &owner() || body_generation != 7 {
            return Err("fixture authority identity mismatch".to_string());
        }
        self.context
            .read()
            .map_err(|_| "fixture authority lock poisoned".to_string())?
            .clone()
    }
}

fn authority(context: RetrievalExecutionContextV1) -> Arc<AuthorityFixture> {
    Arc::new(AuthorityFixture {
        context: RwLock::new(Ok(context)),
    })
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn owner() -> AgentId {
    AgentId::parse("00000000-0000-4000-8000-000000000321").expect("owner")
}

fn context(suffix: &str) -> RetrievalExecutionContextV1 {
    let policy = sqlite_owner_retrieval_policy_v1().expect("policy");
    let external = digest(&format!("provider-external-{suffix}"));
    let generation_vector = LaneCGenerationVectorV1 {
        scope_id: StableId::new(format!("scope:provider:{suffix}")).expect("scope"),
        purpose_id: StableId::new("purpose:provider-recall").expect("purpose"),
        memory_ledger_frontier: 1,
        knowledge_fact_frontier: 1,
        tombstone_frontier: 1,
        source_ledger_frontier: 1,
        knowledge_graph_generation: Generation::new(/*value*/ 1).expect("kg generation"),
        compact_checkpoint_generation: Generation::new(/*value*/ 1).expect("compact generation"),
        prompt_registry_revision: Revision::new(/*value*/ 1).expect("prompt revision"),
        retrieval_profile_digest: policy.digest(),
        encoder_preprocessor_digest: external,
        authority_epoch: 1,
        model_digest: external,
        tokenizer_digest: external,
        template_digest: external,
        tool_schema_digest: external,
    };
    let vector_digest = generation_vector.digest();
    let context = RetrievalExecutionContextV1 {
        generation_vector,
        objective_digest: digest(&format!("objective-{suffix}")),
        approved_context_digest: digest(&format!("approved-{suffix}")),
        cue_profile_digest: sqlite_owner_cue_profile_digest(),
        retrieval_policy: policy,
        engram_snapshot: EngramSnapshotV1::new(
            vector_digest,
            digest(&format!("engram-{suffix}")),
            Vec::new(),
            Vec::new(),
        )
        .expect("engram"),
        dynamics_policy: EngramDynamicsPolicyV1::product_default().expect("dynamics"),
    };
    context.validate().expect("context");
    context
}

fn lease_window() -> (u64, u64) {
    let now = now_unix_ms().expect("clock");
    (now.saturating_sub(1_000), now.saturating_add(60_000))
}

#[test]
fn provider_binds_common_generation_identity_and_current_lease() {
    let (issued, expires) = lease_window();
    let provider = ProductMemoryRetrievalContextV1::new(
        owner(),
        /*body_generation*/ 7,
        context("initial"),
        issued,
        expires,
        authority(context("initial")),
    )
    .expect("provider");
    let current = provider
        .current(&owner(), /*body_generation*/ 7)
        .expect("current");
    let snapshot = provider.snapshot().expect("snapshot");
    assert_eq!(current.binding_digest(), snapshot.context_binding_digest);
    assert_eq!(
        generation_identity_digest(&current),
        snapshot.generation_identity_digest
    );
    assert!(!snapshot.snapshot_digest.is_zero());
}

#[test]
fn rotation_is_revision_fenced_and_recovery_preserves_current_state() {
    let (issued, expires) = lease_window();
    let current = authority(context("initial"));
    let provider = ProductMemoryRetrievalContextV1::new(
        owner(),
        /*body_generation*/ 7,
        context("initial"),
        issued,
        expires,
        current.clone(),
    )
    .expect("provider");
    let rotated = provider
        .rotate(
            /*expected_revision*/ 1,
            context("rotated"),
            issued,
            expires,
        )
        .expect("rotate");
    assert_eq!(rotated.revision, 2);
    assert!(
        provider
            .rotate(
                /*expected_revision*/ 1,
                context("stale"),
                issued,
                expires
            )
            .is_err()
    );
    *current.context.write().expect("authority lock") = Ok(context("rotated"));
    let recovered =
        ProductMemoryRetrievalContextV1::recover(rotated.clone(), current).expect("recover");
    assert_eq!(recovered.snapshot().expect("snapshot"), rotated);
    assert_eq!(
        recovered
            .current(&owner(), /*body_generation*/ 7)
            .expect("current")
            .objective_digest,
        context("rotated").objective_digest
    );
}

#[test]
fn revocation_and_expiry_fail_closed_across_recovery() {
    let (issued, expires) = lease_window();
    let provider = ProductMemoryRetrievalContextV1::new(
        owner(),
        /*body_generation*/ 7,
        context("revoked"),
        issued,
        expires,
        authority(context("revoked")),
    )
    .expect("provider");
    let revoked = provider.revoke(/*expected_revision*/ 1).expect("revoke");
    assert!(provider.current(&owner(), /*body_generation*/ 7).is_err());
    let recovered =
        ProductMemoryRetrievalContextV1::recover(revoked, authority(context("revoked")))
            .expect("recover");
    assert!(recovered.current(&owner(), /*body_generation*/ 7).is_err());

    let expired = ProductMemoryRetrievalContextV1::new(
        owner(),
        /*body_generation*/ 7,
        context("expired"),
        /*issued_at_unix_ms*/ 1,
        /*expires_at_unix_ms*/ 2,
        authority(context("expired")),
    )
    .expect("expired provider");
    assert!(expired.current(&owner(), /*body_generation*/ 7).is_err());
}

#[test]
fn identity_generation_and_snapshot_tampering_are_rejected() {
    let (issued, expires) = lease_window();
    let provider = ProductMemoryRetrievalContextV1::new(
        owner(),
        /*body_generation*/ 7,
        context("identity"),
        issued,
        expires,
        authority(context("identity")),
    )
    .expect("provider");
    let other = AgentId::parse("00000000-0000-4000-8000-000000000322").expect("other");
    assert!(provider.current(&other, /*body_generation*/ 7).is_err());
    assert!(provider.current(&owner(), /*body_generation*/ 8).is_err());

    let mut tampered = provider.snapshot().expect("snapshot");
    tampered.context.objective_digest = digest("tampered-objective");
    tampered.snapshot_digest = tampered.compute_snapshot_digest();
    assert!(
        ProductMemoryRetrievalContextV1::recover(tampered, authority(context("identity"))).is_err()
    );
}

#[test]
fn authoritative_mismatch_and_errors_fail_closed() {
    let (issued, expires) = lease_window();
    let current = authority(context("different"));
    let provider = ProductMemoryRetrievalContextV1::new(
        owner(),
        /*body_generation*/ 7,
        context("bound"),
        issued,
        expires,
        current.clone(),
    )
    .expect("provider");
    assert!(provider.current(&owner(), /*body_generation*/ 7).is_err());
    *current.context.write().expect("authority lock") =
        Err("fixture authority unavailable".to_string());
    assert_eq!(
        provider.current(&owner(), /*body_generation*/ 7),
        Err("fixture authority unavailable".to_string())
    );
    *current.context.write().expect("authority lock") = Ok(context("bound"));
    assert_eq!(
        provider
            .current(&owner(), /*body_generation*/ 7)
            .expect("current"),
        context("bound")
    );
}

struct RevokingAuthorityFixture {
    context: RetrievalExecutionContextV1,
    provider: OnceLock<Weak<ProductMemoryRetrievalContextV1>>,
}

impl CurrentMemoryRetrievalContext for RevokingAuthorityFixture {
    fn current(
        &self,
        requested_owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if requested_owner != &owner() || body_generation != 7 {
            return Err("fixture authority identity mismatch".to_string());
        }
        let provider = self
            .provider
            .get()
            .and_then(Weak::upgrade)
            .ok_or_else(|| "fixture provider unavailable".to_string())?;
        provider.revoke(/*expected_revision*/ 1)?;
        Ok(self.context.clone())
    }
}

#[test]
fn local_revocation_during_authoritative_read_is_rechecked_without_locking_delegate() {
    let (issued, expires) = lease_window();
    let current = Arc::new(RevokingAuthorityFixture {
        context: context("bound"),
        provider: OnceLock::new(),
    });
    let provider = Arc::new(
        ProductMemoryRetrievalContextV1::new(
            owner(),
            /*body_generation*/ 7,
            context("bound"),
            issued,
            expires,
            current.clone(),
        )
        .expect("provider"),
    );
    assert!(current.provider.set(Arc::downgrade(&provider)).is_ok());
    assert_eq!(
        provider.current(&owner(), /*body_generation*/ 7),
        Err("retrieval provider changed during authoritative read".to_string())
    );
    let snapshot = provider.snapshot().expect("snapshot");
    assert_eq!(snapshot.revision, 2);
    assert!(snapshot.revoked);
}

struct ExpiringAuthorityFixture {
    context: RetrievalExecutionContextV1,
    expires_at_unix_ms: u64,
    entered: std::sync::atomic::AtomicBool,
}

impl CurrentMemoryRetrievalContext for ExpiringAuthorityFixture {
    fn current(
        &self,
        requested_owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if requested_owner != &owner() || body_generation != 7 {
            return Err("fixture authority identity mismatch".to_string());
        }
        self.entered
            .store(true, std::sync::atomic::Ordering::SeqCst);
        let started = std::time::Instant::now();
        while now_unix_ms()? < self.expires_at_unix_ms {
            if started.elapsed() >= std::time::Duration::from_secs(2) {
                return Err("fixture clock did not reach original expiry".to_string());
            }
            std::thread::sleep(std::time::Duration::from_millis(1));
        }
        Ok(self.context.clone())
    }
}

#[test]
fn authoritative_read_crossing_original_lease_expiry_is_rejected() {
    let now = now_unix_ms().expect("clock");
    let issued = now.saturating_sub(1_000);
    let expires = now.checked_add(500).expect("future lease expiry");
    let current = Arc::new(ExpiringAuthorityFixture {
        context: context("waited"),
        expires_at_unix_ms: expires,
        entered: std::sync::atomic::AtomicBool::new(false),
    });
    let provider = ProductMemoryRetrievalContextV1::new(
        owner(),
        /*body_generation*/ 7,
        context("waited"),
        issued,
        expires,
        current.clone(),
    )
    .expect("provider");
    let before = provider.snapshot().expect("before");
    assert_eq!(
        provider.current(&owner(), /*body_generation*/ 7),
        Err("retrieval provider lease is not current".to_string()),
    );
    assert!(current.entered.load(std::sync::atomic::Ordering::SeqCst));
    let after = provider.snapshot().expect("after");
    assert_eq!(after, before);
    assert_eq!(after.issued_at_unix_ms, issued);
    assert_eq!(after.expires_at_unix_ms, expires);
}

struct AtomicLifecycleAuthorityFixture {
    context: RetrievalExecutionContextV1,
    binding: Digest32,
    expires: u64,
    deadlines: std::sync::Mutex<Vec<std::time::Instant>>,
}

impl CurrentMemoryRetrievalContext for AtomicLifecycleAuthorityFixture {
    fn current(
        &self,
        _owner: &AgentId,
        _body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        Err("atomic fixture must retain the lifecycle observation".to_string())
    }

    fn acquire_context(
        &self,
        requested_owner: &AgentId,
        body_generation: u64,
    ) -> Result<(RetrievalExecutionContextV1, Digest32, Option<u64>), String> {
        if requested_owner != &owner() || body_generation != 7 {
            return Err("fixture authority identity mismatch".to_string());
        }
        Ok((self.context.clone(), self.binding, Some(self.expires)))
    }

    fn acquire_context_before(
        &self,
        owner: &AgentId,
        body_generation: u64,
        deadline: std::time::Instant,
    ) -> Result<(RetrievalExecutionContextV1, Digest32, Option<u64>), String> {
        crate::cognitive_retrieval_context::check_retrieval_deadline(deadline)?;
        self.deadlines
            .lock()
            .expect("deadline observations")
            .push(deadline);
        self.acquire_context(owner, body_generation)
    }

    fn delivers_hnmf(&self, _owner: &AgentId) -> bool {
        false
    }
    fn canary_policy_version(&self) -> u8 {
        2
    }
    fn canary_threshold_ppm(&self) -> u32 {
        12_345
    }
    fn canary_cohort_salt(&self) -> Digest32 {
        digest("atomic-cohort-salt")
    }
    fn shadow_maximum_channel_candidates(&self) -> u32 {
        2
    }
    fn shadow_maximum_nodes(&self) -> usize {
        3
    }
    fn shadow_maximum_synapses(&self) -> usize {
        4
    }
    fn shadow_maximum_settling_steps(&self) -> u8 {
        5
    }
}

#[test]
fn owner_engram_wrapper_preserves_atomic_lifecycle_deadline_and_rollout() {
    let (_, expires) = lease_window();
    let source = Arc::new(AtomicLifecycleAuthorityFixture {
        context: context("atomic-wrapper"),
        binding: digest("atomic-publication-lifecycle"),
        expires,
        deadlines: std::sync::Mutex::new(Vec::new()),
    });
    let wrapper = crate::OwnerEngramRetrievalContext::new(source.clone());
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(1);
    let (actual, binding, lease) = wrapper
        .acquire_context_before(&owner(), 7, deadline)
        .expect("same atomic acquisition");
    assert_eq!(actual, source.context);
    assert_eq!(binding, source.binding);
    assert_eq!(lease, Some(expires));
    assert_eq!(*source.deadlines.lock().expect("deadlines"), vec![deadline]);
    assert!(!wrapper.delivers_hnmf(&owner()));
    assert_eq!(wrapper.canary_policy_version(), 2);
    assert_eq!(wrapper.canary_threshold_ppm(), 12_345);
    assert_eq!(wrapper.canary_cohort_salt(), digest("atomic-cohort-salt"));
    assert_eq!(wrapper.shadow_maximum_channel_candidates(), 2);
    assert_eq!(wrapper.shadow_maximum_nodes(), 3);
    assert_eq!(wrapper.shadow_maximum_synapses(), 4);
    assert_eq!(wrapper.shadow_maximum_settling_steps(), 5);
    assert_eq!(
        wrapper.engram_source(),
        crate::MemoryRetrievalEngramSource::CognitiveStore
    );
    assert!(
        wrapper
            .acquire_context_before(&owner(), 7, std::time::Instant::now())
            .is_err()
    );
    assert_eq!(source.deadlines.lock().expect("deadlines").len(), 1);
}

#[test]
fn local_snapshot_never_mints_a_signed_lease_and_binds_its_original_revision() {
    let (issued, expires) = lease_window();
    let unsigned = ProductMemoryRetrievalContextV1::new(
        owner(),
        7,
        context("unsigned"),
        issued,
        expires,
        authority(context("unsigned")),
    )
    .expect("local provider");
    let (_, first_binding, lease) = unsigned
        .acquire_context(&owner(), 7)
        .expect("unsigned acquisition");
    assert_eq!(lease, None);
    unsigned
        .rotate(1, context("unsigned"), issued, expires)
        .expect("same payload new revision");
    let (_, second_binding, lease) = unsigned
        .acquire_context(&owner(), 7)
        .expect("rotated acquisition");
    assert_eq!(lease, None);
    assert_ne!(first_binding, second_binding);
}

#[test]
fn local_snapshot_preserves_atomic_delegate_and_does_not_extend_either_lease() {
    let (issued, expires) = lease_window();
    let source = Arc::new(AtomicLifecycleAuthorityFixture {
        context: context("delegated-lease"),
        binding: digest("original-delegated-lifecycle"),
        expires: expires + 60_000,
        deadlines: std::sync::Mutex::new(Vec::new()),
    });
    let provider = ProductMemoryRetrievalContextV1::new(
        owner(),
        7,
        source.context.clone(),
        issued,
        expires,
        source.clone(),
    )
    .expect("local provider");
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(1);
    let (actual, binding, lease) = provider
        .acquire_context_before(&owner(), 7, deadline)
        .expect("bounded atomic delegate");
    assert_eq!(actual, source.context);
    assert_eq!(lease, Some(expires));
    assert_ne!(binding, source.binding);
    assert_eq!(*source.deadlines.lock().expect("deadlines"), vec![deadline]);
    assert_eq!(provider.canary_threshold_ppm(), 12_345);
    let earlier = Arc::new(AtomicLifecycleAuthorityFixture {
        context: context("earlier-delegate"),
        binding: digest("earlier-delegated-lifecycle"),
        expires,
        deadlines: std::sync::Mutex::new(Vec::new()),
    });
    let later_local = ProductMemoryRetrievalContextV1::new(
        owner(),
        7,
        earlier.context.clone(),
        issued,
        expires + 60_000,
        earlier,
    )
    .expect("later local lease");
    assert_eq!(
        later_local
            .acquire_context(&owner(), 7)
            .expect("original delegate lease")
            .2,
        Some(expires),
    );
}
