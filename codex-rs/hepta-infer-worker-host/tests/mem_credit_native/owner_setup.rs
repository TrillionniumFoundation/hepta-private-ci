//! One original CJ04 writer, paired credit writer, and unchanged cold reopen.
use super::Q;
use super::Result;
use super::checked;
use super::digest;
use super::files::Clock;
use super::files::{self};
use super::generation;
use super::scope;
use codex_hepta_infer_worker_host::MemDirectCandidateEncoderV1;
use codex_hepta_neuron::*;
use std::fs::File;
use std::fs::OpenOptions;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::path::PathBuf;
pub type Owner = CellMemCreditOwnerV1<
    FileAnchorWitnessStore,
    FileAnchorWitnessStore,
    Clock,
    MemDirectCandidateEncoderV1,
>;
pub struct Store {
    pub root: PathBuf,
    clock: Clock,
    libraries: CellMemCreditLibrariesV1,
}
impl Store {
    pub fn create(root: &Path, clock: Clock, libraries: CellMemCreditLibrariesV1) -> Result<Self> {
        files::create_dir(root)?;
        files::create_dir(&root.join("materials"))?;
        for name in ["memory", "memory-witness", "credit", "credit-witness"] {
            let file = OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .custom_flags(libc::O_NOFOLLOW)
                .open(root.join(name))?;
            file.sync_all()?;
        }
        File::open(root)?.sync_all()?;
        Ok(Self {
            root: root.to_owned(),
            clock,
            libraries,
        })
    }
    fn file(&self, name: &str) -> Result<File> {
        Ok(OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(libc::O_NOFOLLOW)
            .open(self.root.join(name))?)
    }
    fn witness(&self, name: &str) -> Result<FileAnchorWitnessStore> {
        checked(FileAnchorWitnessStore::open(
            self.file(name)?,
            JournalScope {
                scope_digest: digest(&format!("vertical-{name}")),
                objective_digest: digest("literal-mem-credit-function-check"),
            },
            generation(1),
            256,
        ))
    }
    pub fn profile(&self) -> Result<CellMemCreditProfileV1> {
        checked(CellMemCreditProfileV1::new(
            scope("persistent-memory"),
            self.clock.window()?.clock_epoch(),
            self.libraries,
            (Q / 2) as u32,
            checked(CellMemCreditBudgetV1::new(
                1024 * 1024,
                4 * 1024 * 1024,
                256,
                21,
            ))?,
        ))
    }
    pub fn open(&self) -> Result<Owner> {
        let profile = self.profile()?;
        let definition = CellMemDefinitionV1 {
            cell_id: profile.scope().cell_id.clone(),
            library_digest: self.libraries.memory(),
            generations: [7, 9],
        };
        let inner = checked(CellOwnerJournalV1::open_heterogeneous(
            self.file("memory")?,
            self.witness("memory-witness")?,
            vec![CellJournalPartitionV2::MemPair(CellMemJournalPartitionV1 {
                scope: profile.scope().clone(),
                definition,
                source_frontier: digest("fixed-two-head-vertical-input"),
                writer_epoch: 1,
            })],
            256,
        ))?;
        let materials = checked(CellMemCreditMaterialsV1::open(
            self.root.join("materials"),
            digest("retained-vertical-material-store"),
            profile.budget().material_bytes(),
        ))?;
        checked(CellMemCreditOwnerV1::open(
            inner,
            self.file("credit")?,
            self.witness("credit-witness")?,
            materials,
            profile,
            self.clock.clone(),
            MemDirectCandidateEncoderV1,
        ))
    }
}
