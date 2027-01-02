//! Named product-owner host for immutable learning-artifact publication.
//!
//! The host owns the local writer fence and durable publication checkpoints.
//! It authenticates a bounded writer lease and signed registry-head witnesses
//! with host-supplied Ed25519 trust. Selection, activation, promotion and release
//! remain outside this component.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::fmt;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::TryLockError;
use std::io::Read;
use std::io::Write;
#[cfg(unix)]
use std::os::unix::fs::DirBuilderExt;
#[cfg(unix)]
use std::os::unix::fs::MetadataExt;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::str::FromStr;
use std::sync::Arc;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::VerifyingKey;

use crate::ArtifactEvent;
use crate::ArtifactPublicationError;
use crate::ArtifactPublicationPhaseV1;
use crate::ArtifactPublicationTransactionSnapshotV1;
use crate::ArtifactPublicationTransactionV1;
use crate::ArtifactRegistry;
use crate::ArtifactRegistryError;
use crate::DatasetWithdrawalRegistry;
use crate::RegistryAppendReceipt;
use crate::RegistryHeadRequirementV1;
use crate::RegistryHeadWitnessReceipt;
use crate::RegistryHeadWitnessV1;
use crate::RegistrySnapshotReceipt;
use crate::VerifiedCurrentRegistryViewV1;
use crate::WithdrawalBoundArtifactAdmissionV3;
use crate::read_candidate_payload;
use crate::read_registry_head_witness;
use crate::read_registry_snapshot;
use crate::storage::encode_head_witness;
use crate::storage::encode_snapshot;
use crate::validate_registry_head_witness;
use crate::write_candidate_payload_beneath;
use crate::write_registry_head_witness_beneath;
use crate::write_registry_snapshot_beneath;

#[path = "owner_retained_fence.rs"]
mod retained_fence;
pub(crate) use retained_fence::RetainedArtifactOwnerFence;

#[cfg(target_os = "linux")]
#[path = "owner_read_channel.rs"]
pub(crate) mod read_channel;
#[cfg(target_os = "linux")]
pub use read_channel::ArtifactOwnerReadErrorV1;
#[cfg(target_os = "linux")]
pub use read_channel::ArtifactReadLocalProgramV1;
#[cfg(target_os = "linux")]
pub use read_channel::ArtifactReadProcessV1;
#[cfg(target_os = "linux")]
pub use read_channel::ArtifactReadSessionPolicyV1;
#[cfg(target_os = "linux")]
pub use read_channel::ArtifactRootReadClientV1;
#[cfg(target_os = "linux")]
pub use read_channel::RootArtifactCurrentReadV1;

#[path = "owner_live_authority.rs"]
mod live_authority;
pub(crate) use live_authority::OriginalArtifactReadAuthorityV1;

#[path = "owner_signed_withdrawal_frontier.rs"]
mod signed_withdrawal_frontier;
pub use signed_withdrawal_frontier::SignedDatasetWithdrawalFrontierV1;

#[path = "owner_publication_capacity.rs"]
mod publication_capacity;
#[path = "owner_publication_history.rs"]
mod publication_history;
#[path = "owner_revocation_records.rs"]
mod revocation_records;
pub use publication_history::ArtifactPublicationHistoryBindingV1;
pub use publication_history::ArtifactPublicationHistoryV1;
pub use publication_history::MAX_PUBLICATION_HISTORY_BYTES_V1;
#[path = "owner_revocation.rs"]
mod legacy_dataset_revocation;
#[path = "owner_manifest_provenance.rs"]
mod manifest_provenance;
#[path = "owner_manifest_provenance_restore.rs"]
mod manifest_provenance_restore;
pub use manifest_provenance_restore::ManifestProvenanceRestorePlanV1;
pub use manifest_provenance_restore::ManifestProvenanceRestoreReceiptV1;
pub use revocation_records::DatasetRevocationPublicationReceiptV1;

#[path = "owner_acknowledgement.rs"]
mod acknowledgement;

#[path = "owner_current_reader.rs"]
mod current_reader;
#[path = "owner_record_decode_scope.rs"]
mod record_decode_scope;
pub use record_decode_scope::with_artifact_record_decode_scope;
#[path = "owner_observation.rs"]
pub(crate) mod owner_observation;

#[path = "owner_host_preparation.rs"]
mod original_preparation;
#[path = "owner_host_readback.rs"]
mod original_readback;
#[path = "owner_host_registry_durable.rs"]
mod original_registry_durable;
pub use original_readback::OriginalArtifactPublicationReadbackErrorV1;
pub use original_readback::OriginalArtifactPublicationReadbackV1;
pub use original_registry_durable::OriginalArtifactRegistryDurableV1;

#[path = "owner_admission_recovery.rs"]
mod admission_recovery;
#[path = "owner_admissions.rs"]
mod admissions;
#[path = "owner_read_admissions.rs"]
mod read_admissions;

#[path = "owner_file_boundary.rs"]
mod file_boundary;

#[path = "owner_drain_control.rs"]
mod drain_control;

#[path = "owner_pft_sidecars.rs"]
mod pft_sidecars;
#[path = "owner_publication_suffix.rs"]
mod publication_suffix;
#[path = "owner_withdrawal_floor.rs"]
pub(crate) mod withdrawal_floor;

pub(crate) use pft_sidecars::PublicationPayloadV1;

#[path = "owner_pending_retirement.rs"]
mod pending_retirement;
pub use pending_retirement::ArtifactPublicationRetirementV1;

#[path = "owner_current_closure.rs"]
mod current_closure;
pub use current_closure::ArtifactCurrentClosureV1;
pub use current_closure::ArtifactCurrentClosureWithdrawalV1;
pub use current_closure::ArtifactWithdrawnCurrentClosureV1;

pub use current_reader::ArtifactOwnerCurrentReaderV1;
use current_reader::ArtifactOwnerStoreReader;

#[cfg(target_os = "linux")]
#[path = "owner_original_reader.rs"]
mod original_reader;
#[cfg(target_os = "linux")]
#[path = "owner_withdrawal_frontier.rs"]
mod withdrawal_frontier;
#[cfg(target_os = "linux")]
pub use original_reader::LearningArtifactReadViewV1;

const MAX_TRUSTED_SIGNERS: usize = 32;
const MAX_HEAD_RECORDS: usize = 4_096;
const MAX_SMALL_RECORD_BYTES: usize = 16 * 1024;
const CHECKPOINT_MAGIC: &str = "HEPTA-ARTIFACT-CHECKPOINT-V1";
const REVOCATION_CHECKPOINT_MAGIC: &str = "HEPTA-ARTIFACT-REVOCATION-CHECKPOINT-V2";
#[path = "owner_revocation_host.rs"]
mod revocation;
pub use revocation::ArtifactRevocationBindingV2;
const CURRENT_HEAD_MAGIC: &str = "HEPTA-ARTIFACT-CURRENT-HEAD-V1";

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TrustedArtifactSignerV1 {
    pub signer_id: StableId,
    pub verifying_key: [u8; 32],
    pub minimum_authority_epoch: u64,
    pub maximum_authority_epoch: u64,
    pub valid_from: u64,
    pub expires_at: u64,
    pub revoked_at: Option<u64>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactOwnerTrustV1 {
    pub registry_id: StableId,
    pub withdrawal_scope_digest: Digest32,
    pub minimum_registry_generation: Generation,
    pub genesis_predecessor_head_digest: Digest32,
    pub minimum_authority_epoch: u64,
    pub writer_signers: Vec<TrustedArtifactSignerV1>,
    pub head_signers: Vec<TrustedArtifactSignerV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SignedArtifactWriterLeaseV1 {
    pub lease_id: StableId,
    pub producer_id: StableId,
    pub registry_id: StableId,
    pub withdrawal_scope_digest: Digest32,
    pub signer_id: StableId,
    pub signing_key_digest: Digest32,
    pub authority_epoch: u64,
    pub lease_generation: u64,
    pub issued_at: u64,
    pub expires_at: u64,
    pub signature: [u8; 64],
}

impl SignedArtifactWriterLeaseV1 {
    #[must_use]
    pub fn signing_bytes(&self) -> Vec<u8> {
        let mut bytes = b"hepta.learning-artifacts.writer-lease.v1".to_vec();
        push_id(&mut bytes, &self.lease_id);
        push_id(&mut bytes, &self.producer_id);
        push_id(&mut bytes, &self.registry_id);
        bytes.extend_from_slice(self.withdrawal_scope_digest.as_array());
        push_id(&mut bytes, &self.signer_id);
        bytes.extend_from_slice(self.signing_key_digest.as_array());
        for value in [
            self.authority_epoch,
            self.lease_generation,
            self.issued_at,
            self.expires_at,
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        bytes
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SignedCurrentArtifactHeadV1 {
    pub withdrawal_scope_digest: Digest32,
    pub binding: Digest32,
    pub witness: RegistryHeadWitnessV1,
    pub signature: [u8; 64],
}

impl SignedCurrentArtifactHeadV1 {
    #[must_use]
    pub fn signing_bytes(&self) -> Vec<u8> {
        let mut bytes = b"hepta.learning-artifacts.current-head.v1".to_vec();
        bytes.extend_from_slice(self.withdrawal_scope_digest.as_array());
        bytes.extend_from_slice(self.binding.as_array());
        push_id(&mut bytes, &self.witness.registry_id);
        bytes.extend_from_slice(&self.witness.generation.get().to_be_bytes());
        bytes.extend_from_slice(self.witness.head_digest.as_array());
        bytes.extend_from_slice(self.witness.predecessor_head_digest.as_array());
        bytes.extend_from_slice(&self.witness.authority_epoch.to_be_bytes());
        push_id(&mut bytes, &self.witness.signer_id);
        bytes.extend_from_slice(self.witness.signing_key_digest.as_array());
        bytes.extend_from_slice(&self.witness.issued_at.to_be_bytes());
        bytes.extend_from_slice(&self.witness.expires_at.to_be_bytes());
        bytes
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct VerifiedCurrentArtifactHeadV1 {
    pub signed: SignedCurrentArtifactHeadV1,
    pub witness_digest: Digest32,
    pub trust_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactOwnerPublicationCheckpointV1 {
    /// None preserves publication V1 bytes; irreversible denial uses its
    /// original explicit V2 domain in the same owner journal.
    pub revocation: Option<ArtifactRevocationBindingV2>,
    pub operation_id: StableId,
    pub phase: ArtifactPublicationPhaseV1,
    pub intent_digest: Digest32,
    pub admission_digest: Digest32,
    pub withdrawal_scope_digest: Digest32,
    pub withdrawal_head_digest: Digest32,
    pub expected_registry_predecessor_head: Digest32,
    pub state_digest: Digest32,
    pub original_writer_lease_digest: Digest32,
    pub registry_receipt: Option<RegistrySnapshotReceipt>,
    pub witness_receipt: Option<RegistryHeadWitnessReceipt>,
    pub acknowledged_at: Option<u64>,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactOwnerRecoveryV1 {
    pub checkpoint: ArtifactOwnerPublicationCheckpointV1,
    pub requires_exact_snapshot: bool,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug)]
struct VerifiedArtifactWriterLeaseV1 {
    producer_id: StableId,
    lease_digest: Digest32,
}

#[derive(Clone, Debug)]
pub struct ArtifactOwnerVerifierV1 {
    trust: ArtifactOwnerTrustV1,
    trust_digest: Digest32,
    writer_signers: BTreeMap<StableId, TrustedArtifactSignerV1>,
    head_signers: BTreeMap<StableId, TrustedArtifactSignerV1>,
}

impl ArtifactOwnerVerifierV1 {
    pub fn new(mut trust: ArtifactOwnerTrustV1) -> Result<Self, ArtifactOwnerHostError> {
        if trust.withdrawal_scope_digest.is_zero()
            || trust.minimum_authority_epoch == 0
            || trust.writer_signers.is_empty()
            || trust.writer_signers.len() > MAX_TRUSTED_SIGNERS
            || trust.head_signers.is_empty()
            || trust.head_signers.len() > MAX_TRUSTED_SIGNERS
        {
            return Err(ArtifactOwnerHostError::InvalidTrust);
        }
        trust
            .writer_signers
            .sort_by(|left, right| left.signer_id.cmp(&right.signer_id));
        trust
            .head_signers
            .sort_by(|left, right| left.signer_id.cmp(&right.signer_id));
        let writer_signers = validate_signers(&trust.writer_signers)?;
        let head_signers = validate_signers(&trust.head_signers)?;

        let mut bytes = b"hepta.learning-artifacts.owner-trust.v1".to_vec();
        push_id(&mut bytes, &trust.registry_id);
        bytes.extend_from_slice(trust.withdrawal_scope_digest.as_array());
        bytes.extend_from_slice(&trust.minimum_registry_generation.get().to_be_bytes());
        bytes.extend_from_slice(trust.genesis_predecessor_head_digest.as_array());
        bytes.extend_from_slice(&trust.minimum_authority_epoch.to_be_bytes());
        digest_signer_set(&mut bytes, &trust.writer_signers);
        digest_signer_set(&mut bytes, &trust.head_signers);
        Ok(Self {
            trust,
            trust_digest: Digest32::of_bytes(&bytes),
            writer_signers,
            head_signers,
        })
    }

    #[must_use]
    pub const fn trust_digest(&self) -> Digest32 {
        self.trust_digest
    }

    /// Authenticate one CURRENT head and the exact immutable registry snapshot
    /// backing it. The returned view is opaque outside this crate and is the
    /// only public input accepted by final-use candidate revalidation.
    pub fn verify_current_registry_view(
        &self,
        snapshot_file: File,
        snapshot_receipt: RegistrySnapshotReceipt,
        signed_head: &SignedCurrentArtifactHeadV1,
        requirement: &RegistryHeadRequirementV1,
    ) -> Result<VerifiedCurrentRegistryViewV1, ArtifactOwnerHostError> {
        let verified = self.verify_signed_head(
            signed_head,
            requirement,
            /*require_current_signer*/ true,
        )?;
        if snapshot_receipt.binding != signed_head.binding
            || snapshot_receipt.head_digest != signed_head.witness.head_digest
        {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        let registry = read_registry_snapshot(snapshot_file, snapshot_receipt)?;
        if registry.snapshot().head_digest != signed_head.witness.head_digest {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        let mut view = VerifiedCurrentRegistryViewV1::new(
            snapshot_receipt,
            registry,
            verified.witness_digest,
            verified.trust_digest,
            verified.signed,
        );
        let signer = self
            .head_signers
            .get(&signed_head.witness.signer_id)
            .ok_or(ArtifactOwnerHostError::UnknownSigner)?;
        view.bind_use_window(
            crate::VerifiedCurrentRegistryUseWindowV1::from_verified_head(
                &signed_head.witness,
                signer,
                requirement.now,
            ),
        );
        Ok(view)
    }

    fn verify_writer_lease(
        &self,
        lease: &SignedArtifactWriterLeaseV1,
        now: u64,
    ) -> Result<VerifiedArtifactWriterLeaseV1, ArtifactOwnerHostError> {
        if lease.registry_id != self.trust.registry_id
            || lease.withdrawal_scope_digest != self.trust.withdrawal_scope_digest
            || lease.authority_epoch < self.trust.minimum_authority_epoch
            || lease.authority_epoch == 0
            || lease.lease_generation == 0
            || lease.issued_at > now
            || now > lease.expires_at
            || lease.issued_at > lease.expires_at
        {
            return Err(ArtifactOwnerHostError::WriterLeaseContext);
        }
        let signer = self
            .writer_signers
            .get(&lease.signer_id)
            .ok_or(ArtifactOwnerHostError::UnknownSigner)?;
        verify_signer_context(
            signer,
            lease.signing_key_digest,
            lease.authority_epoch,
            lease.issued_at,
            now,
            /*require_current*/ true,
        )?;
        verify_signature(
            &signer.verifying_key,
            &lease.signing_bytes(),
            &lease.signature,
        )?;
        let mut digest_bytes = lease.signing_bytes();
        digest_bytes.extend_from_slice(&lease.signature);
        Ok(VerifiedArtifactWriterLeaseV1 {
            producer_id: lease.producer_id.clone(),
            lease_digest: Digest32::of_bytes(&digest_bytes),
        })
    }

    fn verify_signed_head(
        &self,
        signed: &SignedCurrentArtifactHeadV1,
        requirement: &RegistryHeadRequirementV1,
        require_current_signer: bool,
    ) -> Result<VerifiedCurrentArtifactHeadV1, ArtifactOwnerHostError> {
        if signed.withdrawal_scope_digest != self.trust.withdrawal_scope_digest
            || signed.binding.is_zero()
        {
            return Err(ArtifactOwnerHostError::CurrentHeadContext);
        }
        let signer = self
            .head_signers
            .get(&signed.witness.signer_id)
            .ok_or(ArtifactOwnerHostError::UnknownSigner)?;
        verify_signer_context(
            signer,
            signed.witness.signing_key_digest,
            signed.witness.authority_epoch,
            signed.witness.issued_at,
            requirement.now,
            require_current_signer,
        )?;
        verify_signature(
            &signer.verifying_key,
            &signed.signing_bytes(),
            &signed.signature,
        )?;
        let receipt = validate_registry_head_witness(&signed.witness, requirement)
            .map_err(|_| ArtifactOwnerHostError::CurrentHeadContext)?;
        Ok(VerifiedCurrentArtifactHeadV1 {
            signed: signed.clone(),
            witness_digest: receipt.witness_digest,
            trust_digest: self.trust_digest,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

/// The one named local product writer for learning artifacts.
///
/// Construction acquires an exclusive OS file lock. The lock, trust snapshot
/// and signed lease stay immutable for the host lifetime. A new lease or trust
/// generation requires constructing a new host.
pub struct LearningArtifactOwnerHost {
    root: PathBuf,
    writer_fence: Arc<RetainedArtifactOwnerFence>,
    observation_fence: owner_observation::CurrentObservationFenceV1,
    #[cfg(test)]
    pub(crate) acknowledgement_sync_fault: std::sync::atomic::AtomicBool,
    #[cfg(test)]
    pub(crate) revocation_checkpoint_sync_fault:
        std::sync::Mutex<Option<ArtifactPublicationPhaseV1>>,
    verifier: ArtifactOwnerVerifierV1,
    lease: SignedArtifactWriterLeaseV1,
    verified_lease: VerifiedArtifactWriterLeaseV1,
    required_current_head: Option<SignedCurrentArtifactHeadV1>,
    complete_provenance_required: bool,
}

impl fmt::Debug for LearningArtifactOwnerHost {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("LearningArtifactOwnerHost")
            .field("root", &self.root)
            .field("trust_digest", &self.verifier.trust_digest())
            .field("producer_id", &self.verified_lease.producer_id)
            .finish()
    }
}

impl LearningArtifactOwnerHost {
    fn store_reader(&self) -> ArtifactOwnerStoreReader<'_> {
        ArtifactOwnerStoreReader {
            root: &self.root,
            verifier: &self.verifier,
            required_current_head: self.required_current_head.as_ref(),
        }
    }

    pub fn open(
        root: impl AsRef<Path>,
        trust: ArtifactOwnerTrustV1,
        lease: SignedArtifactWriterLeaseV1,
        now: u64,
    ) -> Result<Self, ArtifactOwnerHostError> {
        let host =
            Self::open_internal(root, trust, lease, /*required_current_head*/ None, now)?;
        host.reject_activated_withdrawal_frontier()?;
        Ok(host)
    }

    /// Open with an independently retained signed current-head floor.
    ///
    /// This is the production restart path after a current head has ever been
    /// published. Restoring an older local backup that does not contain and
    /// extend this anchor fails closed even when the restored directory is
    /// internally self-consistent.
    pub fn open_with_required_current_head(
        root: impl AsRef<Path>,
        trust: ArtifactOwnerTrustV1,
        lease: SignedArtifactWriterLeaseV1,
        required_current_head: SignedCurrentArtifactHeadV1,
        now: u64,
    ) -> Result<Self, ArtifactOwnerHostError> {
        let host = Self::open_internal(root, trust, lease, Some(required_current_head), now)?;
        host.reject_activated_withdrawal_frontier()?;
        host.discover_current_head(now)?;
        Ok(host)
    }

    fn open_internal(
        root: impl AsRef<Path>,
        trust: ArtifactOwnerTrustV1,
        lease: SignedArtifactWriterLeaseV1,
        required_current_head: Option<SignedCurrentArtifactHeadV1>,
        now: u64,
    ) -> Result<Self, ArtifactOwnerHostError> {
        let verifier = ArtifactOwnerVerifierV1::new(trust)?;
        let verified_lease = verifier.verify_writer_lease(&lease, now)?;
        // Creation permissions must not depend on the service manager's umask.
        // DirBuilder leaves existing paths and their permissions unchanged.
        let mut directories = fs::DirBuilder::new();
        directories.recursive(/*recursive*/ true);
        #[cfg(unix)]
        directories.mode(/*mode*/ 0o700);
        directories.create(root.as_ref())?;
        let root = fs::canonicalize(root)?;
        for directory in [
            "writer",
            "transactions",
            "payloads",
            "registries",
            "witnesses",
            "heads",
        ] {
            ensure_real_directory(&root, directory)?;
        }
        let fence_path = root.join("writer").join("owner.lock");
        match owner_file_metadata(&fence_path) {
            Ok(_) | Err(ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)) => {}
            Err(error) => return Err(error),
        }
        let mut options = OpenOptions::new();
        options.read(true).write(true).create(true);
        #[cfg(unix)]
        options.mode(0o600);
        let writer_fence = options.open(&fence_path)?;
        match writer_fence.try_lock() {
            Ok(()) => {}
            Err(TryLockError::WouldBlock) => return Err(ArtifactOwnerHostError::WriterFenceBusy),
            Err(TryLockError::Error(error)) => return Err(error.into()),
        }
        verify_owner_file(&writer_fence, &fence_path)?;
        let observation_fence =
            owner_observation::CurrentObservationFenceV1::create_for_writer(&root)?;
        Ok(Self {
            root,
            writer_fence: Arc::new(RetainedArtifactOwnerFence { file: writer_fence }),
            observation_fence,
            #[cfg(test)]
            acknowledgement_sync_fault: std::sync::atomic::AtomicBool::new(/*v*/ false),
            #[cfg(test)]
            revocation_checkpoint_sync_fault: std::sync::Mutex::new(/*t*/ None),
            verifier,
            lease,
            verified_lease,
            required_current_head,
            complete_provenance_required: false,
        })
    }

    #[must_use]
    pub fn producer_id(&self) -> &StableId {
        &self.verified_lease.producer_id
    }

    #[must_use]
    pub const fn writer_lease_digest(&self) -> Digest32 {
        self.verified_lease.lease_digest
    }

    #[must_use]
    pub fn trust_digest(&self) -> Digest32 {
        self.verifier.trust_digest()
    }

    fn require_current_writer(
        &self,
        now: u64,
    ) -> Result<VerifiedArtifactWriterLeaseV1, ArtifactOwnerHostError> {
        verify_owner_file(
            &self.writer_fence.file,
            &self.root.join("writer").join("owner.lock"),
        )?;
        self.verifier.verify_writer_lease(&self.lease, now)
    }

    pub fn begin_publication(
        &self,
        operation_id: StableId,
        admission: WithdrawalBoundArtifactAdmissionV3,
        withdrawal_registry: &DatasetWithdrawalRegistry,
        registry: &ArtifactRegistry,
        expected_registry_predecessor_head: Digest32,
        now: u64,
    ) -> Result<ArtifactPublicationTransactionV1, ArtifactOwnerHostError> {
        let writer = self.require_current_writer(now)?;
        self.require_no_pending_dataset_revocation()?;
        self.require_unretired_operation(&operation_id)?;
        if admission.validated_manifest.manifest.producer_id != writer.producer_id
            || admission.withdrawal_scope_digest != self.verifier.trust.withdrawal_scope_digest
            || withdrawal_registry.scope_digest()
                != Some(self.verifier.trust.withdrawal_scope_digest)
        {
            return Err(ArtifactOwnerHostError::WriterLeaseContext);
        }
        self.require_publication_capacity(registry, Some(&operation_id))?;
        let transaction = ArtifactPublicationTransactionV1::begin(
            operation_id,
            admission,
            withdrawal_registry,
            registry,
            expected_registry_predecessor_head,
            now,
        )?;
        if self.complete_provenance_required {
            self.store_reader()
                .validate_parent_provenance(&transaction.intent().admission, registry)?;
            self.persist_admission(&transaction.intent().admission)?;
        }
        self.persist_checkpoint(&transaction)?;
        Ok(transaction)
    }

    /// Append the compatibility registration under the owner fence. The full
    /// V2/V3 admission remains authoritative in the publication transaction.
    pub fn stage_compatibility_registration(
        &self,
        transaction: &ArtifactPublicationTransactionV1,
        registry: &mut ArtifactRegistry,
        now: u64,
    ) -> Result<RegistryAppendReceipt, ArtifactOwnerHostError> {
        let writer = self.require_current_writer(now)?;
        self.require_unretired_operation(&transaction.intent().operation_id)?;
        let admission = &transaction.intent().admission;
        let v2 = &admission.validated_manifest.manifest;
        if v2.producer_id != writer.producer_id {
            return Err(ArtifactOwnerHostError::WriterLeaseContext);
        }
        if registry.snapshot().head_digest
            != transaction.intent().expected_registry_predecessor_head
        {
            return Err(ArtifactOwnerHostError::RegistryPredecessorMismatch);
        }
        if self.complete_provenance_required {
            self.store_reader()
                .validate_parent_provenance(admission, registry)?;
        }
        let event_id = StableId::new(format!(
            "artifact-publication:{}",
            transaction.intent().intent_digest
        ))
        .map_err(|_| ArtifactOwnerHostError::InternalInvariant)?;
        Ok(registry.append(ArtifactEvent::Register {
            event_id,
            manifest: admission.validated_manifest.compatibility_manifest(),
        })?)
    }

    /// Persist or reconcile immutable payload bytes, then checkpoint the
    /// PayloadDurable phase. Existing bytes are accepted only after full
    /// registry-bound digest and length validation.
    pub fn ensure_payload_durable(
        &self,
        transaction: &mut ArtifactPublicationTransactionV1,
        staged_registry: &ArtifactRegistry,
        bytes: &[u8],
        now: u64,
    ) -> Result<PathBuf, ArtifactOwnerHostError> {
        if crate::pft_parameter_shards::is_pft_parameter_shards_v1(bytes) {
            return Err(ArtifactOwnerHostError::ShardedPayloadRequired);
        }
        self.ensure_payload_durable_inner(transaction, staged_registry, bytes, now)
    }

    fn ensure_payload_durable_inner(
        &self,
        transaction: &mut ArtifactPublicationTransactionV1,
        staged_registry: &ArtifactRegistry,
        bytes: &[u8],
        now: u64,
    ) -> Result<PathBuf, ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        self.require_no_pending_dataset_revocation()?;
        self.require_unretired_operation(&transaction.intent().operation_id)?;
        self.require_original_publication_checkpoint(transaction)?;
        let manifest = &transaction.intent().admission.validated_manifest.manifest;
        let relative = PathBuf::from("payloads").join(format!(
            "{}-{}.bin",
            manifest.artifact_id, manifest.bytes_digest
        ));
        let (digest, length) = match write_candidate_payload_beneath(
            &self.root,
            &relative,
            staged_registry,
            &manifest.artifact_id,
            bytes,
        ) {
            Ok(digest) => (digest, bytes.len() as u64),
            Err(crate::ArtifactStorageError::AlreadyExists) => {
                let path = self.root.join(&relative);
                let file = open_owner_file(&path)?;
                let loaded = read_candidate_payload(
                    file.try_clone()?,
                    staged_registry,
                    &manifest.artifact_id,
                )?;
                verify_owner_file(&file, &path)?;
                sync_recovered_owner_file(&file, &path)?;
                (Digest32::of_bytes(&loaded), loaded.len() as u64)
            }
            Err(error) => return Err(error.into()),
        };
        sync_owner_directory(&self.root.join("payloads"))?;
        transaction.record_payload_durable(digest, length)?;
        self.persist_checkpoint(transaction)?;
        Ok(relative)
    }

    pub fn ensure_registry_durable(
        &self,
        transaction: &mut ArtifactPublicationTransactionV1,
        registry: &ArtifactRegistry,
        withdrawal_registry: &DatasetWithdrawalRegistry,
        binding: Digest32,
        now: u64,
    ) -> Result<RegistrySnapshotReceipt, ArtifactOwnerHostError> {
        self.require_ordinary_payload(transaction, now)?;
        self.ensure_registry_durable_inner(transaction, registry, withdrawal_registry, binding, now)
    }

    fn ensure_registry_durable_inner(
        &self,
        transaction: &mut ArtifactPublicationTransactionV1,
        registry: &ArtifactRegistry,
        withdrawal_registry: &DatasetWithdrawalRegistry,
        binding: Digest32,
        now: u64,
    ) -> Result<RegistrySnapshotReceipt, ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        self.require_no_pending_dataset_revocation()?;
        self.require_unretired_operation(&transaction.intent().operation_id)?;
        self.require_original_publication_checkpoint(transaction)?;
        if registry.records().last().is_some_and(|record| {
            matches!(
                &record.event,
                ArtifactEvent::Quarantine(_) | ArtifactEvent::Revoke(_)
            )
        }) {
            self.require_state_change_transaction(transaction, now)?;
            Self::require_suffix_registry_binding(transaction, registry)?;
        }
        self.persist_manifest_provenance(transaction, registry)?;
        let encoded = encode_snapshot(registry, binding)?;
        let expected = RegistrySnapshotReceipt {
            binding,
            head_digest: registry.snapshot().head_digest,
            file_digest: Digest32::of_bytes(&encoded),
            records: registry.records().len(),
            encoded_bytes: encoded.len(),
        };
        let relative = PathBuf::from("registries").join(format!(
            "{}-{}.snapshot",
            expected.head_digest, expected.file_digest
        ));
        let receipt =
            match write_registry_snapshot_beneath(&self.root, &relative, registry, binding) {
                Ok(receipt) => receipt,
                Err(crate::ArtifactStorageError::AlreadyExists) => {
                    let path = self.root.join(&relative);
                    let file = open_owner_file(&path)?;
                    let reopened = read_registry_snapshot(file.try_clone()?, expected)?;
                    verify_owner_file(&file, &path)?;
                    if reopened.snapshot().head_digest != expected.head_digest {
                        return Err(ArtifactOwnerHostError::CheckpointMismatch);
                    }
                    sync_recovered_owner_file(&file, &path)?;
                    expected
                }
                Err(error) => return Err(error.into()),
            };
        sync_owner_directory(&self.root.join("registries"))?;
        transaction.record_registry_durable(registry, receipt, withdrawal_registry, now)?;
        self.persist_checkpoint(transaction)?;
        Ok(receipt)
    }

    /// Publish an authenticated immutable head record and the canonical witness
    /// file, then checkpoint WitnessDurable. A crash after head creation but
    /// before the checkpoint is reconciled by exact existing-file validation.
    pub fn ensure_witness_durable(
        &self,
        transaction: &mut ArtifactPublicationTransactionV1,
        signed: &SignedCurrentArtifactHeadV1,
        withdrawal_registry: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<RegistryHeadWitnessReceipt, ArtifactOwnerHostError> {
        self.require_ordinary_payload(transaction, now)?;
        self.ensure_witness_durable_inner(transaction, signed, withdrawal_registry, now)
    }

    fn ensure_witness_durable_inner(
        &self,
        transaction: &mut ArtifactPublicationTransactionV1,
        signed: &SignedCurrentArtifactHeadV1,
        withdrawal_registry: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<RegistryHeadWitnessReceipt, ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        self.require_no_pending_dataset_revocation()?;
        self.require_unretired_operation(&transaction.intent().operation_id)?;
        self.require_original_publication_checkpoint(transaction)?;
        let current = self.discover_current_head(now)?;
        let expected_predecessor = transaction.intent().expected_registry_predecessor_head;
        let requirement = match current.as_ref() {
            Some(current) if current.signed.witness.head_digest == signed.witness.head_digest => {
                RegistryHeadRequirementV1 {
                    registry_id: self.verifier.trust.registry_id.clone(),
                    minimum_generation: signed.witness.generation,
                    expected_predecessor_head_digest: expected_predecessor,
                    minimum_authority_epoch: self.verifier.trust.minimum_authority_epoch,
                    now,
                }
            }
            Some(current) if current.signed.witness.head_digest == expected_predecessor => {
                RegistryHeadRequirementV1 {
                    registry_id: self.verifier.trust.registry_id.clone(),
                    minimum_generation: current
                        .signed
                        .witness
                        .generation
                        .next()
                        .map_err(|_| ArtifactOwnerHostError::CurrentHeadContext)?,
                    expected_predecessor_head_digest: expected_predecessor,
                    minimum_authority_epoch: current.signed.witness.authority_epoch,
                    now,
                }
            }
            None if expected_predecessor == self.verifier.trust.genesis_predecessor_head_digest => {
                RegistryHeadRequirementV1 {
                    registry_id: self.verifier.trust.registry_id.clone(),
                    minimum_generation: self.verifier.trust.minimum_registry_generation,
                    expected_predecessor_head_digest: expected_predecessor,
                    minimum_authority_epoch: self.verifier.trust.minimum_authority_epoch,
                    now,
                }
            }
            Some(_) | None => return Err(ArtifactOwnerHostError::CurrentHeadConflict),
        };
        let verified = self.verifier.verify_signed_head(
            signed,
            &requirement,
            /*require_current_signer*/ true,
        )?;
        let encoded = encode_head_witness(&signed.witness, signed.binding)?;
        let expected_receipt = RegistryHeadWitnessReceipt {
            binding: signed.binding,
            witness_digest: verified.witness_digest,
            file_digest: Digest32::of_bytes(&encoded),
            encoded_bytes: encoded.len(),
        };
        // Validate the full transition before publishing any witness or CURRENT.
        // Keep the original state until the durable head is read back exactly.
        let mut staged = transaction.clone();
        staged.record_witness_durable(
            &signed.witness,
            &requirement,
            expected_receipt,
            withdrawal_registry,
            now,
        )?;
        let relative = Self::witness_path(signed.witness.generation, verified.witness_digest);
        let receipt = match write_registry_head_witness_beneath(
            &self.root,
            &relative,
            &signed.witness,
            &requirement,
            signed.binding,
        ) {
            Ok(receipt) => receipt,
            Err(crate::ArtifactStorageError::AlreadyExists) => {
                let path = self.root.join(&relative);
                let file = open_owner_file(&path)?;
                let reopened =
                    read_registry_head_witness(file.try_clone()?, expected_receipt, &requirement)?;
                verify_owner_file(&file, &path)?;
                if reopened != signed.witness {
                    return Err(ArtifactOwnerHostError::CurrentHeadConflict);
                }
                sync_recovered_owner_file(&file, &path)?;
                expected_receipt
            }
            Err(error) => return Err(error.into()),
        };
        if receipt != expected_receipt {
            return Err(ArtifactPublicationError::WitnessReceiptMismatch.into());
        }
        sync_owner_directory(&self.root.join("witnesses"))?;
        self.persist_signed_head_record(signed)?;
        let discovered = self
            .discover_current_head(now)?
            .ok_or(ArtifactOwnerHostError::CurrentHeadConflict)?;
        if discovered.signed != *signed {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        *transaction = staged;
        self.persist_checkpoint(transaction)?;
        Ok(receipt)
    }

    pub fn acknowledge(
        &self,
        transaction: &mut ArtifactPublicationTransactionV1,
        withdrawal_registry: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<crate::ArtifactPublicationReceiptV1, ArtifactOwnerHostError> {
        self.require_ordinary_payload(transaction, now)?;
        self.acknowledge_inner(transaction, withdrawal_registry, now)
    }

    fn acknowledge_inner(
        &self,
        transaction: &mut ArtifactPublicationTransactionV1,
        withdrawal_registry: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<crate::ArtifactPublicationReceiptV1, ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        self.require_no_pending_dataset_revocation()?;
        self.require_unretired_operation(&transaction.intent().operation_id)?;
        self.require_original_publication_checkpoint(transaction)?;
        let current = self
            .discover_current_head(now)?
            .ok_or(ArtifactOwnerHostError::CurrentHeadConflict)?;
        let snapshot = transaction.snapshot();
        let witness = &current.signed.witness;
        let witness_receipt = snapshot
            .witness_receipt
            .ok_or(ArtifactOwnerHostError::CurrentHeadConflict)?;
        if snapshot.registry_receipt.map(|receipt| receipt.head_digest) != Some(witness.head_digest)
            || witness_receipt.witness_digest != current.witness_digest
            || witness_receipt.binding != current.signed.binding
        {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        // CURRENT and the independently persisted witness are separate files.
        // Reopen the witness before acknowledging, including after a restart.
        let requirement = RegistryHeadRequirementV1 {
            registry_id: witness.registry_id.clone(),
            minimum_generation: witness.generation,
            expected_predecessor_head_digest: snapshot.intent.expected_registry_predecessor_head,
            minimum_authority_epoch: witness.authority_epoch,
            now,
        };
        let path = self.root.join(Self::witness_path(
            witness.generation,
            witness_receipt.witness_digest,
        ));
        let file = open_owner_file(&path)?;
        if read_registry_head_witness(file.try_clone()?, witness_receipt, &requirement)? != *witness
        {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        verify_owner_file(&file, &path)?;
        let receipt = transaction.acknowledge(withdrawal_registry, now)?;
        self.persist_checkpoint(transaction)?;
        Ok(receipt)
    }

    fn witness_path(generation: Generation, witness_digest: Digest32) -> PathBuf {
        PathBuf::from("witnesses").join(format!("{}-{witness_digest}.witness", generation.get()))
    }

    /// Recover an exact durable registry snapshot by its chain head.
    ///
    /// The genesis predecessor resolves to an empty registry. Non-genesis heads
    /// must be bound by at least one RegistryDurable-or-later transaction
    /// checkpoint, and every matching checkpoint must name the same receipt.
    pub fn recover_registry_by_head(
        &self,
        head_digest: Digest32,
    ) -> Result<ArtifactRegistry, ArtifactOwnerHostError> {
        if self.complete_provenance_required {
            admission_recovery::all_checkpoints(self)?;
        }
        if head_digest == self.verifier.trust.genesis_predecessor_head_digest {
            return Ok(ArtifactRegistry::new());
        }
        let mut matched: Option<RegistrySnapshotReceipt> = None;
        for entry in fs::read_dir(self.root.join("transactions"))? {
            let entry = entry?;
            let metadata = fs::symlink_metadata(entry.path())?;
            if metadata.file_type().is_symlink() || !metadata.is_file() {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            }
            if entry.path().extension().and_then(|value| value.to_str()) != Some("checkpoint") {
                continue;
            }
            let checkpoint =
                decode_checkpoint(&read_small_record(&entry.path(), MAX_SMALL_RECORD_BYTES)?)?;
            if phase_code(checkpoint.phase)
                < phase_code(ArtifactPublicationPhaseV1::RegistryDurable)
            {
                continue;
            }
            let Some(receipt) = checkpoint.registry_receipt else {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            };
            if receipt.head_digest != head_digest {
                continue;
            }
            match matched {
                Some(existing) if existing != receipt => {
                    return Err(ArtifactOwnerHostError::IdentityConflict);
                }
                Some(_) => {}
                None => matched = Some(receipt),
            }
        }
        let receipt = matched.ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
        self.read_durable_registry(receipt)
    }

    /// Recover only after the complete CURRENT chain and retained floor validate.
    pub(crate) fn recover_registry_from_current_chain(
        &self,
        head_digest: Digest32,
        now: u64,
    ) -> Result<ArtifactRegistry, ArtifactOwnerHostError> {
        if head_digest == self.verifier.trust.genesis_predecessor_head_digest {
            return self.recover_registry_by_head(head_digest);
        }
        let store = self.store_reader();
        let verified = store.verified_registry_head(head_digest, now)?;
        store.recover_registry_at_verified_head(&verified, self)
    }

    pub(crate) fn require_independent_current_head(&self) -> Result<(), ArtifactOwnerHostError> {
        if self.required_current_head.is_none() {
            return Err(ArtifactOwnerHostError::CurrentHeadFloorRequired);
        }
        Ok(())
    }

    pub(crate) fn read_durable_registry(
        &self,
        receipt: RegistrySnapshotReceipt,
    ) -> Result<ArtifactRegistry, ArtifactOwnerHostError> {
        let path = self.root.join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest
        ));
        let file = open_owner_file(&path)?;
        let registry = read_registry_snapshot(file.try_clone()?, receipt)?;
        verify_owner_file(&file, &path)?;
        Ok(registry)
    }

    /// Return the authenticated exact registry view backing the newest signed
    /// CURRENT head discovered by this owner. The opaque result cannot be
    /// fabricated from a bare file and receipt by a product consumer.
    pub fn current_registry_view(
        &self,
        now: u64,
    ) -> Result<VerifiedCurrentRegistryViewV1, ArtifactOwnerHostError> {
        Ok(self
            .store_reader()
            .current_registry_view_for_owner(now, self)?
            .0)
    }

    /// Recheck an opaque view's retained authority against this live owner's
    /// immutable trust. The service separately pins its current registry head.
    /// This does not read CURRENT, authenticate a raw head, or refresh a grant.
    pub(crate) fn revalidate_current_registry_view(
        &self,
        view: &VerifiedCurrentRegistryViewV1,
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        live_authority::revalidate_retained_current_view(&self.verifier, view, now)
    }

    pub fn recover_current_registry(
        &self,
        now: u64,
    ) -> Result<ArtifactRegistry, ArtifactOwnerHostError> {
        self.store_reader()
            .recover_current_registry_for_owner(now, self)
    }

    /// Return the latest non-terminal transaction checkpoints. Product service
    /// composition uses this as a startup fence: unrelated writes may not start
    /// while a prior operation still requires reconciliation.
    pub fn recovery_required_operations(
        &self,
    ) -> Result<Vec<ArtifactOwnerPublicationCheckpointV1>, ArtifactOwnerHostError> {
        if self.complete_provenance_required {
            return admission_recovery::recovery_required_operations(self);
        }
        self.store_reader().recovery_required_operations()
    }

    pub fn recover_publication(
        &self,
        operation_id: &StableId,
    ) -> Result<Option<ArtifactOwnerRecoveryV1>, ArtifactOwnerHostError> {
        if self.complete_provenance_required {
            let latest = admission_recovery::recover_checkpoint_chain(self, operation_id)?;
            if let Some(checkpoint) = latest.as_ref() {
                admission_recovery::validate_recovered_registry(&self.store_reader(), checkpoint)?;
            }
            return Ok(latest.map(|checkpoint| ArtifactOwnerRecoveryV1 {
                requires_exact_snapshot: checkpoint.phase
                    != ArtifactPublicationPhaseV1::Acknowledged,
                checkpoint,
                authority: AuthorityPosture::DENY_ALL,
            }));
        }
        self.store_reader().recover_publication(operation_id)
    }

    /// Resume only when the caller can reproduce the exact digest-bound
    /// transaction snapshot matching the durable host checkpoint.
    pub fn resume_publication(
        &self,
        snapshot: ArtifactPublicationTransactionSnapshotV1,
        now: u64,
    ) -> Result<ArtifactPublicationTransactionV1, ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        self.require_unretired_operation(&snapshot.intent.operation_id)?;
        let recovery = self
            .recover_publication(&snapshot.intent.operation_id)?
            .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
        let expected =
            checkpoint_from_snapshot(&snapshot, recovery.checkpoint.original_writer_lease_digest);
        if expected != recovery.checkpoint {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        Ok(ArtifactPublicationTransactionV1::from_snapshot(snapshot)?)
    }

    pub fn discover_current_head(
        &self,
        now: u64,
    ) -> Result<Option<VerifiedCurrentArtifactHeadV1>, ArtifactOwnerHostError> {
        self.store_reader().discover_current_head(now)
    }

    fn persist_checkpoint(
        &self,
        transaction: &ArtifactPublicationTransactionV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        let checkpoint =
            checkpoint_from_snapshot(&transaction.snapshot(), self.verified_lease.lease_digest);
        self.persist_publication_checkpoint(&checkpoint)
    }

    fn persist_publication_checkpoint(
        &self,
        checkpoint: &ArtifactOwnerPublicationCheckpointV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        let bytes = encode_checkpoint(checkpoint);
        write_create_only_or_exact_before_sync(
            &self.checkpoint_path(&checkpoint.operation_id, checkpoint.phase),
            &bytes,
            || {
                #[cfg(test)]
                if checkpoint.revocation.is_some() {
                    let mut fault = self
                        .revocation_checkpoint_sync_fault
                        .lock()
                        .map_err(|_| ArtifactOwnerHostError::InternalInvariant)?;
                    if fault.as_ref() == Some(&checkpoint.phase) {
                        *fault = None;
                        return Err(ArtifactOwnerHostError::Indeterminate);
                    }
                }
                #[cfg(test)]
                if checkpoint.phase == ArtifactPublicationPhaseV1::Acknowledged
                    && self
                        .acknowledgement_sync_fault
                        .swap(/*val*/ false, std::sync::atomic::Ordering::Relaxed)
                {
                    return Err(ArtifactOwnerHostError::Indeterminate);
                }
                Ok(())
            },
        )
    }

    fn checkpoint_path(
        &self,
        operation_id: &StableId,
        phase: ArtifactPublicationPhaseV1,
    ) -> PathBuf {
        self.store_reader().checkpoint_path(operation_id, phase)
    }

    fn persist_signed_head_record(
        &self,
        signed: &SignedCurrentArtifactHeadV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        write_create_only_or_exact(
            &self.signed_head_record_path(signed),
            &encode_signed_head(signed),
        )
    }

    fn signed_head_record_path(&self, signed: &SignedCurrentArtifactHeadV1) -> PathBuf {
        self.store_reader().signed_head_record_path(signed)
    }
}

fn checkpoint_from_snapshot(
    snapshot: &ArtifactPublicationTransactionSnapshotV1,
    original_writer_lease_digest: Digest32,
) -> ArtifactOwnerPublicationCheckpointV1 {
    ArtifactOwnerPublicationCheckpointV1 {
        revocation: None,
        operation_id: snapshot.intent.operation_id.clone(),
        phase: snapshot.phase,
        intent_digest: snapshot.intent.intent_digest,
        admission_digest: snapshot.intent.admission.admission_digest,
        withdrawal_scope_digest: snapshot.intent.admission.withdrawal_scope_digest,
        withdrawal_head_digest: snapshot.intent.admission.withdrawal_head_digest,
        expected_registry_predecessor_head: snapshot.intent.expected_registry_predecessor_head,
        state_digest: snapshot.state_digest,
        original_writer_lease_digest,
        registry_receipt: snapshot.registry_receipt,
        witness_receipt: snapshot.witness_receipt,
        acknowledged_at: snapshot.acknowledged_at,
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn ordered_phases() -> [ArtifactPublicationPhaseV1; 5] {
    [
        ArtifactPublicationPhaseV1::Prepared,
        ArtifactPublicationPhaseV1::PayloadDurable,
        ArtifactPublicationPhaseV1::RegistryDurable,
        ArtifactPublicationPhaseV1::WitnessDurable,
        ArtifactPublicationPhaseV1::Acknowledged,
    ]
}

const fn phase_code(phase: ArtifactPublicationPhaseV1) -> u8 {
    match phase {
        ArtifactPublicationPhaseV1::Prepared => 0,
        ArtifactPublicationPhaseV1::PayloadDurable => 1,
        ArtifactPublicationPhaseV1::RegistryDurable => 2,
        ArtifactPublicationPhaseV1::WitnessDurable => 3,
        ArtifactPublicationPhaseV1::Acknowledged => 4,
    }
}

fn phase_from_code(value: &str) -> Result<ArtifactPublicationPhaseV1, ArtifactOwnerHostError> {
    match value {
        "0" => Ok(ArtifactPublicationPhaseV1::Prepared),
        "1" => Ok(ArtifactPublicationPhaseV1::PayloadDurable),
        "2" => Ok(ArtifactPublicationPhaseV1::RegistryDurable),
        "3" => Ok(ArtifactPublicationPhaseV1::WitnessDurable),
        "4" => Ok(ArtifactPublicationPhaseV1::Acknowledged),
        _ => Err(ArtifactOwnerHostError::CheckpointMismatch),
    }
}

fn encode_checkpoint(value: &ArtifactOwnerPublicationCheckpointV1) -> Vec<u8> {
    let magic = if value.revocation.is_some() {
        REVOCATION_CHECKPOINT_MAGIC
    } else {
        CHECKPOINT_MAGIC
    };
    let registry = value.registry_receipt.map_or_else(
        || "-".to_owned(),
        |receipt| {
            format!(
                "{},{},{},{},{}",
                receipt.binding,
                receipt.head_digest,
                receipt.file_digest,
                receipt.records,
                receipt.encoded_bytes
            )
        },
    );
    let witness = value.witness_receipt.map_or_else(
        || "-".to_owned(),
        |receipt| {
            format!(
                "{},{},{},{}",
                receipt.binding, receipt.witness_digest, receipt.file_digest, receipt.encoded_bytes
            )
        },
    );
    let mut bytes = format!(
        "{magic}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{registry}\n{witness}\n{}\n",
        value.operation_id,
        phase_code(value.phase),
        value.intent_digest,
        value.admission_digest,
        value.withdrawal_scope_digest,
        value.withdrawal_head_digest,
        value.expected_registry_predecessor_head,
        value.state_digest,
        value.original_writer_lease_digest,
        value
            .acknowledged_at
            .map_or_else(|| "-".to_owned(), |at| at.to_string()),
    )
    .into_bytes();
    if let Some(revocation) = &value.revocation {
        bytes.extend_from_slice(revocation.encode_suffix().as_bytes());
    }
    bytes
}

fn decode_checkpoint(
    bytes: &[u8],
) -> Result<ArtifactOwnerPublicationCheckpointV1, ArtifactOwnerHostError> {
    record_decode_scope::decode_checkpoint(bytes, || decode_checkpoint_uncached(bytes))
}

fn decode_checkpoint_uncached(
    bytes: &[u8],
) -> Result<ArtifactOwnerPublicationCheckpointV1, ArtifactOwnerHostError> {
    let text =
        std::str::from_utf8(bytes).map_err(|_| ArtifactOwnerHostError::CheckpointMismatch)?;
    let fields = text.lines().collect::<Vec<_>>();
    let revocation = match fields.first().copied() {
        Some(CHECKPOINT_MAGIC) if fields.len() == 13 => None,
        Some(REVOCATION_CHECKPOINT_MAGIC) if fields.len() == 18 => {
            Some(revocation::decode_binding(&fields[13..])?)
        }
        _ => return Err(ArtifactOwnerHostError::CheckpointMismatch),
    };
    let checkpoint = ArtifactOwnerPublicationCheckpointV1 {
        revocation,
        operation_id: StableId::new(fields[1].to_owned())
            .map_err(|_| ArtifactOwnerHostError::CheckpointMismatch)?,
        phase: phase_from_code(fields[2])?,
        intent_digest: parse_digest(fields[3])?,
        admission_digest: parse_digest(fields[4])?,
        withdrawal_scope_digest: parse_digest(fields[5])?,
        withdrawal_head_digest: parse_digest(fields[6])?,
        expected_registry_predecessor_head: parse_digest(fields[7])?,
        state_digest: parse_digest(fields[8])?,
        original_writer_lease_digest: parse_digest(fields[9])?,
        registry_receipt: parse_registry_receipt(fields[10])?,
        witness_receipt: parse_witness_receipt(fields[11])?,
        acknowledged_at: parse_optional_u64(fields[12])?,
        authority: AuthorityPosture::DENY_ALL,
    };
    if checkpoint.revocation.is_some() {
        revocation::validate_checkpoint(&checkpoint)?;
    }
    Ok(checkpoint)
}

fn parse_registry_receipt(
    value: &str,
) -> Result<Option<RegistrySnapshotReceipt>, ArtifactOwnerHostError> {
    if value == "-" {
        return Ok(None);
    }
    let fields = value.split(',').collect::<Vec<_>>();
    if fields.len() != 5 {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    Ok(Some(RegistrySnapshotReceipt {
        binding: parse_digest(fields[0])?,
        head_digest: parse_digest(fields[1])?,
        file_digest: parse_digest(fields[2])?,
        records: parse_usize(fields[3])?,
        encoded_bytes: parse_usize(fields[4])?,
    }))
}

fn parse_witness_receipt(
    value: &str,
) -> Result<Option<RegistryHeadWitnessReceipt>, ArtifactOwnerHostError> {
    if value == "-" {
        return Ok(None);
    }
    let fields = value.split(',').collect::<Vec<_>>();
    if fields.len() != 4 {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    Ok(Some(RegistryHeadWitnessReceipt {
        binding: parse_digest(fields[0])?,
        witness_digest: parse_digest(fields[1])?,
        file_digest: parse_digest(fields[2])?,
        encoded_bytes: parse_usize(fields[3])?,
    }))
}

fn encode_signed_head(value: &SignedCurrentArtifactHeadV1) -> Vec<u8> {
    format!(
        "{CURRENT_HEAD_MAGIC}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n",
        value.withdrawal_scope_digest,
        value.binding,
        value.witness.registry_id,
        value.witness.generation.get(),
        value.witness.head_digest,
        value.witness.predecessor_head_digest,
        value.witness.authority_epoch,
        value.witness.signer_id,
        value.witness.signing_key_digest,
        value.witness.issued_at,
        value.witness.expires_at,
        encode_hex(&value.signature),
    )
    .into_bytes()
}

fn decode_signed_head(bytes: &[u8]) -> Result<SignedCurrentArtifactHeadV1, ArtifactOwnerHostError> {
    record_decode_scope::decode_head(bytes, || decode_signed_head_uncached(bytes))
}

fn decode_signed_head_uncached(
    bytes: &[u8],
) -> Result<SignedCurrentArtifactHeadV1, ArtifactOwnerHostError> {
    let text =
        std::str::from_utf8(bytes).map_err(|_| ArtifactOwnerHostError::CurrentHeadContext)?;
    let fields = text.lines().collect::<Vec<_>>();
    if fields.len() != 13 || fields[0] != CURRENT_HEAD_MAGIC {
        return Err(ArtifactOwnerHostError::CurrentHeadContext);
    }
    Ok(SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: parse_digest(fields[1])?,
        binding: parse_digest(fields[2])?,
        witness: RegistryHeadWitnessV1 {
            registry_id: StableId::new(fields[3].to_owned())
                .map_err(|_| ArtifactOwnerHostError::CurrentHeadContext)?,
            generation: Generation::new(parse_u64(fields[4])?)
                .map_err(|_| ArtifactOwnerHostError::CurrentHeadContext)?,
            head_digest: parse_digest(fields[5])?,
            predecessor_head_digest: parse_digest(fields[6])?,
            authority_epoch: parse_u64(fields[7])?,
            signer_id: StableId::new(fields[8].to_owned())
                .map_err(|_| ArtifactOwnerHostError::CurrentHeadContext)?,
            signing_key_digest: parse_digest(fields[9])?,
            issued_at: parse_u64(fields[10])?,
            expires_at: parse_u64(fields[11])?,
        },
        signature: decode_signature(fields[12])?,
    })
}

fn validate_signers(
    signers: &[TrustedArtifactSignerV1],
) -> Result<BTreeMap<StableId, TrustedArtifactSignerV1>, ArtifactOwnerHostError> {
    let mut result = BTreeMap::new();
    for signer in signers {
        if signer.minimum_authority_epoch == 0
            || signer.maximum_authority_epoch < signer.minimum_authority_epoch
            || signer.valid_from > signer.expires_at
        {
            return Err(ArtifactOwnerHostError::InvalidTrust);
        }
        let key = VerifyingKey::from_bytes(&signer.verifying_key)
            .map_err(|_| ArtifactOwnerHostError::InvalidKey)?;
        if key.is_weak() {
            return Err(ArtifactOwnerHostError::InvalidKey);
        }
        if result
            .insert(signer.signer_id.clone(), signer.clone())
            .is_some()
        {
            return Err(ArtifactOwnerHostError::InvalidTrust);
        }
    }
    Ok(result)
}

fn verify_signer_context(
    signer: &TrustedArtifactSignerV1,
    signing_key_digest: Digest32,
    authority_epoch: u64,
    issued_at: u64,
    now: u64,
    require_current: bool,
) -> Result<(), ArtifactOwnerHostError> {
    if signing_key_digest != Digest32::of_bytes(&signer.verifying_key)
        || authority_epoch < signer.minimum_authority_epoch
        || authority_epoch > signer.maximum_authority_epoch
        || issued_at < signer.valid_from
        || issued_at > signer.expires_at
        || now < issued_at
    {
        return Err(ArtifactOwnerHostError::SignerContext);
    }
    if signer.revoked_at.is_some_and(|at| issued_at >= at)
        || (require_current && signer.revoked_at.is_some_and(|at| now >= at))
        || (require_current && now > signer.expires_at)
    {
        return Err(ArtifactOwnerHostError::SignerRevoked);
    }
    Ok(())
}

fn verify_signature(
    verifying_key: &[u8; 32],
    message: &[u8],
    signature: &[u8; 64],
) -> Result<(), ArtifactOwnerHostError> {
    crate::signature_verification::verify_exact(verifying_key, message, signature).map_err(
        |error| match error {
            crate::signature_verification::SignatureVerificationError::InvalidKey => {
                ArtifactOwnerHostError::InvalidKey
            }
            crate::signature_verification::SignatureVerificationError::InvalidSignature => {
                ArtifactOwnerHostError::InvalidSignature
            }
        },
    )
}

fn digest_signer_set(bytes: &mut Vec<u8>, signers: &[TrustedArtifactSignerV1]) {
    bytes.extend_from_slice(&(signers.len() as u64).to_be_bytes());
    for signer in signers {
        push_id(bytes, &signer.signer_id);
        bytes.extend_from_slice(&signer.verifying_key);
        bytes.extend_from_slice(&signer.minimum_authority_epoch.to_be_bytes());
        bytes.extend_from_slice(&signer.maximum_authority_epoch.to_be_bytes());
        bytes.extend_from_slice(&signer.valid_from.to_be_bytes());
        bytes.extend_from_slice(&signer.expires_at.to_be_bytes());
        match signer.revoked_at {
            Some(at) => {
                bytes.push(1);
                bytes.extend_from_slice(&at.to_be_bytes());
            }
            None => bytes.push(0),
        }
    }
}

fn ensure_real_directory(root: &Path, name: &str) -> Result<(), ArtifactOwnerHostError> {
    let path = root.join(name);
    match fs::symlink_metadata(&path) {
        Ok(metadata) => {
            if metadata.file_type().is_symlink() || !metadata.is_dir() {
                return Err(ArtifactOwnerHostError::PathBoundary);
            }
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            let mut directory = fs::DirBuilder::new();
            #[cfg(unix)]
            directory.mode(/*mode*/ 0o700);
            directory.create(&path)?;
        }
        Err(error) => return Err(error.into()),
    }
    sync_owner_directory(root)
}

/// On Unix, a file sync does not make creation of its directory entry durable.
/// Keep the existing publication behavior on platforms without this primitive.
fn sync_owner_directory(path: &Path) -> Result<(), ArtifactOwnerHostError> {
    #[cfg(unix)]
    File::open(path)
        .and_then(|directory| directory.sync_all())
        .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
    #[cfg(not(unix))]
    let _ = path;
    Ok(())
}

fn sync_recovered_owner_file(file: &File, path: &Path) -> Result<(), ArtifactOwnerHostError> {
    #[cfg(unix)]
    {
        let _ = path;
        file.sync_all()
            .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
    }
    #[cfg(windows)]
    {
        // FlushFileBuffers requires write access. Keep ordinary reads read-only,
        // and reopen only at the recovered-file durability barrier. The real
        // held file identity must match before the writable handle is flushed.
        let reopened = OpenOptions::new()
            .read(true)
            .write(true)
            .open(path)
            .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
        verify_owner_file(&reopened, path)?;
        if !codex_utils_path::same_file_handles(file, &reopened)
            .map_err(|_| ArtifactOwnerHostError::Indeterminate)?
        {
            return Err(ArtifactOwnerHostError::PathBoundary);
        }
        reopened
            .sync_all()
            .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
    }
    #[cfg(not(any(unix, windows)))]
    let _ = (file, path);
    Ok(())
}

fn write_create_only_or_exact(path: &Path, bytes: &[u8]) -> Result<(), ArtifactOwnerHostError> {
    write_create_only_or_exact_before_sync(path, bytes, || Ok(()))
}

fn write_create_only_or_exact_before_sync(
    path: &Path,
    bytes: &[u8],
    before_sync: impl FnOnce() -> Result<(), ArtifactOwnerHostError>,
) -> Result<(), ArtifactOwnerHostError> {
    let mut options = OpenOptions::new();
    options.read(true).write(true).create_new(true);
    #[cfg(unix)]
    options.mode(0o600);
    match options.open(path) {
        Ok(mut file) => {
            file.write_all(bytes)
                .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
            before_sync()?;
            file.sync_all()
                .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            let (file, existing) = open_small_record(path, MAX_SMALL_RECORD_BYTES)?;
            if existing != bytes {
                return Err(ArtifactOwnerHostError::IdentityConflict);
            }
            before_sync()?;
            sync_recovered_owner_file(&file, path)?;
        }
        Err(error) => return Err(error.into()),
    }
    let parent = path.parent().ok_or(ArtifactOwnerHostError::PathBoundary)?;
    sync_owner_directory(parent)
}

fn read_small_record(path: &Path, limit: usize) -> Result<Vec<u8>, ArtifactOwnerHostError> {
    open_small_record(path, limit).map(|(_, bytes)| bytes)
}

fn owner_file_metadata(path: &Path) -> Result<fs::Metadata, ArtifactOwnerHostError> {
    let located = fs::symlink_metadata(path)?;
    if !located.is_file() {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    #[cfg(unix)]
    if located.nlink() != 1 || located.mode() & 0o077 != 0 {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    Ok(located)
}

fn verify_owner_file(file: &File, path: &Path) -> Result<(), ArtifactOwnerHostError> {
    let located = owner_file_metadata(path)?;
    let opened = file.metadata()?;
    if !opened.is_file() {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    #[cfg(unix)]
    if (opened.dev(), opened.ino()) != (located.dev(), located.ino())
        || opened.nlink() != 1
        || opened.mode() & 0o077 != 0
    {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    #[cfg(not(unix))]
    let _ = located;
    Ok(())
}

/// Open only the final ordinary file component without following a Unix
/// symlink. Each caller retains its own single-link or exact terminal-pair
/// policy; the containing directories remain the fenced owner's boundary.
fn open_owner_file_read_only(path: &Path) -> std::io::Result<File> {
    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(unix)]
    options.custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC | libc::O_NONBLOCK);
    options.open(path)
}

fn open_owner_file(path: &Path) -> Result<File, ArtifactOwnerHostError> {
    let admitted = owner_file_metadata(path)?;
    let file = open_owner_file_read_only(path)?;
    #[cfg(unix)]
    {
        let opened = file.metadata()?;
        if (opened.dev(), opened.ino()) != (admitted.dev(), admitted.ino()) {
            return Err(ArtifactOwnerHostError::PathBoundary);
        }
    }
    #[cfg(not(unix))]
    let _ = admitted;
    verify_owner_file(&file, path)?;
    Ok(file)
}

fn open_small_record(path: &Path, limit: usize) -> Result<(File, Vec<u8>), ArtifactOwnerHostError> {
    let (file, bytes) = file_boundary::read_locked_small_record(open_owner_file(path)?, limit)?;
    verify_owner_file(&file, path)?;
    let _ = file.unlock();
    Ok((file, bytes))
}

fn parse_digest(value: &str) -> Result<Digest32, ArtifactOwnerHostError> {
    Digest32::from_str(value).map_err(|_| ArtifactOwnerHostError::CheckpointMismatch)
}

fn parse_u64(value: &str) -> Result<u64, ArtifactOwnerHostError> {
    value
        .parse::<u64>()
        .map_err(|_| ArtifactOwnerHostError::CheckpointMismatch)
}

fn parse_usize(value: &str) -> Result<usize, ArtifactOwnerHostError> {
    value
        .parse::<usize>()
        .map_err(|_| ArtifactOwnerHostError::CheckpointMismatch)
}

fn parse_optional_u64(value: &str) -> Result<Option<u64>, ArtifactOwnerHostError> {
    if value == "-" {
        Ok(None)
    } else {
        parse_u64(value).map(Some)
    }
}

fn encode_hex(bytes: &[u8]) -> String {
    let mut value = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        use std::fmt::Write as _;
        let _ = write!(&mut value, "{byte:02x}");
    }
    value
}

fn decode_signature(value: &str) -> Result<[u8; 64], ArtifactOwnerHostError> {
    if value.len() != 128 {
        return Err(ArtifactOwnerHostError::CurrentHeadContext);
    }
    let raw = value.as_bytes();
    let mut signature = [0u8; 64];
    for (index, output) in signature.iter_mut().enumerate() {
        let high =
            decode_hex_digit(raw[index * 2]).ok_or(ArtifactOwnerHostError::CurrentHeadContext)?;
        let low = decode_hex_digit(raw[index * 2 + 1])
            .ok_or(ArtifactOwnerHostError::CurrentHeadContext)?;
        *output = (high << 4) | low;
    }
    Ok(signature)
}

const fn decode_hex_digit(value: u8) -> Option<u8> {
    match value {
        b'0'..=b'9' => Some(value - b'0'),
        b'a'..=b'f' => Some(value - b'a' + 10),
        _ => None,
    }
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    bytes.extend_from_slice(&(value.as_str().len() as u64).to_be_bytes());
    bytes.extend_from_slice(value.as_str().as_bytes());
}

#[derive(Debug)]
pub enum ArtifactOwnerHostError {
    DatasetRevocationRecoveryRequired(StableId),
    DatasetRevocationNoticeMismatch,
    DatasetRevocationNoChange,
    DatasetRevocation(crate::DatasetRevocationError),
    ManifestProvenanceMissing,
    ManifestProvenanceMismatch,
    CurrentHeadFloorRequired,
    ParameterShards(crate::PftParameterShardErrorV1),
    ShardedPayloadRequired,
    LegacyShardedCheckpoint,
    Storage(crate::ArtifactStorageError),
    Publication(ArtifactPublicationError),
    Registry(ArtifactRegistryError),
    Io(std::io::ErrorKind),
    InvalidTrust,
    InvalidKey,
    UnknownSigner,
    InvalidSignature,
    SignerContext,
    SignerRevoked,
    WriterLeaseContext,
    WriterFenceBusy,
    CurrentObservationFence,
    CurrentObservationBusy,
    CurrentObservationUnsettled,
    UnsupportedObservationPlatform,
    WithdrawalFloorConflict,
    WithdrawalFrontierRequired,
    WithdrawalFrontierConflict,
    WithdrawalFrontierUnsupportedPlatform,
    RegistryPredecessorMismatch,
    CurrentHeadContext,
    CurrentHeadConflict,
    CurrentHeadFork,
    CurrentHeadExpired,
    CurrentHeadRollback,
    CheckpointMissing,
    CheckpointGap,
    CheckpointMismatch,
    PublicationRetired,
    RetirementNotPermitted,
    RetirementFrontierConflict,
    RetirementMismatch,
    PublicationClosedWithoutAcknowledgement,
    CurrentClosureNotPermitted,
    CurrentClosureFrontierConflict,
    CurrentClosureMismatch,
    IdentityConflict,
    ProvenanceMismatch,
    PathBoundary,
    Capacity,
    Indeterminate,
    InternalInvariant,
}

impl fmt::Display for ArtifactOwnerHostError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for ArtifactOwnerHostError {}

impl From<std::io::Error> for ArtifactOwnerHostError {
    fn from(value: std::io::Error) -> Self {
        Self::Io(value.kind())
    }
}

impl From<crate::ArtifactStorageError> for ArtifactOwnerHostError {
    fn from(value: crate::ArtifactStorageError) -> Self {
        Self::Storage(value)
    }
}

impl From<ArtifactPublicationError> for ArtifactOwnerHostError {
    fn from(value: ArtifactPublicationError) -> Self {
        Self::Publication(value)
    }
}

impl From<ArtifactRegistryError> for ArtifactOwnerHostError {
    fn from(value: ArtifactRegistryError) -> Self {
        Self::Registry(value)
    }
}

#[cfg(all(test, unix))]
#[path = "owner_file_boundary_tests.rs"]
mod file_boundary_tests;

#[cfg(test)]
#[path = "owner_host_witness_preflight_tests.rs"]
mod witness_preflight_tests;

#[cfg(test)]
mod tests {
    use super::*;
    use crate::ArtifactKind;

    use std::process::Command;
    use std::process::Stdio;
    use std::thread;
    use std::time::Duration;

    use ed25519_dalek::Signer;
    use ed25519_dalek::SigningKey;

    use crate::DatasetWithdrawalScopeV1;
    use crate::LearningArtifactManifestV2;
    use crate::ProvenanceModeV1;
    use crate::admit_manifest_at_withdrawal_head_v3;
    use crate::test_support::FixtureError;
    use crate::test_support::FixtureValue;
    use crate::test_support::artifact_test_dir;

    pub(super) fn id(value: &str) -> StableId {
        StableId::new(value.to_owned()).fixture("valid test id")
    }

    pub(super) fn digest(value: &str) -> Digest32 {
        Digest32::of_bytes(value.as_bytes())
    }

    pub(super) fn signer() -> SigningKey {
        SigningKey::from_bytes(&[7u8; 32])
    }

    fn trusted_signer(key: &SigningKey) -> TrustedArtifactSignerV1 {
        TrustedArtifactSignerV1 {
            signer_id: id("owner-authority"),
            verifying_key: key.verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 10,
            valid_from: 1,
            expires_at: 10_000,
            revoked_at: None,
        }
    }

    pub(super) fn trust(key: &SigningKey, scope_digest: Digest32) -> ArtifactOwnerTrustV1 {
        ArtifactOwnerTrustV1 {
            registry_id: id("learning-artifacts"),
            withdrawal_scope_digest: scope_digest,
            minimum_registry_generation: Generation::new(/*value*/ 1).fixture("generation"),
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![trusted_signer(key)],
            head_signers: vec![trusted_signer(key)],
        }
    }

    pub(super) fn lease(key: &SigningKey, scope_digest: Digest32) -> SignedArtifactWriterLeaseV1 {
        let mut value = SignedArtifactWriterLeaseV1 {
            lease_id: id("writer-lease"),
            producer_id: id("trainer"),
            registry_id: id("learning-artifacts"),
            withdrawal_scope_digest: scope_digest,
            signer_id: id("owner-authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            authority_epoch: 1,
            lease_generation: 1,
            issued_at: 10,
            expires_at: 1_000,
            signature: [0; 64],
        };
        value.signature = key.sign(&value.signing_bytes()).to_bytes();
        value
    }

    pub(super) fn withdrawal_scope() -> DatasetWithdrawalScopeV1 {
        DatasetWithdrawalScopeV1 {
            authority_domain_id: id("dataset-authority"),
            registry_id: id("withdrawals"),
            scope_id: id("scope"),
        }
    }

    pub(super) fn manifest() -> LearningArtifactManifestV2 {
        LearningArtifactManifestV2 {
            artifact_id: id("candidate"),
            kind: ArtifactKind::Model,
            generation: Generation::new(/*value*/ 1).fixture("generation"),
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: vec![digest("dataset")],
            lineage_digests: vec![digest("lineage")],
            predecessor_ids: Vec::new(),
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
            producer_id: id("trainer"),
            created_at: 10,
            expires_at: 1_000,
        }
    }

    pub(super) fn signed_head(
        key: &SigningKey,
        scope_digest: Digest32,
        head_digest: Digest32,
    ) -> SignedCurrentArtifactHeadV1 {
        let mut value = SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: scope_digest,
            binding: digest("binding"),
            witness: RegistryHeadWitnessV1 {
                registry_id: id("learning-artifacts"),
                generation: Generation::new(/*value*/ 1).fixture("generation"),
                head_digest,
                predecessor_head_digest: Digest32::ZERO,
                authority_epoch: 1,
                signer_id: id("owner-authority"),
                signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                issued_at: 20,
                expires_at: 1_000,
            },
            signature: [0; 64],
        };
        value.signature = key.sign(&value.signing_bytes()).to_bytes();
        value
    }

    #[test]
    fn owner_host_exclusively_fences_writer_lease() {
        let directory = artifact_test_dir();
        let key = signer();
        let scope_digest = withdrawal_scope().digest();
        let owner = LearningArtifactOwnerHost::open(
            directory.path(),
            trust(&key, scope_digest),
            lease(&key, scope_digest),
            /*now*/ 20,
        )
        .fixture("first owner");
        assert!(matches!(
            LearningArtifactOwnerHost::open(
                directory.path(),
                trust(&key, scope_digest),
                lease(&key, scope_digest),
                /*now*/ 20,
            )
            .fixture_error("second owner must be fenced"),
            ArtifactOwnerHostError::WriterFenceBusy
        ));
        drop(owner);
        LearningArtifactOwnerHost::open(
            directory.path(),
            trust(&key, scope_digest),
            lease(&key, scope_digest),
            /*now*/ 20,
        )
        .fixture("fence is released");
    }

    #[test]
    fn owner_host_checkpoint_recovery_requires_exact_snapshot() {
        let directory = artifact_test_dir();
        let key = signer();
        let scope = withdrawal_scope();
        let scope_digest = scope.digest();
        let owner = LearningArtifactOwnerHost::open(
            directory.path(),
            trust(&key, scope_digest),
            lease(&key, scope_digest),
            /*now*/ 20,
        )
        .fixture("owner");
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope);
        let admission = admit_manifest_at_withdrawal_head_v3(
            &withdrawals,
            withdrawals.head_digest(),
            manifest(),
            /*now*/ 20,
        )
        .fixture("admission");
        let registry = ArtifactRegistry::new();
        let mut transaction = owner
            .begin_publication(
                id("operation"),
                admission,
                &withdrawals,
                &registry,
                Digest32::ZERO,
                /*now*/ 20,
            )
            .fixture("begin");
        transaction
            .record_payload_durable(digest("payload"), /*encoded_bytes*/ 7)
            .fixture("payload durable");
        owner
            .persist_checkpoint(&transaction)
            .fixture("payload checkpoint");
        let snapshot = transaction.snapshot();
        drop(owner);

        let reopened = LearningArtifactOwnerHost::open(
            directory.path(),
            trust(&key, scope_digest),
            lease(&key, scope_digest),
            /*now*/ 21,
        )
        .fixture("reopen");
        let recovery = reopened
            .recover_publication(&id("operation"))
            .fixture("recover")
            .fixture("checkpoint exists");
        assert_eq!(
            recovery.checkpoint.phase,
            ArtifactPublicationPhaseV1::PayloadDurable
        );
        assert!(recovery.requires_exact_snapshot);
        let resumed = reopened
            .resume_publication(snapshot, /*now*/ 21)
            .fixture("exact snapshot resumes");
        assert_eq!(resumed.phase(), ArtifactPublicationPhaseV1::PayloadDurable);
        assert_eq!(
            reopened
                .recovery_required_operations()
                .fixture("startup recovery"),
            vec![recovery.checkpoint],
        );
        let operation = id("operation");
        let prepared = reopened.checkpoint_path(&operation, ArtifactPublicationPhaseV1::Prepared);
        fs::remove_file(prepared).fixture("model a missing earlier phase");
        assert!(matches!(
            reopened.recovery_required_operations(),
            Err(ArtifactOwnerHostError::CheckpointGap)
        ));
    }

    #[test]
    fn independent_current_head_anchor_rejects_restored_old_backup() {
        let current_directory = artifact_test_dir();
        let old_backup = artifact_test_dir();
        let key = signer();
        let scope_digest = withdrawal_scope().digest();

        let current = LearningArtifactOwnerHost::open(
            current_directory.path(),
            trust(&key, scope_digest),
            lease(&key, scope_digest),
            /*now*/ 20,
        )
        .fixture("current owner");
        let head = signed_head(&key, scope_digest, digest("current-head"));
        current
            .persist_signed_head_record(&head)
            .fixture("persist current head");
        drop(current);

        let failure = LearningArtifactOwnerHost::open_with_required_current_head(
            old_backup.path(),
            trust(&key, scope_digest),
            lease(&key, scope_digest),
            head,
            /*now*/ 21,
        )
        .fixture_error("old backup must not satisfy independent current-head floor");
        assert!(matches!(
            failure,
            ArtifactOwnerHostError::CurrentHeadRollback
        ));
    }

    fn deterministic_publication(
        owner: &LearningArtifactOwnerHost,
        withdrawals: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> (ArtifactRegistry, ArtifactPublicationTransactionV1) {
        let admission = admit_manifest_at_withdrawal_head_v3(
            withdrawals,
            withdrawals.head_digest(),
            manifest(),
            now,
        )
        .fixture("process admission");
        let mut registry = ArtifactRegistry::new();
        let transaction = owner
            .begin_publication(
                id("process-operation"),
                admission,
                withdrawals,
                &registry,
                Digest32::ZERO,
                now,
            )
            .fixture("process begin");
        owner
            .stage_compatibility_registration(&transaction, &mut registry, now)
            .fixture("stage compatibility registration");
        (registry, transaction)
    }

    fn durable_process_marker(root: &Path, stage: &str) {
        let path = root.join(format!("worker-{stage}.ready"));
        let mut file = File::create(path).fixture("create process marker");
        file.write_all(stage.as_bytes())
            .and_then(|()| file.sync_all())
            .fixture("sync process marker");
    }

    fn worker_stage(root: &Path, stage: &str) {
        let key = signer();
        let scope = withdrawal_scope();
        let scope_digest = scope.digest();
        let owner = LearningArtifactOwnerHost::open(
            root,
            trust(&key, scope_digest),
            lease(&key, scope_digest),
            /*now*/ 20,
        )
        .fixture("worker owner");
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope);
        let (registry, mut transaction) =
            deterministic_publication(&owner, &withdrawals, /*now*/ 20);
        let payload_relative = PathBuf::from("payloads").join(format!(
            "{}-{}.bin",
            id("candidate"),
            digest("payload")
        ));
        let binding = digest("binding");

        match stage {
            "prepared" => {}
            "payload-effect" => {
                write_candidate_payload_beneath(
                    root,
                    &payload_relative,
                    &registry,
                    &id("candidate"),
                    b"payload",
                )
                .fixture("payload effect");
            }
            "payload-durable" | "registry-effect" | "registry-durable" | "head-effect"
            | "witness-durable" | "acknowledged" => {
                owner
                    .ensure_payload_durable(
                        &mut transaction,
                        &registry,
                        b"payload",
                        /*now*/ 20,
                    )
                    .fixture("payload durable");
                if stage == "payload-durable" {
                    durable_process_marker(root, stage);
                    loop {
                        thread::sleep(Duration::from_secs(1));
                    }
                }

                if stage == "registry-effect" {
                    let encoded = encode_snapshot(&registry, binding).fixture("encode registry");
                    let receipt = RegistrySnapshotReceipt {
                        binding,
                        head_digest: registry.snapshot().head_digest,
                        file_digest: Digest32::of_bytes(&encoded),
                        records: registry.records().len(),
                        encoded_bytes: encoded.len(),
                    };
                    let relative = PathBuf::from("registries").join(format!(
                        "{}-{}.snapshot",
                        receipt.head_digest, receipt.file_digest
                    ));
                    write_registry_snapshot_beneath(root, relative, &registry, binding)
                        .fixture("registry effect");
                    durable_process_marker(root, stage);
                    loop {
                        thread::sleep(Duration::from_secs(1));
                    }
                }

                owner
                    .ensure_registry_durable(
                        &mut transaction,
                        &registry,
                        &withdrawals,
                        binding,
                        /*now*/ 20,
                    )
                    .fixture("registry durable");
                if stage == "registry-durable" {
                    durable_process_marker(root, stage);
                    loop {
                        thread::sleep(Duration::from_secs(1));
                    }
                }

                let head = signed_head(&key, scope_digest, registry.snapshot().head_digest);
                if stage == "head-effect" {
                    let requirement = RegistryHeadRequirementV1 {
                        registry_id: id("learning-artifacts"),
                        minimum_generation: Generation::new(/*value*/ 1).fixture("generation"),
                        expected_predecessor_head_digest: Digest32::ZERO,
                        minimum_authority_epoch: 1,
                        now: 20,
                    };
                    write_registry_head_witness_beneath(
                        root,
                        PathBuf::from("witnesses").join(format!(
                            "{}-{}.witness",
                            head.witness.generation.get(),
                            owner
                                .verifier
                                .verify_signed_head(
                                    &head,
                                    &requirement,
                                    /*require_current_signer*/ true
                                )
                                .fixture("verify head")
                                .witness_digest
                        )),
                        &head.witness,
                        &requirement,
                        binding,
                    )
                    .fixture("witness side effect");
                    owner
                        .persist_signed_head_record(&head)
                        .fixture("signed head side effect");
                    durable_process_marker(root, stage);
                    loop {
                        thread::sleep(Duration::from_secs(1));
                    }
                }

                owner
                    .ensure_witness_durable(&mut transaction, &head, &withdrawals, /*now*/ 20)
                    .fixture("witness durable");
                if stage == "witness-durable" {
                    durable_process_marker(root, stage);
                    loop {
                        thread::sleep(Duration::from_secs(1));
                    }
                }

                owner
                    .acknowledge(&mut transaction, &withdrawals, /*now*/ 20)
                    .fixture("acknowledge");
            }
            other => panic!("unknown process fault stage: {other}"),
        }

        durable_process_marker(root, stage);
        loop {
            thread::sleep(Duration::from_secs(1));
        }
    }

    #[test]
    #[ignore = "worker is invoked only by owner_host_process_kill_reopen_matrix"]
    fn owner_host_process_fault_worker() {
        if std::env::var("HEPTA_ARTIFACT_OWNER_WORKER").ok().as_deref() != Some("1") {
            return;
        }
        let root = std::env::var_os("HEPTA_ARTIFACT_OWNER_ROOT")
            .map(PathBuf::from)
            .fixture("worker root");
        let stage = std::env::var("HEPTA_ARTIFACT_OWNER_STAGE").fixture("worker stage");
        worker_stage(&root, &stage);
    }

    // A marker assertion can unwind before the explicit kill/wait below.
    // Keep ownership of the real child until it has exited and been reaped.
    struct OwnerWorkerGuard {
        child: std::process::Child,
    }

    impl Drop for OwnerWorkerGuard {
        fn drop(&mut self) {
            if matches!(self.child.try_wait(), Ok(Some(_))) {
                return;
            }
            let _ = self.child.kill();
            let _ = self.child.wait();
        }
    }

    fn spawn_owner_worker(executable: &Path, root: &Path, stage: &str) -> OwnerWorkerGuard {
        let child = Command::new(executable)
            .arg("--ignored")
            .arg("--exact")
            .arg("owner_host::tests::owner_host_process_fault_worker")
            .arg("--nocapture")
            .env("HEPTA_ARTIFACT_OWNER_WORKER", "1")
            .env("HEPTA_ARTIFACT_OWNER_ROOT", root)
            .env("HEPTA_ARTIFACT_OWNER_STAGE", stage)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .fixture("spawn owner worker");
        OwnerWorkerGuard { child }
    }

    fn wait_for_worker_marker(child: &mut std::process::Child, root: &Path, stage: &str) {
        let marker = root.join(format!("worker-{stage}.ready"));
        for _ in 0..500 {
            if marker.is_file() {
                return;
            }
            if child.try_wait().fixture("poll worker").is_some() {
                panic!("owner worker exited before durable marker at stage {stage}");
            }
            thread::sleep(Duration::from_millis(10));
        }
        panic!("owner worker did not reach stage marker: {stage}");
    }

    #[test]
    fn owner_host_process_kill_reopen_matrix() {
        let mut observations = Vec::new();
        let executable = std::env::current_exe().fixture("current test executable");
        for (stage, expected_phase) in [
            ("prepared", ArtifactPublicationPhaseV1::Prepared),
            ("payload-effect", ArtifactPublicationPhaseV1::Prepared),
            (
                "payload-durable",
                ArtifactPublicationPhaseV1::PayloadDurable,
            ),
            (
                "registry-effect",
                ArtifactPublicationPhaseV1::PayloadDurable,
            ),
            (
                "registry-durable",
                ArtifactPublicationPhaseV1::RegistryDurable,
            ),
            ("head-effect", ArtifactPublicationPhaseV1::RegistryDurable),
            (
                "witness-durable",
                ArtifactPublicationPhaseV1::WitnessDurable,
            ),
            ("acknowledged", ArtifactPublicationPhaseV1::Acknowledged),
        ] {
            let directory = artifact_test_dir();
            let mut child = spawn_owner_worker(&executable, directory.path(), stage);
            wait_for_worker_marker(&mut child.child, directory.path(), stage);
            let child_pid = child.child.id();
            child.child.kill().fixture("kill owner worker");
            let status = child.child.wait().fixture("reap owner worker");
            let marker = fs::read(directory.path().join(format!("worker-{stage}.ready")))
                .fixture("actual durable child marker");

            let key = signer();
            let scope_digest = withdrawal_scope().digest();
            let reopened = LearningArtifactOwnerHost::open(
                directory.path(),
                trust(&key, scope_digest),
                lease(&key, scope_digest),
                21,
            )
            .fixture("reopen owner after process death");
            let recovery = reopened
                .recover_publication(&id("process-operation"))
                .fixture("recover process checkpoint")
                .fixture("process checkpoint exists");
            assert_eq!(recovery.checkpoint.phase, expected_phase);
            observations.push(crate::test_support::artifact_fixture_evidence::owner_stage(
                stage,
                child_pid,
                status,
                &marker,
                phase_code(recovery.checkpoint.phase),
            ));

            if stage == "head-effect" {
                let current = reopened
                    .discover_current_head(21)
                    .fixture("discover head after owner death")
                    .fixture("signed head survived process death");
                assert_eq!(
                    current.signed.witness.head_digest,
                    recovery
                        .checkpoint
                        .registry_receipt
                        .fixture("registry receipt before head effect")
                        .head_digest
                );
            }
        }
        crate::test_support::artifact_fixture_evidence::owner_host(&executable, &observations);
    }

    #[test]
    fn owner_host_process_unwind_releases_original_owner() {
        let directory = artifact_test_dir();
        let executable = std::env::current_exe().fixture("current test executable");
        let mut child = spawn_owner_worker(&executable, directory.path(), "prepared");
        wait_for_worker_marker(&mut child.child, directory.path(), "prepared");
        let unwound = std::panic::catch_unwind(move || {
            let _child = child;
            panic!("exercise owner worker cleanup during unwind");
        });
        assert!(unwound.is_err());

        let key = signer();
        let scope_digest = withdrawal_scope().digest();
        let reopened = LearningArtifactOwnerHost::open(
            directory.path(),
            trust(&key, scope_digest),
            lease(&key, scope_digest),
            /*now*/ 21,
        )
        .fixture("reopen same owner after child guard unwinds");
        let recovery = reopened
            .recover_publication(&id("process-operation"))
            .fixture("recover original prepared checkpoint")
            .fixture("original prepared checkpoint exists");
        assert_eq!(
            recovery.checkpoint.phase,
            ArtifactPublicationPhaseV1::Prepared
        );
    }

    #[test]
    fn current_head_rotation_preserves_history_and_requires_current_key_epoch() {
        let directory = artifact_test_dir();
        let old_only_directory = artifact_test_dir();
        let old_key = signer();
        let new_key = SigningKey::from_bytes(&[9u8; 32]);
        let scope_digest = withdrawal_scope().digest();

        let mut rotated_trust = trust(&old_key, scope_digest);
        let mut historical_signer = trusted_signer(&old_key);
        historical_signer.revoked_at = Some(25);
        let current_signer = TrustedArtifactSignerV1 {
            signer_id: id("owner-authority-v2"),
            verifying_key: new_key.verifying_key().to_bytes(),
            minimum_authority_epoch: 2,
            maximum_authority_epoch: 10,
            valid_from: 25,
            expires_at: 10_000,
            revoked_at: None,
        };
        rotated_trust.head_signers = vec![historical_signer, current_signer];

        let owner = LearningArtifactOwnerHost::open(
            directory.path(),
            rotated_trust.clone(),
            lease(&old_key, scope_digest),
            /*now*/ 40,
        )
        .fixture("rotated owner");

        let head_one = signed_head(&old_key, scope_digest, digest("head-one"));
        owner
            .persist_signed_head_record(&head_one)
            .fixture("persist historical head");

        let mut head_two = SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: scope_digest,
            binding: digest("binding"),
            witness: RegistryHeadWitnessV1 {
                registry_id: id("learning-artifacts"),
                generation: Generation::new(/*value*/ 2).fixture("generation"),
                head_digest: digest("head-two"),
                predecessor_head_digest: head_one.witness.head_digest,
                authority_epoch: 2,
                signer_id: id("owner-authority-v2"),
                signing_key_digest: Digest32::of_bytes(&new_key.verifying_key().to_bytes()),
                issued_at: 30,
                expires_at: 1_000,
            },
            signature: [0; 64],
        };
        head_two.signature = new_key.sign(&head_two.signing_bytes()).to_bytes();
        owner
            .persist_signed_head_record(&head_two)
            .fixture("persist rotated head");

        let latest = owner
            .discover_current_head(/*now*/ 40)
            .fixture("discover rotated chain")
            .fixture("rotated current head");
        assert_eq!(latest.signed, head_two);

        let old_only_owner = LearningArtifactOwnerHost::open(
            old_only_directory.path(),
            rotated_trust,
            lease(&old_key, scope_digest),
            /*now*/ 40,
        )
        .fixture("old-only owner");
        old_only_owner
            .persist_signed_head_record(&head_one)
            .fixture("persist old-only head");
        assert!(matches!(
            old_only_owner
                .discover_current_head(/*now*/ 40)
                .fixture_error("revoked signer cannot remain current"),
            ArtifactOwnerHostError::SignerRevoked
        ));

        let mut stale_epoch = head_two;
        stale_epoch.witness.authority_epoch = 1;
        stale_epoch.signature = new_key.sign(&stale_epoch.signing_bytes()).to_bytes();
        let requirement = RegistryHeadRequirementV1 {
            registry_id: id("learning-artifacts"),
            minimum_generation: Generation::new(/*value*/ 2).fixture("generation"),
            expected_predecessor_head_digest: head_one.witness.head_digest,
            minimum_authority_epoch: 2,
            now: 30,
        };
        assert!(matches!(
            owner
                .verifier
                .verify_signed_head(
                    &stale_epoch,
                    &requirement,
                    /*require_current_signer*/ true
                )
                .fixture_error("rotated signer cannot regress authority epoch"),
            ArtifactOwnerHostError::SignerContext
        ));
    }

    #[test]
    fn authenticated_current_head_is_discovered_and_signature_drift_rejects() {
        let directory = artifact_test_dir();
        let key = signer();
        let scope_digest = withdrawal_scope().digest();
        let owner = LearningArtifactOwnerHost::open(
            directory.path(),
            trust(&key, scope_digest),
            lease(&key, scope_digest),
            /*now*/ 20,
        )
        .fixture("owner");
        let head = signed_head(&key, scope_digest, digest("head"));
        let requirement = RegistryHeadRequirementV1 {
            registry_id: id("learning-artifacts"),
            minimum_generation: Generation::new(/*value*/ 1).fixture("generation"),
            expected_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            now: 20,
        };
        owner
            .verifier
            .verify_signed_head(&head, &requirement, /*require_current_signer*/ true)
            .fixture("signed head");
        owner
            .persist_signed_head_record(&head)
            .fixture("persist signed head");
        let discovered = owner
            .discover_current_head(/*now*/ 20)
            .fixture("discover")
            .fixture("current head");
        assert_eq!(discovered.signed, head);

        let mut drift = head;
        drift.signature[0] ^= 1;
        assert!(matches!(
            owner
                .verifier
                .verify_signed_head(&drift, &requirement, /*require_current_signer*/ true)
                .fixture_error("signature drift"),
            ArtifactOwnerHostError::InvalidSignature
        ));
    }

    #[test]
    fn artifact_signature_scope_preserves_physical_head_reads_and_current_expiry() {
        use pretty_assertions::assert_eq;

        let directory = artifact_test_dir();
        let key = signer();
        let scope_digest = withdrawal_scope().digest();
        let owner = LearningArtifactOwnerHost::open(
            directory.path(),
            trust(&key, scope_digest),
            lease(&key, scope_digest),
            /*now*/ 20,
        )
        .fixture("owner");
        let head = signed_head(&key, scope_digest, digest("head"));
        owner
            .persist_signed_head_record(&head)
            .fixture("persist real signed head");
        let path = owner.signed_head_record_path(&head);
        let rewrite = |bytes: &[u8]| {
            let mut file = OpenOptions::new()
                .write(true)
                .truncate(true)
                .open(&path)
                .fixture("open original head for fixture mutation");
            file.write_all(bytes).fixture("write original head bytes");
            file.sync_all().fixture("sync original head mutation");
        };
        let start = crate::signature_verification::strict_verifications();
        crate::with_artifact_signature_verification_scope(|| {
            assert_eq!(
                owner
                    .discover_current_head(/*now*/ 20)
                    .fixture("discover real head")
                    .fixture("head exists")
                    .signed,
                head,
            );
            owner
                .discover_current_head(/*now*/ 30)
                .fixture("read the same physical head again")
                .fixture("head still exists");
            assert_eq!(
                crate::signature_verification::strict_verifications() - start,
                1,
            );
            assert!(matches!(
                owner.discover_current_head(/*now*/ 1_001),
                Err(ArtifactOwnerHostError::CurrentHeadExpired),
            ));
            let mut revoked = trust(&key, scope_digest);
            revoked.head_signers[0].revoked_at = Some(40);
            let revoked = ArtifactOwnerVerifierV1::new(revoked).fixture("revoked signer context");
            let requirement = RegistryHeadRequirementV1 {
                registry_id: id("learning-artifacts"),
                minimum_generation: Generation::new(/*value*/ 1).fixture("generation"),
                expected_predecessor_head_digest: Digest32::ZERO,
                minimum_authority_epoch: 1,
                now: 40,
            };
            assert!(matches!(
                revoked.verify_signed_head(
                    &head,
                    &requirement,
                    /*require_current_signer*/ true,
                ),
                Err(ArtifactOwnerHostError::SignerRevoked),
            ));
            let mut changed = head.clone();
            changed.signature[0] ^= 1;
            rewrite(&encode_signed_head(&changed));
            assert!(matches!(
                owner.discover_current_head(/*now*/ 30),
                Err(ArtifactOwnerHostError::InvalidSignature),
            ));
            rewrite(&encode_signed_head(&head));
            assert_eq!(
                owner
                    .discover_current_head(/*now*/ 30)
                    .fixture("restored original file is read")
                    .fixture("restored head exists")
                    .signed,
                head,
            );
            fs::remove_file(&path).fixture("remove actual head");
            assert!(
                owner
                    .discover_current_head(/*now*/ 30)
                    .fixture("read the now empty real head directory")
                    .is_none()
            );
        });
    }

    #[cfg(unix)]
    #[test]
    fn owner_artifact_recovery_reader_rejects_link_and_permission_substitution() {
        use std::os::unix::fs::OpenOptionsExt;
        use std::os::unix::fs::PermissionsExt;

        let directory = artifact_test_dir();
        let trusted = directory.path().join("trusted-checkpoint");
        let mut options = OpenOptions::new();
        options.write(true).create_new(true).mode(0o600);
        let mut file = options.open(&trusted).fixture("create private evidence");
        file.write_all(b"immutable-recovery-evidence")
            .fixture("write private evidence");
        file.sync_all().fixture("sync private evidence");
        drop(file);
        open_owner_file(&trusted).fixture("private regular evidence");

        let symbolic = directory.path().join("symbolic-checkpoint");
        std::os::unix::fs::symlink(&trusted, &symbolic).fixture("symbolic alias");
        assert!(matches!(
            open_owner_file(&symbolic),
            Err(ArtifactOwnerHostError::PathBoundary)
        ));

        let linked = directory.path().join("linked-checkpoint");
        fs::hard_link(&trusted, &linked).fixture("hardlink alias");
        assert!(matches!(
            open_owner_file(&trusted),
            Err(ArtifactOwnerHostError::PathBoundary)
        ));
        assert!(matches!(
            open_owner_file(&linked),
            Err(ArtifactOwnerHostError::PathBoundary)
        ));

        fs::remove_file(&linked).fixture("remove alias");
        fs::set_permissions(&trusted, fs::Permissions::from_mode(/*mode*/ 0o644))
            .fixture("widen evidence permissions");
        assert!(matches!(
            open_owner_file(&trusted),
            Err(ArtifactOwnerHostError::PathBoundary)
        ));
    }

    #[cfg(unix)]
    #[test]
    fn owner_writer_fence_rejects_symbolic_hard_and_overpermissive_files() {
        use std::os::unix::fs::PermissionsExt;

        for attack in ["symlink", "hardlink", "overpermissive"] {
            let directory = artifact_test_dir();
            let writer = directory.path().join("writer");
            fs::create_dir(&writer).fixture("create writer dir");
            let victim = directory.path().join("unrelated-data");
            fs::write(&victim, b"unaltered").fixture("create unrelated file");
            let lock = writer.join("owner.lock");
            match attack {
                "symlink" => {
                    std::os::unix::fs::symlink(&victim, &lock).fixture("place symbolic link")
                }
                "hardlink" => fs::hard_link(&victim, &lock).fixture("place hard link"),
                "overpermissive" => {
                    fs::write(&lock, b"lock-data").fixture("create insecure lock");
                    fs::set_permissions(&lock, fs::Permissions::from_mode(/*mode*/ 0o644))
                        .fixture("make lock group/world readable");
                }
                _ => unreachable!("listed attack"),
            }
            let key = signer();
            let scope_digest = withdrawal_scope().digest();
            let error = LearningArtifactOwnerHost::open(
                directory.path(),
                trust(&key, scope_digest),
                lease(&key, scope_digest),
                /*now*/ 20,
            )
            .fixture_error("untrusted owner lock must not be opened");
            assert!(matches!(error, ArtifactOwnerHostError::PathBoundary));
            assert_eq!(
                fs::read(&victim)
                    .fixture("read victim after denial")
                    .as_slice(),
                b"unaltered"
            );
        }
    }

    #[test]
    fn recovery_rejects_cross_phase_withdrawal_head_drift() {
        let directory = artifact_test_dir();
        let key = signer();
        let scope = withdrawal_scope();
        let scope_digest = scope.digest();
        let owner = LearningArtifactOwnerHost::open(
            directory.path(),
            trust(&key, scope_digest),
            lease(&key, scope_digest),
            /*now*/ 20,
        )
        .fixture("owner");
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope);
        let admission = admit_manifest_at_withdrawal_head_v3(
            &withdrawals,
            withdrawals.head_digest(),
            manifest(),
            /*now*/ 20,
        )
        .fixture("admission");
        let mut transaction = owner
            .begin_publication(
                id("head-drift-operation"),
                admission,
                &withdrawals,
                &ArtifactRegistry::new(),
                Digest32::ZERO,
                /*now*/ 20,
            )
            .fixture("begin");
        transaction
            .record_payload_durable(digest("payload"), /*encoded_bytes*/ 7)
            .fixture("payload phase");
        owner
            .persist_checkpoint(&transaction)
            .fixture("checkpoint payload phase");

        // Model a disk-corrupted later checkpoint which still claims the
        // same operation, intent, admission, scope and registry predecessor.
        // Withdrawal-head identity is a frozen admission property, not
        // mutable progress metadata.
        let mut corrupt =
            checkpoint_from_snapshot(&transaction.snapshot(), owner.writer_lease_digest());
        corrupt.withdrawal_head_digest = digest("different-withdrawal-head");
        fs::write(
            owner.checkpoint_path(
                &id("head-drift-operation"),
                ArtifactPublicationPhaseV1::PayloadDurable,
            ),
            encode_checkpoint(&corrupt),
        )
        .fixture("inject withdrawal head drift");
        assert!(matches!(
            owner.recover_publication(&id("head-drift-operation")),
            Err(ArtifactOwnerHostError::CheckpointMismatch)
        ));
        assert!(matches!(
            owner.recovery_required_operations(),
            Err(ArtifactOwnerHostError::CheckpointMismatch)
        ));
    }

    #[cfg(unix)]
    #[test]
    fn replaced_owner_lock_inode_revokes_current_writer() {
        use std::os::unix::fs::PermissionsExt as _;

        let directory = artifact_test_dir();
        let key = signer();
        let scope_digest = withdrawal_scope().digest();
        let owner = LearningArtifactOwnerHost::open(
            directory.path(),
            trust(&key, scope_digest),
            lease(&key, scope_digest),
            /*now*/ 20,
        )
        .fixture("original fenced writer");

        let path = directory.path().join("writer").join("owner.lock");
        fs::remove_file(&path).fixture("unlink original locked inode");
        File::create(&path).fixture("create replacement lock file");
        fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o600))
            .fixture("set replacement lock mode");
        assert!(matches!(
            owner
                .require_current_writer(/*now*/ 20)
                .fixture_error("a replacement inode must revoke the original writer"),
            ArtifactOwnerHostError::PathBoundary
        ));
    }

    #[test]
    fn startup_rejects_noncanonical_checkpoint_filenames() {
        let directory = artifact_test_dir();
        let key = signer();
        let scope = withdrawal_scope();
        let scope_digest = scope.digest();
        let owner = LearningArtifactOwnerHost::open(
            directory.path(),
            trust(&key, scope_digest),
            lease(&key, scope_digest),
            /*now*/ 20,
        )
        .fixture("owner");
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope);
        let admission = admit_manifest_at_withdrawal_head_v3(
            &withdrawals,
            withdrawals.head_digest(),
            manifest(),
            /*now*/ 20,
        )
        .fixture("admission");
        let transaction = owner
            .begin_publication(
                id("filename-operation"),
                admission,
                &withdrawals,
                &ArtifactRegistry::new(),
                Digest32::ZERO,
                /*now*/ 20,
            )
            .fixture("begin");
        let checkpoint =
            checkpoint_from_snapshot(&transaction.snapshot(), owner.writer_lease_digest());
        write_create_only_or_exact(
            &directory
                .path()
                .join("transactions")
                .join("orphan.checkpoint"),
            &encode_checkpoint(&checkpoint),
        )
        .fixture("write orphan alias");
        assert!(matches!(
            owner.recovery_required_operations(),
            Err(ArtifactOwnerHostError::CheckpointMismatch)
        ));
    }

    #[test]
    fn startup_rejects_orphan_terminal_checkpoint_and_missing_phases() {
        let directory = artifact_test_dir();
        let key = signer();
        let scope = withdrawal_scope();
        let scope_digest = scope.digest();
        let owner = LearningArtifactOwnerHost::open(
            directory.path(),
            trust(&key, scope_digest),
            lease(&key, scope_digest),
            /*now*/ 20,
        )
        .fixture("owner");
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope);
        let admission = admit_manifest_at_withdrawal_head_v3(
            &withdrawals,
            withdrawals.head_digest(),
            manifest(),
            /*now*/ 20,
        )
        .fixture("admission");
        let transaction = owner
            .begin_publication(
                id("gap-operation"),
                admission,
                &withdrawals,
                &ArtifactRegistry::new(),
                Digest32::ZERO,
                /*now*/ 20,
            )
            .fixture("begin");
        let mut forged =
            checkpoint_from_snapshot(&transaction.snapshot(), owner.writer_lease_digest());
        forged.phase = ArtifactPublicationPhaseV1::Acknowledged;
        forged.acknowledged_at = Some(20);
        write_create_only_or_exact(
            &owner.checkpoint_path(
                &id("gap-operation"),
                ArtifactPublicationPhaseV1::Acknowledged,
            ),
            &encode_checkpoint(&forged),
        )
        .fixture("write forged terminal checkpoint");
        assert!(matches!(
            owner.recovery_required_operations(),
            Err(ArtifactOwnerHostError::CheckpointGap)
        ));
    }
}

#[cfg(test)]
#[path = "owner_current_reader_tests.rs"]
mod current_reader_tests;

#[cfg(all(test, unix))]
#[path = "owner_nofollow_tests.rs"]
mod nofollow_tests;

#[cfg(test)]
#[path = "owner_host_open_tests.rs"]
mod open_tests;
#[cfg(all(test, windows))]
#[path = "owner_recovered_sync_tests.rs"]
mod recovered_sync_tests;

#[cfg(all(test, feature = "hia-native"))]
#[path = "artifact_registry_owner_native_tests.rs"]
mod artifact_registry_native_tests;

#[cfg(test)]
#[path = "owner_manifest_provenance_tests.rs"]
mod manifest_provenance_tests;
