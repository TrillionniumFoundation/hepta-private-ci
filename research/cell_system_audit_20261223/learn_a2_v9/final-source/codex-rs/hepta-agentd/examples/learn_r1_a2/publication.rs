//! Real existing Artifact Owner publication and read-only original CURRENT.
use super::clock::Clock;
use super::contract::FilePin;
use super::contract::Invocation;
use super::contract::SharedProfile;
use super::files;
use super::head::Identity;
use super::ledger::Ledger;
use super::publication_wire::Anchor;
use super::publication_wire::Manifest;
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_infer_worker_host::SequenceReaderRuntimeV1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde::Deserialize;
use serde::Serialize;
use serde_json::json;
use std::fs::File;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixed research ID")
}
fn key() -> SigningKey {
    SigningKey::from_bytes(&[29; 32])
}
fn storage(profile_digest: Digest32, scope: &str) -> Digest32 {
    Digest32::of_parts(&[
        b"hepta.research.har.a2.artifact-store.v1\0",
        profile_digest.as_array(),
        scope.as_bytes(),
    ])
}
fn config(
    root: &Path,
    profile: &SharedProfile,
    scope: &str,
    created: u64,
    now: u64,
) -> Result<LearningArtifactOwnerServiceConfigV1> {
    ensure!(
        profile.owner_valid_from_unix_ms <= created
            && created <= now
            && now < profile.owner_expires_unix_ms,
        "original pre-frozen artifact lease"
    );
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
        authority_domain_id: id("research.har.fixture-authority"),
        registry_id: id("research.har.withdrawals"),
        scope_id: StableId::new(scope)?,
    });
    let scope_digest = withdrawals.scope_digest().expect("scoped registry");
    let signer = TrustedArtifactSignerV1 {
        signer_id: id("research.har.fixture-artifact-signer"),
        verifying_key: key().verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: profile.owner_valid_from_unix_ms,
        expires_at: profile.owner_expires_unix_ms,
        revoked_at: None,
    };
    let mut lease = SignedArtifactWriterLeaseV1 {
        lease_id: id("research.har.original-lease"),
        producer_id: id("research.har.fixture-writer"),
        registry_id: id("research.har.artifacts"),
        withdrawal_scope_digest: scope_digest,
        signer_id: signer.signer_id.clone(),
        signing_key_digest: Digest32::of_bytes(&key().verifying_key().to_bytes()),
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: created,
        expires_at: profile.owner_expires_unix_ms,
        signature: [0; 64],
    };
    lease.signature = key().sign(&lease.signing_bytes()).to_bytes();
    Ok(LearningArtifactOwnerServiceConfigV1 {
        root: root.to_path_buf(),
        trust: ArtifactOwnerTrustV1 {
            registry_id: id("research.har.artifacts"),
            withdrawal_scope_digest: scope_digest,
            minimum_registry_generation: Generation::new(1)?,
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer],
        },
        writer_lease: lease,
        required_current_head: None,
        withdrawal_registry: withdrawals,
        storage_binding: Digest32::ZERO,
        now,
    })
}

pub struct Published {
    pub root: PathBuf,
    pub artifacts: Arc<Mutex<LearningArtifactOwnerService>>,
    pub manifests: [LearningArtifactManifestV2; 3],
    pub current: SignedCurrentArtifactHeadV1,
    pub created: u64,
}
impl Published {
    pub fn create(
        input: &Invocation,
        profile: &SharedProfile,
        bytes: [&[u8]; 3],
        runtime: &SequenceReaderRuntimeV1,
        objective: Digest32,
        clock: &Clock,
        ledger: &mut Ledger,
    ) -> Result<Self> {
        let root = ledger.root().join("artifact-owner");
        let created = clock.sample()?.unix_ms;
        let mut cfg = config(&root, profile, &input.scope_id, created, created)?;
        cfg.storage_binding = storage(input.profile.digest()?, &input.scope_id);
        let mut owner = LearningArtifactOwnerService::open(cfg)?;
        let mut manifests = Vec::new();
        let mut current = None;
        for (index, (name, payload)) in ["base", "adapter", "head"]
            .into_iter()
            .zip(bytes)
            .enumerate()
        {
            let now = clock.sample()?.unix_ms;
            let manifest = LearningArtifactManifestV2 {
                artifact_id: id(name),
                kind: ArtifactKind::Parameters,
                generation: Generation::new(1)?,
                provenance_mode: ProvenanceModeV1::DatasetDerived,
                source_dataset_digests: vec![profile.source_archive_sha256.parse()?],
                lineage_digests: vec![input.profile.digest()?, Digest32::of_bytes(payload)],
                predecessor_ids: vec![],
                rollback_predecessor: None,
                bytes_digest: Digest32::of_bytes(payload),
                encoded_size_bytes: payload.len() as u64,
                training_code_digest: profile.parameter_producer_source.digest()?,
                runtime_tuple_digest: runtime.runtime_digest(),
                device_profile_digest: runtime.device_profile_digest(),
                objective_class_digest: objective,
                compatibility_digest: Digest32::of_parts(&[
                    b"hepta.research.har.reference-format.v1\0",
                    input.profile.digest()?.as_array(),
                    name.as_bytes(),
                ]),
                schema_profile_digest: Digest32::of_bytes(
                    b"hepta.research.har.original-parameter-ref.v1",
                ),
                normalization_digest: profile.encodings.normalizer.digest()?,
                producer_id: id("research.har.fixture-writer"),
                created_at: now,
                expires_at: profile.owner_expires_unix_ms,
            };
            let predecessor = owner.registry().snapshot().head_digest;
            let admission = admit_manifest_at_withdrawal_head_v3(
                owner.withdrawal_registry(),
                owner.withdrawal_registry().head_digest(),
                manifest.clone(),
                now,
            )?;
            let operation = id(&format!("publish-{name}"));
            let preview = ArtifactPublicationTransactionV1::begin(
                operation.clone(),
                admission.clone(),
                owner.withdrawal_registry(),
                owner.registry(),
                predecessor,
                now,
            )?;
            // A deterministic signing preview, never a second writer or reader.
            let mut staged = owner.registry().clone();
            let m = &admission.validated_manifest.manifest;
            staged.append(ArtifactEvent::Register {
                event_id: id(&format!(
                    "artifact-publication:{}",
                    preview.intent().intent_digest
                )),
                manifest: projection(m, admission.validated_manifest.manifest_digest),
            })?;
            let mut anchor = SignedCurrentArtifactHeadV1 {
                withdrawal_scope_digest: owner.withdrawal_registry().scope_digest().expect("scope"),
                binding: storage(input.profile.digest()?, &input.scope_id),
                witness: RegistryHeadWitnessV1 {
                    registry_id: id("research.har.artifacts"),
                    generation: Generation::new(index as u64 + 1)?,
                    head_digest: staged.snapshot().head_digest,
                    predecessor_head_digest: predecessor,
                    authority_epoch: 1,
                    signer_id: id("research.har.fixture-artifact-signer"),
                    signing_key_digest: Digest32::of_bytes(&key().verifying_key().to_bytes()),
                    issued_at: now,
                    expires_at: profile.owner_expires_unix_ms,
                },
                signature: [0; 64],
            };
            anchor.signature = key().sign(&anchor.signing_bytes()).to_bytes();
            files::json(
                &ledger
                    .root()
                    .join(format!("PUBLICATION_{index}_BEGIN.json")),
                &json!({
                    "operation":operation.to_string(),"predecessor":predecessor.to_string(),
                    "manifest":Manifest::from_actual(&manifest),"original_signed_current":Anchor::from_actual(&anchor),
                    "clock":clock.sample()?,
                }),
                32_768,
            )?;
            let receipt = owner.publish(LearningArtifactPublishRequestV1 {
                operation_id: operation,
                admission,
                payload: payload.to_vec(),
                signed_current_head: anchor.clone(),
                expected_registry_predecessor_head: predecessor,
                now,
            })?;
            files::json(
                &ledger
                    .root()
                    .join(format!("PUBLICATION_{index}_RESULT.json")),
                &json!({
                    "receipt_debug":format!("{receipt:?}"),"manifest":Manifest::from_actual(&manifest),
                    "actual_registry_head":owner.registry().snapshot().head_digest.to_string(),
                    "clock":clock.sample()?,"fixture_issuer":true,
                }),
                32_768,
            )?;
            manifests.push(manifest);
            current = Some(anchor);
        }
        let current = current.expect("three bounded publications");
        let view = owner.current_registry_view(clock.sample()?.unix_ms)?;
        ensure!(
            view.receipt().head_digest == current.witness.head_digest,
            "actual final owner frontier"
        );
        Ok(Self {
            root,
            artifacts: Arc::new(Mutex::new(owner)),
            manifests: manifests
                .try_into()
                .map_err(|_| anyhow::anyhow!("three manifests"))?,
            current,
            created,
        })
    }
    pub fn file(&self, index: usize) -> Result<File> {
        let m = &self.manifests[index];
        Ok(File::open(self.root.join("payloads").join(format!(
            "{}-{}.bin",
            m.artifact_id, m.bytes_digest
        )))?)
    }
    pub fn inputs(&self) -> Result<CellParameterClosureInputsV1> {
        let part = |index| -> Result<CellParameterPayloadV1> {
            Ok(CellParameterPayloadV1 {
                file: self.file(index)?,
                manifest: self.manifests[index].clone(),
            })
        };
        Ok(CellParameterClosureInputsV1 {
            shared_base: part(0)?,
            adapter: part(1)?,
            head: part(2)?,
            maximum_payload_bytes: 2 * 1_048_576 + 65_536,
        })
    }
    pub fn payload_bytes(&self) -> u64 {
        self.manifests.iter().map(|m| m.encoded_size_bytes).sum()
    }
}
fn projection(m: &LearningArtifactManifestV2, support: Digest32) -> ArtifactManifest {
    ArtifactManifest {
        artifact_id: m.artifact_id.clone(),
        kind: m.kind,
        generation: m.generation,
        predecessor_id: m.predecessor_ids.first().cloned(),
        content_digest: m.bytes_digest,
        objective_digest: m.objective_class_digest,
        support_digest: support,
        producer_id: m.producer_id.clone(),
        compatibility_digest: m.compatibility_digest,
        encoded_size_bytes: m.encoded_size_bytes,
    }
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Selection {
    pub schema: String,
    pub product_head: String,
    pub unit_id: String,
    pub profile_sha256: String,
    pub owner_root: PathBuf,
    pub original_scope_id: String,
    pub created_at: u64,
    pub current: Anchor,
    pub manifests: [Manifest; 3],
    pub head: Identity,
    pub parameter_receipt_debug: String,
    pub parameter_bundle_digest: String,
    pub status: String,
}
impl Published {
    pub fn selection(
        &self,
        input: &Invocation,
        head: &Identity,
        receipt: &CellParameterBundleReceiptV1,
    ) -> Selection {
        Selection {
            schema: "hepta.research.har.a2-owner-selection.v1".into(),
            product_head: super::contract::PRODUCT_HEAD.into(),
            unit_id: input.unit_id.clone(),
            profile_sha256: input.profile.sha256.clone(),
            owner_root: self.root.clone(),
            original_scope_id: input.scope_id.clone(),
            created_at: self.created,
            current: Anchor::from_actual(&self.current),
            manifests: self.manifests.each_ref().map(Manifest::from_actual),
            head: head.clone(),
            parameter_receipt_debug: format!("{receipt:?}"),
            parameter_bundle_digest: receipt.bundle_digest.to_string(),
            status: "PUBLISHED_PARAMETER_DATA_NOT_EXPERIMENTAL_ADOPTION".into(),
        }
    }
}
pub fn read_original_head(
    pin: &FilePin,
    input: &Invocation,
    profile: &SharedProfile,
    ledger: &mut Ledger,
) -> Result<Vec<u8>> {
    let raw = files::read(pin, 65_536)?;
    ledger.account_read(raw.len() as u64, 0)?;
    let selected: Selection = serde_json::from_slice(&raw)?;
    ensure!(
        selected.schema == "hepta.research.har.a2-owner-selection.v1"
            && selected.product_head == super::contract::PRODUCT_HEAD
            && selected.unit_id == input.unit_id
            && selected.profile_sha256 == input.profile.sha256,
        "original same-unit shared-profile selection"
    );
    let now = ledger.clock().sample()?.unix_ms;
    let cfg = config(
        &selected.owner_root,
        profile,
        &selected.original_scope_id,
        selected.created_at,
        now,
    )?;
    let original = selected.current.actual()?;
    ensure!(
        original.binding == storage(input.profile.digest()?, &selected.original_scope_id),
        "original store binding"
    );
    // Existing read-only owner surface: only cfg.trust is consumed here.
    // No writer owner is opened, no append occurs, and no recreated Cell
    // parameter owner is used to claim historical authority.
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        &selected.owner_root,
        cfg.trust,
        original.clone(),
        now,
    )?;
    let before = reader.current_registry_view(now)?;
    ensure!(
        before.receipt().head_digest == original.witness.head_digest,
        "exact original CURRENT, no latest fallback"
    );
    let manifests = selected.manifests.each_ref().map(Manifest::actual);
    let manifests = [
        manifests[0]
            .as_ref()
            .map_err(|e| anyhow::anyhow!("{e:#}"))?
            .clone(),
        manifests[1]
            .as_ref()
            .map_err(|e| anyhow::anyhow!("{e:#}"))?
            .clone(),
        manifests[2]
            .as_ref()
            .map_err(|e| anyhow::anyhow!("{e:#}"))?
            .clone(),
    ];
    for m in &manifests {
        let validated = validate_artifact_manifest_v2(m.clone(), now)?;
        ensure!(
            before.registry().is_eligible(&m.artifact_id)
                && before.registry().manifest(&m.artifact_id)
                    == Some(&projection(&validated.manifest, validated.manifest_digest)),
            "full original manifest projection"
        );
    }
    let m = &manifests[2];
    ensure!(
        m.bytes_digest.to_string() == selected.head.json_sha256
            && m.encoded_size_bytes == selected.head.json_bytes
            && m.encoded_size_bytes <= 65_536,
        "original accepted head byte selection"
    );
    let file = File::open(
        selected
            .owner_root
            .join("payloads")
            .join(format!("{}-{}.bin", m.artifact_id, m.bytes_digest)),
    )?;
    let bytes = read_candidate_payload(file, before.registry(), &m.artifact_id)?;
    ledger.account_read(bytes.len() as u64, 0)?;
    let after = reader.current_registry_view(ledger.clock().sample()?.unix_ms)?;
    ensure!(
        before.receipt() == after.receipt(),
        "CURRENT changed during original-byte readback"
    );
    files::json(
        &ledger.root().join("ORIGINAL_OWNER_READBACK.json"),
        &json!({
            "source_selection":pin,"before":format!("{:?}",before.receipt()),
            "after":format!("{:?}",after.receipt()),"head_json_sha256":Digest32::of_bytes(&bytes).to_string(),
            "bytes":bytes.len(),"native_calls":0,"reader_calls":0,
            "old_parameter_receipt_preserved_as_history":selected.parameter_receipt_debug,
            "new_parameter_owner_not_created":true,"scope":"read-only original Artifact Owner; not an adoption authority",
        }),
        32_768,
    )?;
    Ok(bytes)
}

/// Deterministic serialization of fields returned by an actual opaque owner
/// view. These bytes are evidence data, never a replacement CURRENT authority.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct ObservedCurrent {
    binding: String,
    head_digest: String,
    file_digest: String,
    records: usize,
    encoded_bytes: usize,
    witness_digest: String,
    trust_digest: String,
}
impl Published {
    pub fn observe_current(
        &self,
        label: &str,
        input: &Invocation,
        scope: &codex_hepta_neuron::CellScopeV1,
        head: &super::head::Head,
        clock: &Clock,
        ledger: &mut Ledger,
    ) -> Result<ObservedCurrent> {
        ensure!(
            matches!(label, "BEFORE" | "AFTER"),
            "fixed current observation slot"
        );
        ensure!(
            scope.run_id.as_str() == input.run_id
                && scope.cell_id.as_str() == head.identity.logical_cell_id,
            "original chunk run and logical head"
        );
        let binding = json!({
            "invocation_id":input.invocation_id,"unit_id":input.unit_id,
            "scope_id":input.scope_id,"run_id":input.run_id,"profile_sha256":input.profile.sha256,
            "cell_scope_digest":scope.digest().to_string(),
            "runtime_generation":1,"learning_generation":input.learning_generation,
            "head":head.identity,"original_owner_root":self.root,
        });
        files::json(
            &ledger
                .root()
                .join(format!("OWNER_CURRENT_{label}_BEGIN.json")),
            &json!({
                "binding":binding,"clock":clock.sample()?,"current_view_attempts":1,
                "status":"BEGUN_NOT_YET_CONFIRMED","reader_calls":0,"native_calls":0,
            }),
            16_384,
        )?;
        let sampled = (|| -> Result<(ObservedCurrent, super::clock::Sample)> {
            let owner = self
                .artifacts
                .try_lock()
                .map_err(|_| anyhow::anyhow!("original artifact owner busy/poisoned"))?;
            let view = owner.current_registry_view(clock.sample()?.unix_ms)?;
            let r = view.receipt();
            ensure!(
                r.binding == self.current.binding
                    && r.head_digest == self.current.witness.head_digest
                    && r.records == 3,
                "actual current matches original three-component publication"
            );
            for manifest in &self.manifests {
                let validated =
                    validate_artifact_manifest_v2(manifest.clone(), clock.sample()?.unix_ms)?;
                ensure!(
                    view.registry().is_eligible(&manifest.artifact_id)
                        && view.registry().manifest(&manifest.artifact_id)
                            == Some(&projection(&validated.manifest, validated.manifest_digest)),
                    "actual current complete original manifest projection"
                );
            }
            let manifest = &self.manifests[2];
            ensure!(
                manifest.encoded_size_bytes == head.bytes.len() as u64
                    && manifest.encoded_size_bytes <= 65_536
                    && manifest.bytes_digest.to_string() == head.identity.json_sha256,
                "original full head payload bound before read"
            );
            let actual =
                read_candidate_payload(self.file(2)?, view.registry(), &manifest.artifact_id)?;
            ledger.account_read(actual.len() as u64, 0)?;
            ensure!(
                actual == head.bytes,
                "actual current head payload is the same complete decoded JSON"
            );
            owner.revalidate_current_registry_view(&view, clock.sample()?.unix_ms)?;
            let observed = ObservedCurrent {
                binding: r.binding.to_string(),
                head_digest: r.head_digest.to_string(),
                file_digest: r.file_digest.to_string(),
                records: r.records,
                encoded_bytes: r.encoded_bytes,
                witness_digest: view.witness_digest().to_string(),
                trust_digest: view.trust_digest().to_string(),
            };
            Ok((observed, clock.sample()?))
        })();
        let (observed, returned_clock) = match sampled {
            Ok(value) => value,
            Err(error) => {
                files::json(
                    &ledger
                        .root()
                        .join(format!("OWNER_CURRENT_{label}_FAILURE.json")),
                    &json!({
                        "binding":binding,"error":format!("{error:#}"),
                        "terminal_clock":clock.terminal_sample().ok(),"reader_calls":0,"native_calls":0,
                        "same_original_owner":true,"retry":false,
                    }),
                    16_384,
                )?;
                return Err(error);
            }
        };
        let bytes = serde_json::to_vec(&observed)?;
        let pin = files::create(
            &ledger.root().join(format!("OWNER_CURRENT_{label}.bytes")),
            &bytes,
            16_384,
        )?;
        files::json(
            &ledger
                .root()
                .join(format!("OWNER_CURRENT_{label}_RESULT.json")),
            &json!({
                "status":"CONFIRMED_OWNER_VIEW_AND_PAYLOAD","binding":binding,
                "actual_view":observed,"actual_view_bytes":pin,"returned_clock":returned_clock,
                "original_published_anchor":Anchor::from_actual(&self.current),
                "current_registry_view_calls":1,"current_revalidation_calls":1,
                "complete_head_payload_reads":1,"complete_head_payload_bytes":head.bytes.len(),
                "view_internal_io_bytes_exact":null,"reader_calls":0,"native_calls":0,
                "scope":"point-in-time original owner sample; no persistent or effect authority",
            }),
            32_768,
        )?;
        clock.sample()?;
        Ok(observed)
    }
}
