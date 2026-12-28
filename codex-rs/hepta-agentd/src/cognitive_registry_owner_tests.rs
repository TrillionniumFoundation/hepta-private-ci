//! Exercise the production Agentd registry adapter against the existing owner.

use std::sync::Arc;
use std::time::SystemTime;

use codex_hepta_intelligence_eval::SelfEvolutionSelectionClockV1;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactOwnerCurrentReaderV1;
use codex_hepta_learning_artifacts::ArtifactOwnerTrustV1;
use codex_hepta_learning_artifacts::ArtifactPublicationPhaseV1;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_learning_artifacts::DatasetWithdrawalRegistry;
use codex_hepta_learning_artifacts::DatasetWithdrawalScopeV1;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::LearningArtifactOwnerHost;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::RegistryHeadWitnessV1;
use codex_hepta_learning_artifacts::SignedArtifactWriterLeaseV1;
use codex_hepta_learning_artifacts::SignedCurrentArtifactHeadV1;
use codex_hepta_learning_artifacts::TrustedArtifactSignerV1;
use codex_hepta_learning_artifacts::admit_manifest_at_withdrawal_head_v3;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::CurrentCognitiveRegistry;

type TestResult<T> = Result<T, Box<dyn std::error::Error>>;

fn id(value: &str) -> TestResult<StableId> {
    Ok(StableId::new(value.to_owned())?)
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

struct OwnerFixture {
    key: SigningKey,
    now: u64,
    trust: ArtifactOwnerTrustV1,
    lease: SignedArtifactWriterLeaseV1,
    withdrawals: DatasetWithdrawalRegistry,
}

impl OwnerFixture {
    fn new() -> TestResult<Self> {
        let key = SigningKey::from_bytes(&[7_u8; 32]);
        let now = SelfEvolutionSelectionClockV1::from_system_time(SystemTime::now())?
            .ledger_unix_millis();
        let scope = DatasetWithdrawalScopeV1 {
            authority_domain_id: id("agentd-clock-dataset-authority")?,
            registry_id: id("agentd-clock-withdrawals")?,
            scope_id: id("agentd-clock-scope")?,
        };
        let signer = TrustedArtifactSignerV1 {
            signer_id: id("agentd-clock-authority")?,
            verifying_key: key.verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 10,
            valid_from: now - 1_000,
            expires_at: now + 600_000,
            revoked_at: None,
        };
        let trust = ArtifactOwnerTrustV1 {
            registry_id: id("agentd-clock-artifacts")?,
            withdrawal_scope_digest: scope.digest(),
            minimum_registry_generation: Generation::new(1)?,
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer],
        };
        let mut lease = SignedArtifactWriterLeaseV1 {
            lease_id: id("agentd-clock-lease")?,
            producer_id: id("agentd-clock-trainer")?,
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: scope.digest(),
            signer_id: id("agentd-clock-authority")?,
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            authority_epoch: 1,
            lease_generation: 1,
            issued_at: now,
            expires_at: now + 600_000,
            signature: [0; 64],
        };
        lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
        Ok(Self {
            key,
            now,
            trust,
            lease,
            withdrawals: DatasetWithdrawalRegistry::new_scoped(scope),
        })
    }

    fn publish(
        &self,
        owner: &LearningArtifactOwnerHost,
        prior: &ArtifactRegistry,
        number: u64,
    ) -> TestResult<(ArtifactRegistry, SignedCurrentArtifactHeadV1)> {
        let manifest = LearningArtifactManifestV2 {
            artifact_id: id(&format!("agentd-clock-candidate-{number}"))?,
            kind: ArtifactKind::Model,
            generation: Generation::new(number)?,
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: vec![digest("dataset")],
            lineage_digests: vec![digest("lineage")],
            predecessor_ids: if number == 1 {
                Vec::new()
            } else {
                vec![id(&format!("agentd-clock-candidate-{}", number - 1))?]
            },
            rollback_predecessor: None,
            bytes_digest: digest("payload"),
            encoded_size_bytes: 7,
            training_code_digest: digest("code"),
            runtime_tuple_digest: digest("runtime"),
            device_profile_digest: digest("device"),
            objective_class_digest: digest("objective"),
            compatibility_digest: digest("compatibility"),
            schema_profile_digest: digest("schema"),
            normalization_digest: digest("normalization"),
            producer_id: self.lease.producer_id.clone(),
            created_at: self.now,
            expires_at: self.now + 600_000,
        };
        let admission = admit_manifest_at_withdrawal_head_v3(
            &self.withdrawals,
            self.withdrawals.head_digest(),
            manifest,
            self.now,
        )?;
        let prior_head = prior.snapshot().head_digest;
        let mut transaction = owner.begin_publication(
            id(&format!("agentd-clock-publication-{number}"))?,
            admission,
            &self.withdrawals,
            prior,
            prior_head,
            self.now,
        )?;
        let mut registry = prior.clone();
        owner.stage_compatibility_registration(&transaction, &mut registry, self.now)?;
        owner.ensure_payload_durable(&mut transaction, &registry, b"payload", self.now)?;
        owner.ensure_registry_durable(
            &mut transaction,
            &registry,
            &self.withdrawals,
            digest("agentd-clock-binding"),
            self.now,
        )?;
        let mut signed = SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: self.trust.withdrawal_scope_digest,
            binding: digest("agentd-clock-binding"),
            witness: RegistryHeadWitnessV1 {
                registry_id: self.trust.registry_id.clone(),
                generation: Generation::new(number)?,
                head_digest: registry.snapshot().head_digest,
                predecessor_head_digest: prior_head,
                authority_epoch: 1,
                signer_id: self.lease.signer_id.clone(),
                signing_key_digest: self.lease.signing_key_digest,
                issued_at: self.now,
                expires_at: self.now + 600_000,
            },
            signature: [0; 64],
        };
        signed.signature = self.key.sign(&signed.signing_bytes()).to_bytes();
        owner.ensure_witness_durable(&mut transaction, &signed, &self.withdrawals, self.now)?;
        owner.acknowledge(&mut transaction, &self.withdrawals, self.now)?;
        assert_eq!(
            transaction.phase(),
            ArtifactPublicationPhaseV1::Acknowledged
        );
        Ok((registry, signed))
    }
}

#[test]
fn actual_owner_current_registry_adapter_uses_ledger_clock_and_refreshes_publication()
-> TestResult<()> {
    let directory = tempfile::tempdir()?;
    let fixture = OwnerFixture::new()?;
    let owner = LearningArtifactOwnerHost::open(
        directory.path(),
        fixture.trust.clone(),
        fixture.lease.clone(),
        fixture.now,
    )?;
    let (first, floor) = fixture.publish(&owner, &ArtifactRegistry::new(), 1)?;
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        directory.path(),
        fixture.trust.clone(),
        floor,
        fixture.now,
    )?;
    let current: Arc<dyn CurrentCognitiveRegistry> = Arc::new(reader);
    let first_view = current.current()?;
    assert_eq!(first_view.receipt().records, 1);
    assert_eq!(
        first_view.receipt().head_digest,
        first.snapshot().head_digest
    );

    let (second, _) = fixture.publish(&owner, &first, 2)?;
    let second_view = current.current()?;
    assert_eq!(second_view.receipt().records, 2);
    assert_eq!(
        second_view.receipt().head_digest,
        second.snapshot().head_digest
    );
    assert!(
        second_view
            .registry()
            .is_eligible(&id("agentd-clock-candidate-2")?)
    );
    assert_eq!(first_view.receipt().records, 1);
    Ok(())
}
