//! Actual original artifact files and signatures for read-only recovery tests.

use std::collections::BTreeMap;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::TryLockError;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::path::Path;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use pretty_assertions::assert_eq;

use super::*;

pub(super) struct OriginalPublicationReadbackFixture {
    // Drop the actual writer before the isolated directory tries to remove
    // files protected by Windows mandatory locks.
    pub(super) service: LearningArtifactOwnerService,
    pub(super) key: SigningKey,
    pub(super) config: LearningArtifactOwnerServiceConfigV1,
    pub(super) baseline: LearningArtifactPublishRequestV1,
    pub(super) baseline_intent: Digest32,
    pub(super) directory: TestDir,
}

enum CurrentWindow {
    Fresh,
    Expired,
}

impl OriginalPublicationReadbackFixture {
    pub(super) fn fresh() -> Self {
        Self::new(CurrentWindow::Fresh)
    }

    pub(super) fn expired_current() -> Self {
        Self::new(CurrentWindow::Expired)
    }

    fn new(window: CurrentWindow) -> Self {
        let directory = TestDir::new();
        let key = key();
        let clock = now_millis();
        let issued = clock - 60_000;
        let expires = clock + 120_000;
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope());
        let scope_digest = withdrawals.scope_digest().fixture("original scope");
        let mut original_trust = trust(&key, scope_digest);
        for signer in original_trust
            .writer_signers
            .iter_mut()
            .chain(original_trust.head_signers.iter_mut())
        {
            signer.valid_from = issued - 1;
            signer.expires_at = expires;
        }
        let mut original_lease = lease(&key, scope_digest);
        original_lease.issued_at = issued;
        original_lease.expires_at = expires;
        original_lease.signature = key.sign(&original_lease.signing_bytes()).to_bytes();
        let (observed, head_expires) = match window {
            CurrentWindow::Fresh => (clock, clock + 60_000),
            CurrentWindow::Expired => (clock - 10_000, clock - 1_000),
        };
        let config = LearningArtifactOwnerServiceConfigV1 {
            root: directory.root.clone(),
            trust: original_trust,
            writer_lease: original_lease,
            required_current_head: None,
            withdrawal_registry: withdrawals,
            storage_binding: digest("binding"),
            now: observed,
        };
        let mut service =
            LearningArtifactOwnerService::open(config.clone()).fixture("original owner");
        let (baseline, baseline_intent) = request_for(
            &service,
            &key,
            "readback-baseline",
            issued,
            expires,
            observed,
            head_expires,
        );
        service
            .publish(baseline.clone())
            .fixture("original baseline publication");
        Self {
            directory,
            key,
            service,
            config,
            baseline,
            baseline_intent,
        }
    }

    pub(super) fn pending_request(&self) -> (LearningArtifactPublishRequestV1, Digest32) {
        let clock = now_millis();
        request_for(
            &self.service,
            &self.key,
            "readback-pending",
            clock - 1_000,
            clock + 60_000,
            clock,
            clock + 60_000,
        )
    }

    pub(super) fn begin_pending(&mut self) -> (LearningArtifactPublishRequestV1, Digest32) {
        let (request, intent) = self.pending_request();
        let manifest = &request.admission.validated_manifest.manifest;
        let obstruction = self.directory.root.join("payloads").join(format!(
            "{}-{}.bin",
            manifest.artifact_id, manifest.bytes_digest
        ));
        // Allow valid admission, then fail the actual payload write. Invalid
        // requests now stop before Prepared and cannot represent a crash cut.
        fs::create_dir(&obstruction).fixture("block this fixture's payload write");
        let result = self.service.publish(request.clone());
        fs::remove_dir(&obstruction).fixture("clear fixture obstruction");
        assert!(result.is_err());
        assert_eq!(
            self.service.recovery_required(),
            Some(&request.operation_id)
        );
        (request, intent)
    }

    pub(super) fn reopen(self) -> Self {
        let Self {
            directory,
            key,
            service,
            mut config,
            baseline,
            baseline_intent,
        } = self;
        drop(service);
        config.required_current_head = Some(baseline.signed_current_head.clone());
        config.now = now_millis();
        let service = LearningArtifactOwnerService::open(config.clone()).fixture("original reopen");
        Self {
            directory,
            key,
            service,
            config,
            baseline,
            baseline_intent,
        }
    }

    pub(super) fn bytes(&self) -> BTreeMap<std::path::PathBuf, Vec<u8>> {
        fn visit(
            root: &Path,
            at: &Path,
            observation_guard: Option<&File>,
            out: &mut BTreeMap<std::path::PathBuf, Vec<u8>>,
        ) {
            for entry in fs::read_dir(at).fixture("original files") {
                let path = entry.fixture("original entry").path();
                if path.is_dir() {
                    visit(root, &path, observation_guard, out);
                } else {
                    let relative = path.strip_prefix(root).fixture("owned path").to_owned();
                    let bytes = if relative == Path::new("writer/owner.lock") {
                        // The original owner keeps this empty fence exclusively locked.
                        // Verify its exact bytes through its length without reopening it
                        // for a read forbidden by Windows' mandatory byte-range lock.
                        assert_eq!(fs::metadata(&path).fixture("original fence").len(), 0);
                        let contender = OpenOptions::new()
                            .read(/*read*/ true)
                            .write(/*write*/ true)
                            .open(&path)
                            .fixture("original fence contender");
                        assert!(matches!(
                            contender.try_lock(),
                            Err(TryLockError::WouldBlock)
                        ));
                        Vec::new()
                    } else if let Some(guard) = observation_guard
                        .filter(|_| relative == Path::new("writer/current-observation.lock"))
                    {
                        let contender = OpenOptions::new()
                            .read(/*read*/ true)
                            .write(/*write*/ true)
                            .open(&path)
                            .fixture("original observation fence contender");
                        assert!(matches!(
                            contender.try_lock(),
                            Err(TryLockError::WouldBlock)
                        ));
                        let bytes = retained_observation_bytes(guard);
                        assert!(matches!(
                            contender.try_lock(),
                            Err(TryLockError::WouldBlock)
                        ));
                        bytes
                    } else {
                        fs::read(&path).fixture("original bytes")
                    };
                    out.insert(relative, bytes);
                }
            }
        }
        let mut result = BTreeMap::new();
        visit(
            &self.directory.root,
            &self.directory.root,
            self.service.observation_guard.as_ref(),
            &mut result,
        );
        result
    }

    pub(super) fn checkpoint_file(&self, operation: &StableId, phase: &str) -> std::path::PathBuf {
        fs::read_dir(self.directory.root.join("transactions"))
            .fixture("transactions")
            .map(|entry| entry.fixture("transaction").path())
            .find(|path| {
                let bytes = fs::read_to_string(path).fixture("checkpoint text");
                let mut lines = bytes.lines();
                let _ = lines.next();
                lines.next() == Some(operation.as_str()) && lines.next() == Some(phase)
            })
            .fixture("actual original phase file")
    }
}

fn retained_observation_bytes(file: &File) -> Vec<u8> {
    // Pending recovery retains this nonempty fence under a mandatory lock.
    // Read its original descriptor and restore the shared cursor on every path.
    let mut file = file;
    let position = file.stream_position().fixture("original fence cursor");
    let read = (|| -> std::io::Result<Vec<u8>> {
        let metadata = file.metadata()?;
        if !metadata.is_file() || metadata.len() > 4096 {
            return Err(std::io::Error::other("invalid observation fence extent"));
        }
        file.seek(SeekFrom::Start(/*offset*/ 0))?;
        let mut bytes = Vec::new();
        (&mut file).take(/*limit*/ 4097).read_to_end(&mut bytes)?;
        if bytes.len() as u64 != metadata.len() || file.metadata()?.len() != metadata.len() {
            return Err(std::io::Error::other(
                "observation fence changed during read",
            ));
        }
        Ok(bytes)
    })();
    file.seek(SeekFrom::Start(position))
        .fixture("restore original fence cursor");
    assert_eq!(
        file.stream_position().fixture("restored fence cursor"),
        position
    );
    read.fixture("original retained observation bytes")
}

fn request_for(
    service: &LearningArtifactOwnerService,
    key: &SigningKey,
    name: &str,
    created: u64,
    expires: u64,
    observed: u64,
    head_expires: u64,
) -> (LearningArtifactPublishRequestV1, Digest32) {
    let mut model = manifest();
    model.artifact_id = id(name);
    model.created_at = created;
    model.expires_at = expires;
    let predecessor = service.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        service.withdrawal_registry(),
        service.withdrawal_registry().head_digest(),
        model,
        observed,
    )
    .fixture("original admission");
    let operation = id(&format!("{name}-operation"));
    let mut staged = service.registry().clone();
    let preview = ArtifactPublicationTransactionV1::begin(
        operation.clone(),
        admission.clone(),
        service.withdrawal_registry(),
        &staged,
        predecessor,
        observed,
    )
    .fixture("original intent");
    service
        .host
        .stage_compatibility_registration(&preview, &mut staged, observed)
        .fixture("in-memory original registration preview");
    let mut signed = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: service
            .withdrawal_registry()
            .scope_digest()
            .fixture("scope"),
        binding: digest("binding"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("learning-artifacts"),
            generation: Generation::new(staged.records().len() as u64).fixture("generation"),
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("owner-authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: observed,
            expires_at: head_expires,
        },
        signature: [0; 64],
    };
    signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
    (
        LearningArtifactPublishRequestV1 {
            operation_id: operation,
            admission,
            payload: b"payload".to_vec(),
            signed_current_head: signed,
            expected_registry_predecessor_head: predecessor,
            now: observed,
        },
        preview.intent().intent_digest,
    )
}

pub(super) fn now_millis() -> u64 {
    u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .fixture("clock")
            .as_millis(),
    )
    .fixture("bounded clock")
}
