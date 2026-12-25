use super::*;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

type TestResult = Result<(), Box<dyn std::error::Error>>;

struct AmbiguousDevice {
    applies: AtomicUsize,
    reads: AtomicUsize,
    invalidations: AtomicUsize,
}

impl crate::OriginalAndroidTextDevice for AmbiguousDevice {
    fn apply(&self, _request: &[u8]) -> Result<Vec<u8>, String> {
        self.applies.fetch_add(1, Ordering::SeqCst);
        Err("original receiver response was lost".to_string())
    }

    fn readback(&self, _request: &[u8]) -> Result<Vec<u8>, String> {
        self.reads.fetch_add(1, Ordering::SeqCst);
        Err("no synthetic causal evidence".to_string())
    }

    fn invalidate(&self) {
        self.invalidations.fetch_add(1, Ordering::SeqCst);
    }
}

struct Wrapper<'a> {
    target: &'a ProductionAndroidTextTarget,
    unconstrained_dispatches: AtomicUsize,
}

impl ProductionOutboxTarget for Wrapper<'_> {
    fn dispatch<'a>(&'a self, _request: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        self.unconstrained_dispatches.fetch_add(1, Ordering::SeqCst);
        Box::pin(async {
            ProductionTargetOutcome::Rejected {
                reason: "wrapper dispatch must never be selected".to_string(),
            }
        })
    }
}

impl FinalUseProductionOutboxTarget for Wrapper<'_> {
    fn destination_id(&self) -> &str {
        self.target.destination_id()
    }

    fn protected_entry(&self) -> ProductionTargetEntry<'_> {
        self.target.protected_entry()
    }
}

#[tokio::test]
async fn android_protected_entry_binds_destination_and_uses_concrete_synchronous_effect()
-> TestResult {
    let temp = tempfile::tempdir()?;
    let fleet_path = temp.path().join("fleet");
    crate::cognitive_test_support::create_private_fleet_root(&fleet_path)?;
    let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d38")?;
    let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
    let golden: serde_json::Value =
        serde_json::from_str(include_str!("../tests/fixtures/android-bound-text-v1.json"))?;
    let raw = golden["request_utf8"].as_str().ok_or("fixture payload")?;
    let parsed = crate::AndroidSetTextV1::from_json(raw)?;
    let intent = crate::android_text_operation_intent(
        raw,
        StableId::new(owner.as_str())?,
        Generation::new(/*value*/ 1)?,
    )?;
    let request = ProductionDispatchRequest {
        schema_version: crate::PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION,
        namespace: crate::PRODUCTION_DURABLE_WRITER_NAMESPACE.to_string(),
        lease_id: "original-android-entry-fixture".to_string(),
        occurrence_key: intent.operation_id().to_string(),
        topic: crate::ANDROID_SET_TEXT_TOPIC_V1.to_string(),
        payload_json: raw.to_string(),
        payload_sha256: Sha256Digest::for_bytes(raw.as_bytes()),
        idempotency_key: intent.operation_id().to_string(),
        operation_scope_sha256: Sha256Digest::parse(intent.scope_digest().to_string())?,
        operation_subject_id: owner.to_string(),
        operation_destination_id: intent.destination_id().to_string(),
        operation_semantic_sha256: Sha256Digest::parse(intent.semantic_digest().to_string())?,
        operation_policy_generation: 1,
        expected_predecessor_sha256: None,
        operation_digest: Sha256Digest::for_bytes(b"fixture-only-final-use"),
    };
    let device = Arc::new(AmbiguousDevice {
        applies: AtomicUsize::new(0),
        reads: AtomicUsize::new(0),
        invalidations: AtomicUsize::new(0),
    });
    let target = ProductionAndroidTextTarget::new(&parsed.observation, device.clone())?;
    let wrapper = Wrapper {
        target: &target,
        unconstrained_dispatches: AtomicUsize::new(0),
    };
    let entry = wrapper.protected_entry();
    entry.require_compatible(&store, wrapper.destination_id(), &request.topic)?;
    assert!(
        entry
            .require_compatible(&store, "changed-destination", &request.topic)
            .is_err()
    );
    assert!(
        entry
            .require_compatible(
                &store,
                wrapper.destination_id(),
                crate::NOTES_REPLACE_TOPIC_V1
            )
            .is_err()
    );
    assert!(
        ProductionTargetEntry::unsupported()
            .require_compatible(&store, wrapper.destination_id(), &request.topic)
            .is_err()
    );
    assert_eq!(device.applies.load(Ordering::SeqCst), 0);

    let mut invalid = request.clone();
    invalid.operation_semantic_sha256 = Sha256Digest::for_bytes(b"changed-operation");
    assert!(matches!(
        entry.dispatch_sync(invalid)?.await,
        ProductionTargetOutcome::Rejected { .. }
    ));
    assert_eq!(device.applies.load(Ordering::SeqCst), 0);

    let future = entry.dispatch_sync(request.clone())?;
    assert_eq!(
        (
            device.applies.load(Ordering::SeqCst),
            device.reads.load(Ordering::SeqCst),
            device.invalidations.load(Ordering::SeqCst)
        ),
        (1, 0, 1)
    );
    assert_eq!(wrapper.unconstrained_dispatches.load(Ordering::SeqCst), 0);
    drop(future);
    assert_eq!(
        (
            device.applies.load(Ordering::SeqCst),
            device.reads.load(Ordering::SeqCst),
            device.invalidations.load(Ordering::SeqCst)
        ),
        (1, 0, 1)
    );
    assert!(matches!(
        target.observe_terminal(&request).await,
        ProductionTerminalObservation::Unavailable { .. }
    ));
    assert_eq!(
        (
            device.applies.load(Ordering::SeqCst),
            device.reads.load(Ordering::SeqCst),
            device.invalidations.load(Ordering::SeqCst)
        ),
        (1, 1, 1)
    );
    assert_eq!(wrapper.unconstrained_dispatches.load(Ordering::SeqCst), 0);
    Ok(())
}
