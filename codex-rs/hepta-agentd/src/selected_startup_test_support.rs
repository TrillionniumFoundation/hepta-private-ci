//! Real owners and original evaluator fixture for the explicit V2 entry point.
use super::*;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_learning_artifacts::CreateOnlyArtifactFile;
use codex_hepta_learning_artifacts::DatasetWithdrawalRegistry;
use codex_hepta_learning_artifacts::SignedDatasetWithdrawalFrontierV1;
use codex_hepta_learning_artifacts::write_dataset_withdrawal_snapshot;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use std::path::PathBuf;

pub(super) struct Fixture {
    pub _directory: tempfile::TempDir,
    pub root: PathBuf,
    pub identity: crate::AgentdIdentity,
    pub registry: FleetRegistry,
    pub items: Vec<crate::CognitiveContextItem>,
    pub selected: Value,
    pub learning: Value,
    pub publication: publication::Published,
    pub pin: TabularPayloadPinV1,
    original_files: Vec<(PathBuf, Vec<u8>)>,
}

fn retain_starting(
    fixture: crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture,
) -> (tempfile::TempDir, crate::AgentdIdentity, FleetRegistry) {
    // All other fields, including the original config, runtime owner, State and
    // learning Arcs, are dropped before a new config or writer is opened.
    (fixture.root, fixture.identity, fixture.registry)
}

fn item(name: &str, text: &str) -> crate::CognitiveContextItem {
    crate::CognitiveContextItem {
        memory_id: name.into(),
        revision: 1,
        content: text.into(),
        content_sha256: Digest32::of_bytes(text.as_bytes()).to_string(),
    }
}

impl Fixture {
    pub async fn new() -> TestResult<Self> {
        use crate::intuition_policy::shared_terminal_runtime_tests::support as original;
        let (directory, identity, registry) =
            retain_starting(original::Fixture::starting(original::WitnessMode::Writable).await);
        let root = directory.path().canonicalize()?;
        let items = vec![
            item("rank-a", "kumquat first memory"),
            item("rank-b", "kumquat second memory"),
        ];
        let models = model::prepare(&root.join("selected-learning"), &items)?;
        let now = evaluation::clock()?.evidence_unix_micros();
        let (_selection_trust, signing) = evaluation_owners::signing(now, 1_000);
        let evaluated = evaluation::qualify(
            &root.join("selected-evaluation"),
            &models.candidate,
            &models.baseline,
            &models.dataset,
            &models.writer.snapshot()?,
            "kumquat",
            &items,
            1,
            &signing,
            true,
        )?;
        let publication =
            publication::prepare(&root, &identity, &models.baseline, &models.candidate)?;
        let pin = evaluation::pin(&models.candidate)?;
        let learning = claims::learning(
            &root,
            &identity,
            &models.signing,
            models.writer.witness_frontier()?.anchor,
        )?;
        let owners = claims::owners(
            &root,
            &identity,
            learning.clone(),
            publication.descriptor.clone(),
            "original",
        )?;
        let selected = claims::selected(
            &root,
            &identity,
            owners,
            &signing,
            &evaluated,
            &models.dataset,
            &publication,
            &pin,
        )?;
        let original_files = [
            "selected-learning/ledger",
            "selected-learning/witness",
            "selected-evaluation/original-final-holdout-cas",
        ]
        .into_iter()
        .map(|path| {
            let path = root.join(path);
            std::fs::read(&path).map(|bytes| (path, bytes))
        })
        .collect::<Result<Vec<_>, _>>()?;
        drop(evaluated);
        drop(models);
        Ok(Self {
            _directory: directory,
            root,
            identity,
            registry,
            items,
            selected,
            learning,
            publication,
            pin,
            original_files,
        })
    }

    pub fn config(&self) -> Result<AgentdConfig, AgentdError> {
        AgentdConfig::load(
            self.root.join("fleet"),
            self.identity.agent_id.clone(),
            self.identity.spawn_generation,
            self.identity.layout.home_root().to_path_buf(),
            self.identity.layout.run_root().to_path_buf(),
            self.identity.layout.home_root().to_path_buf(),
            self.identity.workspace.clone(),
        )
    }

    pub fn descriptor(&self, value: &Value, name: &str) -> TestResult<(PathBuf, Digest32)> {
        let path = self.root.join(format!("selected-{name}.json"));
        let pin = claims::save(&path, value)?;
        Ok((path, pin))
    }

    pub fn load(
        &self,
        value: &Value,
        name: &str,
    ) -> TestResult<Result<(AgentdConfig, crate::SharedTerminalProcessActivationV1), AgentdError>>
    {
        let (path, pin) = self.descriptor(value, name)?;
        Ok(load_selected_shared_terminal_process_v2(
            &path,
            pin,
            self.config()?,
        ))
    }

    pub fn assert_read_only_inputs(&self) -> TestResult<()> {
        for (path, expected) in &self.original_files {
            assert_eq!(
                std::fs::read(path)?,
                *expected,
                "original Ledger/witness/holdout bytes changed"
            );
        }
        Ok(())
    }

    pub fn latest_claims(
        &self,
        registry: &DatasetWithdrawalRegistry,
        frontier: &SignedDatasetWithdrawalFrontierV1,
    ) -> TestResult<(Value, Value)> {
        let path = self.root.join("withdrawals-current.snapshot");
        let receipt = write_dataset_withdrawal_snapshot(
            CreateOnlyArtifactFile::create(&path)?,
            registry,
            digest("withdrawal.storage"),
        )?;
        let mut artifacts = self.publication.descriptor.clone();
        artifacts["withdrawals"] = json!(path);
        artifacts["withdrawal_receipt"] = json!({"binding":receipt.binding.to_string(), "scope_digest":receipt.scope_digest.to_string(),
            "head_digest":receipt.head_digest.to_string(), "file_digest":receipt.file_digest.to_string(),
            "records":receipt.records,"encoded_bytes":receipt.encoded_bytes});
        let (owner_path, owner_digest) = claims::owners(
            &self.root,
            &self.identity,
            self.learning.clone(),
            artifacts.clone(),
            "current",
        )?;
        let mut selected = self.selected.clone();
        selected["owners"] = json!({"path":owner_path,"digest":owner_digest.to_string()});
        selected["withdrawal_frontier"] = claims::frontier(frontier);
        Ok((selected, artifacts))
    }
}
