//! Private Linux qualification directory, independent journal witnesses, live uptime.
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;

use codex_hepta_infer_worker_host::MemDirectCandidateEncoderV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellJournalPartitionV2;
use codex_hepta_neuron::CellMemCreditBudgetV1;
use codex_hepta_neuron::CellMemCreditClockV1;
use codex_hepta_neuron::CellMemCreditLibrariesV1;
use codex_hepta_neuron::CellMemCreditMaterialsV1;
use codex_hepta_neuron::CellMemCreditOperationV1;
use codex_hepta_neuron::CellMemCreditOutcomeSourceV1;
use codex_hepta_neuron::CellMemCreditOutcomeV1;
use codex_hepta_neuron::CellMemCreditOwnerV1;
use codex_hepta_neuron::CellMemCreditProfileV1;
use codex_hepta_neuron::CellMemCreditReadRequestV1;
use codex_hepta_neuron::CellMemCreditWindowV1;
use codex_hepta_neuron::CellMemDefinitionV1;
use codex_hepta_neuron::CellMemJournalPartitionV1;
use codex_hepta_neuron::CellOwnerJournalV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalScope;
use codex_hepta_types::Digest32;

use super::Q;
use super::digest;
use super::generation;
use super::id;
use super::ports;

pub(super) type Owner = CellMemCreditOwnerV1<
    FileAnchorWitnessStore,
    FileAnchorWitnessStore,
    Clock,
    MemDirectCandidateEncoderV1,
>;

// Both processes run on this boot in the same harness. An actual deployment
// must have an independently maintained epoch and outcome provenance.
pub(super) struct Clock;
impl CellMemCreditClockV1 for Clock {
    fn epoch(&self) -> Digest32 {
        digest("fixture-linux-uptime")
    }
    fn now_micros(&mut self) -> Result<u64, CellExecutionError> {
        let value = std::fs::read_to_string("/proc/uptime")
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let (s, cs) = value
            .split_whitespace()
            .next()
            .and_then(|x| x.split_once('.'))
            .ok_or(CellExecutionError::InvalidInput)?;
        if cs.len() != 2 {
            return Err(CellExecutionError::InvalidInput);
        }
        let seconds: u64 = s.parse().map_err(|_| CellExecutionError::InvalidInput)?;
        let centis: u64 = cs.parse().map_err(|_| CellExecutionError::InvalidInput)?;
        seconds
            .checked_mul(1_000_000)
            .and_then(|n| n.checked_add(centis * 10_000))
            .ok_or(CellExecutionError::InvalidInput)
    }
}

pub(super) struct Outcome(pub CellMemCreditOutcomeV1);
impl CellMemCreditOutcomeSourceV1 for Outcome {
    fn outcome(&self) -> &CellMemCreditOutcomeV1 {
        &self.0
    }
    fn require_current(&mut self) -> Result<(), CellExecutionError> {
        if self.0.source_digest() == digest("fixture-feedback")
            && self.0.observed_at_micros() <= Clock.now_micros()?
        {
            Ok(())
        } else {
            Err(CellExecutionError::ModelBindingMismatch)
        }
    }
}

pub(super) fn operation(
    name: &str,
    sequence: u64,
    window: CellMemCreditWindowV1,
) -> CellMemCreditOperationV1 {
    CellMemCreditOperationV1::new(id(name), sequence, window).expect("bounded operation")
}

pub(super) fn read(
    name: &str,
    slot: usize,
    window: CellMemCreditWindowV1,
) -> CellMemCreditReadRequestV1 {
    CellMemCreditReadRequestV1::new(
        operation(name, 3 + slot as u64, window),
        slot,
        id(name),
        digest("consumer"),
        digest(name),
        id("squared-loss"),
        digest("fixture-feedback"),
    )
    .expect("read request")
}

pub(super) fn open(root: &Path, native_limit: u64) -> Owner {
    let file = |name: &str| -> File {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(root.join(name))
            .expect("owner file")
    };
    let witness = |name: &str| {
        FileAnchorWitnessStore::open(
            file(name),
            JournalScope {
                scope_digest: digest(name),
                objective_digest: digest("mem-two-parents"),
            },
            generation(1),
            4096,
        )
        .expect("witness")
    };
    let scope = CellScopeV1 {
        agent_id: id("fixture-agent"),
        cell_id: id("memory"),
        run_id: id("fixture-run"),
        principal_digest: digest("fixture-principal"),
    };
    let libraries = CellMemCreditLibrariesV1::new(
        ports::MEMORY.parse().expect("memory"),
        ports::QUARTER.parse().expect("quarter"),
        ports::TRACE.parse().expect("trace"),
    )
    .expect("library pins");
    let partition = CellMemJournalPartitionV1 {
        scope: scope.clone(),
        definition: CellMemDefinitionV1 {
            cell_id: scope.cell_id.clone(),
            library_digest: libraries.memory(),
            generations: [1, 1],
        },
        source_frontier: digest("frontier"),
        writer_epoch: 7,
    };
    let inner = CellOwnerJournalV1::open_heterogeneous(
        file("memory"),
        witness("memory-witness"),
        vec![CellJournalPartitionV2::MemPair(partition)],
        4096,
    )
    .expect("CJ04");
    let budget =
        CellMemCreditBudgetV1::new(64 << 20, 64 << 20, 4096, native_limit).expect("fixed budget");
    let profile = CellMemCreditProfileV1::new(scope, Clock.epoch(), libraries, Q as u32, budget)
        .expect("profile");
    let materials = CellMemCreditMaterialsV1::open(
        root.join("materials"),
        digest("private-materials"),
        budget.material_bytes(),
    )
    .expect("materials");
    CellMemCreditOwnerV1::open(
        inner,
        file("credit"),
        witness("credit-witness"),
        materials,
        profile,
        Clock,
        MemDirectCandidateEncoderV1,
    )
    .expect("open original companion")
}
