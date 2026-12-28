//! Actual Prepared, native Training and Generator owners under retained Root
//! authority. Fault injection changes the original Mutex's availability only;
//! no substitute source, signature, owner or timestamp supplies authority.

use std::time::Duration;

use pretty_assertions::assert_eq;

use super::*;

#[tokio::test]
async fn original_q24_readback_source_failure_fences_handle_after_owner_availability_returns()
-> anyhow::Result<()> {
    let mut fixture = Fixture::new("readback-original-source-sticky-fence").await?;
    let training = fixture.train().await?;
    let original = fixture.original_bytes()?;
    let cap = fixture
        .readback_cap(training.clone(), Arc::new(AtomicBool::new(/*v*/ false)))
        .await?;
    let trainer = OriginalCellEvaluationTrainerV1::OriginalQ24(cap);
    let receipt = training.receipts.last().expect("actual original Training");
    let expected = trainer.borrow().readback(&training, receipt).await?;
    let ledger_bytes = [
        fs::read(fixture.root.path().join("ledger/dataset.ledger"))?,
        fs::read(fixture.root.path().join("ledger/dataset.witness"))?,
    ];

    // This is the actual retained owner's Mutex. A failure while its guard is
    // held makes that capability unavailable without changing any signed bytes.
    let ledger = Arc::clone(&fixture.dataset.ledger);
    assert!(
        std::thread::spawn(move || {
            let _original_owner = ledger.lock().expect("original Ledger");
            panic!("controlled original Ledger owner availability failure");
        })
        .join()
        .is_err()
    );
    assert!(fixture.dataset.ledger.is_poisoned());
    assert!(
        trainer
            .borrow()
            .require_current_authority_at(now())
            .is_err()
    );
    assert_eq!(fixture.original_bytes()?, original);

    // Only the test custodian clears Mutex poisoning after checking that this
    // controlled failure did not mutate the original owner. The failed handle
    // must remain fenced even though an independent current read now succeeds.
    assert_eq!(
        [
            fs::read(fixture.root.path().join("ledger/dataset.ledger"))?,
            fs::read(fixture.root.path().join("ledger/dataset.witness"))?,
        ],
        ledger_bytes
    );
    fixture.dataset.ledger.clear_poison();
    fixture.prepared.revalidate_source()?;
    assert!(matches!(
        trainer.borrow().require_current_authority_at(now()),
        Err(Error::CommitUncertain)
    ));
    assert!(matches!(
        trainer.borrow().readback(&training, receipt).await,
        Err(Error::CommitUncertain)
    ));
    assert!(matches!(
        trainer.require_training(&training, fixture.prepared.scope()),
        Err(Error::CommitUncertain)
    ));

    // A separately acquired handle must still authenticate the same actual
    // Prepared/Training/Generator owners. Its read causes no fit or new receipt.
    let current = fixture
        .readback_cap(training.clone(), Arc::new(AtomicBool::new(/*v*/ false)))
        .await?;
    assert_eq!(current.readback(&training, receipt).await?, expected);
    assert_eq!(fixture.original_bytes()?, original);
    assert_eq!(
        [
            fs::read(fixture.root.path().join("ledger/dataset.ledger"))?,
            fs::read(fixture.root.path().join("ledger/dataset.witness"))?,
        ],
        ledger_bytes
    );
    fixture.session.stop().await
}

#[tokio::test]
async fn original_q24_readback_current_root_expiry_rejects_still_valid_generator_signature()
-> anyhow::Result<()> {
    let mut fixture =
        Fixture::with_trust_lifetime("readback-original-root-expiry", Some(5)).await?;
    let expires_at = fixture.trust_expires_at.expect("actual signed Root expiry");
    let training = fixture.train().await?;
    let cap = fixture
        .readback_cap(training.clone(), Arc::new(AtomicBool::new(/*v*/ false)))
        .await?;
    let receipt = training.receipts.last().expect("actual original Training");
    let signed = cap.readback(&training, receipt).await?;
    let original = fixture.original_bytes()?;
    let ledger_bytes = [
        fs::read(fixture.root.path().join("ledger/dataset.ledger"))?,
        fs::read(fixture.root.path().join("ledger/dataset.witness"))?,
    ];
    tokio::time::timeout(Duration::from_secs(/*secs*/ 10), async {
        while now() < expires_at {
            tokio::time::sleep(Duration::from_millis(/*millis*/ 10)).await;
        }
    })
    .await?;
    {
        let ledger = fixture.dataset.ledger.lock().expect("original Ledger");
        assert!(ledger.ensure_current_trust(now()).is_err());
        ledger.verifier().verify(
            LearningEvidenceRoleV1::Generator,
            &signed,
            &learning_iteration_receipt_signing_bytes_v1(receipt)?,
            now(),
        )?;
    }
    assert!(cap.require_current_authority().is_err());
    assert!(matches!(
        cap.readback(&training, receipt).await,
        Err(Error::CommitUncertain)
    ));
    assert!(
        fixture
            .readback_cap(training, Arc::new(AtomicBool::new(/*v*/ false)))
            .await
            .is_err()
    );
    assert_eq!(fixture.original_bytes()?, original);
    assert_eq!(
        [
            fs::read(fixture.root.path().join("ledger/dataset.ledger"))?,
            fs::read(fixture.root.path().join("ledger/dataset.witness"))?,
        ],
        ledger_bytes
    );
    fixture.session.stop().await
}

#[tokio::test]
async fn original_q24_readback_wrong_context_does_not_fence_unchanged_actual_source()
-> anyhow::Result<()> {
    let mut fixture = Fixture::new("readback-original-context-is-not-source-failure").await?;
    let training = fixture.train().await?;
    let cap = fixture
        .readback_cap(training.clone(), Arc::new(AtomicBool::new(/*v*/ false)))
        .await?;
    let receipt = training.receipts.last().expect("actual original Training");
    let expected = cap.readback(&training, receipt).await?;
    let original = fixture.original_bytes()?;
    let mut changed_receipt = receipt.clone();
    changed_receipt.evidence_digest = cell::d("caller-copy-is-not-original-Training");
    assert!(matches!(
        cap.readback(&training, &changed_receipt).await,
        Err(Error::WrongScope)
    ));
    let mut changed_cut = training.clone();
    changed_cut.request.source_run_id = cell::id("caller-copy-is-not-original-source");
    assert!(cap.readback(&changed_cut, receipt).await.is_err());
    cap.require_current_authority()?;
    assert_eq!(cap.readback(&training, receipt).await?, expected);
    assert_eq!(fixture.original_bytes()?, original);
    fixture.session.stop().await
}
