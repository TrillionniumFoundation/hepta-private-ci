//! Explicit Artifact issuer under the existing research root. It does not
//! convert Observer/Evaluator credentials into Artifact signing permission.
use super::*;
use crate::AuthoredGoalErrorRootV1;
use crate::authored_tool_state_root::AuthoredToolStateRootV1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signature;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use ed25519_dalek::VerifyingKey;
use std::cell::Cell;
use std::os::fd::AsRawFd;

#[path = "research_readout_ancestry_wire.rs"]
mod ancestry_wire;
#[path = "research_readout_manifest.rs"]
mod manifest;
#[path = "research_readout_artifact_wire.rs"]
mod wire;
pub(crate) use ancestry_wire::decode_readout_manifest_chain_v1;
pub(crate) use ancestry_wire::encode_readout_manifest_chain_v1;
#[path = "research_readout_publication.rs"]
mod publication;
#[path="research_readout_continued_publication.rs"]
mod continued_publication;
pub(crate) use continued_publication::{publish_continued_readout_v2,ResearchContinuedReadoutPublicationAttemptV2};
#[path="research_readout_continued_cold.rs"]
mod continued_cold;
pub(crate) use continued_cold::ResearchContinuedColdReadoutV2;
pub(crate) use publication::ResearchReadoutPublicationV1;
#[path = "research_readout_cold.rs"]
mod cold;
#[path = "research_readout_source_parent.rs"]
mod source_parent;
pub(crate) use cold::ResearchColdReadoutV1;
pub(crate) use cold::ResearchReadoutShadowV1;
pub(crate) use cold::ranking::ResearchReadoutNumericalLeaseV1;
pub(crate) use cold::ranking::ResearchReadoutRankingAttemptV1;
pub(crate) use cold::ranking::ResearchReadoutRankingProposalV1;
pub(crate) use source_parent::ReadoutSourceParentV2;
pub(crate) use source_parent::ReadoutSourceSessionJournalV2;
#[cfg(target_os="linux")]
pub use cold::{ResearchReadoutSessionPredecessorV1,ResearchLearnedDecisionPlanV1,ResearchLearnedProgramResultV1,execute_research_learned_program_v1};
pub(crate) use cold::decision_plan::FrozenResearchReadoutDecisionPlanV1;
pub(crate) use cold::decision_material::ResearchReadoutDecisionMaterialV1;
pub(crate) use cold::decision_use::DecisionReadoutModelUseV1;
#[cfg(target_os="linux")]
pub(crate) use cold::decision_append::ResearchReadoutProgramAttemptV1;
pub(crate) use cold::decision_append::PreparedReadoutDecisionAppendV1;
pub(crate) use cold::decision_append::PreparedResearchReadoutActionV1;
#[path = "research_artifact_profile.rs"]
mod profile;
#[path = "research_tool_state_root_publication.rs"]
mod tool_root_publication;
pub(crate) use tool_root_publication::ResearchToolStatePublicationV1;
#[path = "research_tool_state_cold.rs"]
mod tool_cold;
#[path = "research_tool_state_current.rs"]
mod tool_current;
pub(crate) use tool_cold::ResearchToolStateHistoryV1;
#[path = "research_tool_state_publication.rs"]
mod tool_publication;
pub(crate) use tool_publication::ResearchToolStateDerivedPublicationV1;
pub(crate) use tool_publication::publish_derived_tool_state_v1;
const DIRECTORY: &str = "fresh-readout-artifact-owner";
const FLOOR: &str = "hepta.research-readout-artifact-floor.v1";

pub(crate) struct ResearchReadoutArtifactOwnerV1<'a>(ResearchArtifactOwnerV1<'a>);
pub(crate) struct ResearchToolStateArtifactOwnerV1<'a>(ResearchArtifactOwnerV1<'a>);
impl<'a> std::ops::Deref for ResearchReadoutArtifactOwnerV1<'a> {
    type Target = ResearchArtifactOwnerV1<'a>;
    fn deref(&self) -> &Self::Target {
        &self.0
    }
}
impl std::ops::DerefMut for ResearchReadoutArtifactOwnerV1<'_> {
    fn deref_mut(&mut self) -> &mut Self::Target {
        &mut self.0
    }
}
// The Tool wrapper deliberately does not dereference to the software publisher.
// Only later typed Tool material can add Tool-specific publication/consumption.
pub(crate) struct ResearchArtifactOwnerV1<'a> {
    profile: profile::ArtifactProfile,
    namespace: &'a ResearchLearningNamespaceV1,
    identity: wire::Identity,
    floor: FileAuthorityFrontierStoreV1<wire::Floor>,
    expected: wire::Floor,
    data: File,
    custody: File,
    root: PathBuf,
    roots: roots::Roots,
    fenced: Cell<bool>,
    owner: LearningArtifactOwnerService,
}
impl ResearchLearningNamespaceV1 {
    /// Initialize only absent research Artifact authority. A partial directory
    /// is evidence of an attempt and is never treated as new genesis.
    pub(crate) fn create_readout_artifacts(
        &self,
        root: &AuthoredGoalErrorRootV1,
    ) -> Result<ResearchReadoutArtifactOwnerV1<'_>> {
        self.create_profile_artifacts(profile::AuthoredProfile::Readout(root))
            .map(ResearchReadoutArtifactOwnerV1)
    }
    pub(crate) fn open_readout_artifacts(
        &self,
        root: &AuthoredGoalErrorRootV1,
    ) -> Result<ResearchReadoutArtifactOwnerV1<'_>> {
        self.open_profile_artifacts(profile::AuthoredProfile::Readout(root))
            .map(ResearchReadoutArtifactOwnerV1)
    }
    pub(crate) fn create_tool_state_artifacts(
        &self,
        root: &AuthoredToolStateRootV1,
    ) -> Result<ResearchToolStateArtifactOwnerV1<'_>> {
        self.create_profile_artifacts(profile::AuthoredProfile::ToolState(root))
            .map(ResearchToolStateArtifactOwnerV1)
    }
    pub(crate) fn open_tool_state_artifacts(
        &self,
        root: &AuthoredToolStateRootV1,
    ) -> Result<ResearchToolStateArtifactOwnerV1<'_>> {
        self.open_profile_artifacts(profile::AuthoredProfile::ToolState(root))
            .map(ResearchToolStateArtifactOwnerV1)
    }
    fn create_profile_artifacts(
        &self,
        profile: profile::AuthoredProfile<'_>,
    ) -> Result<ResearchArtifactOwnerV1<'_>> {
        profile.check_namespace(self)?;
        let names = profile.kind().names();
        let root_digest = profile.digest();
        self.check_current()?;
        let data = files::create_directory(&self._data, names.directory)?;
        let custody = files::create_directory(&self._custody, names.directory)?;
        let store = files::create_directory(&data, "store")?;
        for name in [
            "writer",
            "transactions",
            "payloads",
            "registries",
            "witnesses",
            "heads",
        ] {
            files::create_directory(&store, name)?;
        }
        let writer = files::new_key(&custody, "writer")?;
        let head = files::new_key(&custody, "head")?;
        let issued = self.clock.now_unix_ms()? / 1000;
        let expires = self.identity.expires_at_unix_ms / 1000;
        if issued >= expires {
            return Err("original research enrollment has no Artifact publication window".into());
        }
        let storage_binding = Digest32::of_bytes(&serde_json::to_vec(&(
            names.store,
            &self.pin,
            root_digest.to_string(),
            self.paths
                .data_directory
                .join(names.directory)
                .join("store"),
            self.paths.custody_directory.join(names.directory),
            writer.verifying_key().to_bytes(),
            head.verifying_key().to_bytes(),
        ))?);
        let mut body = wire::Identity {
            schema: names.enrollment.into(),
            namespace_pin: self.pin.clone(),
            readout_root: root_digest.to_string(),
            writer_key: writer.verifying_key().to_bytes(),
            head_key: head.verifying_key().to_bytes(),
            issued_at: issued,
            expires_at: expires,
            storage_binding: storage_binding.to_string(),
            writer_lease_signature: vec![0; 64],
        };
        body.writer_lease_signature = writer
            .sign(&body.lease()?.signing_bytes())
            .to_bytes()
            .to_vec();
        let root_file = files::open_file(&self._custody, "root.seed")?;
        let root_key = codex_hepta_supervisor::load_signing_key_from_fd(root_file.as_raw_fd())?;
        if root_key.verifying_key().to_bytes() != self.pin.root_public_key {
            return Err("original root key differs from independent external pin".into());
        }
        let signed = wire::SignedIdentity {
            root_signature: root_key.sign(&body.signing_bytes()?).to_bytes().to_vec(),
            body,
        };
        let original = wire::encode_signed(&signed)?;
        files::write_new(&data, "ROOT-ENROLLMENT.json", &original)?;
        let withdrawals = signed.body.withdrawals()?;
        let withdrawal_receipt = write_dataset_withdrawal_snapshot_beneath(
            self.paths.data_directory.join(names.directory),
            "WITHDRAWALS.snapshot",
            &withdrawals,
            storage_binding,
        )?;
        let expected = wire::Floor {
            schema: names.floor.into(),
            identity_sha256: Digest32::of_bytes(&original).to_string(),
            withdrawals: wire::Withdrawal::of(withdrawal_receipt),
            current: None,
            pending: None,
        };
        let floor = FileAuthorityFrontierStoreV1::create(
            files::create_directory(&custody, "independent-floor")?,
            format!("{}:{}", self.pin.namespace, names.floor_owner),
            expected.clone(),
        )?;
        self.check_current()?;
        ResearchArtifactOwnerV1::finish(self, profile, data, custody, store, floor, expected)
    }

    fn open_profile_artifacts(
        &self,
        profile: profile::AuthoredProfile<'_>,
    ) -> Result<ResearchArtifactOwnerV1<'_>> {
        profile.check_namespace(self)?;
        let names = profile.kind().names();
        self.check_current()?;
        let data = files::open_directory(&self._data, names.directory)?;
        let custody = files::open_directory(&self._custody, names.directory)?;
        let store = files::open_directory(&data, "store")?;
        let floor = FileAuthorityFrontierStoreV1::open(
            files::open_directory(&custody, "independent-floor")?,
            format!("{}:{}", self.pin.namespace, names.floor_owner),
        )?;
        let expected: wire::Floor =
            floor.load(&format!("{}:{}", self.pin.namespace, names.floor_owner))?;
        ResearchArtifactOwnerV1::finish(self, profile, data, custody, store, floor, expected)
    }
}
impl<'a> ResearchArtifactOwnerV1<'a> {
    fn finish(
        namespace: &'a ResearchLearningNamespaceV1,
        profile: profile::AuthoredProfile<'_>,
        data: File,
        custody: File,
        store: File,
        floor: FileAuthorityFrontierStoreV1<wire::Floor>,
        expected: wire::Floor,
    ) -> Result<Self> {
        let names = profile.kind().names();
        let root_digest = profile.digest();
        if expected.schema != names.floor || expected.pending.is_some() {
            return Err("Artifact publication is incomplete; reconcile its original owner terminal without retry".into());
        }
        let original = files::read(&data, "ROOT-ENROLLMENT.json", 64 * 1024)?;
        if Digest32::of_bytes(&original).to_string() != expected.identity_sha256 {
            return Err("Artifact authority differs from independent original floor".into());
        }
        let signed = wire::decode_signed(profile.kind(), &original)?;
        let identity = signed.body;
        if identity.schema != names.enrollment
            || identity.namespace_pin != namespace.pin
            || identity.readout_root != root_digest.to_string()
            || identity.writer_key == identity.head_key
            || identity.expires_at != namespace.identity.expires_at_unix_ms / 1000
        {
            return Err("root-enrolled Artifact identity, roles or original expiry differs".into());
        }
        VerifyingKey::from_bytes(&namespace.pin.root_public_key)?.verify_strict(
            &identity.signing_bytes()?,
            &Signature::from_slice(&signed.root_signature)?,
        )?;
        let storage_binding = Digest32::of_bytes(&serde_json::to_vec(&(
            names.store,
            &namespace.pin,
            root_digest.to_string(),
            namespace
                .paths
                .data_directory
                .join(names.directory)
                .join("store"),
            namespace.paths.custody_directory.join(names.directory),
            identity.writer_key,
            identity.head_key,
        ))?);
        if identity.storage_binding != storage_binding.to_string()
            || expected.withdrawals.binding != identity.storage_binding
        {
            return Err("original Artifact storage binding differs".into());
        }
        let withdrawals = read_dataset_withdrawal_snapshot(
            files::open_file(&data, "WITHDRAWALS.snapshot")?,
            expected.withdrawals.native()?,
        )?;
        // Initial creation owns these directories. Cold open cannot recreate
        // missing storage structure or rely on a process-global umask.
        for name in [
            "writer",
            "transactions",
            "payloads",
            "registries",
            "witnesses",
            "heads",
        ] {
            files::open_directory(&store, name)?;
        }
        let now = namespace.clock.now_unix_ms()? / 1000;
        let owner = LearningArtifactOwnerService::open(LearningArtifactOwnerServiceConfigV1 {
            root: namespace
                .paths
                .data_directory
                .join(names.directory)
                .join("store"),
            trust: identity.trust()?,
            writer_lease: identity.lease()?,
            required_current_head: expected
                .current
                .as_ref()
                .map(wire::Head::native)
                .transpose()?,
            withdrawal_registry: withdrawals,
            storage_binding,
            now,
        })?;
        let paths = ResearchLearningPathsV1 {
            data_directory: namespace
                .paths
                .data_directory
                .join(names.directory)
                .join("store"),
            custody_directory: namespace.paths.custody_directory.join(names.directory),
        };
        let roots = roots::Roots::new(&paths, &store, &custody)?;
        let value = Self {
            profile: profile.kind(),
            namespace,
            identity,
            floor,
            expected,
            data,
            custody,
            root: paths.data_directory,
            roots,
            fenced: Cell::new(false),
            owner,
        };
        value.current()?;
        Ok(value)
    }

    fn current(&self) -> Result<u64> {
        self.current_with_namespace(|| self.namespace.check_current())
    }
    fn current_in_learning_scope(
        &self,
        scope: &crate::file_learning_custody::FileLearningWriterScopeV1<'_>,
    ) -> Result<u64> {
        self.current_with_namespace(|| self.namespace.check_current_in_learning_scope(scope))
    }
    fn current_with_namespace(&self, namespace: impl FnOnce() -> Result<()>) -> Result<u64> {
        if self.fenced.get() {
            return Err("research Artifact owner is fenced after authority uncertainty".into());
        }
        let checked = (|| -> Result<u64> {
            namespace()?;
            self.roots.current()?;
            if self.floor.load(&format!(
                "{}:{}",
                self.namespace.pin.namespace,
                self.profile.names().floor_owner
            ))? != self.expected
            {
                return Err("independently retained Artifact floor changed".into());
            }
            let now = self.namespace.clock.now_unix_ms()? / 1000;
            if now < self.identity.issued_at
                || now > self.identity.expires_at
                || !self.owner.status(now).ready
            {
                return Err("actual Artifact writer is not currently admitted".into());
            }
            self.roots.current()?;
            Ok(now)
        })();
        if checked.is_err() {
            self.fenced.set(true);
        }
        checked
    }

    fn signing_key(&self, label: &str, expected: [u8; 32]) -> Result<SigningKey> {
        self.current()?;
        let file = files::open_file(&self.custody, &format!("{label}.seed"))?;
        let key = codex_hepta_supervisor::load_signing_key_from_fd(file.as_raw_fd())?;
        if key.verifying_key().to_bytes() != expected {
            return Err("Artifact role key differs from root enrollment".into());
        }
        self.current()?;
        Ok(key)
    }
}

#[cfg(test)]
#[path = "research_readout_artifact_tests.rs"]
mod tests;
#[cfg(test)]
#[path = "research_tool_state_final_gate_tests.rs"]
mod tool_final_gate_tests;
#[cfg(test)]
#[path = "research_tool_state_artifact_tests.rs"]
mod tool_tests;
