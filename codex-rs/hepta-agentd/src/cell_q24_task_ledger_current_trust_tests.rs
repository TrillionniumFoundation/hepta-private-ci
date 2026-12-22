//! Real Root-signed distribution windows at the original durable claim boundary.
//! Accepted witnessed facts remain historical reads; expired authority cannot
//! create or complete a new signing claim.

use pretty_assertions::assert_eq;

use super::*;

#[tokio::test]
async fn original_task_expired_distribution_cannot_create_or_sign_before_claim()
-> anyhow::Result<()> {
    let expires_at = fixture::now() + 12;
    let mut f = Fixture::with_distribution_deadline(
        "task-ledger-expired-before-claim",
        /*lifetime*/ 600,
        /*automatic*/ false,
        expires_at,
    )
    .await?;
    f.ledger
        .lock()
        .unwrap()
        .ensure_current_trust(fixture::now())?;
    let original = f.learning_bytes()?;
    fixture::after_expiry(expires_at).await;
    assert!(!f.trust.is_current_at(fixture::now()));
    // The role's own credential is still valid. Only the actual activated
    // Root distribution has expired, so a bare verifier cannot close this gap.
    f.ledger.lock().unwrap().verifier().require_signer_binding(
        LearningEvidenceRoleV1::Generator,
        &f.config.generator,
        fixture::now(),
    )?;
    assert!(matches!(
        f.producer.resume_from_original_source(),
        Err(Error::Ledger(ProductionLedgerError::Binding(
            "learning trust is not current"
        )))
    ));
    assert_eq!(f.learning_bytes()?, original);
    assert!(f.ledger.lock().unwrap().snapshot()?.records().is_empty());

    let inputs = crate::OriginalCellQ24TaskLedgerInputsV1 {
        ledger: Arc::clone(&f.ledger),
        signature_journal: fixture::file(f.root.path(), "expired-new-signatures")?,
        signature_witness: fixture::witness(
            f.root.path(),
            "expired-new-signatures.witness",
            f.publication.input().objective_digest,
        )?,
        open_mode: crate::CircuitQ24TaskOpenModeV1::Create,
        config: f.config.clone(),
        generator_key: SigningKey::from_bytes(&[1; 32]),
    };
    let names = ["expired-new-signatures", "expired-new-signatures.witness"];
    let before = names
        .map(|name| fs::read(f.root.path().join(name)))
        .into_iter()
        .collect::<Result<Vec<_>, _>>()?;
    assert!(matches!(
        crate::OriginalCellQ24TaskLedgerProducerV1::open_original(
            inputs,
            Arc::clone(&f.session.source),
            f.session.cell.clone(),
            f.session.retirement.clone(),
            f.session.runtime.identity.clone(),
        ),
        Err(Error::Ledger(ProductionLedgerError::Binding(
            "learning trust is not current"
        )))
    ));
    assert_eq!(
        names
            .map(|name| fs::read(f.root.path().join(name)))
            .into_iter()
            .collect::<Result<Vec<_>, _>>()?,
        before
    );
    assert_eq!(f.learning_bytes()?, original);
    f.session.stop().await
}

#[tokio::test]
async fn original_task_distribution_expiry_after_durable_claim_remains_pending_on_reopen()
-> anyhow::Result<()> {
    let expires_at = fixture::now() + 12;
    let f = Fixture::with_distribution_deadline(
        "task-ledger-expired-after-claim",
        /*lifetime*/ 600,
        /*automatic*/ false,
        expires_at,
    )
    .await?;
    f.ledger
        .lock()
        .unwrap()
        .ensure_current_trust(fixture::now())?;
    let before = f.learning_bytes()?;
    let result = test_faults::save_decision_before_ledger_after(&f.producer, || {
        // This runs after the real Pending frame and its original witness
        // commit. The production signer sees fresh wall time afterwards.
        while fixture::now() <= expires_at {
            std::thread::sleep(std::time::Duration::from_millis(/*millis*/ 25));
        }
    });
    assert!(!f.trust.is_current_at(fixture::now()));
    f.ledger.lock().unwrap().verifier().require_signer_binding(
        LearningEvidenceRoleV1::Generator,
        &f.config.generator,
        fixture::now(),
    )?;
    assert!(matches!(
        result,
        Err(Error::Owner(LearningOriginalOwnerErrorV1::Binding(
            "original source or Generator changed during claim"
        )))
    ));
    let pending = f.learning_bytes()?;
    assert_eq!(&pending[..2], &before[..2]);
    assert_ne!(&pending[2..], &before[2..]);
    assert!(matches!(
        test_faults::retained_decision(&f.producer),
        Err(Error::Owner(LearningOriginalOwnerErrorV1::Pending))
    ));
    assert!(matches!(
        f.producer.resume_from_original_source(),
        Err(Error::Owner(LearningOriginalOwnerErrorV1::Pending))
    ));
    assert_eq!(f.learning_bytes()?, pending);
    let recovered = f.reopen(/*read_only_witness*/ false).await?;
    assert!(matches!(
        recovered.producer.resume_from_original_source(),
        Err(Error::Owner(LearningOriginalOwnerErrorV1::Pending))
    ));
    assert_eq!(recovered.context.bytes("ledger")?, pending[0]);
    assert_eq!(recovered.context.bytes("ledger.witness")?, pending[1]);
    assert_eq!(recovered.context.bytes("signatures")?, pending[2]);
    assert_eq!(recovered.context.bytes("signatures.witness")?, pending[3]);
    recovered.context.require_original_source()
}

#[tokio::test]
async fn original_task_witnessed_history_survives_distribution_expiry_without_new_claim()
-> anyhow::Result<()> {
    let expires_at = fixture::now() + 12;
    let mut f = Fixture::with_distribution_deadline(
        "task-ledger-historical-expired-root",
        /*lifetime*/ 600,
        /*automatic*/ true,
        expires_at,
    )
    .await?;
    let outcome = f.outcome();
    let signed = f.sign_outcome(&outcome, /*lifetime*/ 600);
    let completed = f
        .producer
        .submit_original_terminal_outcome(outcome.clone(), &signed)?;
    assert!(matches!(completed, Status::Complete { .. }));
    let before = f.learning_bytes()?;
    fixture::after_expiry(expires_at).await;
    assert!(!f.trust.is_current_at(fixture::now()));
    assert!(
        f.ledger
            .lock()
            .unwrap()
            .ensure_current_trust(fixture::now())
            .is_err()
    );
    assert_eq!(f.producer.readback()?, completed);
    assert_eq!(f.producer.resume_from_original_source()?, completed);
    assert_eq!(
        f.producer
            .submit_original_terminal_outcome(outcome, &signed)?,
        completed
    );
    assert_eq!(f.learning_bytes()?, before);
    f.session.stop().await
}
