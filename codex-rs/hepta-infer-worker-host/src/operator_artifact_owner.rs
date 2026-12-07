//! Original same-user Artifact owner with an independently retained CAS floor.
//! Fresh issuance is explicit. Reopen reads only original credentials and files.
use super::operator_action_sample::OperatorResult;
use super::operator_artifact_record::AuthorityRecordV1;
use super::operator_artifact_record::HeadRecordV1;
use super::operator_artifact_record::WithdrawalReceiptRecordV1;
use super::operator_private_storage::PrivateOperatorDirectoryV1;
use super::operator_private_storage::operator_random_32;
use super::operator_runtime_config::OperatorConfigV1;
use codex_hepta_contracts::AuthorityFrontierStore;
use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde::Deserialize;
use serde::Serialize;
use std::fs::File;
use std::os::unix::fs::MetadataExt;

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct ArtifactFrontierV1 {
    schema: String,
    original_config_sha256: String,
    authority_record_sha256: String,
    phase: String,
    current_head: Option<HeadRecordV1>,
    withdrawal: WithdrawalReceiptRecordV1,
}
pub(crate) struct OperatorArtifactOwnerV1 {
    pub owner: LearningArtifactOwnerService,
    pub authority: AuthorityRecordV1,
    root: PrivateOperatorDirectoryV1,
    custody: PrivateOperatorDirectoryV1,
    floor: FileAuthorityFrontierStoreV1<ArtifactFrontierV1>,
    frontier: ArtifactFrontierV1,
    floor_owner: String,
}
impl OperatorArtifactOwnerV1 {
    pub(crate) fn initialize(
        config: &OperatorConfigV1,
        data: &PrivateOperatorDirectoryV1,
        original_custody: &PrivateOperatorDirectoryV1,
        original_config: Digest32,
        producer: &StableId,
        now: u64,
    ) -> OperatorResult<(Self, SigningKey)> {
        if original_config.is_zero()
            || data.path() != config.run_root
            || original_custody.path() != config.custody_root
        {
            return Err("fresh Artifact scope differs from original host configuration".into());
        }
        let root = data.child("artifact-store")?;
        let custody = original_custody.child("artifact-custody")?;
        for name in [
            "writer",
            "transactions",
            "payloads",
            "registries",
            "witnesses",
            "heads",
        ] {
            root.child(name)?;
        }
        let mut seed = operator_random_32()?;
        let key = SigningKey::from_bytes(&seed);
        custody.write_new("writer-key.bytes", &seed)?;
        seed.fill(0);
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
            authority_domain_id: StableId::new(format!(
                "operator-withdrawal-owner:{}",
                Digest32::of_bytes(config.control_id.as_bytes())
            ))?,
            registry_id: StableId::new(format!("operator-withdrawals:{original_config}"))?,
            scope_id: StableId::new(format!("operator-artifact-scope:{original_config}"))?,
        });
        let scope = withdrawals
            .scope_digest()
            .ok_or("missing withdrawal scope")?;
        let mut authority = AuthorityRecordV1 {
            schema: "hepta.operator.artifact-authority.same-user.v1".into(),
            original_config_sha256: original_config.to_string(),
            issuer_id: format!("operator-artifact-issuer:{original_config}"),
            registry_id: format!("operator-artifacts:{original_config}"),
            producer_id: producer.to_string(),
            lease_id: format!("operator-artifact-writer:{original_config}"),
            withdrawal_scope: scope.to_string(),
            storage_binding: Digest32::of_bytes(
                format!("operator-artifact-storage-v1:{original_config}").as_bytes(),
            )
            .to_string(),
            verifying_key: key.verifying_key().to_bytes(),
            issued_at: now,
            expires_at: now
                .checked_add(300)
                .ok_or("Artifact credential expiry overflow")?,
            writer_signature: vec![0; 64],
        };
        let lease = authority
            .configuration(root.path().into(), withdrawals.clone(), None, now)?
            .writer_lease;
        authority.writer_signature = key.sign(&lease.signing_bytes()).to_bytes().to_vec();
        let authority_bytes = serde_json::to_vec(&authority)?;
        custody.write_new("original-authority.json", &authority_bytes)?;
        let withdrawal =
            WithdrawalReceiptRecordV1::encode(write_dataset_withdrawal_snapshot_beneath(
                root.path(),
                "withdrawal-0.snapshot",
                &withdrawals,
                authority.storage_binding.parse()?,
            )?);
        let frontier = ArtifactFrontierV1 {
            schema: "hepta.operator.artifact-frontier.v1".into(),
            original_config_sha256: original_config.to_string(),
            authority_record_sha256: Digest32::of_bytes(&authority_bytes).to_string(),
            phase: "pending-original-publication".into(),
            current_head: None,
            withdrawal,
        };
        let floor_owner = format!("operator-artifact-frontier:{original_config}");
        let floor = FileAuthorityFrontierStoreV1::create(
            custody.child("current-floor")?.descriptor()?,
            floor_owner.clone(),
            frontier.clone(),
        )?;
        let owner = LearningArtifactOwnerService::open(authority.configuration(
            root.path().into(),
            withdrawals,
            None,
            now,
        )?)?;
        Ok((
            Self {
                owner,
                authority,
                root,
                custody,
                floor,
                frontier,
                floor_owner,
            },
            key,
        ))
    }

    pub(crate) fn reopen(
        data: &PrivateOperatorDirectoryV1,
        original_custody: &PrivateOperatorDirectoryV1,
        original_config: Digest32,
        now: u64,
    ) -> OperatorResult<Self> {
        let root = PrivateOperatorDirectoryV1::open_existing(&data.path().join("artifact-store"))?;
        let custody = PrivateOperatorDirectoryV1::open_existing(
            &original_custody.path().join("artifact-custody"),
        )?;
        let floor_owner = format!("operator-artifact-frontier:{original_config}");
        let floor = FileAuthorityFrontierStoreV1::<ArtifactFrontierV1>::open(
            PrivateOperatorDirectoryV1::open_existing(&custody.path().join("current-floor"))?
                .descriptor()?,
            floor_owner.clone(),
        )?;
        let frontier = floor.load(&floor_owner)?;
        if frontier.schema != "hepta.operator.artifact-frontier.v1"
            || frontier.original_config_sha256 != original_config.to_string()
            || frontier.phase != "ready"
            || frontier.current_head.is_none()
        {
            return Err(
                "original Artifact publication frontier is absent, pending or mismatched".into(),
            );
        }
        let bytes = custody.read_file("original-authority.json", 16_384)?;
        if Digest32::of_bytes(&bytes).to_string() != frontier.authority_record_sha256 {
            return Err("original Artifact authority differs from independent frontier".into());
        }
        let authority: AuthorityRecordV1 = serde_json::from_slice(&bytes)?;
        if authority.original_config_sha256 != original_config.to_string() {
            return Err("original Artifact authority configuration differs".into());
        }
        // The generic owner may create missing directories. Refuse every such
        // absence before calling it on this never-initialize restoration path.
        for name in [
            "writer",
            "transactions",
            "payloads",
            "registries",
            "witnesses",
            "heads",
        ] {
            let directory = PrivateOperatorDirectoryV1::open_existing(&root.path().join(name))?;
            if name == "writer" {
                directory.open_file("owner.lock")?;
            }
        }
        let withdrawals = read_dataset_withdrawal_snapshot(
            root.open_file(&frontier.withdrawal.filename())?,
            frontier.withdrawal.decode()?,
        )?;
        let owner = LearningArtifactOwnerService::open(authority.configuration(
            root.path().into(),
            withdrawals,
            frontier.current_head.as_ref(),
            now,
        )?)?;
        let value = Self {
            owner,
            authority,
            root,
            custody,
            floor,
            frontier,
            floor_owner,
        };
        value.check()?;
        Ok(value)
    }

    pub(crate) fn check(&self) -> OperatorResult<()> {
        self.root.check()?;
        self.custody.check()?;
        if self.floor.load(&self.floor_owner)? != self.frontier {
            return Err("original Artifact frontier changed".into());
        }
        Ok(())
    }
    pub(crate) fn original_required_head(&self) -> OperatorResult<Digest32> {
        Ok(self
            .frontier
            .current_head
            .as_ref()
            .ok_or("no acknowledged original head")?
            .head
            .parse()?)
    }
    pub(crate) fn request(
        &self,
        key: &SigningKey,
        operation: &str,
        manifest: LearningArtifactManifestV2,
        payload: Vec<u8>,
        now: u64,
    ) -> OperatorResult<LearningArtifactPublishRequestV1> {
        self.check()?;
        if key.verifying_key().to_bytes() != self.authority.verifying_key
            || !self.owner.status(now).ready
            || manifest.expires_at > self.authority.expires_at
        {
            return Err("fresh publication issuer or original expiry differs".into());
        }
        let admission = admit_manifest_at_withdrawal_head_v3(
            self.owner.withdrawal_registry(),
            self.owner.withdrawal_registry().head_digest(),
            manifest,
            now,
        )?;
        let predecessor = self.owner.registry().snapshot().head_digest;
        let transaction = ArtifactPublicationTransactionV1::begin(
            StableId::new(operation)?,
            admission.clone(),
            self.owner.withdrawal_registry(),
            self.owner.registry(),
            predecessor,
            now,
        )?;
        let value = &admission.validated_manifest.manifest;
        let mut staged = self.owner.registry().clone();
        staged.append(ArtifactEvent::Register {
            event_id: StableId::new(format!(
                "artifact-publication:{}",
                transaction.intent().intent_digest
            ))?,
            manifest: ArtifactManifest {
                artifact_id: value.artifact_id.clone(),
                kind: value.kind,
                generation: value.generation,
                predecessor_id: if value.predecessor_ids.len() == 1 {
                    value.predecessor_ids.first().cloned()
                } else {
                    None
                },
                content_digest: value.bytes_digest,
                objective_digest: value.objective_class_digest,
                support_digest: admission.validated_manifest.manifest_digest,
                producer_id: value.producer_id.clone(),
                compatibility_digest: value.compatibility_digest,
                encoded_size_bytes: value.encoded_size_bytes,
            },
        })?;
        let mut head = SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: self.authority.withdrawal_scope.parse()?,
            binding: self.authority.storage_binding.parse()?,
            witness: RegistryHeadWitnessV1 {
                registry_id: StableId::new(&self.authority.registry_id)?,
                generation: Generation::new(self.owner.registry().records().len() as u64 + 1)?,
                head_digest: staged.snapshot().head_digest,
                predecessor_head_digest: predecessor,
                authority_epoch: 1,
                signer_id: StableId::new(&self.authority.issuer_id)?,
                signing_key_digest: Digest32::of_bytes(&self.authority.verifying_key),
                issued_at: now,
                expires_at: self.authority.expires_at,
            },
            signature: [0; 64],
        };
        head.signature = key.sign(&head.signing_bytes()).to_bytes();
        Ok(LearningArtifactPublishRequestV1 {
            operation_id: StableId::new(operation)?,
            admission,
            payload,
            signed_current_head: head,
            expected_registry_predecessor_head: predecessor,
            now,
        })
    }

    pub(crate) fn acknowledge_original(
        &mut self,
        head: &SignedCurrentArtifactHeadV1,
        now: u64,
    ) -> OperatorResult<()> {
        self.check()?;
        if self.frontier.phase != "pending-original-publication"
            || self.frontier.current_head.is_some()
            || self.owner.current_registry_view(now)?.receipt().head_digest
                != head.witness.head_digest
        {
            return Err("original publication frontier acknowledgement differs".into());
        }
        let mut next = self.frontier.clone();
        next.phase = "ready".into();
        next.current_head = Some(HeadRecordV1::encode(head));
        self.floor
            .compare_and_set(&self.floor_owner, &self.frontier, &next)?;
        self.frontier = next;
        self.check()
    }

    /// Explicit new publication only. Cold reads never load or use this key.
    pub(crate) fn retained_publisher_key(&self, now: u64) -> OperatorResult<SigningKey> {
        self.check()?;
        if self.frontier.phase != "ready" || !self.owner.status(now).ready {
            return Err("original writer is not currently ready".into());
        }
        let mut bytes = self.custody.read_file("writer-key.bytes", 32)?;
        let mut seed: [u8; 32] = bytes
            .as_slice()
            .try_into()
            .map_err(|_| "original writer key length differs")?;
        let key = SigningKey::from_bytes(&seed);
        seed.fill(0);
        bytes.fill(0);
        if key.verifying_key().to_bytes() != self.authority.verifying_key {
            return Err("original writer key differs from retained public authority".into());
        }
        self.check()?;
        Ok(key)
    }

    /// Retain the actual successor ACK's head, without renewing original authority.
    pub(crate) fn acknowledge_successor(
        &mut self,
        head: &SignedCurrentArtifactHeadV1,
        now: u64,
    ) -> OperatorResult<()> {
        self.check()?;
        let previous = self
            .frontier
            .current_head
            .as_ref()
            .ok_or("missing original acknowledged head")?;
        if self.frontier.phase != "ready"
            || previous.generation.checked_add(1) != Some(head.witness.generation.get())
            || previous.head.parse::<Digest32>()? != head.witness.predecessor_head_digest
            || head.witness.expires_at != self.authority.expires_at
            || self.owner.current_registry_view(now)?.receipt().head_digest
                != head.witness.head_digest
        {
            return Err("successor acknowledgement differs from original retained frontier".into());
        }
        let mut next = self.frontier.clone();
        next.current_head = Some(HeadRecordV1::encode(head));
        self.floor
            .compare_and_set(&self.floor_owner, &self.frontier, &next)?;
        self.frontier = next;
        self.check()
    }

    pub(crate) fn files(
        &self,
        artifact_id: &StableId,
        payload_digest: Digest32,
        now: u64,
    ) -> OperatorResult<(File, File)> {
        self.check()?;
        let current = self.owner.current_registry_view(now)?.receipt();
        Ok((
            self.open_bound_file(
                "registries",
                &format!("{}-{}.snapshot", current.head_digest, current.file_digest),
            )?,
            self.open_bound_file("payloads", &format!("{artifact_id}-{payload_digest}.bin"))?,
        ))
    }
    fn open_bound_file(&self, child: &str, name: &str) -> OperatorResult<File> {
        // Names are assembled only from checked IDs or actual owner receipts.
        let directory = PrivateOperatorDirectoryV1::open_existing(&self.root.path().join(child))?;
        let file = File::from(rustix::fs::openat(
            directory.descriptor()?,
            name,
            rustix::fs::OFlags::RDONLY
                | rustix::fs::OFlags::NOFOLLOW
                | rustix::fs::OFlags::CLOEXEC
                | rustix::fs::OFlags::NONBLOCK,
            rustix::fs::Mode::empty(),
        )?);
        let meta = file.metadata()?;
        if !meta.is_file()
            || meta.nlink() != 1
            || meta.uid() != rustix::process::geteuid().as_raw()
            || meta.mode() & 0o777 != 0o600
        {
            return Err("original Artifact payload or snapshot privacy changed".into());
        }
        directory.check()?;
        self.check()?;
        Ok(file)
    }

    pub(crate) fn withdraw_dataset(&mut self, dataset: Digest32, now: u64) -> OperatorResult<()> {
        self.check()?;
        if self.frontier.phase != "ready" || dataset.is_zero() {
            return Err("invalid original withdrawal scope".into());
        }
        let mut next_registry = self.owner.withdrawal_registry().clone();
        next_registry.append(DatasetWithdrawalNoticeV1 {
            notice_id: StableId::new(format!("operator-withdrawal:{dataset}"))?,
            dataset_digest: dataset,
            source_tombstone_digest: Digest32::of_bytes(
                format!("operator-authored-withdrawal:{dataset}:{now}").as_bytes(),
            ),
            authority_id: StableId::new(&self.authority.issuer_id)?,
            credential_chain_digest: Digest32::of_bytes(&serde_json::to_vec(&self.authority)?),
            signing_key_digest: Digest32::of_bytes(&self.authority.verifying_key),
            authority_epoch: 1,
            issued_at: now,
        })?;
        let name = format!(
            "withdrawal-{}.snapshot",
            next_registry.snapshot().records().len()
        );
        let receipt = write_dataset_withdrawal_snapshot_beneath(
            self.root.path(),
            name,
            &next_registry,
            self.authority.storage_binding.parse()?,
        )?;
        let mut next = self.frontier.clone();
        next.withdrawal = WithdrawalReceiptRecordV1::encode(receipt);
        self.floor
            .compare_and_set(&self.floor_owner, &self.frontier, &next)?;
        self.frontier = next;
        self.owner.install_withdrawal_frontier(next_registry)?;
        self.check()
    }
}
