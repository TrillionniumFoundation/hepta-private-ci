//! Real production reconciliation and the unchanged original loop share the same fixture inputs.
use std::collections::BTreeSet;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_operations::OperationIntentV1;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use tempfile::TempDir;
use tokio::sync::Notify;

use super::super::FinalUseProductionOutboxTarget;
use super::super::ProductionAuthorityLease;
use super::super::ProductionAuthorityToken;
use super::super::ProductionAuthorityVerifier;
use super::super::ProductionDispatchFuture;
use super::super::ProductionDispatchRequest;
use super::super::ProductionDurableWriter;
use super::super::ProductionFinalUseOutboxDispatcher;
use super::super::ProductionOutboxTarget;
use super::super::ProductionTargetOutcome;
use super::super::ProductionTerminalObservation;
use super::super::ProductionTerminalObservationFuture;
use super::super::ProductionWriterError;
use super::super::now_unix_seconds;
use crate::CognitiveStore;
use crate::LocalOutcomeState;

type TestResult<T> = Result<T, Box<dyn std::error::Error>>;

#[derive(Clone, Copy)]
enum ObservationPlan {
    AllKinds,
    Unavailable,
}

struct Verifier {
    accepted: AtomicBool,
    calls: AtomicUsize,
}

impl ProductionAuthorityVerifier for Verifier {
    fn verify(
        &self,
        _authority: &ProductionAuthorityLease,
        _expected_agent: &AgentId,
    ) -> Result<(), String> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        if self.accepted.load(Ordering::SeqCst) {
            Ok(())
        } else {
            Err("original live verifier rejection".to_string())
        }
    }
}

struct Target {
    plan: ObservationPlan,
    observed: Mutex<Vec<ProductionDispatchRequest>>,
    destination_calls: AtomicUsize,
    dispatches: AtomicUsize,
    suspend: AtomicBool,
    entered: Notify,
    observation_drops: Arc<AtomicUsize>,
}

struct ObservationDrop(Arc<AtomicUsize>);

impl Drop for ObservationDrop {
    fn drop(&mut self) {
        self.0.fetch_add(/*val*/ 1, Ordering::SeqCst);
    }
}

impl ProductionOutboxTarget for Target {
    fn dispatch<'a>(&'a self, _request: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        self.dispatches.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Box::pin(async {
            ProductionTargetOutcome::Indeterminate {
                reason: "independent destination remains unknown".to_string(),
            }
        })
    }
}

impl FinalUseProductionOutboxTarget for Target {
    fn destination_id(&self) -> &str {
        self.destination_calls
            .fetch_add(/*val*/ 1, Ordering::SeqCst);
        "destination:reconciliation-batch"
    }

    fn observe_terminal<'a>(
        &'a self,
        request: &'a ProductionDispatchRequest,
    ) -> ProductionTerminalObservationFuture<'a> {
        Box::pin(async move {
            let _drop = ObservationDrop(Arc::clone(&self.observation_drops));
            if let Ok(mut observed) = self.observed.lock() {
                observed.push(request.clone());
            } else {
                return ProductionTerminalObservation::Unavailable {
                    reason: "test observer mutex is poisoned".to_string(),
                };
            }
            self.entered.notify_one();
            if self.suspend.load(Ordering::SeqCst) {
                std::future::pending::<()>().await;
            }
            match self.plan {
                ObservationPlan::Unavailable => ProductionTerminalObservation::Unavailable {
                    reason: "unavailable is not terminal".to_string(),
                },
                ObservationPlan::AllKinds => match request.occurrence_key.as_str() {
                    "operation:batch:0" => ProductionTerminalObservation::Applied {
                        receipt: "applied: full receipt 雪\n".to_string(),
                    },
                    "operation:batch:1" => ProductionTerminalObservation::NotApplied {
                        reason: "not applied: full reason 雪\n".to_string(),
                    },
                    "operation:batch:2" => ProductionTerminalObservation::Quarantined {
                        reason: "quarantined: full reason 雪\n".to_string(),
                    },
                    "operation:batch:3" => ProductionTerminalObservation::Indeterminate {
                        reason: "indeterminate: full reason 雪\n".to_string(),
                    },
                    _ => ProductionTerminalObservation::Unavailable {
                        reason: "unavailable is not terminal".to_string(),
                    },
                },
            }
        })
    }
}

struct Fixture {
    _temp: TempDir,
    writer: ProductionDurableWriter,
    target: Arc<Target>,
    dispatcher: ProductionFinalUseOutboxDispatcher,
    verifier: Arc<Verifier>,
}

impl Fixture {
    async fn new(plan: ObservationPlan, deadline: u64) -> TestResult<Self> {
        let temp = TempDir::new()?;
        let fleet_path = temp.path().join("fleet");
        std::fs::create_dir(&fleet_path)?;
        let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
        let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cff")?;
        let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
        let authority = ProductionAuthorityLease::from_verified_parts(
            owner.clone(),
            Sha256Digest::for_bytes(b"reconciliation-batch-grant"),
            /*authority_epoch*/ 31,
            /*owner_epoch*/ 41,
            deadline,
            ProductionAuthorityToken::from_verified_bytes(b"reconciliation-batch-token".to_vec())?,
        )?;
        let verifier = Arc::new(Verifier {
            accepted: AtomicBool::new(/*v*/ true),
            calls: AtomicUsize::new(/*v*/ 0),
        });
        let writer = ProductionDurableWriter::open_with_live_verifier(
            store,
            authority,
            verifier.clone(),
            "production:reconciliation-batch",
            /*generation*/ 1,
        )
        .await?;
        let authority_dir = temp.path().join("final-use-authority");
        std::fs::create_dir(&authority_dir)?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            std::fs::set_permissions(
                &authority_dir,
                std::fs::Permissions::from_mode(/*mode*/ 0o700),
            )?;
        }
        let issuer = SigningKey::from_bytes(&[83; 32]);
        let final_use = FinalUseAuthority::open_state_dir(
            &authority_dir,
            "batch-observer-owner".to_string(),
            issuer.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 71,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        )?;
        let target = Arc::new(Target {
            plan,
            observed: Mutex::new(Vec::new()),
            destination_calls: AtomicUsize::new(/*v*/ 0),
            dispatches: AtomicUsize::new(/*v*/ 0),
            suspend: AtomicBool::new(/*v*/ false),
            entered: Notify::new(),
            observation_drops: Arc::new(AtomicUsize::new(/*v*/ 0)),
        });
        let dispatcher = ProductionFinalUseOutboxDispatcher::attach(final_use, target.clone());
        let payload = r#"{"fact":"same independent fixture"}"#;
        for ordinal in 0_u8..5 {
            let operation_id = format!("operation:batch:{ordinal}");
            let generation = 1;
            let expected_predecessor = None;
            let intent = OperationIntentV1::new(
                StableId::new(&operation_id)?,
                StableId::new(owner.as_str())?,
                StableId::new(target.destination_id())?,
                Digest32::of_bytes(payload.as_bytes()),
                Digest32::of_bytes(b"scope:reconciliation-batch"),
                Generation::new(generation)?,
                expected_predecessor,
            )?;
            let queued = writer
                .prepare_operation(intent, "memory.write", payload)
                .await?;
            let binding = writer
                .final_use_binding(&queued, target.destination_id())
                .await?;
            let signed = signed_grant(&issuer, binding.clone(), &operation_id)?;
            let result = dispatcher
                .dispatch(&writer, &signed, &binding, queued)
                .await?;
            assert_eq!(result.state, LocalOutcomeState::Indeterminate);
        }
        verifier.calls.store(/*val*/ 0, Ordering::SeqCst);
        target.destination_calls.store(/*val*/ 0, Ordering::SeqCst);
        Ok(Self {
            _temp: temp,
            writer,
            target,
            dispatcher,
            verifier,
        })
    }

    async fn original(&self, limit: usize) -> Result<usize, ProductionWriterError> {
        self.writer
            .reconcile_target_batch_with_cursor_original(
                self.target.as_ref(),
                limit,
                &self.dispatcher.reconciliation_cursor,
            )
            .await
    }

    async fn snapshot(&self) -> TestResult<Snapshot> {
        let observed = self
            .target
            .observed
            .lock()
            .map_err(|_| std::io::Error::other("test observer mutex is poisoned"))?
            .clone();
        let destination_calls = self.target.destination_calls.load(Ordering::SeqCst);
        let verifier_calls = self.verifier.calls.load(Ordering::SeqCst);
        let mut states = Vec::new();
        for ordinal in 0..5 {
            states.push(
                self.writer
                    .status(format!("operation:batch:{ordinal}"))
                    .await?,
            );
        }
        let events = sqlx::query_as::<_, (String, String)>(
            "SELECT event_kind, payload_json
             FROM cognitive_local_events
             WHERE event_kind LIKE 'reconcile_%'
             ORDER BY event_sequence",
        )
        .fetch_all(&self.writer.store.pool)
        .await?;
        Ok(Snapshot {
            observed,
            states,
            events,
            destination_calls,
            verifier_calls,
            dispatches: self.target.dispatches.load(Ordering::SeqCst),
            observation_drops: self.target.observation_drops.load(Ordering::SeqCst),
        })
    }
}

fn signed_grant(
    issuer: &SigningKey,
    binding: FinalUseBinding,
    operation_id: &str,
) -> TestResult<SignedFinalUseGrant> {
    let now_ms = u64::try_from(
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)?
            .as_millis(),
    )?;
    let now_nanos = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)?
        .as_nanos();
    let material = format!("{operation_id}:{now_nanos}:{}", std::process::id());
    let nonce: [u8; 32] = <sha2::Sha256 as sha2::Digest>::digest(material.as_bytes()).into();
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "batch-observer-owner".to_string(),
        authority_epoch: 71,
        grant_id: operation_id.to_string(),
        nonce,
        binding,
        not_before_unix_ms: now_ms.saturating_sub(/*rhs*/ 1_000),
        expires_at_unix_ms: now_ms + 30_000,
    };
    let signature = issuer.sign(&grant.signing_bytes()?).to_bytes().to_vec();
    Ok(SignedFinalUseGrant { grant, signature })
}

#[derive(Debug, Eq, PartialEq)]
struct Snapshot {
    observed: Vec<ProductionDispatchRequest>,
    states: Vec<LocalOutcomeState>,
    events: Vec<(String, String)>,
    destination_calls: usize,
    verifier_calls: usize,
    dispatches: usize,
    observation_drops: usize,
}

#[tokio::test]
async fn native_batch_matches_original_full_observations_journal_and_cursor() -> TestResult<()> {
    let deadline = now_unix_seconds()? + 3_600;
    let native = Fixture::new(ObservationPlan::AllKinds, deadline).await?;
    let original = Fixture::new(ObservationPlan::AllKinds, deadline).await?;
    let native_count = native
        .dispatcher
        .reconcile(&native.writer, /*limit*/ 256)
        .await?;
    let original_count = original.original(/*limit*/ 256).await?;
    assert_eq!((native_count, original_count), (4, 4));
    let native_snapshot = native.snapshot().await?;
    let original_snapshot = original.snapshot().await?;
    assert_eq!(native_snapshot, original_snapshot);
    assert_eq!(
        native_snapshot.states,
        [
            LocalOutcomeState::Committed,
            LocalOutcomeState::Rejected,
            LocalOutcomeState::Rejected,
            LocalOutcomeState::Indeterminate,
            LocalOutcomeState::Indeterminate,
        ]
    );
    assert_eq!(
        (
            native_snapshot.observed.len(),
            native_snapshot.destination_calls,
            native_snapshot.dispatches,
            native_snapshot.observation_drops,
        ),
        // One owner selection plus the existing Notes and Calculator
        // retirement filters add three destination identity reads.
        (5, 14, 5, 5)
    );
    Ok(())
}

#[tokio::test]
async fn authority_rejection_precedes_limit_and_observer_in_both_loops() -> TestResult<()> {
    let deadline = now_unix_seconds()? + 3_600;
    let native = Fixture::new(ObservationPlan::Unavailable, deadline).await?;
    let original = Fixture::new(ObservationPlan::Unavailable, deadline).await?;
    native
        .verifier
        .accepted
        .store(/*val*/ false, Ordering::SeqCst);
    original
        .verifier
        .accepted
        .store(/*val*/ false, Ordering::SeqCst);
    let native_error = native
        .dispatcher
        .reconcile(&native.writer, /*limit*/ 0)
        .await;
    let original_error = original.original(/*limit*/ 0).await;
    match (native_error, original_error) {
        (
            Err(ProductionWriterError::AuthorityRejected(native_reason)),
            Err(ProductionWriterError::AuthorityRejected(original_reason)),
        ) => assert_eq!(native_reason, original_reason),
        other => panic!("both original authority errors were required: {other:?}"),
    }
    assert_eq!(
        (
            native.verifier.calls.load(Ordering::SeqCst),
            original.verifier.calls.load(Ordering::SeqCst),
            native.target.destination_calls.load(Ordering::SeqCst),
            original.target.destination_calls.load(Ordering::SeqCst),
        ),
        (1, 1, 0, 0)
    );
    native
        .verifier
        .accepted
        .store(/*val*/ true, Ordering::SeqCst);
    original
        .verifier
        .accepted
        .store(/*val*/ true, Ordering::SeqCst);
    let native_error = native
        .dispatcher
        .reconcile(&native.writer, /*limit*/ 257)
        .await;
    let original_error = original.original(/*limit*/ 257).await;
    match (native_error, original_error) {
        (
            Err(ProductionWriterError::Invalid(native_reason)),
            Err(ProductionWriterError::Invalid(original_reason)),
        ) => assert_eq!(native_reason, original_reason),
        other => panic!("both original invalid-limit errors were required: {other:?}"),
    }
    Ok(())
}

#[tokio::test]
async fn cancellation_keeps_reserved_cursor_and_drops_observer_before_next_iteration()
-> TestResult<()> {
    let deadline = now_unix_seconds()? + 3_600;
    let native = Fixture::new(ObservationPlan::Unavailable, deadline).await?;
    let original = Fixture::new(ObservationPlan::Unavailable, deadline).await?;
    native.target.suspend.store(/*val*/ true, Ordering::SeqCst);
    original
        .target
        .suspend
        .store(/*val*/ true, Ordering::SeqCst);
    let mut native_future = Box::pin(native.dispatcher.reconcile(&native.writer, /*limit*/ 2));
    tokio::select! {
        _ = native.target.entered.notified() => {}
        result = &mut native_future => panic!("observer should be pending: {result:?}"),
    }
    drop(native_future);
    let mut original_future = Box::pin(original.original(/*limit*/ 2));
    tokio::select! {
        _ = original.target.entered.notified() => {}
        result = &mut original_future => panic!("original observer should be pending: {result:?}"),
    }
    drop(original_future);
    assert_eq!(
        (
            native.target.observation_drops.load(Ordering::SeqCst),
            original.target.observation_drops.load(Ordering::SeqCst),
        ),
        (1, 1)
    );
    native.target.suspend.store(/*val*/ false, Ordering::SeqCst);
    original
        .target
        .suspend
        .store(/*val*/ false, Ordering::SeqCst);
    assert_eq!(
        (
            native
                .dispatcher
                .reconcile(&native.writer, /*limit*/ 1)
                .await?,
            original.original(/*limit*/ 1).await?,
        ),
        (0, 0)
    );
    let native_snapshot = native.snapshot().await?;
    assert_eq!(native_snapshot, original.snapshot().await?);
    assert_eq!(
        native_snapshot
            .observed
            .iter()
            .map(|request| request.occurrence_key.as_str())
            .collect::<Vec<_>>(),
        ["operation:batch:0", "operation:batch:1"]
    );
    Ok(())
}

/// Revocation after a successful observer await is a legal live-authority boundary.
struct RevokeAfterObservation<'a> {
    target: &'a Target,
    verifier: &'a Verifier,
}

impl ProductionOutboxTarget for RevokeAfterObservation<'_> {
    fn dispatch<'a>(&'a self, request: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        self.target.dispatch(request)
    }
}

impl FinalUseProductionOutboxTarget for RevokeAfterObservation<'_> {
    fn destination_id(&self) -> &str {
        self.target.destination_id()
    }

    fn observe_terminal<'a>(
        &'a self,
        request: &'a ProductionDispatchRequest,
    ) -> ProductionTerminalObservationFuture<'a> {
        Box::pin(async move {
            let observation = self.target.observe_terminal(request).await;
            self.verifier
                .accepted
                .store(/*val*/ false, Ordering::SeqCst);
            observation
        })
    }
}

#[tokio::test]
async fn observer_revocation_keeps_original_error_journal_and_reserved_cursor() -> TestResult<()> {
    let deadline = now_unix_seconds()? + 3_600;
    let native = Fixture::new(ObservationPlan::AllKinds, deadline).await?;
    let original = Fixture::new(ObservationPlan::AllKinds, deadline).await?;
    let native_target = RevokeAfterObservation {
        target: native.target.as_ref(),
        verifier: native.verifier.as_ref(),
    };
    let original_target = RevokeAfterObservation {
        target: original.target.as_ref(),
        verifier: original.verifier.as_ref(),
    };
    let native_error = native
        .writer
        .reconcile_target_batch_with_cursor(
            &native_target,
            /*limit*/ 2,
            &native.dispatcher.reconciliation_cursor,
        )
        .await;
    let original_error = original
        .writer
        .reconcile_target_batch_with_cursor_original(
            &original_target,
            /*limit*/ 2,
            &original.dispatcher.reconciliation_cursor,
        )
        .await;
    match (native_error, original_error) {
        (
            Err(ProductionWriterError::AuthorityRejected(native_reason)),
            Err(ProductionWriterError::AuthorityRejected(original_reason)),
        ) => {
            assert_eq!(native_reason, original_reason);
            assert_eq!(native_reason, "original live verifier rejection");
        }
        other => panic!("both post-observer authority errors were required: {other:?}"),
    }
    assert_eq!(
        (
            native.target.observation_drops.load(Ordering::SeqCst),
            original.target.observation_drops.load(Ordering::SeqCst),
        ),
        (1, 1)
    );
    native
        .verifier
        .accepted
        .store(/*val*/ true, Ordering::SeqCst);
    original
        .verifier
        .accepted
        .store(/*val*/ true, Ordering::SeqCst);
    let rejected = native.snapshot().await?;
    assert_eq!(rejected, original.snapshot().await?);
    assert!(rejected.events.is_empty());
    assert!(
        rejected
            .states
            .iter()
            .all(|state| *state == LocalOutcomeState::Indeterminate)
    );
    assert_eq!(
        rejected
            .observed
            .iter()
            .map(|request| request.occurrence_key.as_str())
            .collect::<Vec<_>>(),
        ["operation:batch:0"]
    );
    assert_eq!(
        (
            native
                .dispatcher
                .reconcile(&native.writer, /*limit*/ 1)
                .await?,
            original.original(/*limit*/ 1).await?,
        ),
        (1, 1)
    );
    let resumed = native.snapshot().await?;
    assert_eq!(resumed, original.snapshot().await?);
    assert_eq!(
        resumed
            .observed
            .iter()
            .map(|request| request.occurrence_key.as_str())
            .collect::<Vec<_>>(),
        ["operation:batch:0", "operation:batch:1"]
    );
    assert_eq!(resumed.states[0], LocalOutcomeState::Indeterminate);
    assert_eq!(resumed.states[1], LocalOutcomeState::Rejected);
    Ok(())
}
