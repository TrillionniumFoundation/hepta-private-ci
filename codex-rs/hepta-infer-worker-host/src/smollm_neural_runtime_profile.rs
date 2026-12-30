//! Explicit V2 runtime snapshots beside the unchanged public V1 configuration.
//! A snapshot binds executable inputs; it does not select a model or grant use.

use std::collections::BTreeMap;
use std::ops::Deref;

use codex_hepta_agentd::NeuralCognitiveExecutionV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;

use super::profile::Action;
use super::profile::NoAuthority;
use super::profile::PROFILE;
use super::profile::Ready;
use super::profile::SCHEMA;
use super::profile::SmolLmNeuralReadConfigV1;
use super::session::read_bounded;

pub(super) const SCHEMA_V2: &str = "hepta-smollm-neural-read-worker-v2";

pub(crate) enum RuntimeSnapshot {
    OriginalV1,
    PinnedV2(Vec<u8>),
}

pub(crate) struct RuntimeProfile<'a> {
    config: &'a SmolLmNeuralReadConfigV1,
    runtime_snapshot: &'a RuntimeSnapshot,
}

impl<'a> RuntimeProfile<'a> {
    pub(crate) fn new(
        config: &'a SmolLmNeuralReadConfigV1,
        runtime_snapshot: &'a RuntimeSnapshot,
    ) -> Self {
        Self {
            config,
            runtime_snapshot,
        }
    }

    pub(crate) fn schema(&self) -> &'static str {
        match self.runtime_snapshot {
            RuntimeSnapshot::OriginalV1 => SCHEMA,
            RuntimeSnapshot::PinnedV2(_) => SCHEMA_V2,
        }
    }

    pub(crate) fn runtime_bytes(&self) -> Option<&[u8]> {
        match self.runtime_snapshot {
            RuntimeSnapshot::OriginalV1 => None,
            RuntimeSnapshot::PinnedV2(bytes) => Some(bytes),
        }
    }

    pub(crate) fn verify_runtime(
        &self,
        execution: &NeuralCognitiveExecutionV1,
    ) -> Result<(), String> {
        match self.runtime_snapshot {
            RuntimeSnapshot::OriginalV1 => Ok(()),
            RuntimeSnapshot::PinnedV2(bytes) => {
                super::python_runtime::verify_snapshot(&self.python, bytes, execution)
            }
        }
    }

    pub(crate) fn execution_profile_digest(&self) -> Result<Digest32, String> {
        let RuntimeSnapshot::PinnedV2(snapshot) = self.runtime_snapshot else {
            return self.config.execution_profile_digest();
        };
        let sources = self.source_identities()?;
        let actions = self.actions();
        let bytes = serde_json::to_vec(&(
            "hepta-smollm-runtime-bound-execution-v2",
            PROFILE,
            sources,
            actions,
            super::python_runtime::snapshot_digest(snapshot)?.to_string(),
            self.contract_digest.to_string(),
            self.adapter_digest.to_string(),
            Digest32::of_bytes(&self.target_contract).to_string(),
            Digest32::of_bytes(&self.wrapped_adapter).to_string(),
            self.backbone_digest.to_string(),
            self.tokenizer_digest.to_string(),
            4_u32,
        ))
        .map_err(|error| error.to_string())?;
        Ok(Digest32::of_bytes(&bytes))
    }

    pub(crate) fn source_identities(&self) -> Result<BTreeMap<String, String>, String> {
        if matches!(self.runtime_snapshot, RuntimeSnapshot::OriginalV1) {
            return self.config.source_identities();
        }
        let mut identities = BTreeMap::new();
        for (path, expected) in &self.source_pins {
            if !path.is_absolute() || expected.is_zero() {
                return Err("neural executable pin must be absolute and nonzero".to_owned());
            }
            let name = path
                .file_name()
                .and_then(|value| value.to_str())
                .ok_or("neural source filename")?;
            if identities
                .insert(name.to_owned(), expected.to_string())
                .is_some()
            {
                return Err("duplicate neural source filename".to_owned());
            }
        }
        let required = [
            "contract_wire.py",
            "devnet-v1.json",
            "ledger-v1.json",
            "llm_adapter_contract.py",
            "llm_base_material.py",
            "llm_inherited_runtime.py",
            "llm_neural_read_worker.py",
            "llm_parent_material.py",
            "llm_python_runtime_contract.py",
            "llm_runtime_pilot.py",
            "model-family-smollm2-135m-v1.json",
            "model-family-v1.json",
            "work-profile-v1.json",
        ];
        if identities.keys().map(String::as_str).collect::<Vec<_>>() != required {
            return Err(
                "neural worker requires the complete executable and family pin set".to_owned(),
            );
        }
        Ok(identities)
    }

    pub(crate) fn verify_sources(&self) -> Result<(), String> {
        if matches!(self.runtime_snapshot, RuntimeSnapshot::OriginalV1) {
            return self.config.verify_sources();
        }
        self.source_identities()?;
        for (path, expected) in &self.source_pins {
            if Digest32::of_bytes(&read_bounded(path, /*limit*/ 2 * 1024 * 1024)?) != *expected {
                return Err("neural executable changed; independent reload required".to_owned());
            }
        }
        Ok(())
    }
}

impl Deref for RuntimeProfile<'_> {
    type Target = SmolLmNeuralReadConfigV1;

    fn deref(&self) -> &Self::Target {
        self.config
    }
}

pub(super) struct DecodedReady {
    pub(super) ready: Ready,
    pub(super) runtime_snapshot_sha256: Option<String>,
}

#[derive(Deserialize)]
struct ReadySchema {
    schema: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ReadyV2 {
    schema: String,
    actual_loaded_parent: String,
    file_sha256: String,
    contract: String,
    generation: u64,
    backbone: String,
    tokenizer: String,
    source_pins: BTreeMap<String, String>,
    worker_source: String,
    runtime_snapshot_sha256: String,
    actions: Vec<Action>,
    observed_rss_bytes: u64,
    authority: NoAuthority,
}

pub(super) fn decode_ready(raw: &[u8]) -> Result<DecodedReady, String> {
    // Probe only the schema, then decode the original bytes into the strict
    // versioned struct. Parsing through a Value would lose duplicate-field checks.
    let schema: ReadySchema = serde_json::from_slice(raw).map_err(|error| error.to_string())?;
    match schema.schema.as_str() {
        SCHEMA => Ok(DecodedReady {
            ready: serde_json::from_slice(raw).map_err(|error| error.to_string())?,
            runtime_snapshot_sha256: None,
        }),
        SCHEMA_V2 => {
            let value: ReadyV2 = serde_json::from_slice(raw).map_err(|error| error.to_string())?;
            Ok(DecodedReady {
                runtime_snapshot_sha256: Some(value.runtime_snapshot_sha256),
                ready: Ready {
                    schema: value.schema,
                    actual_loaded_parent: value.actual_loaded_parent,
                    file_sha256: value.file_sha256,
                    contract: value.contract,
                    generation: value.generation,
                    backbone: value.backbone,
                    tokenizer: value.tokenizer,
                    source_pins: value.source_pins,
                    worker_source: value.worker_source,
                    actions: value.actions,
                    observed_rss_bytes: value.observed_rss_bytes,
                    authority: value.authority,
                },
            })
        }
        _ => Err("unsupported neural Ready schema".to_owned()),
    }
}
