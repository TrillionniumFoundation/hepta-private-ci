//! The original qualification registry writer, reused across the two candidates.
//! New immutable files do not activate the next model in the running Fleet.
use std::fs::File;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_contracts::AgentId;
use codex_hepta_intelligence_eval::VerifiedSelfEvolutionSelectionV1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::Value;
use serde_json::json;

use super::TestResult;
use super::evaluation;
use super::evaluation_owners;
use super::wire;
use super::wire::Wire;
use codex_hepta_agentd::CurrentCognitiveRegistry;
use codex_hepta_agentd::PinnedCognitiveRanker;

#[derive(Clone)]
pub(super) struct Published {
    pub prefix: String,
    pub receipt: RegistrySnapshotReceipt,
    pub manifest: ArtifactManifest,
    pub pin: TabularPayloadPinV1,
    pub trust: ArtifactOwnerTrustV1,
    pub signed: SignedCurrentArtifactHeadV1,
    pub requirement: RegistryHeadRequirementV1,
}

impl Published {
    pub fn wire(&self) -> Value {
        json!({"prefix":self.prefix, "receipt":self.receipt.wire(), "manifest":self.manifest.wire(), "pin":self.pin.wire(), "trust":self.trust.wire(), "signed":self.signed.wire(), "requirement":self.requirement.wire()})
    }
    pub fn read(value: &Value) -> TestResult<Self> {
        let fields = wire::exact(
            value,
            &[
                "prefix",
                "receipt",
                "manifest",
                "pin",
                "trust",
                "signed",
                "requirement",
            ],
        )?;
        let prefix = String::read(&fields["prefix"])?;
        if !matches!(prefix.as_str(), "seed" | "next") {
            return Err("unknown immutable registry version".into());
        }
        Ok(Self {
            prefix,
            receipt: RegistrySnapshotReceipt::read(&fields["receipt"])?,
            manifest: ArtifactManifest::read(&fields["manifest"])?,
            pin: TabularPayloadPinV1::read(&fields["pin"])?,
            trust: ArtifactOwnerTrustV1::read(&fields["trust"])?,
            signed: SignedCurrentArtifactHeadV1::read(&fields["signed"])?,
            requirement: RegistryHeadRequirementV1::read(&fields["requirement"])?,
        })
    }
    pub fn snapshot(&self, root: &Path) -> PathBuf {
        root.join(format!("{}-registry-snapshot", self.prefix))
    }
    pub fn payload(&self, root: &Path) -> PathBuf {
        root.join(format!("{}-ranker-payload", self.prefix))
    }
    pub fn current(&self, root: &Path) -> PathBuf {
        root.join(format!("{}-CURRENT", self.prefix))
    }
}

struct CurrentView {
    snapshot: PathBuf,
    current: PathBuf,
    publication: Published,
    signed_bytes: Vec<u8>,
    verifier: ArtifactOwnerVerifierV1,
}
impl CurrentCognitiveRegistry for CurrentView {
    fn current(&self) -> Result<VerifiedCurrentRegistryViewV1, String> {
        if std::fs::read(&self.current).map_err(|error| error.to_string())? != self.signed_bytes {
            return Err("original signed CURRENT changed".into());
        }
        let mut requirement = self.publication.requirement.clone();
        requirement.now = evaluation::clock()
            .map_err(|error| error.to_string())?
            .ledger_unix_millis();
        self.verifier
            .verify_current_registry_view(
                File::open(&self.snapshot).map_err(|error| error.to_string())?,
                self.publication.receipt,
                &self.publication.signed,
                &requirement,
            )
            .map_err(|error| error.to_string())
    }
}

fn manifest(
    model: &TabularOperatorArtifactV1,
    predecessor: Option<codex_hepta_types::StableId>,
) -> TestResult<ArtifactManifest> {
    let bytes = encode_tabular_payload_v1(model)?;
    Ok(ArtifactManifest {
        artifact_id: model.artifact_id.clone(),
        kind: ArtifactKind::Policy,
        generation: model.generation,
        predecessor_id: predecessor,
        content_digest: Digest32::of_bytes(&bytes),
        objective_digest: model.objective_digest,
        support_digest: model.dataset_digest,
        producer_id: model.producer_id.clone(),
        compatibility_digest: evaluation_owners::digest("ranker-consumer-v1"),
        encoded_size_bytes: bytes.len().try_into()?,
    })
}

fn finish(
    root: &Path,
    prefix: &str,
    registry: &ArtifactRegistry,
    model: &TabularOperatorArtifactV1,
    manifest: ArtifactManifest,
    predecessor_head: Digest32,
) -> TestResult<Published> {
    let payload = encode_tabular_payload_v1(model)?;
    write_candidate_payload(
        CreateOnlyArtifactFile::create(root.join(format!("{prefix}-ranker-payload")))?,
        registry,
        &manifest.artifact_id,
        &payload,
    )?;
    let receipt = write_registry_snapshot(
        CreateOnlyArtifactFile::create(root.join(format!("{prefix}-registry-snapshot")))?,
        registry,
        evaluation_owners::digest("same-domain-existing-registry-binding"),
    )?;
    let now = evaluation::clock()?.ledger_unix_millis();
    let key = SigningKey::from_bytes(&[23; 32]);
    let signer_id = evaluation_owners::id("evaluated-read-ranker-current-signer")?;
    let registry_id = evaluation_owners::id("evaluated-read-ranker-registry")?;
    let scope = evaluation_owners::digest("evaluated-read-ranker-current-scope");
    let signer = TrustedArtifactSignerV1 {
        signer_id: signer_id.clone(),
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 10,
        valid_from: now - 1_000,
        expires_at: now + 600_000,
        revoked_at: None,
    };
    let trust = ArtifactOwnerTrustV1 {
        registry_id: registry_id.clone(),
        withdrawal_scope_digest: scope,
        minimum_registry_generation: Generation::new(1)?,
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer],
    };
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
            expires_at: now + 600_000,
        },
        signature: [0; 64],
    };
    signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
    let mut bytes = signed.signing_bytes();
    bytes.extend_from_slice(&signed.signature);
    use std::io::Write;
    let mut current = std::fs::OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(root.join(format!("{prefix}-CURRENT")))?;
    current.write_all(&bytes)?;
    current.sync_all()?;
    File::open(root)?.sync_all()?;
    let publication = Published {
        prefix: prefix.into(),
        receipt,
        manifest,
        pin: evaluation::pin(model)?,
        trust,
        signed,
        requirement: RegistryHeadRequirementV1 {
            registry_id,
            minimum_generation: generation,
            expected_predecessor_head_digest: predecessor_head,
            minimum_authority_epoch: 1,
            now,
        },
    };
    current_view(root, &publication)?.current()?;
    Ok(publication)
}

pub(super) fn publish_seed(
    root: &Path,
    baseline: &TabularOperatorArtifactV1,
    candidate: &TabularOperatorArtifactV1,
) -> TestResult<Published> {
    let mut registry = ArtifactRegistry::new();
    let baseline_manifest = manifest(baseline, None)?;
    registry.append(ArtifactEvent::Register {
        event_id: evaluation_owners::id("same-domain-register-baseline")?,
        manifest: baseline_manifest.clone(),
    })?;
    write_candidate_payload(
        CreateOnlyArtifactFile::create(root.join("baseline-payload"))?,
        &registry,
        &baseline_manifest.artifact_id,
        &encode_tabular_payload_v1(baseline)?,
    )?;
    let prior = registry.snapshot().head_digest;
    let candidate_manifest = manifest(candidate, Some(baseline.artifact_id.clone()))?;
    registry.append(ArtifactEvent::Register {
        event_id: evaluation_owners::id("same-domain-register-seed")?,
        manifest: candidate_manifest.clone(),
    })?;
    finish(
        root,
        "seed",
        &registry,
        candidate,
        candidate_manifest,
        prior,
    )
}

pub(super) fn publish_next(
    root: &Path,
    seed: &Published,
    candidate: &TabularOperatorArtifactV1,
) -> TestResult<Published> {
    // The prior writer finished before the Fleet starts. Reopen that exact
    // immutable registry; no concurrent or shadow registry is introduced.
    let mut registry = read_registry_snapshot(File::open(seed.snapshot(root))?, seed.receipt)?;
    let prior = registry.snapshot().head_digest;
    let next_manifest = manifest(candidate, Some(seed.manifest.artifact_id.clone()))?;
    registry.append(ArtifactEvent::Register {
        event_id: evaluation_owners::id("same-domain-register-next")?,
        manifest: next_manifest.clone(),
    })?;
    finish(root, "next", &registry, candidate, next_manifest, prior)
}

pub(super) fn current_view(
    root: &Path,
    publication: &Published,
) -> TestResult<Arc<dyn CurrentCognitiveRegistry>> {
    let mut signed_bytes = publication.signed.signing_bytes();
    signed_bytes.extend_from_slice(&publication.signed.signature);
    let verifier = ArtifactOwnerVerifierV1::new(publication.trust.clone())?;
    let value = Arc::new(CurrentView {
        snapshot: publication.snapshot(root),
        current: publication.current(root),
        publication: publication.clone(),
        signed_bytes,
        verifier,
    });
    value.current()?;
    Ok(value)
}

pub(super) fn load(
    root: &Path,
    publication: &Published,
    owner: AgentId,
    generation: u64,
    selected: &VerifiedSelfEvolutionSelectionV1,
) -> TestResult<Arc<PinnedCognitiveRanker>> {
    Ok(Arc::new(PinnedCognitiveRanker::load_evaluated(
        owner,
        generation,
        File::open(publication.snapshot(root))?,
        File::open(publication.payload(root))?,
        PinnedCandidateSpec {
            registry_receipt: publication.receipt,
            manifest: publication.manifest.clone(),
        },
        publication.pin.clone(),
        current_view(root, publication)?,
        selected,
    )?))
}
