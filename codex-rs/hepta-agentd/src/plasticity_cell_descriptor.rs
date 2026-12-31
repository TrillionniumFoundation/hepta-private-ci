//! Reopen an original Sparse Cell owner from a pinned process descriptor.
//! This schema does not accept checkpoints, synthetic eligibility, or kernels
//! other than the original Sparse family. Recovery never dispatches inference.

use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellHistoricalCheckpointQueryV1;
use codex_hepta_neuron::CellOwnerJournalV1;
use codex_hepta_neuron::CellPlasticityActionV1;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::JournalScope;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

#[path = "plasticity_cell_descriptor_codec.rs"]
mod codec;

#[derive(Debug, Serialize, Deserialize)]
enum SourceSchema {
    #[serde(rename = "hepta.agentd.cell-sparse-history.v1")]
    SparseV1,
}

#[derive(Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct WitnessDescriptor {
    path: PathBuf,
    #[serde(with = "codec::WitnessScope")]
    scope: JournalScope,
    #[serde(with = "codec::generation")]
    generation: Generation,
    max_records: usize,
    #[serde(with = "codec::Anchor")]
    expected_head: JournalAnchor,
}

#[derive(Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct CellSparseHistoryDescriptorV1 {
    schema: SourceSchema,
    #[serde(with = "codec::id")]
    owner_id: StableId,
    journal_path: PathBuf,
    max_records: usize,
    witness: WitnessDescriptor,
    partitions: Vec<codec::Partition>,
    #[serde(with = "codec::Action")]
    action: CellHistoricalCheckpointQueryV1,
}

pub(super) struct RecoveredCellSourceV1 {
    pub(super) owner: Arc<Mutex<CellOwnerJournalV1<FileAnchorWitnessStore>>>,
    pub(super) query: CellHistoricalCheckpointQueryV1,
    pub(super) observation: CellPlasticityActionV1,
}

impl CellSparseHistoryDescriptorV1 {
    pub(super) fn owner_id(&self) -> &StableId {
        &self.owner_id
    }

    pub(super) fn paths(&self) -> [&Path; 2] {
        [&self.journal_path, &self.witness.path]
    }

    pub(super) fn recover(&self, agent_id: &StableId) -> Result<RecoveredCellSourceV1, String> {
        if self.action.scope.agent_id != *agent_id
            || !(1..=1024).contains(&self.partitions.len())
            || self.witness.expected_head.sequence == 0
        {
            return Err("invalid Cell source scope, admission table or witness anchor".to_string());
        }
        let specs = self
            .partitions
            .iter()
            .map(|entry| entry.0.clone())
            .collect::<Vec<_>>();
        for spec in &specs {
            spec.definition
                .semantic_digest()
                .map_err(|error| format!("invalid frozen Cell definition: {error}"))?;
        }
        let journal_file = existing_nonempty_file(&self.journal_path)?;
        let witness_file = existing_nonempty_file(&self.witness.path)?;
        require_distinct_files(
            &journal_file,
            &witness_file,
            &self.journal_path,
            &self.witness.path,
        )?;
        let witness = FileAnchorWitnessStore::open(
            witness_file,
            self.witness.scope,
            self.witness.generation,
            self.witness.max_records,
        )
        .map_err(|error| format!("Cell witness recovery failed: {error}"))?;
        if witness.current().map_err(|error| error.to_string())? != Some(self.witness.expected_head)
        {
            return Err(
                "Cell witness does not match the independently retained acknowledgement"
                    .to_string(),
            );
        }
        let mut owner = CellOwnerJournalV1::open(journal_file, witness, specs, self.max_records)
            .map_err(|error| format!("Cell owner recovery failed: {error}"))?;
        let observation = owner
            .witnessed_plasticity_action(&self.action)
            .map_err(|error| {
                format!("original Cell action is unavailable under the current lineage: {error}")
            })?;
        Ok(RecoveredCellSourceV1 {
            owner: Arc::new(Mutex::new(owner)),
            query: self.action.clone(),
            observation,
        })
    }
}

fn existing_nonempty_file(path: &Path) -> Result<File, String> {
    if !path.is_absolute() {
        return Err("Cell journal and witness paths must be absolute".to_string());
    }
    let before = std::fs::symlink_metadata(path).map_err(|error| error.to_string())?;
    if !before.is_file() || before.file_type().is_symlink() || before.len() == 0 {
        return Err("Cell recovery requires existing nonempty regular files".to_string());
    }
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(path)
        .map_err(|error| error.to_string())?;
    let after = file.metadata().map_err(|error| error.to_string())?;
    if !after.is_file() || after.len() == 0 {
        return Err("Cell recovery file changed while opening".to_string());
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        if (before.dev(), before.ino()) != (after.dev(), after.ino()) {
            return Err("Cell recovery file identity changed while opening".to_string());
        }
    }
    Ok(file)
}

fn require_distinct_files(
    left: &File,
    right: &File,
    left_path: &Path,
    right_path: &Path,
) -> Result<(), String> {
    if left_path == right_path {
        return Err("Cell journal and witness must be distinct files".to_string());
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        let left = left.metadata().map_err(|error| error.to_string())?;
        let right = right.metadata().map_err(|error| error.to_string())?;
        if (left.dev(), left.ino()) == (right.dev(), right.ino()) {
            return Err("Cell journal and witness alias the same file".to_string());
        }
    }
    #[cfg(not(unix))]
    if left_path
        .canonicalize()
        .map_err(|error| error.to_string())?
        == right_path
            .canonicalize()
            .map_err(|error| error.to_string())?
    {
        return Err("Cell journal and witness alias the same file".to_string());
    }
    Ok(())
}

#[cfg(test)]
#[path = "plasticity_cell_descriptor_tests.rs"]
mod tests;
