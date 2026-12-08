//! Existing external key custody plus the actual root-activated learning writer.
//! This loader never generates a key, enrolls a role, or accepts descriptor trust.
use crate::IntuitionPolicyLearningSink;
use crate::SemanticPredictionResultV1 as Result;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::HostAnchoredAuthorityClockV1;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::fs::OpenOptions;
use std::os::fd::AsRawFd;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::sync::Arc;

#[path = "file_registered_generator.rs"]
mod generator;
#[path = "file_learning_custody_journal.rs"]
mod journal;
#[path = "file_learning_role_signers.rs"]
mod roles;
#[path = "file_tool_state_roles.rs"]
mod tool_state;
#[path = "file_learning_signature_wire.rs"]
mod wire;
pub use generator::FileRegisteredVerificationGeneratorV1;
pub use roles::FileRegisteredProgramObserverV1;
pub use roles::FileSnapshotEvaluatorV1;
pub(crate) use tool_state::CapturedToolStateFreezeV1;
pub(crate) use tool_state::FileToolStateDatasetRolesV1;
pub(crate) use tool_state::FrozenToolStateDatasetEntryV1;
pub(crate) use tool_state::FrozenToolStateDatasetV1;
#[path = "file_self_evolution_selector.rs"]
mod selection;
pub use selection::FileSelfEvolutionSelectionAttemptV2;
pub use selection::FileSelfEvolutionSelectorV2;
#[path = "file_readout_source_session.rs"]
mod readout_session;
pub(crate) use readout_session::FileReadoutSourceSessionEvaluatorV2;
pub(crate) use readout_session::ReadoutSourceSessionSignatureAttemptV2;
#[path="file_readout_pre_feature_generator.rs"]
mod readout_pre_feature;
pub(crate) use readout_pre_feature::{FileReadoutPreFeatureGeneratorV1,ReadoutPreFeatureSignatureAttemptV1,SignedReadoutPreFeaturePlanV1,OriginalReadoutPreFeatureEntryV1};
#[path="file_readout_research_generator.rs"]
mod readout_research_generator;
pub(crate) use readout_research_generator::{FileReadoutResearchGeneratorV1,CapturedResearchDecisionSignatureV1};

/// Expected file and public identity only. The actual LedgerWriter verifies
/// root enrollment and the requested role before a signer can be returned.
pub struct FileLearningSignerConfigV1 {
    pub key_file: PathBuf,
    pub expected_public_key: [u8; 32],
    pub principal_id: StableId,
    pub signature_journal: PathBuf,
    pub evidence_lifetime_ms: u64,
}

#[derive(Clone, Copy)]
enum Role {
    Generator,
    Observer,
    Evaluator,
    Selector,
}
impl Role {
    fn native(self) -> LearningEvidenceRoleV1 {
        match self {
            Self::Generator => LearningEvidenceRoleV1::Generator,
            Self::Observer => LearningEvidenceRoleV1::Observer,
            Self::Evaluator => LearningEvidenceRoleV1::Evaluator,
            Self::Selector => LearningEvidenceRoleV1::Selector,
        }
    }
    fn label(self) -> &'static str {
        match self {
            Self::Generator => "generator",
            Self::Observer => "observer",
            Self::Evaluator => "evaluator",
            Self::Selector => "selector",
        }
    }
}

struct FileLearningCustodyV1 {
    key: SigningKey,
    role: Role,
    principal: AuthenticatedPrincipalV1,
    controller: StableId,
    distribution: Digest32,
    generation: u64,
    learning: Arc<IntuitionPolicyLearningSink>,
    clock: Arc<HostAnchoredAuthorityClockV1>,
    journal: journal::Journal,
    lifetime: u64,
    #[cfg(test)]
    after_signature: Option<SignatureHook>,
}

// A returned signature is diagnostic until all current checks pass. Abrupt
// process loss still leaves the original journal intent UNKNOWN, without retry.
struct CapturedLearningSignatureV1 {
    original: SignedLearningEvidenceV1,
    current: Result<()>,
}
#[cfg(test)]
struct SignatureHook {
    path: PathBuf,
    run: fn(&std::path::Path) -> Result<()>,
}

/// A borrow created only inside the original sink's actual writer lock. It
/// cannot be constructed, cloned, serialized or retained as current authority.
pub(crate) struct FileLearningWriterScopeV1<'a> {
    learning: &'a Arc<IntuitionPolicyLearningSink>,
    writer: &'a LedgerWriter,
}
impl<'a> FileLearningWriterScopeV1<'a> {
    pub(crate) fn writer_for(
        &self,
        expected: &Arc<IntuitionPolicyLearningSink>,
    ) -> Result<&'a LedgerWriter> {
        if !Arc::ptr_eq(self.learning, expected) {
            return Err("held learning writer belongs to another actual sink".into());
        }
        Ok(self.writer)
    }
}

impl FileLearningCustodyV1 {
    fn open(
        config: FileLearningSignerConfigV1,
        role: Role,
        learning: Arc<IntuitionPolicyLearningSink>,
        clock: Arc<HostAnchoredAuthorityClockV1>,
    ) -> Result<Self> {
        if !config.key_file.is_absolute()
            || !config.signature_journal.is_absolute()
            || !(1..=300_000).contains(&config.evidence_lifetime_ms)
        {
            return Err(
                "explicit absolute custody paths and bounded signature lifetime required".into(),
            );
        }
        let file = OpenOptions::new()
            .read(true)
            .custom_flags(rustix::fs::OFlags::NOFOLLOW.bits() as i32)
            .open(&config.key_file)?;
        let metadata = file.metadata()?;
        if !metadata.is_file()
            || metadata.permissions().mode() & 0o077 != 0
            || metadata.nlink() != 1
            || metadata.len() > codex_hepta_supervisor::MAX_SIGNING_KEY_INPUT_BYTES as u64
        {
            return Err("key custody requires a single-link owner-only regular file".into());
        }
        // Use the existing bounded parser/zeroization with this already-open
        // descriptor, avoiding its path helper's metadata/open race.
        let key = codex_hepta_supervisor::load_signing_key_from_fd(file.as_raw_fd())?;
        if key.verifying_key().to_bytes() != config.expected_public_key {
            return Err("custody key differs from the separately pinned public identity".into());
        }
        let journal = OpenOptions::new()
            .read(true)
            .custom_flags(
                (rustix::fs::OFlags::DIRECTORY | rustix::fs::OFlags::NOFOLLOW).bits() as i32,
            )
            .open(&config.signature_journal)?;
        let journal =
            journal::Journal::from_open(journal, config.signature_journal, metadata.uid())?;
        let (principal, controller, distribution, generation) =
            learning.try_with_writer(|writer| -> Result<_> {
                let now = clock.now_unix_ms()?;
                let verifier = writer.verifier();
                let payload = serde_json::to_vec(&(
                    "hepta.file-learning-custody-binding-probe.v1",
                    config.principal_id.as_str(),
                    role.label(),
                    config.expected_public_key,
                ))?;
                let mut probe = SignedLearningEvidenceV1 {
                    evidence_id: StableId::new(format!(
                        "custody-probe:{}",
                        Digest32::of_bytes(&payload)
                    ))?,
                    principal_id: config.principal_id.clone(),
                    role: role.native(),
                    trust_digest: verifier.trust_digest(),
                    scope_digest: verifier.scope_digest(),
                    objective_digest: verifier.objective_digest(),
                    authority_epoch: verifier.authority_epoch(),
                    issued_at: now,
                    expires_at: now,
                    payload_digest: Digest32::of_bytes(&payload),
                    signature: [0; 64],
                };
                probe.signature = key.sign(&probe.signing_bytes()).to_bytes();
                let actual = verifier.verify(role.native(), &probe, &payload, now)?;
                // The probe never escapes, enters a Dataset, or represents an
                // observed execution; it proves possession against existing trust.
                Ok((
                    actual.principal().clone(),
                    actual.controller_id().clone(),
                    writer.trust_distribution_digest(),
                    writer.trust_generation(),
                ))
            })??;
        Ok(Self {
            key,
            role,
            principal,
            controller,
            distribution,
            generation,
            learning,
            clock,
            journal,
            lifetime: config.evidence_lifetime_ms,
            #[cfg(test)]
            after_signature: None,
        })
    }

    fn current(&self, writer: &LedgerWriter) -> Result<u64> {
        self.learning.require_current_owner_roots()?;
        self.journal.current()?;
        let now = self.clock.now_unix_ms()?;
        if (
            writer.trust_distribution_digest(),
            writer.trust_generation(),
        ) != (self.distribution, self.generation)
        {
            return Err(
                "actual signer trust changed; reopen explicitly without stale fallback".into(),
            );
        }
        writer.verifier().require_current(now)?;
        self.learning.require_current_owner_roots()?;
        Ok(now)
    }

    fn verify(
        &self,
        writer: &LedgerWriter,
        value: &SignedLearningEvidenceV1,
        payload: &[u8],
    ) -> Result<()> {
        let actual =
            writer
                .verifier()
                .verify(self.role.native(), value, payload, self.current(writer)?)?;
        if actual.principal() != &self.principal || actual.controller_id() != &self.controller {
            return Err("actual role custody identity changed".into());
        }
        Ok(())
    }

    // Private to concrete fixed-decision/factual/snapshot signers. There is no
    // exported arbitrary-payload signer or way to select a new role here.
    fn sign(
        &self,
        payload: &[u8],
        require: impl FnOnce(&LedgerWriter) -> Result<()>,
    ) -> Result<SignedLearningEvidenceV1> {
        let captured = self.sign_captured(payload, require)?;
        captured.current?;
        Ok(captured.original)
    }

    fn sign_captured(
        &self,
        payload: &[u8],
        require: impl FnOnce(&LedgerWriter) -> Result<()>,
    ) -> Result<CapturedLearningSignatureV1> {
        self.sign_captured_in_writer_scope(payload, |scope| require(scope.writer))
    }
    fn sign_captured_in_writer_scope(
        &self,
        payload: &[u8],
        require: impl FnOnce(&FileLearningWriterScopeV1<'_>) -> Result<()>,
    ) -> Result<CapturedLearningSignatureV1> {
        if payload.len() > 1024 * 1024 {
            return Err("learning signature payload exceeds native bound".into());
        }
        self.learning.try_with_writer(|writer| -> Result<_> {
            self.current(writer)?;
            require(&FileLearningWriterScopeV1 {
                learning: &self.learning,
                writer,
            })?;
            let identity = serde_json::to_vec(&(
                "hepta.file-custody-original-operation.v1",
                self.principal.principal_id.as_str(),
                self.role.label(),
                self.distribution.to_string(),
                Digest32::of_bytes(payload).to_string(),
            ))?;
            let operation = Digest32::of_bytes(&identity);
            let evidence_id = StableId::new(format!("custody-original:{operation}"))?;
            let directory = match self.journal.operation(&operation.to_string())? {
                journal::Operation::Existing(directory) => {
                    let intent = self.journal.read(&directory, "INTENT.json", 16 * 1024)?;
                    let original = self.journal.read(&directory, "PAYLOAD.bin", 1024 * 1024)?;
                    if intent != identity || original != payload {
                        return Err(
                            "original signature intent or payload changed; reconcile only".into(),
                        );
                    }
                    let record: wire::Record = serde_json::from_slice(&self.journal.read(
                        &directory,
                        "SIGNED.json",
                        16 * 1024,
                    )?)?;
                    let value = record.claimed(self)?;
                    if value.evidence_id != evidence_id {
                        return Err("original signature operation identity differs".into());
                    }
                    let current = (|| -> Result<()> {
                        self.verify(writer, &value, payload)?;
                        self.journal.current()?;
                        self.learning.require_current_owner_roots()?;
                        Ok(())
                    })();
                    return Ok(CapturedLearningSignatureV1 {
                        original: value,
                        current,
                    });
                }
                journal::Operation::New(directory) => directory,
            };
            self.journal
                .write_new(&directory, "INTENT.json", &identity)?;
            self.journal.write_new(&directory, "PAYLOAD.bin", payload)?;
            // Evidence lifetime starts at this new signature's real issuance,
            // after source admission and durable intent/payload preparation.
            // Existing operations return above and retain their original time.
            let now = self.current(writer)?;
            let expires = now
                .checked_add(self.lifetime)
                .ok_or("signature expiry overflow")?
                .min(self.principal.expires_at);
            if expires <= now {
                return Err("actual enrolled signer expired; original intent retained".into());
            }
            let verifier = writer.verifier();
            let mut value = SignedLearningEvidenceV1 {
                evidence_id,
                principal_id: self.principal.principal_id.clone(),
                role: self.role.native(),
                trust_digest: verifier.trust_digest(),
                scope_digest: verifier.scope_digest(),
                objective_digest: verifier.objective_digest(),
                authority_epoch: verifier.authority_epoch(),
                issued_at: now,
                expires_at: expires,
                payload_digest: Digest32::of_bytes(payload),
                signature: [0; 64],
            };
            value.signature = self.key.sign(&value.signing_bytes()).to_bytes();
            // Capture before the first fallible operation after key.sign.
            let current = (|| -> Result<()> {
                #[cfg(test)]
                if let Some(hook) = &self.after_signature {
                    (hook.run)(&hook.path)?;
                }
                self.verify(writer, &value, payload)?;
                self.journal.write_new(
                    &directory,
                    "SIGNED.json",
                    &serde_json::to_vec(&wire::Record::original(self, &value))?,
                )?;
                self.verify(writer, &value, payload)?;
                Ok(())
            })();
            Ok(CapturedLearningSignatureV1 {
                original: value,
                current,
            })
        })?
    }
}

#[cfg(test)]
#[path = "file_learning_custody_tests.rs"]
mod tests;
