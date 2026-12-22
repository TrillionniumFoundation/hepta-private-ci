//! Real prepared Dataset and native Training owners across the Generator's
//! durable signature claim. The delayed witness delegates every physical CAS
//! before waiting for the independently signed Root distribution to expire.

use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_intelligence_eval::ProductEvaluationExecutionStoreErrorV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::WitnessStoreError;

use super::*;
use crate::learning_owner_journal::LearningOriginalOwnerErrorV1;

struct ReceiptFixture {
    task: Fixture,
    native: CellQ24TrainingOwnerV1<FileAnchorWitnessStore>,
    config: OriginalCellQ24TrainingSigningConfigV1,
    _prepared: Arc<CellQ24PreparedLearningV1>,
    _experience: OriginalCellQ24SourceReceiptOwnerV1<FileAnchorWitnessStore>,
    _dataset_owner: OriginalCellQ24SourceReceiptOwnerV1<FileAnchorWitnessStore>,
}

impl ReceiptFixture {
    async fn complete(run: &str, expires_at: u64) -> anyhow::Result<Self> {
        let completed = TrainingFixture::complete_with_distribution_deadline(
            run,
            FixedQ32::from_raw(2_i64 << 32),
            expires_at,
        )
        .await?;
        let TrainingFixture {
            task,
            prepared,
            dataset,
            training: _,
            stage,
            _experience,
            _dataset_owner,
        } = completed;
        // Release the only stage owner before reopening its original writable
        // journal and witness. No live writable descriptor is duplicated.
        assert_eq!(Arc::strong_count(&stage), 1);
        drop(stage);
        let material = prepared.training_material(dataset.clone(), prepared.scope().clone())?;
        let mut native = CellQ24TrainingOwnerV1::recover(
            fixture::file(task.root.path(), "comparison-native")?,
            fixture::witness(
                task.root.path(),
                "comparison-native.witness",
                dataset.request.envelope.objective_digest,
            )?,
            material.plan,
            material.batch,
            material.rule,
        )?;
        native.require_original_dataset_provenance()?;
        let config = OriginalCellQ24TrainingSigningConfigV1 {
            dataset,
            scope: prepared.scope().clone(),
            signer: task.signers[0].clone(),
            verifier: task.trust.verifier().clone(),
            maximum_signature_lifetime_seconds: 600,
        };
        Ok(Self {
            task,
            native,
            config,
            _prepared: prepared,
            _experience,
            _dataset_owner,
        })
    }

    fn witness(&self) -> anyhow::Result<FileAnchorWitnessStore> {
        fixture::witness(
            self.task.root.path(),
            "current-training-receipt.witness",
            self.config.dataset.request.envelope.objective_digest,
        )
    }

    fn create<W: AnchorWitnessStore>(
        &self,
        witness: W,
    ) -> anyhow::Result<OriginalCellQ24TrainingReceiptOwnerV1<W>> {
        Ok(OriginalCellQ24TrainingReceiptOwnerV1::create(
            fixture::file(self.task.root.path(), "current-training-receipt")?,
            witness,
            self.config.clone(),
            SigningKey::from_bytes(&[1; 32]),
        )?)
    }

    fn signature_bytes(&self) -> anyhow::Result<Vec<Vec<u8>>> {
        [
            "current-training-receipt",
            "current-training-receipt.witness",
        ]
        .map(|name| std::fs::read(self.task.root.path().join(name)))
        .into_iter()
        .collect::<Result<Vec<_>, _>>()
        .map_err(Into::into)
    }

    fn native_bytes(&self) -> anyhow::Result<Vec<Vec<u8>>> {
        ["comparison-native", "comparison-native.witness"]
            .map(|name| std::fs::read(self.task.root.path().join(name)))
            .into_iter()
            .collect::<Result<Vec<_>, _>>()
            .map_err(Into::into)
    }

    fn require_expired_distribution_with_live_generator(&self) -> anyhow::Result<()> {
        assert!(!self.task.trust.is_current_at(fixture::now()));
        self.config.verifier.require_signer_binding(
            LearningEvidenceRoleV1::Generator,
            &self.config.signer,
            fixture::now(),
        )?;
        Ok(())
    }
}

struct ExpiringClaimWitness {
    original: FileAnchorWitnessStore,
    expires_at: u64,
    armed: Arc<AtomicBool>,
    delayed: Arc<AtomicBool>,
}

impl AnchorWitnessStore for ExpiringClaimWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.original.current()
    }

    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.original.compare_and_swap(expected, next)?;
        if self.armed.swap(/*val*/ false, Ordering::SeqCst) {
            assert!(expected.is_some(), "delay follows the real witnessed claim");
            self.delayed.store(/*val*/ true, Ordering::SeqCst);
            while fixture::now() <= self.expires_at {
                std::thread::sleep(Duration::from_millis(/*millis*/ 25));
            }
        }
        Ok(())
    }
}

#[tokio::test]
async fn original_training_receipt_expired_distribution_refuses_before_claim() -> anyhow::Result<()>
{
    let expires_at = fixture::now() + 12;
    let mut f =
        ReceiptFixture::complete("training-receipt-expired-before-claim", expires_at).await?;
    let mut owner = f.create(f.witness()?)?;
    let before = f.signature_bytes()?;
    let native = f.native_bytes()?;
    fixture::after_expiry(expires_at).await;
    f.require_expired_distribution_with_live_generator()?;

    assert!(owner.attest_original_completion(&mut f.native).is_err());
    assert!(matches!(
        owner.read_original_signature_record_for_test(),
        Err(LearningOriginalOwnerErrorV1::Store(
            ProductEvaluationExecutionStoreErrorV1::Missing
        ))
    ));
    assert_eq!(f.signature_bytes()?, before);
    assert_eq!(f.native_bytes()?, native);
    f.task.session.stop().await
}

#[tokio::test]
async fn original_training_receipt_expiry_after_witnessed_claim_stays_pending_on_reopen()
-> anyhow::Result<()> {
    let expires_at = fixture::now() + 12;
    let mut f =
        ReceiptFixture::complete("training-receipt-expired-after-claim", expires_at).await?;
    let armed = Arc::new(AtomicBool::new(/*v*/ false));
    let delayed = Arc::new(AtomicBool::new(/*v*/ false));
    let mut owner = f.create(ExpiringClaimWitness {
        original: f.witness()?,
        expires_at,
        armed: Arc::clone(&armed),
        delayed: Arc::clone(&delayed),
    })?;
    let before = f.signature_bytes()?;
    let native = f.native_bytes()?;
    assert!(f.task.trust.is_current_at(fixture::now()));
    armed.store(/*val*/ true, Ordering::SeqCst);
    let result = owner.attest_original_completion(&mut f.native);
    assert!(delayed.load(Ordering::SeqCst));
    f.require_expired_distribution_with_live_generator()?;
    assert!(result.is_err());
    let record = owner.read_original_signature_record_for_test();
    assert!(
        matches!(&record, Err(LearningOriginalOwnerErrorV1::Pending)),
        "expired source completed a signature: {}",
        record.is_ok()
    );
    let pending = f.signature_bytes()?;
    assert_ne!(pending, before);
    assert_eq!(f.native_bytes()?, native);
    drop(owner);

    let mut reopened = OriginalCellQ24TrainingReceiptOwnerV1::recover(
        fixture::file(f.task.root.path(), "current-training-receipt")?,
        f.witness()?,
        f.config.clone(),
        SigningKey::from_bytes(&[1; 32]),
    )?;
    assert!(matches!(
        reopened.read_original_signature_record_for_test(),
        Err(LearningOriginalOwnerErrorV1::Pending)
    ));
    assert!(reopened.attest_original_completion(&mut f.native).is_err());
    assert!(reopened.readback(&mut f.native).is_err());
    assert_eq!(f.signature_bytes()?, pending);
    assert_eq!(f.native_bytes()?, native);
    f.task.session.stop().await
}

#[tokio::test]
async fn original_training_receipt_current_exact_retry_keeps_original_signature_and_files()
-> anyhow::Result<()> {
    let mut f = ReceiptFixture::complete(
        "training-receipt-current-exact-retry",
        fixture::now() + 3_600,
    )
    .await?;
    let mut owner = f.create(f.witness()?)?;
    let native = f.native_bytes()?;
    let first = owner.attest_original_completion(&mut f.native)?;
    let completed = f.signature_bytes()?;
    let record = owner.read_original_signature_record_for_test()?;
    assert_eq!(owner.attest_original_completion(&mut f.native)?, first);
    assert_eq!(owner.readback(&mut f.native)?, first);
    assert_eq!(owner.read_original_signature_record_for_test()?, record);
    assert_eq!(f.signature_bytes()?, completed);
    assert_eq!(f.native_bytes()?, native);
    f.task.session.stop().await
}
