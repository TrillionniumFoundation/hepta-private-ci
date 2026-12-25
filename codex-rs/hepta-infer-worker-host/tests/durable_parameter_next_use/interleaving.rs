//! Deterministic real Artifact CURRENT publication at the durable post-check.
//! The hook reports the original file witness; it never fabricates an anchor.
use super::*;
use std::sync::TryLockError;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum ReadPath {
    Load,
    Reader,
    NextUse,
}

enum Consumer {
    Reader(Box<AgentdCellParameterReaderV1>),
    NextUse(Box<AgentdCellParameterNextUseV1>),
}
impl Consumer {
    fn require_current(&mut self) -> std::result::Result<(), AgentdCellParameterErrorV1> {
        match self {
            Self::Reader(reader) => reader.require_current(),
            Self::NextUse(next) => next.require_current(),
        }
    }
}

#[derive(Debug, Eq, PartialEq)]
enum Attempt {
    WouldBlock,
    Published,
    Rejected,
    Poisoned,
}
struct PendingPublication {
    request: Option<LearningArtifactPublishRequestV1>,
    attempts: Vec<Attempt>,
}

#[test]
fn artifact_current_cannot_advance_during_the_durable_post_check() -> Result<()> {
    for path in [ReadPath::Load, ReadPath::Reader, ReadPath::NextUse] {
        let mut f = Fixture::new()?;
        f.publish(/*n*/ 1, Q / 2)?;
        let owner = f.artifact_owner();
        let prepared = prepare_publication(&f)?;
        let old_current = owner
            .lock()
            .map_err(|_| "artifact mutex")?
            .registry()
            .snapshot()
            .head_digest;
        let parameter_bytes = f.parameter_bytes()?;
        let pending = Arc::new(Mutex::new(PendingPublication {
            request: Some(prepared),
            attempts: Vec::new(),
        }));
        let active = Arc::new(AtomicBool::new(path == ReadPath::Load));
        let armed = Arc::new(AtomicBool::new(/*v*/ false));
        let clock_active = Arc::clone(&active);
        let clock_armed = Arc::clone(&armed);
        let hook_pending = Arc::clone(&pending);
        let hook_owner = Arc::clone(&owner);
        *f.current_hook.lock().map_err(|_| "current hook mutex")? = Some(Box::new(move || {
            // The pre-check happens before this Reader's original clock. The
            // clock arms only the post-check, for one nonblocking lock attempt.
            if !armed.swap(/*val*/ false, Ordering::SeqCst) {
                return;
            }
            let mut pending = hook_pending.lock().expect("pending publication");
            let attempt = match hook_owner.try_lock() {
                Err(TryLockError::WouldBlock) => Attempt::WouldBlock,
                Err(TryLockError::Poisoned(_)) => Attempt::Poisoned,
                Ok(mut actual) => {
                    match actual.publish(pending.request.take().expect("original request")) {
                        Ok(_) => Attempt::Published,
                        Err(_) => Attempt::Rejected,
                    }
                }
            };
            pending.attempts.push(attempt);
        }));
        let origin = checked(f.reader_with_clock(Box::new(move || {
            if clock_active.load(Ordering::SeqCst) {
                clock_armed.store(/*val*/ true, Ordering::SeqCst);
            }
            20
        })))?;
        let mut consumer = match path {
            ReadPath::Load | ReadPath::Reader => Consumer::Reader(Box::new(origin)),
            ReadPath::NextUse => Consumer::NextUse(Box::new(f.next(origin)?)),
        };
        if path != ReadPath::Load {
            active.store(/*val*/ true, Ordering::SeqCst);
            checked(consumer.require_current())?;
        }
        active.store(/*val*/ false, Ordering::SeqCst);
        *f.current_hook.lock().map_err(|_| "current hook mutex")? = None;
        let request = {
            let mut pending = pending.lock().map_err(|_| "pending publication")?;
            assert_eq!(pending.attempts, vec![Attempt::WouldBlock], "{path:?}");
            pending
                .request
                .take()
                .ok_or("no publication before the read returns")?
        };
        let mut actual = owner.lock().map_err(|_| "same artifact owner")?;
        assert_eq!(actual.registry().snapshot().head_digest, old_current);
        // This is the same prepared request. Only after the read releases the
        // guard can the original Artifact Owner commit its real next CURRENT.
        checked(actual.publish(request))?;
        assert_ne!(actual.registry().snapshot().head_digest, old_current);
        drop(actual);
        assert_eq!(f.parameter_bytes()?, parameter_bytes);
        assert!(matches!(
            consumer.require_current(),
            Err(AgentdCellParameterErrorV1::Closure(_))
        ));
        assert!(matches!(
            consumer.require_current(),
            Err(AgentdCellParameterErrorV1::Invalidated)
        ));
    }
    Ok(())
}

fn prepare_publication(f: &Fixture) -> Result<LearningArtifactPublishRequestV1> {
    let (mut manifest, payload) = f.head_material()?;
    manifest.artifact_id = id("durable-post-check-artifact");
    let owner_arc = f.artifact_owner();
    let owner = owner_arc.lock().map_err(|_| "original artifact owner")?;
    let predecessor = owner.registry().snapshot().head_digest;
    let admission = checked(admit_manifest_at_withdrawal_head_v3(
        owner.withdrawal_registry(),
        owner.withdrawal_registry().head_digest(),
        manifest,
        /*now*/ 20,
    ))?;
    let operation = id("durable-post-check-publication");
    let preview = checked(ArtifactPublicationTransactionV1::begin(
        operation.clone(),
        admission.clone(),
        owner.withdrawal_registry(),
        owner.registry(),
        predecessor,
        /*now*/ 20,
    ))?;
    let mut registry = owner.registry().clone();
    let manifest = &admission.validated_manifest.manifest;
    checked(registry.append(ArtifactEvent::Register {
        event_id: id(&format!(
            "artifact-publication:{}",
            preview.intent().intent_digest
        )),
        manifest: ArtifactManifest {
            artifact_id: manifest.artifact_id.clone(),
            kind: manifest.kind,
            generation: manifest.generation,
            predecessor_id: manifest.predecessor_ids.first().cloned(),
            content_digest: manifest.bytes_digest,
            objective_digest: manifest.objective_class_digest,
            support_digest: admission.validated_manifest.manifest_digest,
            producer_id: manifest.producer_id.clone(),
            compatibility_digest: manifest.compatibility_digest,
            encoded_size_bytes: manifest.encoded_size_bytes,
        },
    }))?;
    let key = SigningKey::from_bytes(&[29; 32]);
    let mut current = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: owner
            .withdrawal_registry()
            .scope_digest()
            .ok_or("missing original withdrawal scope")?,
        binding: digest("fixture-storage-binding"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("fixture-artifacts"),
            generation: generation(/*value*/ 4),
            head_digest: registry.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("fixture-artifact-authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: 20,
            expires_at: 1_000,
        },
        signature: [0; 64],
    };
    current.signature = key.sign(&current.signing_bytes()).to_bytes();
    Ok(LearningArtifactPublishRequestV1 {
        operation_id: operation,
        admission,
        payload,
        signed_current_head: current,
        expected_registry_predecessor_head: predecessor,
        now: 20,
    })
}
