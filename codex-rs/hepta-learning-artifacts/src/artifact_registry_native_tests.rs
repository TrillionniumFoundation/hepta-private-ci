use super::*;
use crate::ArtifactEvent;
use crate::RegistryAppendDisposition;
use codex_hepta_types::Generation;
use std::cell::Cell;

#[derive(Clone, Copy, Eq, PartialEq)]
enum Fault {
    None,
    Abi,
    Short,
    Echo,
    Status,
    StatusCode(u64),
    Value,
    Length,
    Order,
    Duplicate,
    Index,
    Tail,
    UnexpectedCall,
}
thread_local! {
    static FAULT: Cell<Fault> = const { Cell::new(Fault::None) };
}
pub(super) fn invoker() -> Option<NativeInvoker> {
    FAULT.with(|fault| (fault.get() != Fault::None).then_some(inject as NativeInvoker))
}
fn with_fault<T>(fault: Fault, operation: impl FnOnce() -> T) -> T {
    struct Restore(Fault);
    impl Drop for Restore {
        fn drop(&mut self) {
            FAULT.with(|fault| fault.set(self.0));
        }
    }
    let _restore = Restore(FAULT.with(|slot| slot.replace(fault)));
    operation()
}
fn inject(source: &[u8], output: &mut [u8], workspace: &mut [u8]) -> Result<u32, NativeAbiError> {
    let fault = FAULT.with(Cell::get);
    assert!(workspace.is_empty());
    match fault {
        Fault::Abi => return Err(NativeAbiError::InvalidRequest),
        Fault::Short => return Err(NativeAbiError::InsufficientBuffer),
        Fault::UnexpectedCall => panic!("decision invoked before owner preflight completed"),
        _ => {}
    }
    let written = codex_utils_hia_native::artifact_registry_decision(source, output, workspace)?;
    let prefix = REPLY_BYTES + source.len();
    match fault {
        Fault::Echo => output[REPLY_BYTES] ^= 1,
        Fault::Status => put_word(output, /*offset*/ 0, /*value*/ 99),
        Fault::StatusCode(value) => put_word(output, /*offset*/ 0, value),
        Fault::Value => put_word(output, /*offset*/ 8, u64::MAX),
        Fault::Length => return Ok(u32::try_from(output.len() + 1).expect("bounded")),
        Fault::Order => {
            put_word(output, prefix, /*value*/ 2);
            put_word(output, prefix + 8, /*value*/ 1);
        }
        Fault::Duplicate => {
            put_word(output, prefix, /*value*/ 1);
            put_word(output, prefix + 8, /*value*/ 1);
        }
        Fault::Index => put_word(output, prefix, MISSING),
        Fault::Tail => output[usize::try_from(written).expect("bounded")] = 1,
        Fault::None | Fault::Abi | Fault::Short | Fault::UnexpectedCall => {}
    }
    Ok(written)
}
fn id(value: &str) -> StableId {
    StableId::new(value).expect("test identity")
}
fn manifest(name: &str) -> ArtifactManifest {
    ArtifactManifest {
        artifact_id: id(name),
        kind: ArtifactKind::Policy,
        generation: Generation::new(1).expect("nonzero"),
        predecessor_id: None,
        content_digest: Digest32::from_array([1; 32]),
        objective_digest: Digest32::from_array([2; 32]),
        support_digest: Digest32::from_array([3; 32]),
        producer_id: id("producer"),
        compatibility_digest: Digest32::from_array([4; 32]),
        encoded_size_bytes: 1,
    }
}
fn event(name: &str) -> ArtifactEvent {
    ArtifactEvent::Register {
        event_id: id(&format!("event-{name}")),
        manifest: manifest(name),
    }
}
fn assert_unchanged(registry: &mut ArtifactRegistry, event: ArtifactEvent) {
    let records = registry.records.clone();
    let digests = registry.event_digests.clone();
    let entries: Vec<_> = registry
        .artifacts
        .iter()
        .map(|(id, entry)| (id.clone(), entry.manifest.clone(), entry.state))
        .collect();
    assert_eq!(
        registry.append(event),
        Err(ArtifactRegistryError::InternalInvariant)
    );
    assert_eq!(registry.records, records);
    assert_eq!(registry.event_digests, digests);
    let after: Vec<_> = registry
        .artifacts
        .iter()
        .map(|(id, entry)| (id.clone(), entry.manifest.clone(), entry.state))
        .collect();
    assert_eq!(after, entries);
}
#[test]
fn native_abi_and_malformed_scalar_replies_refuse_before_all_registry_writes() {
    let mut registry = ArtifactRegistry::new();
    registry
        .append(event("existing"))
        .expect("actual native register");
    for fault in [
        Fault::Abi,
        Fault::Short,
        Fault::Echo,
        Fault::Status,
        Fault::Value,
        Fault::Length,
    ] {
        with_fault(fault, || {
            assert_unchanged(&mut registry, event("new"));
            assert_unchanged(
                &mut registry,
                ArtifactEvent::Revoke(StateChange {
                    event_id: id("revoke"),
                    artifact_id: id("existing"),
                    evaluator_id: id("reviewer"),
                    reason_digest: Digest32::from_array([8; 32]),
                }),
            );
        });
    }
    assert!(registry.is_eligible(&id("existing")));
    assert_eq!(
        registry
            .append(event("new"))
            .expect("retry same event remains new")
            .disposition,
        RegistryAppendDisposition::Appended
    );
}
#[test]
fn native_read_refusal_unknown_status_invalid_count_order_and_tail_fail_closed() {
    let mut registry = ArtifactRegistry::new();
    registry.append(event("a")).expect("a");
    registry.append(event("b")).expect("b");
    let mut other = manifest("c");
    other.kind = ArtifactKind::Model;
    registry
        .append(ArtifactEvent::Register {
            event_id: id("event-c"),
            manifest: other,
        })
        .expect("c");
    let objective = Digest32::from_array([2; 32]);
    assert_eq!(
        registry
            .eligible_candidates(ArtifactKind::Policy, objective)
            .len(),
        2
    );
    for fault in [
        Fault::Abi,
        Fault::Short,
        Fault::Echo,
        Fault::Status,
        Fault::Value,
        Fault::Length,
    ] {
        with_fault(fault, || {
            assert!(!registry.is_eligible(&id("a")));
            assert!(
                registry
                    .eligible_candidates(ArtifactKind::Policy, objective)
                    .is_empty()
            );
        });
    }
    for fault in [Fault::Order, Fault::Duplicate, Fault::Index, Fault::Tail] {
        with_fault(fault, || {
            assert!(
                registry
                    .eligible_candidates(ArtifactKind::Policy, objective)
                    .is_empty()
            );
        });
    }
    assert!(registry.is_eligible(&id("a")));
    assert_eq!(
        registry
            .eligible_candidates(ArtifactKind::Policy, objective)
            .len(),
        2
    );
}
#[test]
fn append_idempotency_identity_drift_and_existing_record_limit_precede_native_call() {
    let mut registry = ArtifactRegistry::new();
    let original = event("a");
    let receipt = registry.append(original.clone()).expect("first append");
    with_fault(Fault::UnexpectedCall, || {
        let replay = registry
            .append(original.clone())
            .expect("idempotent without native call");
        assert_eq!(
            replay.disposition,
            RegistryAppendDisposition::IdempotentReplay
        );
        assert_eq!(replay.chain_digest, receipt.chain_digest);
        let mut drift = manifest("different");
        drift.content_digest = Digest32::ZERO;
        assert_eq!(
            registry.append(ArtifactEvent::Register {
                event_id: id("event-a"),
                manifest: drift,
            }),
            Err(ArtifactRegistryError::IdentityConflict(
                "event-a".to_owned()
            ))
        );
        // This private length-only fixture verifies preflight order; it does
        // not claim that repeated records form a valid durable log.
        registry
            .records
            .resize(MAX_DURABLE_ARTIFACT_RECORDS, registry.records[0].clone());
        assert_eq!(
            registry.append(event("new")),
            Err(ArtifactRegistryError::RecordLimitExceeded)
        );
        assert_eq!(
            registry
                .append(original)
                .expect("replay before limit")
                .disposition,
            RegistryAppendDisposition::IdempotentReplay
        );
    });
    assert_eq!(registry.event_digests.len(), 1);
    assert_eq!(registry.artifacts.len(), 1);
}

#[test]
fn native_foreign_domain_statuses_refuse_before_all_registry_writes() {
    let mut registry = ArtifactRegistry::new();
    registry
        .append(event("existing"))
        .expect("actual native register");

    // State-change error codes cannot be interpreted as registration outcomes.
    for status in (13_u64..=17).chain(std::iter::once(u64::MAX)) {
        with_fault(Fault::StatusCode(status), || {
            assert_unchanged(&mut registry, event("new"));
        });
    }
    // Registration error codes cannot be interpreted as state-change outcomes.
    for status in (1_u64..=12).chain(std::iter::once(u64::MAX)) {
        with_fault(Fault::StatusCode(status), || {
            assert_unchanged(
                &mut registry,
                ArtifactEvent::Revoke(StateChange {
                    event_id: id("revoke"),
                    artifact_id: id("existing"),
                    evaluator_id: id("reviewer"),
                    reason_digest: Digest32::from_array([8; 32]),
                }),
            );
        });
    }

    assert!(registry.is_eligible(&id("existing")));
    assert_eq!(
        registry
            .append(event("new"))
            .expect("rejected replies leave the event available")
            .disposition,
        RegistryAppendDisposition::Appended
    );
}

pub(crate) fn with_native_refusal<T>(operation: impl FnOnce() -> T) -> T {
    with_fault(Fault::Abi, operation)
}
