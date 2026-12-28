//! Reopen only a byte-identical private copy of the original completed owner.
use super::Result;
use super::checked;
use super::digest;
use super::evidence::Tree;
use super::files;
use super::generation;
use super::scope;
use codex_hepta_infer_worker_host::MemDirectCandidateEncoderV1;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;
use std::fs::File;
use std::fs::OpenOptions;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::time::Instant;

#[derive(Clone)]
pub struct Clock {
    started: Instant,
    pub deadline_ns: u64,
    pub epoch: Value,
    pub digest: Digest32,
    sample_ns: u64,
}
impl Clock {
    pub fn begin() -> Result<Self> {
        let started = Instant::now();
        let sample_ns = files::monotonic_ns()?;
        let epoch = files::epoch()?;
        let elapsed = u64::try_from(started.elapsed().as_nanos())?;
        let remaining = 120_000_000_000_u64
            .checked_sub(elapsed)
            .ok_or("initial budget")?;
        let deadline_ns = sample_ns.checked_add(remaining).ok_or("clock overflow")?;
        let digest = Digest32::of_bytes(&serde_json::to_vec(&epoch)?);
        Ok(Self {
            started,
            deadline_ns,
            epoch,
            digest,
            sample_ns,
        })
    }
    pub fn check(&self) -> Result<()> {
        if files::epoch()? != self.epoch
            || self.started.elapsed().as_nanos() >= 120_000_000_000
            || files::monotonic_ns()? >= self.deadline_ns
        {
            return Err("original prefix observation deadline/epoch".into());
        }
        Ok(())
    }
    pub fn elapsed_ns(&self) -> u128 {
        self.started.elapsed().as_nanos()
    }
    pub fn retain(&self, root: &Path) -> Result<()> {
        files::save_json(
            &root.join("CLOCK.json"),
            &json!({
            "epoch":self.epoch,"epoch_digest":self.digest.to_string(),
            "sample_ns":self.sample_ns,"original_deadline_ns":self.deadline_ns,
            "budget_ns":120_000_000_000_u64,
            "scope":"new verification attempt; historical use/settlement deadlines are not renewed"}),
        )
    }
}
impl CellMemCreditClockV1 for Clock {
    fn epoch(&self) -> Digest32 {
        self.digest
    }
    fn now_micros(&mut self) -> std::result::Result<u64, CellExecutionError> {
        self.check()
            .map_err(|_| CellExecutionError::DeadlineExceeded)?;
        files::monotonic_ns()
            .map(|n| n / 1000)
            .map_err(|_| CellExecutionError::DeadlineExceeded)
    }
}
pub type Owner = CellMemCreditOwnerV1<
    FileAnchorWitnessStore,
    FileAnchorWitnessStore,
    Clock,
    MemDirectCandidateEncoderV1,
>;

pub fn copy_tree(root: &Path, tree: &Tree) -> Result<()> {
    files::create_dir(root)?;
    for (relative, raw) in &tree.0 {
        let mut parent = root.to_owned();
        for component in relative.parent().ok_or("relative parent")?.components() {
            parent.push(component);
            if !parent.try_exists()? {
                files::create_dir(&parent)?;
            }
        }
        files::save(&root.join(relative), raw)?;
    }
    Ok(())
}

pub fn open(root: &Path, clock: Clock, libraries: CellMemCreditLibrariesV1) -> Result<Owner> {
    let file = |name: &str| -> Result<File> {
        Ok(OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(libc::O_NOFOLLOW)
            .open(root.join(name))?)
    };
    let witness = |name: &str| -> Result<FileAnchorWitnessStore> {
        checked(FileAnchorWitnessStore::open(
            file(name)?,
            JournalScope {
                scope_digest: digest(&format!("vertical-{name}")),
                objective_digest: digest("literal-mem-credit-function-check"),
            },
            generation(1)?,
            256,
        ))
    };
    let profile = checked(CellMemCreditProfileV1::new(
        scope("persistent-memory")?,
        clock.digest,
        libraries,
        (super::Q / 2) as u32,
        checked(CellMemCreditBudgetV1::new(
            1024 * 1024,
            4 * 1024 * 1024,
            256,
            21,
        ))?,
    ))?;
    let definition = CellMemDefinitionV1 {
        cell_id: profile.scope().cell_id.clone(),
        library_digest: libraries.memory(),
        generations: [7, 9],
    };
    let inner = checked(CellOwnerJournalV1::open_heterogeneous(
        file("memory")?,
        witness("memory-witness")?,
        vec![CellJournalPartitionV2::MemPair(CellMemJournalPartitionV1 {
            scope: profile.scope().clone(),
            definition,
            source_frontier: digest("fixed-two-head-vertical-input"),
            writer_epoch: 1,
        })],
        256,
    ))?;
    let materials = checked(CellMemCreditMaterialsV1::open(
        root.join("materials"),
        digest("retained-vertical-material-store"),
        profile.budget().material_bytes(),
    ))?;
    checked(CellMemCreditOwnerV1::open(
        inner,
        file("credit")?,
        witness("credit-witness")?,
        materials,
        profile,
        clock,
        MemDirectCandidateEncoderV1,
    ))
}
