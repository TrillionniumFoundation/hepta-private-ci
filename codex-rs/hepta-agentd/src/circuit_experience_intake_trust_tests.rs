//! Real Source and durable writer fixtures with independently bounded trust.

use super::*;

use std::fs::File;
use std::fs::OpenOptions;

use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::LearningTrustDistributionV1;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_learning_ledger::activate_learning_trust;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

struct TrustFixture {
    writer: LedgerWriter,
    // Test-only signature/credential check; never supplied to the writer.
    role_verifier: LearningEvidenceVerifierV1,
    _directory: tempfile::TempDir,
}

impl TrustFixture {
    fn new(root_expires_at: u64, distribution_expires_at: u64) -> anyhow::Result<Self> {
        let directory = tempfile::tempdir()?;
        let file = |name| {
            OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .open(directory.path().join(name))
        };
        let ledger = DurableLedger::create(
            file("ledger")?,
            d("experience-trust-window"),
            /*max_records*/ 32,
        )?;
        let witness = LedgerWitnessStore::create(file("witness")?, d("experience-trust-window"))?;
        let root_key = SigningKey::from_bytes(&[99; 32]);
        let root = LearningTrustRootV1 {
            root_id: id("root"),
            scope_digest: d("scope"),
            verifying_key: root_key.verifying_key().to_bytes(),
            valid_from: 0,
            expires_at: root_expires_at,
            revoked_at: None,
        };
        let mut signed = SignedLearningTrustDistributionV1 {
            distribution: LearningTrustDistributionV1 {
                distribution_id: id("experience-trust"),
                generation: 1,
                effective_at: 20,
                trust: LearningEvidenceTrustV1 {
                    scope_digest: d("scope"),
                    objective_digest: d("objective"),
                    authority_epoch: 1,
                    signers: [
                        LearningEvidenceRoleV1::Generator,
                        LearningEvidenceRoleV1::Observer,
                    ]
                    .into_iter()
                    .map(ledger::trusted)
                    .collect(),
                },
            },
            root_id: root.root_id.clone(),
            issued_at: 15,
            expires_at: distribution_expires_at,
            signature: [0; 64],
        };
        signed.signature = root_key.sign(&signed.signing_bytes()?).to_bytes();
        let role_verifier = LearningEvidenceVerifierV1::new(signed.distribution.trust.clone())?;
        let trust =
            activate_learning_trust(&root, signed, /*previous*/ None, /*now*/ 50)?;
        let directory_handle = File::open(directory.path())?;
        let writer = LedgerWriter::from_durable(
            ledger,
            witness,
            trust,
            &directory_handle,
            &directory_handle,
        )?;
        Ok(Self {
            writer,
            role_verifier,
            _directory: directory,
        })
    }

    fn bytes(&mut self) -> anyhow::Result<[Vec<u8>; 2]> {
        const MAXIMUM_FILE_BYTES: u64 = 8 * 1024 * 1024;
        Ok(self.writer.qualification_file_bytes(MAXIMUM_FILE_BYTES)?)
    }
}

fn verify_role_evidence_at_expiry(
    fixture: &TrustFixture,
    request: &OriginalCircuitExperienceRequestV1,
) -> anyhow::Result<()> {
    assert!(matches!(
        fixture.writer.verifier().require_current(/*now*/ 60),
        Err(SignedEvidenceError::ValidityWindow)
    ));
    // Both signatures and their enrolled principals remain current at 60.
    // Check that property against the identical host-owned role trust alone;
    // the writer's activated verifier must reject the expired distribution.
    assert_eq!(
        fixture.role_verifier.trust_digest(),
        fixture.writer.verifier().trust_digest()
    );
    let decision_payload = decision_signing_payload_v2(&request.decision)?;
    let outcome_payload = outcome_signing_payload_v2(&request.outcome);
    for (role, evidence, payload) in [
        (
            LearningEvidenceRoleV1::Generator,
            &request.decision_evidence,
            &decision_payload,
        ),
        (
            LearningEvidenceRoleV1::Observer,
            &request.outcome_evidence,
            &outcome_payload,
        ),
    ] {
        fixture
            .role_verifier
            .verify(role, evidence, payload, /*now*/ 60)?;
        assert!(matches!(
            fixture
                .writer
                .verifier()
                .verify(role, evidence, payload, /*now*/ 60),
            Err(SignedEvidenceError::ValidityWindow)
        ));
    }
    Ok(())
}

#[tokio::test]
async fn expired_root_or_distribution_is_rejected_at_the_first_clock_without_writes()
-> anyhow::Result<()> {
    // Activation requires distribution expiry <= root expiry. The second case
    // exercises that root-bound limit; it never constructs an invalid bundle
    // whose distribution outlives its root.
    for (root_expires_at, distribution_expires_at) in [(100, 60), (60, 60)] {
        let root = tempfile::tempdir()?;
        let mut fixture = TrustFixture::new(root_expires_at, distribution_expires_at)?;
        let (_, bundle) = source::model(root.path())?;
        let identity = crate::circuit_task::source_test_support::identity(root.path())?;
        let run = circuit_learning_run_id_v1(&fixture.writer, &identity.agent_id, &id("episode"))?;
        let (identity, original) =
            source::completed(root.path(), &bundle, &run, &source::observation([0, 0])).await?;
        let source = original.readback();
        let request = request(
            &fixture.writer,
            &source.read_run_publication(&identity, &run)?,
        )?;
        verify_role_evidence_at_expiry(&fixture, &request)?;
        fixture.writer.ensure_current_trust(/*now*/ 59)?;
        let bytes = fixture.bytes()?;
        let snapshot = fixture.writer.read_current_durable_snapshot()?;
        let frontier = fixture.writer.witness_frontier()?;
        let mut calls = 0;
        let result = append_with_clock(&source, &identity, &mut fixture.writer, &request, || {
            calls += 1;
            Ok(60)
        });
        assert!(matches!(
            result,
            Err(Error::Ledger(ProductionLedgerError::Binding(
                "learning trust is not current"
            )))
        ));
        assert_eq!(calls, 1);
        assert_eq!(fixture.writer.read_current_durable_snapshot()?, snapshot);
        assert_eq!(fixture.writer.witness_frontier()?, frontier);
        assert_eq!(fixture.bytes()?, bytes);
    }
    Ok(())
}

#[tokio::test]
async fn root_or_distribution_expiry_after_outcome_does_not_acknowledge_the_committed_pair()
-> anyhow::Result<()> {
    for (root_expires_at, distribution_expires_at) in [(100, 60), (60, 60)] {
        let root = tempfile::tempdir()?;
        let mut fixture = TrustFixture::new(root_expires_at, distribution_expires_at)?;
        let (_, bundle) = source::model(root.path())?;
        let identity = crate::circuit_task::source_test_support::identity(root.path())?;
        let run = circuit_learning_run_id_v1(&fixture.writer, &identity.agent_id, &id("episode"))?;
        let (identity, original) =
            source::completed(root.path(), &bundle, &run, &source::observation([0, 0])).await?;
        let source = original.readback();
        let request = request(
            &fixture.writer,
            &source.read_run_publication(&identity, &run)?,
        )?;
        verify_role_evidence_at_expiry(&fixture, &request)?;
        let mut times = [50, 50, 50, 60].into_iter();
        let result = append_with_clock(&source, &identity, &mut fixture.writer, &request, || {
            times
                .next()
                .ok_or(Error::Binding("unexpected extra clock sample"))
        });
        assert!(matches!(
            result,
            Err(Error::Ledger(ProductionLedgerError::Binding(
                "learning trust is not current"
            )))
        ));
        assert_eq!(times.next(), None);
        let snapshot = fixture.writer.read_current_durable_snapshot()?;
        assert_eq!(snapshot.records().len(), 2);
        let frontier = fixture.writer.witness_frontier()?;
        assert_eq!(frontier.anchor.sequence, 2);
        let bytes = fixture.bytes()?;
        assert!(matches!(
            append_with_clock(&source, &identity, &mut fixture.writer, &request, || Ok(60)),
            Err(Error::Ledger(ProductionLedgerError::Binding(
                "learning trust is not current"
            )))
        ));
        assert_eq!(fixture.writer.read_current_durable_snapshot()?, snapshot);
        assert_eq!(fixture.writer.witness_frontier()?, frontier);
        assert_eq!(fixture.bytes()?, bytes);
    }
    Ok(())
}
