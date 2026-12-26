//! Actual Evaluator signature and final physical-read boundaries under a
//! retained Root activation. Original role evidence stays valid throughout.
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_learning_artifacts::learning_iteration_receipt_signing_bytes_v1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedEvidenceError;
use pretty_assertions::assert_eq;

use super::*;
use crate::LearningIterationRuntimeErrorV1;
use crate::OriginalCellEvaluationReceiptErrorV1 as ReceiptError;
use crate::OriginalCellEvaluationReceiptOwnerV1 as ReceiptOwner;
use crate::learning_owner_journal::LearningOriginalOwnerErrorV1 as ReceiptStoreError;

fn current_time() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("real receipt fixture clock")
        .as_secs()
}

fn wait_until_expired(expires_at: u64) {
    let started = Instant::now();
    while current_time() < expires_at {
        assert!(started.elapsed() < Duration::from_secs(/*secs*/ 10));
        std::thread::sleep(Duration::from_millis(/*millis*/ 10));
    }
}

fn original_role_windows_remain_valid(f: &PositiveFixture) -> anyhow::Result<()> {
    let config = f.evaluation.qualification_configuration();
    config.verifier.verify(
        LearningEvidenceRoleV1::Generator,
        &config.training_evidence,
        &learning_iteration_receipt_signing_bytes_v1(
            config
                .training
                .receipts
                .last()
                .expect("actual original Training"),
        )?,
        current_time(),
    )?;
    config.verifier.verify(
        LearningEvidenceRoleV1::Evaluator,
        &f.evaluation.stage_evidence,
        &learning_iteration_receipt_signing_bytes_v1(&f.evaluation.stage_receipt)?,
        current_time(),
    )?;
    Ok(())
}

enum ExpiryBoundary {
    DurableClaim,
    FinalCompletedRead,
}

struct ExpiryWitness {
    original: FileAnchorWitnessStore,
    boundary: ExpiryBoundary,
    expires_at: u64,
    completed_observations: AtomicUsize,
    reached: Arc<AtomicBool>,
}

impl AnchorWitnessStore for ExpiryWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        let current = self.original.current()?;
        if matches!(self.boundary, ExpiryBoundary::FinalCompletedRead)
            && current.as_ref().is_some_and(|anchor| anchor.sequence == 3)
        {
            let observation = self
                .completed_observations
                .fetch_add(/*val*/ 1, Ordering::SeqCst)
                + 1;
            // commit_once authenticates its first Completed lookup with two
            // before/after witness pairs. Observation five starts the distinct
            // final lookup after the second actual Trainer response. The test
            // also verifies two served requests, so an earlier failure cannot
            // masquerade as this final physical-read boundary.
            if observation == 5 {
                self.reached.store(/*val*/ true, Ordering::SeqCst);
                wait_until_expired(self.expires_at);
            }
        }
        Ok(current)
    }

    fn compare_and_swap(
        &mut self,
        before: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        let claim = next.sequence == 2;
        self.original.compare_and_swap(before, next)?;
        if claim && matches!(self.boundary, ExpiryBoundary::DurableClaim) {
            self.reached.store(/*val*/ true, Ordering::SeqCst);
            wait_until_expired(self.expires_at);
        }
        Ok(())
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn original_evaluation_receipt_expired_root_consumes_client_before_claim()
-> anyhow::Result<()> {
    let mut f = PositiveFixture::ready().await?;
    let name = "receipt-current-root-before-claim";
    let config = f.evaluation.evaluation_configuration();
    let original = f.evaluation.qualification_configuration();
    let (raw, witness) = f.evaluation.qualification_files(name, /*create*/ true)?;
    let mut owner = ReceiptOwner::create(raw, witness, config, SigningKey::from_bytes(&[42; 32]))?;
    let before = f.evaluation.qualification_bytes(name)?;
    let expires_at = current_time() + 5;
    let trust = f.qualification_trust_until(expires_at)?;
    let (trainer, thread) = f
        .evaluation
        .qualification_peer_with_trust(original.training_evidence, trust.clone())?;
    let active_at = current_time();
    trainer.require_current_trust_at(active_at)?;
    wait_until_expired(expires_at);
    assert!(!trust.is_current_at(current_time()));
    original_role_windows_remain_valid(&f)?;
    for _ in 0..2 {
        assert!(matches!(
            f.evaluation.attest_evaluation(&mut owner, &trainer).await,
            Err(ReceiptError::Trainer(
                LearningIterationRuntimeErrorV1::Evidence(SignedEvidenceError::InvalidTrust)
            ))
        ));
        assert_eq!(f.evaluation.qualification_bytes(name)?, before);
    }
    assert!(trainer.require_current_trust_at(active_at).is_err());
    drop(owner);
    drop(trainer);
    assert_eq!(thread.join().expect("expired receipt Trainer")?, 0);
    assert_eq!(f.evaluation.qualification_provider_counts(), (1, 1));
    f.finish().await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn original_evaluation_receipt_root_expiry_after_claim_cannot_sign() -> anyhow::Result<()> {
    let mut f = PositiveFixture::ready().await?;
    let name = "receipt-current-root-after-claim";
    let config = f.evaluation.evaluation_configuration();
    let original = f.evaluation.qualification_configuration();
    let (raw, witness) = f.evaluation.qualification_files(name, /*create*/ true)?;
    let expires_at = current_time() + 5;
    let trust = f.qualification_trust_until(expires_at)?;
    let reached = Arc::new(AtomicBool::new(/*v*/ false));
    let mut owner = ReceiptOwner::create(
        raw,
        ExpiryWitness {
            original: witness,
            boundary: ExpiryBoundary::DurableClaim,
            expires_at,
            completed_observations: AtomicUsize::new(/*v*/ 0),
            reached: Arc::clone(&reached),
        },
        config.clone(),
        SigningKey::from_bytes(&[42; 32]),
    )?;
    let before = f.evaluation.qualification_bytes(name)?;
    let (trainer, thread) = f
        .evaluation
        .qualification_peer_with_trust(original.training_evidence.clone(), trust.clone())?;
    assert!(matches!(
        f.evaluation.attest_evaluation(&mut owner, &trainer).await,
        Err(ReceiptError::Owner(ReceiptStoreError::Binding(
            "original Trainer current authority"
        )))
    ));
    assert!(reached.load(Ordering::SeqCst));
    assert!(!trust.is_current_at(current_time()));
    original_role_windows_remain_valid(&f)?;
    let claimed = f.evaluation.qualification_bytes(name)?;
    assert_ne!(claimed[0], before[0]);
    assert_ne!(claimed[1], before[1]);
    drop(owner);
    drop(trainer);
    assert_eq!(thread.join().expect("original pre-claim Trainer")?, 1);

    let (raw, witness) = f.evaluation.qualification_files(name, /*create*/ false)?;
    let mut recovered =
        ReceiptOwner::recover(raw, witness, config, SigningKey::from_bytes(&[42; 32]))?;
    let (current_trainer, current_thread) = f
        .evaluation
        .qualification_peer(original.training_evidence)?;
    assert!(matches!(
        f.evaluation
            .read_evaluation(&mut recovered, &current_trainer)
            .await,
        Err(ReceiptError::Owner(ReceiptStoreError::Pending))
    ));
    assert_eq!(f.evaluation.qualification_bytes(name)?, claimed);
    drop(recovered);
    drop(current_trainer);
    assert_eq!(
        current_thread
            .join()
            .expect("Pending has no new Trainer read")?,
        0
    );
    assert_eq!(f.evaluation.qualification_provider_counts(), (1, 1));
    f.finish().await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn original_evaluation_receipt_root_expiry_in_final_journal_read_withholds_result()
-> anyhow::Result<()> {
    let mut f = PositiveFixture::ready().await?;
    let name = "receipt-current-root-final-read";
    let config = f.evaluation.evaluation_configuration();
    let original = f.evaluation.qualification_configuration();
    let (raw, witness) = f.evaluation.qualification_files(name, /*create*/ true)?;
    let expires_at = current_time() + 5;
    let trust = f.qualification_trust_until(expires_at)?;
    let reached = Arc::new(AtomicBool::new(/*v*/ false));
    let mut owner = ReceiptOwner::create(
        raw,
        ExpiryWitness {
            original: witness,
            boundary: ExpiryBoundary::FinalCompletedRead,
            expires_at,
            completed_observations: AtomicUsize::new(/*v*/ 0),
            reached: Arc::clone(&reached),
        },
        config.clone(),
        SigningKey::from_bytes(&[42; 32]),
    )?;
    let before = f.evaluation.qualification_bytes(name)?;
    let (trainer, thread) = f
        .evaluation
        .qualification_peer_with_trust(original.training_evidence.clone(), trust.clone())?;
    assert!(matches!(
        f.evaluation.attest_evaluation(&mut owner, &trainer).await,
        Err(ReceiptError::Trainer(
            LearningIterationRuntimeErrorV1::Evidence(SignedEvidenceError::InvalidTrust)
        ))
    ));
    assert!(reached.load(Ordering::SeqCst));
    assert!(!trust.is_current_at(current_time()));
    original_role_windows_remain_valid(&f)?;
    let completed = f.evaluation.qualification_bytes(name)?;
    assert_ne!(completed[0], before[0]);
    assert_ne!(completed[1], before[1]);
    drop(owner);
    drop(trainer);
    assert_eq!(
        thread
            .join()
            .expect("both original Trainer reads preceded expiry")?,
        2
    );

    // A separately retained current Root may reconcile the exact completed
    // bytes. The expired connection never publishes or renews their authority.
    let (raw, witness) = f.evaluation.qualification_files(name, /*create*/ false)?;
    let mut recovered = ReceiptOwner::recover(
        raw,
        witness,
        config.clone(),
        SigningKey::from_bytes(&[42; 32]),
    )?;
    let (current_trainer, current_thread) = f
        .evaluation
        .qualification_peer(original.training_evidence)?;
    let (receipt, signature) = f
        .evaluation
        .read_evaluation(&mut recovered, &current_trainer)
        .await?;
    assert!(signature.issued_at < expires_at);
    config.signing.verifier.verify(
        LearningEvidenceRoleV1::Evaluator,
        &signature,
        &learning_iteration_receipt_signing_bytes_v1(&receipt)?,
        current_time(),
    )?;
    assert_eq!(f.evaluation.qualification_bytes(name)?, completed);
    drop(recovered);
    drop(current_trainer);
    assert_eq!(
        current_thread
            .join()
            .expect("exact recovered Evaluation read")?,
        1
    );
    assert_eq!(f.evaluation.qualification_provider_counts(), (1, 1));
    f.finish().await
}
