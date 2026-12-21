use super::*;
use crate::IndependentEvaluationDecisionV1;
use crate::IndependentEvaluationDispositionV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

static NEXT: AtomicU64 = AtomicU64::new(/*v*/ 0);
struct TestDir(PathBuf);
impl TestDir {
    fn new() -> Self {
        let path = std::env::temp_dir().join(format!(
            "hepta-product-evidence-{}-{}",
            std::process::id(),
            NEXT.fetch_add(/*val*/ 1, Ordering::Relaxed)
        ));
        if let Err(error) = fs::create_dir(&path) {
            panic!("create fixture directory: {error}");
        }
        match path.canonicalize() {
            Ok(path) => Self(path),
            Err(error) => panic!("canonical fixture directory: {error}"),
        }
    }
    fn path(&self) -> PathBuf {
        self.0.join("qualification.evidence")
    }
}
impl Drop for TestDir {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn id(value: &str) -> StableId {
    match StableId::new(value) {
        Ok(value) => value,
        Err(error) => panic!("invalid fixture id {value}: {error}"),
    }
}
fn decision() -> SignedEvaluationDecisionV1 {
    SignedEvaluationDecisionV1 {
        decision: IndependentEvaluationDecisionV1 {
            evaluation_id: id("evaluation"),
            candidate_id: id("candidate"),
            baseline_id: id("baseline"),
            disposition: IndependentEvaluationDispositionV1::Ineligible,
            failed_metrics: vec![id("quality"), id("retention")],
            evidence_digest: digest("full evidence"),
            authority: AuthorityPosture::DENY_ALL,
        },
        trust_digest: digest("independent trust"),
        authentication_digest: digest("verified signatures"),
    }
}
fn with_sync_fault<T>(path: &Path, action: impl FnOnce() -> T) -> T {
    struct Reset;
    impl Drop for Reset {
        fn drop(&mut self) {
            SYNC_FAULT.with(|fault| *fault.borrow_mut() = None);
        }
    }
    SYNC_FAULT.with(|fault| *fault.borrow_mut() = Some(path.to_owned()));
    let _reset = Reset;
    action()
}

#[test]
fn full_decision_roundtrip_exact_retry_and_pinned_bootstrap_read() {
    let dir = TestDir::new();
    let path = dir.path();
    let expected = decision();
    let execution = digest("execution");
    let mut sink = FileProductQualificationEvidenceSinkV1::new(&path).unwrap();
    let receipt = sink.persist(execution, &expected).unwrap();
    assert_eq!(receipt, Digest32::of_bytes(&fs::read(&path).unwrap()));
    assert_eq!(sink.persist(execution, &expected).unwrap(), receipt);
    drop(sink);
    let record = read_product_qualification_evidence_v1(&path, receipt).unwrap();
    assert_eq!(
        record,
        ProductQualificationEvidenceRecordV1 {
            execution_digest: execution,
            decision: expected.clone(),
            publication_digest: receipt,
        }
    );
    assert_eq!(
        FileProductQualificationEvidenceSinkV1::new(&path)
            .unwrap()
            .persist(execution, &expected)
            .unwrap(),
        receipt
    );
}

#[test]
fn complete_readable_bytes_after_failed_sync_are_not_success_until_real_retry() {
    let dir = TestDir::new();
    let path = dir.path();
    let mut sink = FileProductQualificationEvidenceSinkV1::new(&path).unwrap();
    let expected = decision();
    let execution = digest("execution");
    assert_eq!(
        with_sync_fault(&path, || sink.persist(execution, &expected)),
        Err(ProductEvidenceSinkErrorV1::Indeterminate)
    );
    let bytes = fs::read(&path).unwrap();
    let checksum = Digest32::of_bytes(&bytes);
    assert_eq!(
        with_sync_fault(&path, || sink.persist(execution, &expected)),
        Err(ProductEvidenceSinkErrorV1::Indeterminate)
    );
    assert_eq!(
        with_sync_fault(&path, || read_product_qualification_evidence_v1(
            &path, checksum
        )),
        Err(ProductEvidenceSinkErrorV1::Indeterminate)
    );
    assert_eq!(fs::read(&path).unwrap(), bytes);
    assert_eq!(sink.persist(execution, &expected).unwrap(), checksum);
    assert_eq!(
        read_product_qualification_evidence_v1(&path, checksum)
            .unwrap()
            .decision(),
        &expected
    );
}

#[test]
fn changed_full_decision_or_execution_never_overwrites_existing_record() {
    for mode in [
        "execution",
        "trust",
        "authentication",
        "disposition",
        "metric",
        "candidate",
        "evidence",
    ] {
        let dir = TestDir::new();
        let path = dir.path();
        let mut sink = FileProductQualificationEvidenceSinkV1::new(&path).unwrap();
        let mut expected = decision();
        let mut execution = digest("execution");
        let receipt = sink.persist(execution, &expected).unwrap();
        let original = fs::read(&path).unwrap();
        match mode {
            "execution" => execution = digest("changed"),
            "trust" => expected.trust_digest = digest("changed"),
            "authentication" => expected.authentication_digest = digest("changed"),
            "disposition" => {
                expected.decision.disposition =
                    IndependentEvaluationDispositionV1::InsufficientEvidence
            }
            "metric" => expected.decision.failed_metrics.pop().map(|_| ()).unwrap(),
            "candidate" => expected.decision.candidate_id = StableId::new("other").unwrap(),
            "evidence" => expected.decision.evidence_digest = digest("changed"),
            _ => unreachable!(),
        }
        assert_eq!(
            sink.persist(execution, &expected),
            Err(ProductEvidenceSinkErrorV1::Rejected)
        );
        assert_eq!(fs::read(&path).unwrap(), original);
        assert!(read_product_qualification_evidence_v1(&path, receipt).is_ok());
    }
}

#[test]
fn concurrent_different_creators_cannot_both_acknowledge_and_busy_readers_refuse() {
    let dir = TestDir::new();
    let path = dir.path();
    let barrier = std::sync::Arc::new(std::sync::Barrier::new(/*n*/ 2));
    let mut jobs = Vec::new();
    for execution in [digest("first"), digest("second")] {
        let path = path.clone();
        let barrier = barrier.clone();
        jobs.push(std::thread::spawn(move || {
            let mut sink = FileProductQualificationEvidenceSinkV1::new(path).unwrap();
            barrier.wait();
            sink.persist(execution, &decision())
        }));
    }
    let results: Vec<_> = jobs.into_iter().map(|job| job.join().unwrap()).collect();
    assert!(results.iter().filter(|result| result.is_ok()).count() <= 1);
    if let Some(receipt) = results.into_iter().find_map(Result::ok) {
        assert!(read_product_qualification_evidence_v1(&path, receipt).is_ok());
    } else {
        // A loser may briefly lock a newly created empty file before its
        // creator locks it. Both callers may fail closed; no receipt is minted
        // and the immutable path is not repaired into a guessed outcome.
        assert!(
            read_product_qualification_evidence_v1(
                &path,
                Digest32::of_bytes(&fs::read(&path).unwrap())
            )
            .is_err()
        );
    }
    let path = dir.0.join("lock.evidence");
    let digest = FileProductQualificationEvidenceSinkV1::new(&path)
        .unwrap()
        .persist(digest("lock execution"), &decision())
        .unwrap();
    let guard = File::open(&path).unwrap();
    guard.try_lock().unwrap();
    assert_eq!(
        read_product_qualification_evidence_v1(&path, digest),
        Err(ProductEvidenceSinkErrorV1::Unavailable)
    );
    drop(guard);
    assert!(read_product_qualification_evidence_v1(&path, digest).is_ok());
}
