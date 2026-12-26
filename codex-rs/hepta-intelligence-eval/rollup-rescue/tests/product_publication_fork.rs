//! The library forbids unsafe code. This separate integration-test crate uses
//! only public storage APIs and contains the narrowly scoped process FFI.
//! Synthetic decisions below test storage ownership, not evaluator authentication.

#![cfg(any(target_os = "linux", target_os = "macos"))]

use std::error::Error as StdError;
use std::ffi::c_int;
use std::fs::OpenOptions;
use std::io;

use codex_hepta_intelligence_eval::IndependentEvaluationDecisionV1;
use codex_hepta_intelligence_eval::IndependentEvaluationDispositionV1;
use codex_hepta_intelligence_eval::LockedFileProductEvidenceSinkV1;
use codex_hepta_intelligence_eval::ProductEvidenceSinkErrorV1;
use codex_hepta_intelligence_eval::ProductPublicationStoreErrorV1;
use codex_hepta_intelligence_eval::ProductQualificationEvidenceSinkV1;
use codex_hepta_intelligence_eval::SignedEvaluationDecisionV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[test]
fn inherited_product_publication_owner_is_rejected_before_io() -> Result<(), Box<dyn StdError>> {
    unsafe extern "C" {
        fn fork() -> c_int;
        fn waitpid(pid: c_int, status: *mut c_int, options: c_int) -> c_int;
        fn _exit(status: c_int) -> !;
    }

    let directory = tempfile::tempdir()?;
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(directory.path().join("publication.bin"))?;
    let binding = Digest32::of_bytes(b"forked-publication-owner");
    let execution = Digest32::of_bytes(b"forked-publication-execution");
    let decision = SignedEvaluationDecisionV1 {
        decision: IndependentEvaluationDecisionV1 {
            evaluation_id: StableId::new("evaluation")?,
            candidate_id: StableId::new("candidate")?,
            baseline_id: StableId::new("baseline")?,
            disposition: IndependentEvaluationDispositionV1::Ineligible,
            failed_metrics: vec![StableId::new("utility")?, StableId::new("cost")?],
            evidence_digest: Digest32::of_bytes(b"evidence"),
            authority: AuthorityPosture::DENY_ALL,
        },
        trust_digest: Digest32::of_bytes(b"trust"),
        authentication_digest: Digest32::of_bytes(b"authentication"),
    };
    let mut sink = LockedFileProductEvidenceSinkV1::create(file, binding)?;
    let published = sink.persist(execution, &decision)?;
    let checkpoint = sink.checkpoint()?;
    let observed = sink.lookup(execution, &decision)?;

    // All fixture allocation and publication happen before fork. The child only
    // takes the allocation-free PID rejection path and exits without destructors.
    // SAFETY: no child path takes a Rust mutex, encodes data, formats an error,
    // allocates, or runs Drop. Unexpected acceptance exits immediately.
    let child = unsafe { fork() };
    if child == 0 {
        if !matches!(
            sink.checkpoint(),
            Err(ProductPublicationStoreErrorV1::Indeterminate)
        ) {
            // SAFETY: terminate without running inherited destructors.
            unsafe {
                _exit(/*status*/ 10)
            };
        }
        if !matches!(
            sink.lookup(execution, &decision),
            Err(ProductPublicationStoreErrorV1::Indeterminate)
        ) {
            // SAFETY: terminate without running inherited destructors.
            unsafe {
                _exit(/*status*/ 11)
            };
        }
        if !matches!(
            sink.persist(execution, &decision),
            Err(ProductEvidenceSinkErrorV1::Indeterminate)
        ) {
            // SAFETY: terminate without running inherited destructors.
            unsafe {
                _exit(/*status*/ 12)
            };
        }
        // SAFETY: successful rejection also skips all inherited destructors.
        unsafe {
            _exit(/*status*/ 0)
        };
    }
    if child < 0 {
        return Err(io::Error::last_os_error().into());
    }

    let mut status = 0;
    loop {
        // SAFETY: child is the exact fork result; status is writable for c_int.
        let waited = unsafe {
            waitpid(child, &raw mut status, /*options*/ 0)
        };
        if waited < 0 {
            let error = io::Error::last_os_error();
            if error.kind() == io::ErrorKind::Interrupted {
                continue;
            }
            return Err(error.into());
        }
        assert_eq!(waited, child);
        break;
    }
    assert_eq!(status, 0);
    assert_eq!(sink.checkpoint()?, checkpoint);
    assert_eq!(sink.lookup(execution, &decision)?, observed);
    assert_eq!(sink.persist(execution, &decision)?, published);
    assert_eq!(sink.checkpoint()?, checkpoint);
    Ok(())
}
