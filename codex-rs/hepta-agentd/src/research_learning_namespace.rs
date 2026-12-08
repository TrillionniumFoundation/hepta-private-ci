//! Explicit new research enrollment using the existing root-activated Ledger,
//! host-anchored clock and independently retained witness. No production scope
//! is adopted, and application role separation is not OS or science isolation.
use crate::IntuitionPolicyLearningSink;
use crate::SemanticPredictionResultV1 as Result;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityFrontierStore;
use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use codex_hepta_contracts::HostAnchoredAuthorityClockV1;
use codex_hepta_contracts::HostAuthorityClockPolicyV1;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LedgerRecovery;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use std::fs::File;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

#[path = "research_learning_files.rs"]
mod files;
#[path = "research_learning_identity.rs"]
mod identity;
#[path = "research_learning_roots.rs"]
mod roots;
pub(crate) use roots::Roots as ResearchNamespaceRootGateV1;
#[path = "research_fixed_program_effect.rs"]
mod fixed_program_effect;
#[path="research_readout_decision_effect.rs"]
mod readout_decision_effect;
pub(crate) use readout_decision_effect::{ResearchLearnedEffectIssuerV1,ResearchLearnedEffectGrantAttemptV1};
pub(crate) use readout_decision_effect::OriginalEffectEnrollmentV1;
pub(crate) use readout_decision_effect::ResearchProgramDispatchEntryV1;
#[cfg(target_os="linux")]
pub(crate) use readout_decision_effect::ClaimedResearchReadoutProgramV1;
#[path="research_readout_memory.rs"]
mod readout_memory;
pub(crate) use readout_memory::{ResearchReadoutMemoryV1,ResearchToolStateMemoryV1,ToolStateOriginalSourceReadV1};
pub(crate) use readout_memory::RetainedToolAvailabilityEntryV1;
#[path="research_retained_tool_command.rs"]
mod retained_tool_command;
pub use retained_tool_command::{ResearchRetainedSourcePinV1,ResearchRetainedToolActionV1,ResearchRetainedToolTaskV1,
    ResearchRetainedToolResultV1,execute_research_retained_tool_v1};
#[path="research_readout_artifact.rs"]
mod readout_artifact;
pub(crate) use readout_artifact::ReadoutSourceParentV2;
pub(crate) use readout_artifact::ReadoutSourceSessionJournalV2;
pub(crate) use readout_artifact::ResearchReadoutArtifactOwnerV1;
pub(crate) use readout_artifact::ResearchToolStateArtifactOwnerV1;
pub(crate) use readout_artifact::ResearchToolStateDerivedPublicationV1;
pub(crate) use readout_artifact::ResearchToolStateHistoryV1;
pub(crate) use readout_artifact::publish_derived_tool_state_v1;
#[path = "research_tool_state_entry.rs"]
mod tool_entry;
pub use tool_entry::{ResearchToolOriginalReferenceV1,ResearchToolStateTaskV1,ResearchToolWindowReferenceV1,
    ResearchToolStateBatchTaskV1,ResearchToolStateContinueTaskV1,ResearchToolStateResultV1,initialize_research_tool_state_v1,initialize_research_tool_state_batches_v1};
pub(crate) use readout_artifact::{encode_readout_manifest_chain_v1,decode_readout_manifest_chain_v1};
pub(crate) use readout_artifact::{publish_continued_readout_v2,ResearchContinuedReadoutPublicationAttemptV2};
pub(crate) use readout_artifact::ResearchContinuedColdReadoutV2;
pub(crate) use readout_artifact::FrozenResearchReadoutDecisionPlanV1;
pub(crate) use readout_artifact::ResearchReadoutDecisionMaterialV1;
pub(crate) use readout_artifact::DecisionReadoutModelUseV1;
#[cfg(target_os="linux")]
pub(crate) use readout_artifact::ResearchReadoutProgramAttemptV1;
pub(crate) use readout_artifact::PreparedReadoutDecisionAppendV1;
pub(crate) use readout_artifact::PreparedResearchReadoutActionV1;
pub use tool_entry::continue_research_tool_state_v1;
#[cfg(target_os="linux")]
pub use readout_artifact::{ResearchReadoutSessionPredecessorV1,ResearchLearnedDecisionPlanV1,ResearchLearnedProgramResultV1,execute_research_learned_program_v1};

#[derive(Clone, Debug)]
pub struct ResearchLearningPathsV1 {
    pub data_directory: PathBuf,
    pub custody_directory: PathBuf,
}
pub struct NewResearchLearningNamespaceV1 {
    pub paths: ResearchLearningPathsV1,
    pub namespace: String,
    pub purpose_digest: Digest32,
    pub objective_digest: Digest32,
    pub authority_lifetime_ms: u64,
    pub clock_policy: HostAuthorityClockPolicyV1,
}
/// Independently retained output of explicit initialization. Reopen requires
/// this complete external pin; it is never inferred from the candidate data.
#[derive(Clone, Debug, Eq, PartialEq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchLearningNamespacePinV1 {
    pub schema: String,
    pub namespace: String,
    pub root_public_key: [u8; 32],
    pub identity_sha256: String,
    pub ledger_binding_sha256: String,
    pub root_digest: String,
    pub distribution_digest: String,
    pub generation: u64,
}
pub struct ResearchLearningNamespaceV1 {
    paths: ResearchLearningPathsV1,
    identity: identity::Identity,
    pin: ResearchLearningNamespacePinV1,
    trust: FileAuthorityFrontierStoreV1<ResearchLearningNamespacePinV1>,
    clock: Arc<HostAnchoredAuthorityClockV1>,
    learning: Arc<IntuitionPolicyLearningSink>,
    roots: Arc<roots::Roots>,
    _data: File,
    _custody: File,
}
impl ResearchLearningNamespaceV1 {
    /// Create only absent roots for an explicitly named research purpose.
    /// Partial initialization remains on disk and is never reset or retried.
    pub fn create(config: NewResearchLearningNamespaceV1) -> Result<Self> {
        Self::create_profile(config, identity::EnrollmentProfile::ProgramLearning)
    }
    /// New namespace only. This enrolls a distinct Selector from inception and
    /// never rotates, rewrites or expands an existing three-role namespace.
    pub fn create_with_independent_selector(
        config: NewResearchLearningNamespaceV1,
    ) -> Result<Self> {
        Self::create_profile(config, identity::EnrollmentProfile::IndependentSelection)
    }
    fn create_profile(
        config: NewResearchLearningNamespaceV1,
        profile: identity::EnrollmentProfile,
    ) -> Result<Self> {
        files::validate_paths(&config.paths)?;
        if !config.namespace.starts_with("research:")
            || !(10..=80).contains(&config.namespace.len())
            || config
                .namespace
                .bytes()
                .any(|b| !b.is_ascii_alphanumeric() && !b"-_:".contains(&b))
            || config.purpose_digest.is_zero()
            || config.objective_digest.is_zero()
            || !(60_000..=3_600_000).contains(&config.authority_lifetime_ms)
        {
            return Err(
                "new bounded research namespace and explicit nonzero purpose/objective required"
                    .into(),
            );
        }
        let data = files::create_root(&config.paths.data_directory)?;
        let custody = files::create_root(&config.paths.custody_directory)?;
        let clock_owner = format!("{}:authority-clock", config.namespace);
        let floor = FileAuthorityFrontierStoreV1::create(
            files::create_directory(&custody, "clock-floor")?,
            clock_owner.clone(),
            /*initial*/ 0_u64,
        )?;
        let clock = Arc::new(HostAnchoredAuthorityClockV1::from_host(
            clock_owner,
            config.clock_policy,
            Arc::new(floor),
        )?);
        let root = files::new_key(&custody, "root")?;
        let scope = Digest32::of_bytes(&serde_json::to_vec(&(
            "hepta.new-research-learning-scope.v1",
            &config.namespace,
            config.purpose_digest.to_string(),
            config.objective_digest.to_string(),
            &config.paths.data_directory,
            &config.paths.custody_directory,
            root.verifying_key().to_bytes(),
        ))?);
        let now = clock.now_unix_ms()?;
        let expires = now
            .checked_add(config.authority_lifetime_ms)
            .ok_or("research credential expiry overflow")?;
        let mut identity = identity::Identity::new(
            config.namespace,
            config.purpose_digest,
            config.objective_digest,
            scope,
            now,
            expires,
            &root,
            profile,
        );
        for &label in profile.labels() {
            identity.enroll(label, &files::new_key(&custody, label)?, &root)?;
            files::create_directory(&custody, &format!("{label}-journal"))?;
        }
        identity.sign_distribution(&root)?;
        let activated = identity.activate(root.verifying_key().to_bytes(), clock.now_unix_ms()?)?;
        let bytes = serde_json::to_vec(&identity)?;
        let identity_sha = Digest32::of_bytes(&bytes);
        let binding = Digest32::of_bytes(&serde_json::to_vec(&(
            "hepta.new-research-learning-ledger.v1",
            scope.to_string(),
            identity_sha.to_string(),
        ))?);
        let pin = ResearchLearningNamespacePinV1 {
            schema: "hepta.research-learning-external-pin.v1".into(),
            namespace: identity.namespace.clone(),
            root_public_key: root.verifying_key().to_bytes(),
            identity_sha256: identity_sha.to_string(),
            ledger_binding_sha256: binding.to_string(),
            root_digest: activated.root_digest().to_string(),
            distribution_digest: activated.distribution_digest().to_string(),
            generation: activated.generation(),
        };
        files::write_new(&data, "IDENTITY.json", &bytes)?;
        let trust = FileAuthorityFrontierStoreV1::create(
            files::create_directory(&custody, "trust-floor")?,
            format!("{}:learning-trust", pin.namespace),
            pin.clone(),
        )?;
        let ledger_dir = files::create_directory(&data, "ledger")?;
        let witness_dir = files::create_directory(&custody, "ledger-witness")?;
        let ledger = DurableLedger::create(
            files::create_file(&ledger_dir, "events.v1")?,
            binding,
            /*max_records*/ 8192,
        )?;
        let witness =
            LedgerWitnessStore::create(files::create_file(&witness_dir, "witness.v1")?, binding)?;
        let writer =
            LedgerWriter::from_durable(ledger, witness, activated, &ledger_dir, &witness_dir)?;
        files::write_new(
            &custody,
            "INITIAL-PUBLIC-PIN.json",
            &serde_json::to_vec(&pin)?,
        )?;
        let roots = Arc::new(roots::Roots::new(&config.paths, &data, &custody)?);
        let value = Self {
            paths: config.paths,
            identity,
            pin,
            trust,
            clock,
            learning: Arc::new(IntuitionPolicyLearningSink::new_research(
                writer,
                roots.clone(),
            )),
            roots,
            _data: data,
            _custody: custody,
        };
        value.check_current()?;
        Ok(value)
    }

    /// Reopen the original clock/trust floors and independent acknowledged
    /// witness. Missing authority is refusal, never new genesis or renewal.
    pub fn open(
        paths: ResearchLearningPathsV1,
        expected: ResearchLearningNamespacePinV1,
        policy: HostAuthorityClockPolicyV1,
    ) -> Result<Self> {
        files::validate_paths(&paths)?;
        if expected.schema != "hepta.research-learning-external-pin.v1" || expected.generation != 1
        {
            return Err("explicit original research external pin required".into());
        }
        let data = files::open_root(&paths.data_directory)?;
        let custody = files::open_root(&paths.custody_directory)?;
        let trust = FileAuthorityFrontierStoreV1::open(
            files::open_directory(&custody, "trust-floor")?,
            format!("{}:learning-trust", expected.namespace),
        )?;
        if trust.load(&format!("{}:learning-trust", expected.namespace))? != expected {
            return Err("independent original trust floor differs from the host pin".into());
        }
        let bytes = files::read(&data, "IDENTITY.json", 64 * 1024)?;
        if Digest32::of_bytes(&bytes).to_string() != expected.identity_sha256 {
            return Err("original root enrollment bytes changed".into());
        }
        let identity: identity::Identity = serde_json::from_slice(&bytes)?;
        if identity.namespace != expected.namespace {
            return Err("research namespace differs from external pin".into());
        }
        let scope = Digest32::of_bytes(&serde_json::to_vec(&(
            "hepta.new-research-learning-scope.v1",
            &identity.namespace,
            &identity.purpose_sha256,
            &identity.objective_sha256,
            &paths.data_directory,
            &paths.custody_directory,
            expected.root_public_key,
        ))?);
        let binding = Digest32::of_bytes(&serde_json::to_vec(&(
            "hepta.new-research-learning-ledger.v1",
            scope.to_string(),
            expected.identity_sha256.clone(),
        ))?);
        if scope.to_string() != identity.scope_sha256
            || binding.to_string() != expected.ledger_binding_sha256
        {
            return Err(
                "original namespace paths/purpose and independently pinned ledger binding differ"
                    .into(),
            );
        }
        let clock_owner = format!("{}:authority-clock", expected.namespace);
        let floor = FileAuthorityFrontierStoreV1::open(
            files::open_directory(&custody, "clock-floor")?,
            clock_owner.clone(),
        )?;
        let clock = Arc::new(HostAnchoredAuthorityClockV1::from_host(
            clock_owner,
            policy,
            Arc::new(floor),
        )?);
        let activated = identity.activate(expected.root_public_key, clock.now_unix_ms()?)?;
        if (
            activated.root_digest().to_string(),
            activated.distribution_digest().to_string(),
            activated.generation(),
        ) != (
            expected.root_digest.clone(),
            expected.distribution_digest.clone(),
            expected.generation,
        ) {
            return Err("actual root-activated trust differs from original retained floor".into());
        }
        let ledger_dir = files::open_directory(&data, "ledger")?;
        let witness_dir = files::open_directory(&custody, "ledger-witness")?;
        let witness =
            LedgerWitnessStore::recover(files::open_file(&witness_dir, "witness.v1")?, binding)?;
        let frontier = witness.frontier()?;
        // The original independently recovered empty witness has no record to
        // acknowledge. Never replace a missing witness with a new empty one.
        let recovery = if frontier == codex_hepta_learning_ledger::LedgerWitnessFrontier::empty() {
            LedgerRecovery::Unacknowledged
        } else {
            LedgerRecovery::Acknowledged(frontier.anchor)
        };
        let ledger = DurableLedger::recover(
            files::open_file(&ledger_dir, "events.v1")?,
            binding,
            /*max_records*/ 8192,
            recovery,
        )?;
        let writer =
            LedgerWriter::from_durable(ledger, witness, activated, &ledger_dir, &witness_dir)?;
        let roots = Arc::new(roots::Roots::new(&paths, &data, &custody)?);
        let value = Self {
            paths,
            identity,
            pin: expected,
            trust,
            clock,
            learning: Arc::new(IntuitionPolicyLearningSink::new_research(
                writer,
                roots.clone(),
            )),
            roots,
            _data: data,
            _custody: custody,
        };
        value.check_current()?;
        Ok(value)
    }
    fn check_current(&self) -> Result<()> {
        self.roots.current()?;
        if self
            .trust
            .load(&format!("{}:learning-trust", self.pin.namespace))?
            != self.pin
        {
            return Err("original trust floor changed; explicit re-enrollment required".into());
        }
        self.learning.try_with_writer(|writer| -> Result<()> {
            if (
                writer.trust_distribution_digest().to_string(),
                writer.trust_generation(),
            ) != (self.pin.distribution_digest.clone(), self.pin.generation)
            {
                return Err(
                    "actual learning writer trust changed from this research enrollment".into(),
                );
            }
            writer
                .verifier()
                .require_current(self.clock.now_unix_ms()?)?;
            Ok(())
        })??;
        self.roots.current()
    }
    /// The signer already holds this exact sink's writer. Revalidate all
    /// original namespace gates without recursively acquiring the same lock.
    pub(crate) fn check_current_in_learning_scope(
        &self,
        scope: &crate::file_learning_custody::FileLearningWriterScopeV1<'_>,
    ) -> Result<()> {
        let writer = scope.writer_for(&self.learning)?;
        self.roots.current()?;
        if self
            .trust
            .load(&format!("{}:learning-trust", self.pin.namespace))?
            != self.pin
        {
            return Err("original trust floor changed; explicit re-enrollment required".into());
        }
        if (
            writer.trust_distribution_digest().to_string(),
            writer.trust_generation(),
        ) != (self.pin.distribution_digest.clone(), self.pin.generation)
        {
            return Err(
                "actual learning writer trust changed from this research enrollment".into(),
            );
        }
        writer
            .verifier()
            .require_current(self.clock.now_unix_ms()?)?;
        self.roots.current()
    }
    pub fn pin(&self) -> &ResearchLearningNamespacePinV1 {
        &self.pin
    }
    pub fn clock(&self) -> Arc<HostAnchoredAuthorityClockV1> {
        self.clock.clone()
    }
    pub fn learning(&self) -> Result<Arc<IntuitionPolicyLearningSink>> {
        self.check_current()?;
        Ok(self.learning.clone())
    }
    fn signer_config(
        &self,
        label: &str,
        lifetime_ms: u64,
    ) -> Result<crate::file_learning_custody::FileLearningSignerConfigV1> {
        self.check_current()?;
        Ok(crate::file_learning_custody::FileLearningSignerConfigV1 {
            key_file: self.paths.custody_directory.join(format!("{label}.seed")),
            expected_public_key: self.identity.role_public_key(label)?,
            principal_id: self.identity.principal_id(label)?,
            signature_journal: self
                .paths
                .custody_directory
                .join(format!("{label}-journal")),
            evidence_lifetime_ms: lifetime_ms,
        })
    }
    pub fn observer(
        &self,
        lifetime_ms: u64,
    ) -> Result<crate::file_learning_custody::FileRegisteredProgramObserverV1> {
        let value = crate::file_learning_custody::FileRegisteredProgramObserverV1::open(
            self.signer_config("observer", lifetime_ms)?,
            self.learning.clone(),
            self.clock.clone(),
        )?;
        self.check_current()?;
        Ok(value)
    }
    pub(crate) fn tool_state_roles(
        &self,
        lifetime_ms: u64,
    ) -> Result<Arc<crate::file_learning_custody::FileToolStateDatasetRolesV1>> {
        let value = crate::file_learning_custody::FileToolStateDatasetRolesV1::open(
            self.signer_config("observer", lifetime_ms)?,
            self.signer_config("evaluator", lifetime_ms)?,
            self.learning.clone(),
            self.clock.clone(),
        )?;
        self.check_current()?;
        Ok(value)
    }
    pub fn generator(
        &self,
        plan: Arc<crate::RegisteredVerificationPlanV1>,
        features: &crate::FrozenSoftwareFeaturesV1,
        lifetime_ms: u64,
    ) -> Result<crate::file_learning_custody::FileRegisteredVerificationGeneratorV1> {
        let value = crate::file_learning_custody::FileRegisteredVerificationGeneratorV1::open(
            self.signer_config("generator", lifetime_ms)?,
            self.learning.clone(),
            self.clock.clone(),
            plan,
            features,
        )?;
        self.check_current()?;
        Ok(value)
    }
    pub fn evaluator(
        &self,
        plan: codex_hepta_learning_ledger::DatasetFreezePlanV2,
        lifetime_ms: u64,
    ) -> Result<crate::file_learning_custody::FileSnapshotEvaluatorV1> {
        let value = crate::file_learning_custody::FileSnapshotEvaluatorV1::open(
            self.signer_config("evaluator", lifetime_ms)?,
            self.learning.clone(),
            self.clock.clone(),
            plan,
        )?;
        self.check_current()?;
        Ok(value)
    }
    pub fn selector(&self, lifetime_ms: u64) -> Result<crate::FileSelfEvolutionSelectorV2> {
        let value = crate::FileSelfEvolutionSelectorV2::open(
            self.signer_config("selector", lifetime_ms)?,
            self.learning.clone(),
            self.clock.clone(),
        )?;
        self.check_current()?;
        Ok(value)
    }
    pub(crate) fn readout_source_evaluator(
        &self,
        lifetime_ms: u64,
    ) -> Result<crate::file_learning_custody::FileReadoutSourceSessionEvaluatorV2> {
        let value = crate::file_learning_custody::FileReadoutSourceSessionEvaluatorV2::open(
            self.signer_config("evaluator", lifetime_ms)?,
            self.learning.clone(),
            self.clock.clone(),
        )?;
        self.check_current()?;
        Ok(value)
    }
    pub(crate) fn sign_readout_feature_plan(&self,plan:&FrozenResearchReadoutDecisionPlanV1,lifetime_ms:u64)
        -> Result<crate::file_learning_custody::ReadoutPreFeatureSignatureAttemptV1> {
        let signer=crate::file_learning_custody::FileReadoutPreFeatureGeneratorV1::open(self.signer_config("generator",lifetime_ms)?,self.learning.clone(),self.clock.clone())?;
        self.check_current()?;signer.sign_plan(plan)
    }
    pub(crate) fn research_readout_generator(&self,material:&ResearchReadoutDecisionMaterialV1,lifetime_ms:u64)
        -> Result<crate::file_learning_custody::FileReadoutResearchGeneratorV1> {
        let signer=crate::file_learning_custody::FileReadoutResearchGeneratorV1::open(self.signer_config("generator",lifetime_ms)?,self.learning.clone(),self.clock.clone(),material)?;
        self.check_current()?;Ok(signer)
    }
}

#[cfg(test)]
#[path = "research_learning_namespace_tests.rs"]
mod tests;
