//! Existing independently signed selection and pinned artifact loader.
//! Keys and metadata are qualification fixtures, not deployed credentials.

use std::fs::File;

use codex_hepta_infer_worker_host::LoadedSequenceHeadV1;
use codex_hepta_learning_artifacts as artifacts;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::super::native;
use super::super::publication::PublishedContextArtifact;

pub(super) type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

pub(super) struct IndependentSelectionFixture {
    pub signed: artifacts::SignedArtifactSelectionV1,
    pub trust: artifacts::ArtifactSelectionTrustV1,
    pub owner_trust: artifacts::ArtifactOwnerTrustV1,
}

impl IndependentSelectionFixture {
    pub(super) fn new(fixture: &native::Fixture, published: &PublishedContextArtifact) -> Self {
        let now = native::owners::now_ms().expect("independent selector clock");
        let owner = &fixture
            .owner
            .as_ref()
            .expect("native artifact owner")
            .artifacts;
        let current = owner
            .current_registry_view(now)
            .expect("actual published CURRENT");
        owner
            .revalidate_current_registry_view(&current, now)
            .expect("same sole owner");
        let scope = owner
            .withdrawal_registry()
            .scope_digest()
            .expect("native withdrawal scope");
        let owner_trust = native::owners::public_artifact_trust(
            SigningKey::from_bytes(&[9; 32]).verifying_key().to_bytes(),
            scope,
            fixture.signing.now,
        )
        .expect("original owner trust, not model bytes");
        let key = SigningKey::from_bytes(&[83; 32]);
        let trust = artifacts::ArtifactSelectionTrustV1 {
            registry_id: native::id("native-artifacts"),
            withdrawal_scope_digest: scope,
            minimum_authority_epoch: 1,
            selectors: vec![artifacts::TrustedArtifactSelectorV1 {
                selector_id: native::id("native-independent-sequence-selector"),
                verifying_key: key.verifying_key().to_bytes(),
                minimum_authority_epoch: 1,
                maximum_authority_epoch: 1,
                valid_from: fixture.signing.now - 1_000,
                expires_at: fixture.signing.now + 120_000,
                revoked_at: None,
            }],
        };
        let manifest = &published.projection;
        let mut signed = artifacts::SignedArtifactSelectionV1 {
            selection_id: native::id(&format!("select:{}", manifest.artifact_id)),
            artifact_id: manifest.artifact_id.clone(),
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: scope,
            registry_head_digest: current.receipt().head_digest,
            current_witness_digest: current.witness_digest(),
            current_trust_digest: current.trust_digest(),
            artifact_kind: manifest.kind,
            artifact_generation: manifest.generation,
            predecessor_id: manifest.predecessor_id.clone(),
            content_digest: manifest.content_digest,
            objective_digest: manifest.objective_digest,
            support_digest: manifest.support_digest,
            compatibility_digest: manifest.compatibility_digest,
            encoded_size_bytes: manifest.encoded_size_bytes,
            selector_id: trust.selectors[0].selector_id.clone(),
            selector_credential_digest: native::digest("native-independent-selector-credential"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            authority_epoch: 1,
            issued_at: now,
            expires_at: fixture.signing.now + 45_000,
            signature: [0; 64],
        };
        signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
        let selected = Self {
            signed,
            trust,
            owner_trust,
        };
        let verified = selected
            .verifier()
            .verify(&selected.signed, &current, now)
            .expect("original selector verifies its independent signature and exact registration");
        assert_eq!(verified.authority(), AuthorityPosture::DENY_ALL);
        selected
    }

    pub(super) fn verifier(&self) -> artifacts::ArtifactSelectionVerifierV1 {
        artifacts::ArtifactSelectionVerifierV1::new(self.trust.clone(), &self.owner_trust)
            .expect("existing key-separation checks")
    }
}

pub(super) fn checked_current(
    owner: &artifacts::LearningArtifactOwnerService,
    verifier: &artifacts::ArtifactSelectionVerifierV1,
    signed: &artifacts::SignedArtifactSelectionV1,
    full: &artifacts::LearningArtifactManifestV2,
    now: u64,
) -> TestResult<artifacts::VerifiedCurrentRegistryViewV1> {
    let current = owner.current_registry_view(now)?;
    owner.revalidate_current_registry_view(&current, now)?;
    verifier.verify(signed, &current, now)?;
    let manifest = owner
        .withdrawal_registry()
        .admit_manifest(full.clone(), now)?;
    if manifest.manifest_digest != signed.support_digest {
        return Err(artifacts::ArtifactSelectionError::ManifestMismatch.into());
    }
    Ok(current)
}

pub(super) fn load(
    fixture: &native::Fixture,
    published: &PublishedContextArtifact,
    selection: &IndependentSelectionFixture,
) -> TestResult<(artifacts::LearningArtifactManifestV2, LoadedSequenceHeadV1)> {
    let owner = &fixture
        .owner
        .as_ref()
        .expect("original native owner")
        .artifacts;
    // Read the committed full V2 source. No caller-retained request or V1
    // reconstruction is needed to recover provenance for this new request.
    let (full, payload) = owner.with_current_published_artifact_v1(
        &published.projection,
        selection.signed.registry_head_digest,
        /*maximum_payload_bytes*/ 16_764,
        || Ok(native::owners::now_ms().expect("actual owner read clock")),
        |full, bytes, _| (full.manifest.clone(), bytes.to_vec()),
    )?;
    let verifier = selection.verifier();
    let now = native::owners::now_ms()?;
    let current = checked_current(owner, &verifier, &selection.signed, &full, now)?;
    let verified = verifier.verify(&selection.signed, &current, now)?;
    let root = fixture.root.path().join("artifacts");
    let snapshot = root.join("registries").join(format!(
        "{}-{}.snapshot",
        current.receipt().head_digest,
        current.receipt().file_digest,
    ));
    let payload_path = root
        .join("payloads")
        .join(format!("{}-{}.bin", full.artifact_id, full.bytes_digest,));
    let mut candidate = artifacts::load_selected_candidate(
        File::open(snapshot)?,
        File::open(&payload_path)?,
        verified,
    )?;
    candidate.with_current(current, |bytes| assert_eq!(bytes, payload))?;
    // The real owner payload format is already raw canonical bytes. Reopening
    // it is bounded and hashes these same bytes against the independent pin.
    let loaded = LoadedSequenceHeadV1::load_canonical(
        File::open(payload_path)?,
        selection.signed.content_digest,
    )?;
    assert_eq!(loaded.artifact_digest(), full.bytes_digest);
    assert_eq!(loaded.head().to_canonical_bytes_v1(), payload);
    checked_current(
        owner,
        &verifier,
        &selection.signed,
        &full,
        native::owners::now_ms()?,
    )?;
    Ok((full, loaded))
}
