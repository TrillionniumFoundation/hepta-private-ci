//! Original durable owners with explicit synthetic test credentials.
use super::*;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::path::Path;
use std::path::PathBuf;
pub(super) fn descriptor_code() -> Digest32 {
    Digest32::of_bytes(include_bytes!("terminal_head_cold_publication.rs"))
}
pub(super) fn descriptor_request(
    owner: &LearningArtifactOwnerService,
    head: &LearningArtifactManifestV2,
    draft: &TerminalHeadProvenanceDraftV1,
    now: u64,
) -> LearningArtifactPublishRequestV1 {
    let mut manifest = head.clone();
    manifest.artifact_id = id("terminal-head-provenance");
    manifest.kind = ArtifactKind::Policy;
    manifest.schema_profile_digest = terminal_head_provenance_schema_digest_v1();
    manifest.training_code_digest = descriptor_code();
    manifest.lineage_digests = draft.required_lineage();
    manifest.bytes_digest = Digest32::of_bytes(draft.payload());
    manifest.encoded_size_bytes = draft.payload().len() as u64;
    manifest.predecessor_ids.clear();
    manifest.rollback_predecessor = None;
    manifest.created_at = now;
    let admission = admit_manifest_at_withdrawal_head_v3(
        owner.withdrawal_registry(),
        owner.withdrawal_registry().head_digest(),
        manifest,
        now,
    )
    .expect("original descriptor admission");
    let operation_id = id("publish-terminal-head-provenance");
    let predecessor = owner.registry().snapshot().head_digest;
    let preview = ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        owner.withdrawal_registry(),
        owner.registry(),
        predecessor,
        now,
    )
    .expect("original preview");
    let mut staged = owner.registry().clone();
    staged
        .append(ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: registry_manifest(&admission.validated_manifest),
        })
        .expect("actual registration projection");
    let signed_current_head = sign_head(
        &staged,
        predecessor,
        now,
        owner.withdrawal_registry().scope_digest().expect("scope"),
    );
    LearningArtifactPublishRequestV1 {
        operation_id,
        admission,
        payload: draft.payload().to_vec(),
        signed_current_head,
        expected_registry_predecessor_head: predecessor,
        now,
    }
}
pub(super) fn sign_head(
    registry: &ArtifactRegistry,
    predecessor: Digest32,
    now: u64,
    scope: Digest32,
) -> SignedCurrentArtifactHeadV1 {
    let key = SigningKey::from_bytes(&[9; 32]);
    let mut head = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: scope,
        binding: digest("native-artifact-binding"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("native-artifacts"),
            generation: Generation::new(registry.records().len() as u64).expect("generation"),
            head_digest: registry.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("native-artifact-authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: now,
            expires_at: now + 60_000,
        },
        signature: [0; 64],
    };
    head.signature = key.sign(&head.signing_bytes()).to_bytes();
    head
}
pub(super) struct Pair {
    pub fixture: Fixture,
    pub owner: LearningArtifactOwnerService,
    pub config: LearningArtifactOwnerServiceConfigV1,
    pub pin: RetainedTerminalHeadColdPinV1,
    pub head: CellHeadV1,
    pub head_request: LearningArtifactPublishRequestV1,
    pub descriptor_request: LearningArtifactPublishRequestV1,
}
impl Pair {
    pub fn new() -> Self {
        let fixture = Fixture::new(&[FixedQ32::ONE]);
        let now = owners::now_ms().expect("clock");
        let config = warm::configuration(&fixture.root.path().join("cold-artifacts"), now);
        let mut owner = LearningArtifactOwnerService::open(config.clone()).expect("owner");
        let candidate = warm::prepared(&fixture);
        let head = candidate.head().clone();
        let head_request = warm::request(&owner, &candidate, now, |_| {});
        let published = PreparedTerminalHeadPublicationV1::prepare(
            candidate,
            warm::code_digest(),
            head_request.clone(),
        )
        .expect("prepared head")
        .publish(&mut owner, &fixture.ledger, now)
        .expect("actual head ACK");
        let draft = TerminalHeadProvenanceDraftV1::from_published(
            &published,
            &head_request,
            &owner,
            &fixture.ledger,
            now,
        )
        .expect("original provenance");
        let descriptor_request = descriptor_request(
            &owner,
            &head_request.admission.validated_manifest.manifest,
            &draft,
            owners::now_ms().expect("clock"),
        );
        let pin = draft
            .prepare(descriptor_code(), descriptor_request.clone())
            .expect("descriptor request binding")
            .publish(&mut owner, &fixture.ledger, now)
            .expect("actual descriptor ACK");
        Self {
            fixture,
            owner,
            config,
            pin,
            head,
            head_request,
            descriptor_request,
        }
    }
    pub fn files(&self) -> TerminalHeadColdFilesV1 {
        open_files(
            &self.config.root,
            &self.owner,
            &self.head_request.admission.validated_manifest,
            &self.descriptor_request.admission.validated_manifest,
        )
    }
    pub fn load(&self) -> Result<ColdTerminalHeadConsumerV1, TerminalHeadColdErrorV1> {
        load_terminal_head_cold_v1(
            self.pin.clone(),
            &self.owner,
            &self.fixture.ledger,
            self.files(),
            owners::now_ms().expect("clock"),
        )
    }
    pub fn descriptor(&self) -> TerminalHeadDescriptorV1 {
        codec::decode_descriptor(
            &self.descriptor_request.payload,
            self.descriptor_request
                .admission
                .validated_manifest
                .manifest
                .bytes_digest,
            owners::now_ms().expect("clock"),
        )
        .expect("descriptor decode")
    }
}
pub(super) fn payload_path(root: &Path, manifest: &ValidatedArtifactManifestV2) -> PathBuf {
    root.join("payloads").join(format!(
        "{}-{}.bin",
        manifest.manifest.artifact_id, manifest.manifest.bytes_digest
    ))
}
pub(super) fn open_files(
    root: &Path,
    owner: &LearningArtifactOwnerService,
    head: &ValidatedArtifactManifestV2,
    descriptor: &ValidatedArtifactManifestV2,
) -> TerminalHeadColdFilesV1 {
    let current = owner
        .current_registry_view(owners::now_ms().expect("clock"))
        .expect("current owner view");
    let prefix = format!("{}-", current.receipt().head_digest);
    let snapshot = std::fs::read_dir(root.join("registries"))
        .expect("snapshots")
        .map(|e| e.expect("entry").path())
        .find(|p| {
            p.file_name()
                .expect("name")
                .to_string_lossy()
                .starts_with(&prefix)
        })
        .expect("current snapshot");
    TerminalHeadColdFilesV1 {
        head_snapshot: File::open(&snapshot).expect("head cohort"),
        descriptor_snapshot: File::open(&snapshot).expect("descriptor cohort"),
        head_payload: File::open(payload_path(root, head)).expect("head payload"),
        descriptor_payload: File::open(payload_path(root, descriptor)).expect("descriptor payload"),
    }
}
