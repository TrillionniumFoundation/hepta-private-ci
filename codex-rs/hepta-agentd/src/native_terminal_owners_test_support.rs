//! Shared qualification credentials and durable owners, independent of Agentd crate identity.
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Arc;

use codex_hepta_learning_artifacts::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

pub(crate) type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

pub(crate) fn now_ms() -> TestResult<u64> {
    Ok(u64::try_from(
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)?
            .as_millis(),
    )?)
}

pub(crate) fn id(value: &str) -> TestResult<StableId> {
    Ok(StableId::new(value)?)
}

pub(crate) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(crate) enum WitnessMode {
    Writable,
    ReadOnly,
}

pub(crate) struct Signing {
    pub now: u64,
    pub verifier: Arc<LearningEvidenceVerifierV1>,
    pub principals: Vec<AuthenticatedPrincipalV1>,
    keys: [SigningKey; 3],
}

impl Signing {
    pub fn sign(
        &self,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
    ) -> TestResult<SignedLearningEvidenceV1> {
        self.sign_until(role, payload, self.now + 30_000)
    }

    /// Sign a newly admitted operation without extending its principal's lifetime.
    pub fn sign_at(
        &self,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
        issued_at: u64,
    ) -> TestResult<SignedLearningEvidenceV1> {
        let index = match role {
            LearningEvidenceRoleV1::Generator => 0,
            LearningEvidenceRoleV1::Observer => 1,
            LearningEvidenceRoleV1::Evaluator => 2,
            _ => return Err("unsupported test role".into()),
        };
        let principal = &self.principals[index];
        principal.validate(issued_at)?;
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(&format!("native-evidence-{role:?}"))?,
            principal_id: principal.principal_id.clone(),
            role,
            trust_digest: self.verifier.trust_digest(),
            scope_digest: principal.scope_digest,
            objective_digest: self.verifier.objective_digest(),
            authority_epoch: principal.authority_epoch,
            issued_at,
            expires_at: issued_at.saturating_add(30_000).min(principal.expires_at),
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        evidence.signature = self.keys[index].sign(&evidence.signing_bytes()).to_bytes();
        Ok(evidence)
    }

    pub fn sign_until(
        &self,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
        expires_at: u64,
    ) -> TestResult<SignedLearningEvidenceV1> {
        let index = match role {
            LearningEvidenceRoleV1::Generator => 0,
            LearningEvidenceRoleV1::Observer => 1,
            LearningEvidenceRoleV1::Evaluator => 2,
            _ => return Err("unsupported test role".into()),
        };
        let principal = &self.principals[index];
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(&format!("native-evidence-{role:?}"))?,
            principal_id: principal.principal_id.clone(),
            role,
            trust_digest: self.verifier.trust_digest(),
            scope_digest: principal.scope_digest,
            objective_digest: self.verifier.objective_digest(),
            authority_epoch: principal.authority_epoch,
            issued_at: self.now - 50,
            expires_at,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        evidence.signature = self.keys[index].sign(&evidence.signing_bytes()).to_bytes();
        Ok(evidence)
    }
}

pub(crate) fn open_directory(path: &Path) -> std::io::Result<File> {
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(0x0200_0000 | 0x0020_0000)
            .open(path)
    }
    #[cfg(not(windows))]
    {
        File::open(path)
    }
}

pub(crate) fn learning(
    path: &Path,
    mode: WitnessMode,
    now: u64,
) -> TestResult<(LedgerWriter, Signing)> {
    learning_with_witness(path, now, |writable, witness_path| match mode {
        WitnessMode::Writable => Ok(writable),
        WitnessMode::ReadOnly => {
            let binding = writable.binding();
            drop(writable);
            Ok(LedgerWitnessStore::recover(
                File::open(witness_path)?,
                binding,
            )?)
        }
    })
}

pub(crate) fn learning_with_witness(
    path: &Path,
    now: u64,
    configure_witness: impl FnOnce(LedgerWitnessStore, &Path) -> TestResult<LedgerWitnessStore>,
) -> TestResult<(LedgerWriter, Signing)> {
    std::fs::create_dir(path)?;
    let keys = [
        SigningKey::from_bytes(&[11; 32]),
        SigningKey::from_bytes(&[22; 32]),
        SigningKey::from_bytes(&[33; 32]),
    ];
    let names = ["generator", "observer", "evaluator"];
    let roles = [
        LearningEvidenceRoleV1::Generator,
        LearningEvidenceRoleV1::Observer,
        LearningEvidenceRoleV1::Evaluator,
    ];
    let principals: Vec<_> = names
        .iter()
        .zip(&keys)
        .map(|(name, key)| {
            Ok(AuthenticatedPrincipalV1 {
                principal_id: id(name)?,
                credential_chain_digest: digest(&format!("{name}-credential")),
                signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                scope_digest: digest("native-scope"),
                authority_epoch: 7,
                authenticated_at: now - 1_000,
                expires_at: now + 60_000,
            })
        })
        .collect::<TestResult<Vec<_>>>()?;
    let trust = LearningEvidenceTrustV1 {
        scope_digest: digest("native-scope"),
        objective_digest: digest("native-objective"),
        authority_epoch: 7,
        signers: principals
            .iter()
            .zip(&keys)
            .zip(roles)
            .map(|((principal, key), role)| {
                Ok(TrustedLearningSignerV1 {
                    principal: principal.clone(),
                    controller_id: id(&format!("{}-controller", principal.principal_id.as_str()))?,
                    verifying_key: key.verifying_key().to_bytes(),
                    roles: vec![role],
                    revoked_at: None,
                })
            })
            .collect::<TestResult<Vec<_>>>()?,
    };
    let root_key = SigningKey::from_bytes(&[99; 32]);
    let root = LearningTrustRootV1 {
        root_id: id("native-learning-root")?,
        scope_digest: digest("native-scope"),
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: now - 10_000,
        expires_at: now + 120_000,
        revoked_at: None,
    };
    let mut distribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("native-learning-distribution")?,
            generation: 1,
            effective_at: now - 500,
            trust,
        },
        root_id: root.root_id.clone(),
        issued_at: now - 600,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    distribution.signature = root_key.sign(&distribution.signing_bytes()?).to_bytes();
    let activated = activate_learning_trust(&root, distribution, None, now)?;
    let verifier = Arc::new(activated.verifier().clone());
    let create = |name: &str| {
        OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(path.join(name))
    };
    let binding = digest("native-ledger-binding");
    let ledger = DurableLedger::create(create("ledger")?, binding, 64)?;
    let writable = LedgerWitnessStore::create(create("witness")?, binding)?;
    let witness = configure_witness(writable, &path.join("witness"))?;
    let parent = open_directory(path)?;
    let writer = LedgerWriter::from_durable(ledger, witness, activated, &parent, &parent)?;
    Ok((
        writer,
        Signing {
            now,
            verifier,
            principals,
            keys,
        },
    ))
}

pub(crate) fn artifact_owner(path: &Path, now: u64) -> TestResult<LearningArtifactOwnerService> {
    std::fs::create_dir(path)?;
    let key = SigningKey::from_bytes(&[9; 32]);
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
        authority_domain_id: id("native-dataset-authority")?,
        registry_id: id("native-withdrawals")?,
        scope_id: id("native-scope")?,
    });
    let scope = withdrawals.scope_digest().ok_or("withdrawal scope")?;
    let signer = TrustedArtifactSignerV1 {
        signer_id: id("native-artifact-authority")?,
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: now - 1_000,
        expires_at: now + 120_000,
        revoked_at: None,
    };
    let trust = ArtifactOwnerTrustV1 {
        registry_id: id("native-artifacts")?,
        withdrawal_scope_digest: scope,
        minimum_registry_generation: Generation::new(1)?,
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer],
    };
    let mut writer_lease = SignedArtifactWriterLeaseV1 {
        lease_id: id("native-writer-lease")?,
        producer_id: id("native-cell-producer")?,
        registry_id: trust.registry_id.clone(),
        withdrawal_scope_digest: scope,
        signer_id: id("native-artifact-authority")?,
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: now - 100,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    writer_lease.signature = key.sign(&writer_lease.signing_bytes()).to_bytes();
    Ok(LearningArtifactOwnerService::open(
        LearningArtifactOwnerServiceConfigV1 {
            root: path.to_path_buf(),
            trust,
            writer_lease,
            required_current_head: None,
            withdrawal_registry: withdrawals,
            storage_binding: digest("native-artifact-binding"),
            now,
        },
    )?)
}

pub(crate) fn decision(name: &str) -> TestResult<ProductionDecisionV2> {
    let candidates = vec![id("read")?, id("abstain")?];
    Ok(ProductionDecisionV2 {
        record_id: id(&format!("{name}.decision"))?,
        episode_id: id(&format!("{name}.episode"))?,
        run_snapshot_digest: digest("native-run-snapshot"),
        objective_digest: digest("native-objective"),
        policy_digest: digest("native-policy"),
        candidate_ids: candidates.clone(),
        selected_candidate_id: id("read")?,
        selected_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompletenessReceiptV1 {
            set_id: id(&format!("{name}.candidate-set"))?,
            state_digest: digest("native-state"),
            generator_id: id("generator")?,
            generator_code_digest: digest("native-generator-code"),
            grammar_digest: digest("native-grammar"),
            hard_filter_digest: digest("native-hard-filter"),
            truncation_digest: digest("native-truncation"),
            candidates_digest: candidate_ids_digest_v2(&candidates),
            candidate_count: 2,
            omitted_count_bound: 0,
            canonical_order_digest: candidate_order_digest_v2(&candidates),
            complete_for_generator: true,
        },
        support_digest: digest("original-production-support"),
    })
}
