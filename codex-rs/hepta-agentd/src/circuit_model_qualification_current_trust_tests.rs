//! Current Root authority at the real Qualification write and read boundaries.
//! The original role signatures and durable owners remain unchanged.
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_intelligence_eval::OriginalProductEvaluationExecutionEvidenceV1;
use codex_hepta_intelligence_eval::evaluation_signing_payload_v2;
use codex_hepta_learning_artifacts::learning_iteration_receipt_signing_bytes_v1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use pretty_assertions::assert_eq;

use super::*;

fn current_time() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("real fixture clock")
        .as_secs()
}

fn wait_until_expired(expires_at: u64) {
    let started = Instant::now();
    while current_time() < expires_at {
        assert!(
            started.elapsed() < Duration::from_secs(/*secs*/ 10),
            "real fixture clock must reach the signed expiry"
        );
        std::thread::sleep(Duration::from_millis(/*millis*/ 10));
    }
}

fn original_role_signatures_remain_valid(f: &PositiveFixture) -> anyhow::Result<()> {
    let config = f.evaluation.qualification_configuration();
    let current = current_time();
    config.verifier.verify(
        LearningEvidenceRoleV1::Generator,
        &config.training_evidence,
        &learning_iteration_receipt_signing_bytes_v1(
            config.training.receipts.last().expect("actual Training"),
        )?,
        current,
    )?;
    config.verifier.verify(
        LearningEvidenceRoleV1::Generator,
        &config.product_evidence.generator_plan,
        config
            .plan
            .product_plan()
            .frozen_plan
            .plan_digest
            .as_array(),
        current,
    )?;
    let bundle = f
        .evaluation
        .runner()
        .qualification_bundle(&f.evaluation.receipt, &config.context)?;
    config.verifier.verify(
        LearningEvidenceRoleV1::Evaluator,
        &config.product_evidence.evaluator_bundle,
        &evaluation_signing_payload_v2(&bundle, &config.plan.product_plan().metric_roles)?,
        current,
    )?;
    OriginalProductEvaluationExecutionEvidenceV1::revalidate(
        &config.execution_evidence,
        &config.verifier,
        current,
    )?;
    Ok(())
}

struct ExpiryWitness {
    original: FileAnchorWitnessStore,
    sequence: u64,
    expires_at: u64,
    reached: Arc<AtomicBool>,
}

impl AnchorWitnessStore for ExpiryWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.original.current()
    }

    fn compare_and_swap(
        &mut self,
        before: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        let selected = next.sequence == self.sequence;
        self.original.compare_and_swap(before, next)?;
        if selected {
            self.reached.store(true, Ordering::SeqCst);
            wait_until_expired(self.expires_at);
        }
        Ok(())
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn original_qualification_expired_root_cannot_claim_or_rearm() -> anyhow::Result<()> {
    let mut f = PositiveFixture::ready().await?;
    let original = f.evaluation.qualification_configuration();
    let config = namespace(&original, "qualification-current-root-before-claim");
    let (raw, witness) = f.evaluation.qualification_files(
        "qualification-current-root-before-claim",
        /*create*/ true,
    )?;
    let mut owner = Owner::create(raw, witness, config)?;
    let before = f
        .evaluation
        .qualification_bytes("qualification-current-root-before-claim")?;
    let expires_at = current_time() + 5;
    let trust = f.qualification_trust_until(expires_at)?;
    let (trainer, thread) = f
        .evaluation
        .qualification_peer_with_trust(original.training_evidence.clone(), trust.clone())?;
    let active_at = current_time();
    trainer.require_current_trust_at(active_at)?;
    wait_until_expired(expires_at);
    assert!(!trust.is_current_at(current_time()));
    original_role_signatures_remain_valid(&f)?;
    assert!(matches!(
        f.evaluation
            .publish_qualification(&mut owner, &trainer)
            .await,
        Err(Error::Trainer(_))
    ));
    assert_eq!(
        f.evaluation
            .qualification_bytes("qualification-current-root-before-claim")?,
        before
    );
    assert!(trainer.require_current_trust_at(active_at).is_err());
    assert!(matches!(
        f.evaluation
            .publish_qualification(&mut owner, &trainer)
            .await,
        Err(Error::CommitUncertain)
    ));
    assert_eq!(f.evaluation.qualification_provider_counts(), (1, 1));
    drop(trainer);
    assert_eq!(thread.join().expect("expired original Trainer")?, 0);
    f.finish().await
}

async fn expiry_during_real_qualification_write(sequence: u64, name: &str) -> anyhow::Result<()> {
    let mut f = PositiveFixture::ready().await?;
    let original = f.evaluation.qualification_configuration();
    let config = namespace(&original, name);
    let (raw, witness) = f.evaluation.qualification_files(name, /*create*/ true)?;
    let expires_at = current_time() + 5;
    let trust = f.qualification_trust_until(expires_at)?;
    let reached = Arc::new(AtomicBool::new(false));
    let mut owner = OriginalCellEvaluationQualificationOwnerV1::create(
        raw,
        ExpiryWitness {
            original: witness,
            sequence,
            expires_at,
            reached: Arc::clone(&reached),
        },
        config.clone(),
    )?;
    let before = f.evaluation.qualification_bytes(name)?;
    let (trainer, thread) = f
        .evaluation
        .qualification_peer_with_trust(original.training_evidence.clone(), trust.clone())?;
    assert!(matches!(
        f.evaluation
            .publish_qualification(&mut owner, &trainer)
            .await,
        Err(Error::Trainer(_))
    ));
    assert!(reached.load(Ordering::SeqCst));
    assert!(!trust.is_current_at(current_time()));
    original_role_signatures_remain_valid(&f)?;
    let uncertain = f.evaluation.qualification_bytes(name)?;
    assert_ne!(uncertain[0], before[0]);
    assert_ne!(uncertain[1], before[1]);
    assert!(matches!(
        f.evaluation
            .publish_qualification(&mut owner, &trainer)
            .await,
        Err(Error::CommitUncertain)
    ));
    assert!(matches!(
        f.evaluation.read_qualification(&mut owner, &trainer).await,
        Err(Error::CommitUncertain)
    ));
    assert_eq!(f.evaluation.qualification_bytes(name)?, uncertain);
    drop(owner);
    drop(trainer);
    assert_eq!(thread.join().expect("original Trainer before write")?, 1);

    // Recover only the exact physical state under a separately retained current
    // Root activation; recovery never gains a new dispatch or rewrites bytes.
    let (raw, witness) = f.evaluation.qualification_files(name, /*create*/ false)?;
    let mut recovered = Owner::recover(raw, witness, config)?;
    let (current_trainer, current_thread) = f
        .evaluation
        .qualification_peer(original.training_evidence.clone())?;
    match sequence {
        2 => {
            assert!(matches!(
                f.evaluation
                    .publish_qualification(&mut recovered, &current_trainer)
                    .await,
                Err(Error::Pending)
            ));
            assert!(matches!(
                f.evaluation
                    .read_qualification(&mut recovered, &current_trainer)
                    .await,
                Err(Error::Pending)
            ));
            drop(current_trainer);
            assert_eq!(
                current_thread.join().expect("Pending has no Trainer IO")?,
                0
            );
        }
        3 => {
            let completed = f
                .evaluation
                .read_qualification(&mut recovered, &current_trainer)
                .await?;
            completed.product().validate_integrity()?;
            assert_eq!(completed.authority(), AuthorityPosture::DENY_ALL);
            drop(current_trainer);
            assert_eq!(current_thread.join().expect("exact Completed readback")?, 2);
        }
        _ => unreachable!("only actual claim and completion sequences"),
    }
    assert_eq!(f.evaluation.qualification_bytes(name)?, uncertain);
    assert_eq!(f.evaluation.qualification_provider_counts(), (1, 1));
    f.finish().await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn original_qualification_root_expiry_after_claim_retains_pending() -> anyhow::Result<()> {
    expiry_during_real_qualification_write(
        /*sequence*/ 2,
        "qualification-current-root-after-claim",
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn original_qualification_root_expiry_after_complete_withholds_publication()
-> anyhow::Result<()> {
    expiry_during_real_qualification_write(
        /*sequence*/ 3,
        "qualification-current-root-after-complete",
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn original_qualification_completed_readback_cannot_renew_root_authority()
-> anyhow::Result<()> {
    let mut f = PositiveFixture::ready().await?;
    let original = f.evaluation.qualification_configuration();
    let before = f.predecessor_bytes()?;
    let expires_at = current_time() + 5;
    let trust = f.qualification_trust_until(expires_at)?;
    let (trainer, thread) = f
        .evaluation
        .qualification_peer_with_trust(original.training_evidence.clone(), trust.clone())?;
    let active_at = current_time();
    assert_eq!(
        f.evaluation.read_original_qualification(&trainer).await?,
        f.evaluation.qualification
    );
    wait_until_expired(expires_at);
    assert!(!trust.is_current_at(current_time()));
    original_role_signatures_remain_valid(&f)?;
    assert!(matches!(
        f.evaluation.read_original_qualification(&trainer).await,
        Err(Error::Trainer(_))
    ));
    assert!(trainer.require_current_trust_at(active_at).is_err());
    assert_eq!(f.predecessor_bytes()?, before);
    assert_eq!(f.evaluation.qualification_provider_counts(), (1, 1));
    drop(trainer);
    assert_eq!(thread.join().expect("original Completed Trainer")?, 2);
    f.finish().await
}
