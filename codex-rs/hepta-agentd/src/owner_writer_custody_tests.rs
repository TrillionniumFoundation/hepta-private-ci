//! Actual original File retention and the unchanged legacy verifier boundary.

use super::*;
use pretty_assertions::assert_eq;
use std::fs::OpenOptions;
use std::os::unix::fs::MetadataExt;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

#[test]
fn legacy_verifier_retains_original_file_and_default_generation_binding()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let (trust, proof) = crate::root_writer_proof::tests::fixture();
    let authority = crate::root_writer_proof::VerifiedRootWriterProof::verify(proof, &trust)?
        .authority()
        .clone();
    let config = crate::root_authority_session::tests::original_config(
        &directory.path().canonicalize()?,
        &trust,
    )?;
    let path = config.identity().layout.writer_lock().to_path_buf();
    let contender = OpenOptions::new().read(true).write(true).open(&path)?;
    let original_identity = contender.metadata()?;
    let denied = Arc::new(AtomicBool::new(/*v*/ false));
    let original_denied = Arc::clone(&denied);
    let expected = authority.clone();
    let verifier = config.retain_production_verifier(Arc::new(
        move |observed: &ProductionAuthorityLease, owner: &AgentId| {
            if original_denied.load(Ordering::Acquire)
                || observed != &expected
                || owner != &expected.agent_id
            {
                Err("controlled-original-verifier-refusal".to_string())
            } else {
                Ok(())
            }
        },
    ));
    drop(config);
    assert!(matches!(
        contender.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    verifier.verify_sender_process_binding(
        &authority,
        &trust.agent_id,
        &trust.local_lease_id,
        trust.spawn_generation,
        trust.spawn_generation,
    )?;
    for (local_generation, spawn_generation) in [
        (trust.spawn_generation, /*spawn_generation*/ 0),
        (trust.spawn_generation, trust.spawn_generation + 1),
    ] {
        assert!(
            verifier
                .verify_sender_process_binding(
                    &authority,
                    &trust.agent_id,
                    &trust.local_lease_id,
                    local_generation,
                    spawn_generation,
                )
                .is_err()
        );
    }
    denied.store(/*val*/ true, Ordering::Release);
    assert_eq!(
        verifier
            .verify_sender_process_binding(
                &authority,
                &trust.agent_id,
                &trust.local_lease_id,
                trust.spawn_generation,
                trust.spawn_generation,
            )
            .unwrap_err(),
        "controlled-original-verifier-refusal"
    );
    assert!(matches!(
        contender.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    drop(verifier);
    contender.try_lock()?;
    let retired_identity = contender.metadata()?;
    assert_eq!(
        (retired_identity.dev(), retired_identity.ino()),
        (original_identity.dev(), original_identity.ino())
    );
    contender.unlock()?;
    Ok(())
}
