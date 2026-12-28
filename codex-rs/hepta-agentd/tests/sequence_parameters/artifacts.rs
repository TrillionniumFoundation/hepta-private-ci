//! Real Artifact Owner files with fixture-only signing keys and clock 20.
//! Base/adapter are literal Q24 parameter bytes; their forward is not executed.
use super::*;
use codex_hepta_learning_artifacts::*;
use std::fs::File;
use std::path::Path;

/// Propagate fixture setup failures with their original context, separately from
/// the typed rejection under test. Implementations retain missing values and
/// underlying errors as failures.
pub(super) trait FixtureResult<T> {
    fn fixture_result(self, context: &str) -> anyhow::Result<T>;
}

impl<T, E: std::fmt::Debug> FixtureResult<T> for std::result::Result<T, E> {
    fn fixture_result(self, context: &str) -> anyhow::Result<T> {
        self.map_err(|error| anyhow::anyhow!("{context}: {error:?}"))
    }
}

impl<T> FixtureResult<T> for Option<T> {
    fn fixture_result(self, context: &str) -> anyhow::Result<T> {
        self.ok_or_else(|| anyhow::anyhow!("{context}"))
    }
}

pub(super) fn fixture_id(value: &str) -> anyhow::Result<StableId> {
    StableId::new(value).fixture_result("fixture identifier")
}

pub(super) fn fixture_generation(value: u64) -> anyhow::Result<Generation> {
    Generation::new(value).fixture_result("fixture generation")
}

fn artifact_key() -> SigningKey {
    SigningKey::from_bytes(&[29; 32])
}

fn owner_config(root: &Path) -> anyhow::Result<LearningArtifactOwnerServiceConfigV1> {
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
        authority_domain_id: fixture_id("fixture-dataset-authority")?,
        registry_id: fixture_id("fixture-withdrawals")?,
        scope_id: fixture_id("fixture-scope")?,
    });
    let scope_digest = withdrawals.scope_digest().fixture_result("scope")?;
    let key = artifact_key();
    let signer = TrustedArtifactSignerV1 {
        signer_id: fixture_id("fixture-artifact-authority")?,
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: 1,
        expires_at: 1_000,
        revoked_at: None,
    };
    let mut lease = SignedArtifactWriterLeaseV1 {
        lease_id: fixture_id("fixture-writer-lease")?,
        producer_id: fixture_id("fixture-artifact-producer")?,
        registry_id: fixture_id("fixture-artifacts")?,
        withdrawal_scope_digest: scope_digest,
        signer_id: signer.signer_id.clone(),
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: 10,
        expires_at: 1_000,
        signature: [0; 64],
    };
    lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
    Ok(LearningArtifactOwnerServiceConfigV1 {
        root: root.to_owned(),
        trust: ArtifactOwnerTrustV1 {
            registry_id: fixture_id("fixture-artifacts")?,
            withdrawal_scope_digest: scope_digest,
            minimum_registry_generation: fixture_generation(/*value*/ 1)?,
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer],
        },
        writer_lease: lease,
        required_current_head: None,
        withdrawal_registry: withdrawals,
        storage_binding: digest("fixture-storage-binding"),
        now: 20,
    })
}

fn publish(
    owner: &mut LearningArtifactOwnerService,
    name: &str,
    bytes: &[u8],
    head_generation: u64,
) -> anyhow::Result<LearningArtifactManifestV2> {
    let manifest = LearningArtifactManifestV2 {
        artifact_id: fixture_id(name)?,
        kind: ArtifactKind::Parameters,
        generation: fixture_generation(/*value*/ 1)?,
        provenance_mode: ProvenanceModeV1::DatasetIndependent,
        source_dataset_digests: vec![],
        lineage_digests: vec![digest("literal-parameter-fixture")],
        predecessor_ids: vec![],
        rollback_predecessor: None,
        bytes_digest: Digest32::of_bytes(bytes),
        encoded_size_bytes: bytes.len() as u64,
        training_code_digest: digest("literal-parameter-writer"),
        runtime_tuple_digest: digest("declared-upstream-runtime"),
        device_profile_digest: digest("declared-device"),
        objective_class_digest: digest("fixture-objective"),
        compatibility_digest: digest("fixture-reference-compatibility"),
        schema_profile_digest: digest("fixture-parameter-format"),
        normalization_digest: digest("fixture-normalization"),
        producer_id: fixture_id("fixture-artifact-producer")?,
        created_at: 10,
        expires_at: 1_000,
    };
    let predecessor = owner.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        owner.withdrawal_registry(),
        owner.withdrawal_registry().head_digest(),
        manifest.clone(),
        /*now*/ 20,
    )
    .fixture_result("original admission")?;
    let operation = fixture_id(&format!("publish-{name}"))?;
    let preview = ArtifactPublicationTransactionV1::begin(
        operation.clone(),
        admission.clone(),
        owner.withdrawal_registry(),
        owner.registry(),
        predecessor,
        /*now*/ 20,
    )
    .fixture_result("preview")?;
    let mut staged = owner.registry().clone();
    let m = &admission.validated_manifest.manifest;
    staged
        .append(ArtifactEvent::Register {
            event_id: fixture_id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            ))?,
            manifest: ArtifactManifest {
                artifact_id: m.artifact_id.clone(),
                kind: m.kind,
                generation: m.generation,
                predecessor_id: m.predecessor_ids.first().cloned(),
                content_digest: m.bytes_digest,
                objective_digest: m.objective_class_digest,
                support_digest: admission.validated_manifest.manifest_digest,
                producer_id: m.producer_id.clone(),
                compatibility_digest: m.compatibility_digest,
                encoded_size_bytes: m.encoded_size_bytes,
            },
        })
        .fixture_result("independent fixture preview")?;
    let key = artifact_key();
    let mut current = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: owner
            .withdrawal_registry()
            .scope_digest()
            .fixture_result("scope")?,
        binding: digest("fixture-storage-binding"),
        witness: RegistryHeadWitnessV1 {
            registry_id: fixture_id("fixture-artifacts")?,
            generation: fixture_generation(head_generation)?,
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: fixture_id("fixture-artifact-authority")?,
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: 20,
            expires_at: 1_000,
        },
        signature: [0; 64],
    };
    current.signature = key.sign(&current.signing_bytes()).to_bytes();
    owner
        .publish(LearningArtifactPublishRequestV1 {
            operation_id: operation,
            admission,
            payload: bytes.to_vec(),
            signed_current_head: current,
            expected_registry_predecessor_head: predecessor,
            now: 20,
        })
        .fixture_result("actual owner publication")?;
    Ok(manifest)
}

pub(super) struct Published {
    directory: tempfile::TempDir,
    pub(super) artifacts: Arc<Mutex<LearningArtifactOwnerService>>,
    manifests: [LearningArtifactManifestV2; 3],
}

impl Published {
    pub(super) fn new(bytes: [&[u8]; 3]) -> anyhow::Result<Self> {
        let directory = tempfile::tempdir().fixture_result("artifact store")?;
        let mut owner = LearningArtifactOwnerService::open(owner_config(directory.path())?)
            .fixture_result("owner")?;
        let manifests = [
            publish(&mut owner, "base", bytes[0], /*head_generation*/ 1)?,
            publish(&mut owner, "adapter", bytes[1], /*head_generation*/ 2)?,
            publish(&mut owner, "head", bytes[2], /*head_generation*/ 3)?,
        ];
        Ok(Self {
            directory,
            artifacts: Arc::new(Mutex::new(owner)),
            manifests,
        })
    }

    pub(super) fn file(&self, index: usize) -> anyhow::Result<File> {
        let m = &self.manifests[index];
        File::open(
            self.directory
                .path()
                .join("payloads")
                .join(format!("{}-{}.bin", m.artifact_id, m.bytes_digest)),
        )
        .fixture_result("original owner payload")
    }

    pub(super) fn inputs(&self) -> anyhow::Result<CellParameterClosureInputsV1> {
        let payload = |index: usize| -> anyhow::Result<CellParameterPayloadV1> {
            Ok(CellParameterPayloadV1 {
                file: self.file(index)?,
                manifest: self.manifests[index].clone(),
            })
        };
        let [shared_base, adapter, head] = [payload(0)?, payload(1)?, payload(2)?];
        Ok(CellParameterClosureInputsV1 {
            shared_base,
            adapter,
            head,
            maximum_payload_bytes: 128 * 1024,
        })
    }

    pub(super) fn advance_current(&self) -> anyhow::Result<()> {
        advance_owner_current(&self.artifacts)
    }

    pub(super) fn parameters(
        &self,
        scope: &CellScopeV1,
        d: &CellDefinitionV1,
    ) -> anyhow::Result<(
        Arc<Mutex<CellParameterBundleOwnerV1>>,
        CellParameterBundleReceiptV1,
    )> {
        let reference = |m: &LearningArtifactManifestV2| -> anyhow::Result<CasArtifactRefV1> {
            Ok(CasArtifactRefV1 {
                artifact_id: m.artifact_id.clone(),
                content_digest: m.bytes_digest,
                manifest_digest: validate_artifact_manifest_v2(m.clone(), /*now*/ 20)
                    .fixture_result("manifest")?
                    .manifest_digest,
                compatibility_digest: m.compatibility_digest,
                encoded_size_bytes: m.encoded_size_bytes,
            })
        };
        let refs = [
            reference(&self.manifests[0])?,
            reference(&self.manifests[1])?,
            reference(&self.manifests[2])?,
        ];
        let mut owner = CellParameterBundleOwnerV1::new(scope.digest())
            .fixture_result("original parameter owner")?;
        let mut last = None;
        assert!((1..=16).contains(&d.runtime.generation.get()));
        for n in 1..=d.runtime.generation.get() {
            let parent = owner.current().map(|p| CellBundlePredecessorV1 {
                bundle_id: p.bundle_id.clone(),
                bundle_digest: p.bundle_digest,
                generation: p.identity.generation,
                lineage_digest: p.identity.lineage_digest,
            });
            let component = |index: usize| -> anyhow::Result<CellComponentRefV1> {
                Ok(CellComponentRefV1 {
                    component_id: fixture_id(if index == 1 { "adapter" } else { "head" })?,
                    mode: if n == 1 {
                        CellComponentModeV1::Reinitialized
                    } else {
                        CellComponentModeV1::Cloned
                    },
                    artifact: refs[index].clone(),
                    source_artifact_digest: (n != 1).then_some(refs[index].content_digest),
                    compatibility_digest: refs[index].compatibility_digest,
                })
            };
            let mut bundle = CellParameterBundleV1 {
                bundle_id: fixture_id(&format!("bundle-{n}"))?,
                identity: CellIdentityV1 {
                    cell_id: d.cell_id.clone(),
                    child_id: fixture_id(&format!("version-{n}"))?,
                    generation: fixture_generation(n)?,
                    scope_digest: scope.digest(),
                    lineage_digest: Digest32::ZERO,
                },
                parent_predecessor: parent,
                shared_base: refs[0].clone(),
                adapter: component(/*index*/ 1)?,
                head: component(/*index*/ 2)?,
                state_schema_digest: d.state_schema_digest,
                optimizer_lineage_digest: digest("fixture-clone-only"),
                artifact_manifest: CellArtifactManifestV1::from_entries(
                    fixture_id("members")?,
                    refs.to_vec(),
                )
                .fixture_result("three actual refs")?,
                rollback_target: None,
                bundle_digest: Digest32::ZERO,
            };
            bundle.seal().fixture_result("seal original successor")?;
            last = Some(
                owner
                    .append(owner.head_digest(), bundle)
                    .fixture_result("real sequential owner append")?,
            );
        }
        Ok((
            Arc::new(Mutex::new(owner)),
            last.fixture_result("current receipt")?,
        ))
    }
}

pub(super) fn advance_owner_current(
    owner: &Arc<Mutex<LearningArtifactOwnerService>>,
) -> anyhow::Result<()> {
    publish(
        &mut *owner.lock().fixture_result("original owner")?,
        "unrelated",
        &[1, 2, 3],
        /*head_generation*/ 4,
    )?;
    Ok(())
}
