//! Native owner fixtures using the ordinary signed registration publication path.

use super::super::super::tests::TestDir;
use super::super::super::tests::digest;
use super::super::super::tests::id;
use super::super::super::tests::lease;
use super::super::super::tests::manifest;
use super::super::super::tests::signed_head;
use super::super::super::tests::signer;
use super::super::super::tests::trust;
use super::super::super::tests::withdrawal_scope;
use super::*;

pub(super) struct Case {
    pub root: TestDir,
    pub key: SigningKey,
    pub withdrawals: DatasetWithdrawalRegistry,
    pub registry: ArtifactRegistry,
    pub head: Option<SignedCurrentArtifactHeadV1>,
    pub trust: ArtifactOwnerTrustV1,
    pub lease: SignedArtifactWriterLeaseV1,
    pub actor: StableId,
    pub now: u64,
}

#[cfg(test)]
impl Case {
    pub fn new(actor: &str) -> (Self, LearningArtifactOwnerHost) {
        let root = TestDir::new();
        let key = signer();
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
        let scope = withdrawals.scope_digest().fixture("scope");
        let mut authority = trust(&key, scope);
        let actor = id(actor);
        for row in authority
            .writer_signers
            .iter_mut()
            .chain(authority.head_signers.iter_mut())
        {
            row.signer_id = actor.clone();
        }
        let mut writer = lease(&key, scope);
        writer.signer_id = actor.clone();
        writer.signature = key.sign(&writer.signing_bytes()).to_bytes();
        let owner = LearningArtifactOwnerHost::open(&root.0, authority.clone(), writer.clone(), 20)
            .fixture("real owner");
        (
            Self {
                root,
                key,
                withdrawals,
                registry: ArtifactRegistry::new(),
                head: None,
                trust: authority,
                lease: writer,
                actor,
                now: 20,
            },
            owner,
        )
    }

    pub fn draft(
        &self,
        name: &str,
        parent: Option<&str>,
    ) -> (crate::WithdrawalBoundArtifactAdmissionV3, StableId) {
        let mut candidate = manifest();
        candidate.artifact_id = id(name);
        if let Some(parent) = parent {
            candidate.predecessor_ids = vec![id(parent)];
            candidate.generation = self
                .registry
                .manifest(&id(parent))
                .fixture("parent manifest")
                .generation
                .next()
                .fixture("model generation");
        }
        let admission = crate::admit_manifest_at_withdrawal_head_v3(
            &self.withdrawals,
            self.withdrawals.head_digest(),
            candidate,
            self.now,
        )
        .fixture("real V3 admission");
        (admission, id(&format!("publish-{name}")))
    }

    pub fn publish(
        &mut self,
        owner: &LearningArtifactOwnerHost,
        name: &str,
        parent: Option<&str>,
    ) -> (
        crate::LearningArtifactPublishRequestV1,
        ArtifactPublicationTransactionV1,
    ) {
        let (admission, operation_id) = self.draft(name, parent);
        let predecessor = self.registry.snapshot().head_digest;
        let mut transaction = owner
            .begin_publication(
                operation_id.clone(),
                admission.clone(),
                &self.withdrawals,
                &self.registry,
                predecessor,
                self.now,
            )
            .fixture("begin ordinary publication");
        owner
            .stage_compatibility_registration(&transaction, &mut self.registry, self.now)
            .fixture("real registration");
        owner
            .ensure_payload_durable(&mut transaction, &self.registry, b"payload", self.now)
            .fixture("payload durable");
        owner
            .ensure_registry_durable(
                &mut transaction,
                &self.registry,
                &self.withdrawals,
                digest("binding"),
                self.now,
            )
            .fixture("registry durable");
        let head = self.successor(self.registry.snapshot().head_digest);
        owner
            .ensure_witness_durable(&mut transaction, &head, &self.withdrawals, self.now)
            .fixture("real signed CURRENT");
        owner
            .acknowledge(&mut transaction, &self.withdrawals, self.now)
            .fixture("publication acknowledged");
        self.head = Some(head.clone());
        (
            crate::LearningArtifactPublishRequestV1 {
                operation_id,
                admission,
                payload: b"payload".to_vec(),
                signed_current_head: head,
                expected_registry_predecessor_head: predecessor,
                now: self.now,
            },
            transaction,
        )
    }

    pub fn successor(&self, head_digest: Digest32) -> SignedCurrentArtifactHeadV1 {
        let mut head = signed_head(
            &self.key,
            self.withdrawals.scope_digest().fixture("scope"),
            head_digest,
        );
        head.witness.signer_id = self.actor.clone();
        head.witness.issued_at = self.now;
        if let Some(previous) = &self.head {
            head.witness.generation = previous
                .witness
                .generation
                .next()
                .fixture("head generation");
            head.witness.predecessor_head_digest = previous.witness.head_digest;
        }
        head.signature = self.key.sign(&head.signing_bytes()).to_bytes();
        head
    }

    pub fn request(&self, event: &str, target: &str) -> ArtifactOwnerRevocationRequestV1 {
        let change = StateChange {
            event_id: id(event),
            artifact_id: id(target),
            evaluator_id: self.actor.clone(),
            reason_digest: digest("administrative-reason"),
        };
        let mut staged = self.registry.clone();
        staged
            .append(ArtifactEvent::Revoke(change.clone()))
            .fixture("signing preview");
        ArtifactOwnerRevocationRequestV1 {
            change,
            signed_current_head: self.successor(staged.snapshot().head_digest),
        }
    }

    pub fn resign(&self, request: &mut ArtifactOwnerRevocationRequestV1) {
        request.signed_current_head.signature = self
            .key
            .sign(&request.signed_current_head.signing_bytes())
            .to_bytes();
    }

    pub fn reopen(&self, now: u64) -> LearningArtifactOwnerHost {
        LearningArtifactOwnerHost::open_with_required_current_head(
            &self.root.0,
            self.trust.clone(),
            self.lease.clone(),
            self.head.clone().fixture("retained floor"),
            now,
        )
        .fixture("reopened owner")
    }

    pub fn refresh(&mut self, owner: &LearningArtifactOwnerHost) {
        self.registry = owner
            .current_registry_view(30)
            .fixture("real current registry")
            .registry()
            .clone();
        self.head = Some(
            owner
                .discover_current_head(30)
                .fixture("discover current")
                .fixture("current exists")
                .signed,
        );
        self.now = 30;
    }

    pub fn service_config(&self) -> crate::LearningArtifactOwnerServiceConfigV1 {
        crate::LearningArtifactOwnerServiceConfigV1 {
            root: self.root.0.clone(),
            trust: self.trust.clone(),
            writer_lease: self.lease.clone(),
            required_current_head: self.head.clone(),
            withdrawal_registry: self.withdrawals.clone(),
            storage_binding: digest("binding"),
            now: self.now,
        }
    }
}

pub(super) fn files(root: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
    let mut result = BTreeMap::new();
    for directory in [
        "transactions",
        "payloads",
        "registries",
        "witnesses",
        "heads",
    ] {
        for entry in fs::read_dir(root.join(directory)).fixture("owner directory") {
            let entry = entry.fixture("entry");
            result.insert(
                PathBuf::from(directory).join(entry.file_name()),
                fs::read(entry.path()).fixture("owner file"),
            );
        }
    }
    result
}

pub(super) use super::super::super::tests::digest as test_digest;
pub(super) use super::super::super::tests::id as test_id;
