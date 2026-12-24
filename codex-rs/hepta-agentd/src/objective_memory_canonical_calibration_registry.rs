//! Original signed CURRENT and learning-trust readers over real fixture files.
//! Only this test fixture publishes; runtime consumers retain read capabilities.
use super::TestResult;
use super::artifacts::EvaluationArtifact;
use super::evaluation::clock;
use super::signing;
use crate::CurrentCognitiveRegistry;
use crate::CurrentCognitiveSelectionTrust;
use codex_hepta_learning_artifacts::*;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_learning_ledger::activate_learning_trust;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

pub(super) struct RegistryFixture {
    pub registry: ArtifactRegistry,
    pub snapshot: PathBuf,
    pub receipt: RegistrySnapshotReceipt,
    pub raw_spec: PinnedCandidateSpec,
    pub value_spec: PinnedCandidateSpec,
    pub raw_payload: PathBuf,
    pub value_payload: PathBuf,
    pub current: Arc<dyn CurrentCognitiveRegistry>,
}

struct CurrentView {
    snapshot: PathBuf,
    current: PathBuf,
    receipt: RegistrySnapshotReceipt,
    signed: SignedCurrentArtifactHeadV1,
    signed_bytes: Vec<u8>,
    verifier: ArtifactOwnerVerifierV1,
    requirement: RegistryHeadRequirementV1,
}

impl CurrentCognitiveRegistry for CurrentView {
    fn current(&self) -> Result<VerifiedCurrentRegistryViewV1, String> {
        if std::fs::read(&self.current).map_err(|error| error.to_string())? != self.signed_bytes {
            return Err("original qualification CURRENT changed or retired".into());
        }
        let mut requirement = self.requirement.clone();
        requirement.now = clock()
            .map_err(|error| error.to_string())?
            .ledger_unix_millis();
        self.verifier
            .verify_current_registry_view(
                File::open(&self.snapshot).map_err(|error| error.to_string())?,
                self.receipt,
                &self.signed,
                &requirement,
            )
            .map_err(|error| error.to_string())
    }
}

fn save(path: &Path, bytes: &[u8]) -> TestResult<()> {
    let mut file = OpenOptions::new().create_new(true).write(true).open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    Ok(())
}

fn manifest(
    artifact: &EvaluationArtifact,
    predecessor: Option<codex_hepta_types::StableId>,
) -> TestResult<ArtifactManifest> {
    Ok(ArtifactManifest {
        artifact_id: artifact.artifact_id.clone(),
        kind: if artifact.calibration.is_some() {
            ArtifactKind::Parameters
        } else {
            ArtifactKind::Policy
        },
        generation: artifact.generation,
        predecessor_id: predecessor,
        content_digest: Digest32::of_bytes(&artifact.bytes),
        objective_digest: artifact.objective_digest,
        support_digest: artifact.dataset_digest,
        producer_id: signing::id("canonical-memory-functional-trainer"),
        compatibility_digest: artifact.semantics(),
        encoded_size_bytes: artifact.bytes.len().try_into()?,
    })
}

pub(super) fn publish(
    root: &Path,
    raw_baseline: &EvaluationArtifact,
    raw_candidate: &EvaluationArtifact,
    value_baseline: &EvaluationArtifact,
    value_candidate: &EvaluationArtifact,
    scope: Digest32,
) -> TestResult<RegistryFixture> {
    std::fs::create_dir(root)?;
    let mut registry = ArtifactRegistry::new();
    let mut manifests = Vec::new();
    let mut predecessor_head = Digest32::ZERO;
    for (name, artifact, predecessor) in [
        ("raw-baseline", raw_baseline, None),
        (
            "raw-candidate",
            raw_candidate,
            Some(raw_baseline.artifact_id.clone()),
        ),
        ("value-baseline", value_baseline, None),
        (
            "value-candidate",
            value_candidate,
            Some(value_baseline.artifact_id.clone()),
        ),
    ] {
        predecessor_head = registry.snapshot().head_digest;
        let manifest = manifest(artifact, predecessor)?;
        registry.append(ArtifactEvent::Register {
            event_id: signing::id(&format!("register-{name}")),
            manifest: manifest.clone(),
        })?;
        write_candidate_payload(
            CreateOnlyArtifactFile::create(root.join(name))?,
            &registry,
            &manifest.artifact_id,
            &artifact.bytes,
        )?;
        manifests.push(manifest);
    }
    let snapshot = root.join("snapshot");
    let receipt = write_registry_snapshot(
        CreateOnlyArtifactFile::create(&snapshot)?,
        &registry,
        signing::digest("qualification.canonical-memory-registry-binding.v1"),
    )?;
    let now = clock()?.ledger_unix_millis();
    let key = SigningKey::from_bytes(&[23; 32]);
    let signer_id = signing::id("canonical-memory-current-signer");
    let registry_id = signing::id("canonical-memory-qualified-registry");
    let signer = TrustedArtifactSignerV1 {
        signer_id: signer_id.clone(),
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 10,
        valid_from: now.checked_sub(1_000).ok_or("CURRENT start clock")?,
        expires_at: now.checked_add(600_000).ok_or("CURRENT end clock")?,
        revoked_at: None,
    };
    let verifier = ArtifactOwnerVerifierV1::new(ArtifactOwnerTrustV1 {
        registry_id: registry_id.clone(),
        withdrawal_scope_digest: scope,
        minimum_registry_generation: Generation::new(1)?,
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer],
    })?;
    let generation = Generation::new(receipt.records.try_into()?)?;
    let mut signed = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: scope,
        binding: receipt.binding,
        witness: RegistryHeadWitnessV1 {
            registry_id: registry_id.clone(),
            generation,
            head_digest: receipt.head_digest,
            predecessor_head_digest: predecessor_head,
            authority_epoch: 1,
            signer_id,
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: now,
            expires_at: now.checked_add(600_000).ok_or("CURRENT expiry")?,
        },
        signature: [0; 64],
    };
    signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
    let mut signed_bytes = signed.signing_bytes();
    signed_bytes.extend_from_slice(&signed.signature);
    let current_path = root.join("CURRENT");
    save(&current_path, &signed_bytes)?;
    File::open(root)?.sync_all()?;
    let current: Arc<dyn CurrentCognitiveRegistry> = Arc::new(CurrentView {
        snapshot: snapshot.clone(),
        current: current_path,
        receipt,
        signed,
        signed_bytes,
        verifier,
        requirement: RegistryHeadRequirementV1 {
            registry_id,
            minimum_generation: generation,
            expected_predecessor_head_digest: predecessor_head,
            minimum_authority_epoch: 1,
            now,
        },
    });
    current.current()?;
    Ok(RegistryFixture {
        registry,
        snapshot,
        receipt,
        raw_spec: PinnedCandidateSpec {
            registry_receipt: receipt,
            manifest: manifests[1].clone(),
        },
        value_spec: PinnedCandidateSpec {
            registry_receipt: receipt,
            manifest: manifests[3].clone(),
        },
        raw_payload: root.join("raw-candidate"),
        value_payload: root.join("value-candidate"),
        current,
    })
}

struct SelectionCurrent {
    path: PathBuf,
    bytes: Vec<u8>,
    root: LearningTrustRootV1,
    distribution: SignedLearningTrustDistributionV1,
}

impl CurrentCognitiveSelectionTrust for SelectionCurrent {
    fn current(&self) -> Result<ActivatedLearningTrustV1, String> {
        if std::fs::read(&self.path).map_err(|error| error.to_string())? != self.bytes {
            return Err("original qualification selector CURRENT changed or retired".into());
        }
        // Re-authenticate the original distribution at the actual post-read clock.
        activate_learning_trust(
            &self.root,
            self.distribution.clone(),
            None,
            clock()
                .map_err(|error| error.to_string())?
                .evidence_unix_micros(),
        )
        .map_err(|error| error.to_string())
    }
}

pub(super) fn selection_current(
    path: &Path,
    signing: &signing::Signing,
) -> TestResult<Arc<dyn CurrentCognitiveSelectionTrust>> {
    let mut bytes = signing.distribution.signing_bytes()?;
    bytes.extend_from_slice(&signing.distribution.signature);
    save(path, &bytes)?;
    let current: Arc<dyn CurrentCognitiveSelectionTrust> = Arc::new(SelectionCurrent {
        path: path.to_owned(),
        bytes,
        root: signing.root.clone(),
        distribution: signing.distribution.clone(),
    });
    current.current()?;
    Ok(current)
}
