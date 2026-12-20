//! Test-only bridge to the original private Circuit driver and current owners.
//! Fixture credentials and model observations do not qualify Root adoption.

use std::path::Path;
use std::sync::Arc;

use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::TaskFlowFence;
use codex_hepta_neuron::CellJournalPartitionV1;
use codex_hepta_neuron::CellOwnerJournalV1;
use codex_hepta_neuron::FileAnchorWitnessStore;

use super::CircuitTaskModeV1;
use super::CircuitTaskReceiptV1;
use super::CircuitTaskRequestV1;
use super::driver::CircuitTaskDriverV1;
use crate::AgentdCircuitCellOwnerV1;
use crate::AgentdIdentity;
use crate::CircuitCellRegistryV1;
use crate::CircuitTaskSourceInputV1;
use crate::DurableCircuitTaskSourceV1;
use crate::circuit_cell::tests::support as cell;

pub(crate) use super::source_test_support::fence;
pub(crate) use super::source_test_support::identity;
pub(crate) use super::source_test_support::opened;
pub(crate) use super::source_test_support::record;
pub(crate) use super::source_test_support::source;
pub(crate) use super::source_test_support::witness;
use super::source_test_support::time;

type Source = DurableCircuitTaskSourceV1<FileAnchorWitnessStore>;

pub(crate) fn cell_owner(
    root: &Path,
    inputs: &[CircuitTaskSourceInputV1],
) -> anyhow::Result<CellOwnerJournalV1<FileAnchorWitnessStore>> {
    Ok(CellOwnerJournalV1::open(
        opened(root, "cell-journal")?,
        witness(root, "cell-witness")?,
        inputs
            .iter()
            .map(|input| CellJournalPartitionV1 {
                scope: input.scope.clone(),
                definition: cell::definition(),
                source_frontier: input.source_frontier,
                writer_epoch: 1,
            })
            .collect(),
        /*max_records*/ 64,
    )?)
}

/// Drive the same retained source through the original private Circuit driver.
/// The concrete source, state owner, model, clock and budgets are unchanged.
pub(crate) async fn drive_dataset_fixture(
    identity: &AgentdIdentity,
    source: Source,
    request: &CircuitTaskRequestV1,
    fence: TaskFlowFence,
    registry: CircuitCellRegistryV1,
    cells: CellOwnerJournalV1<FileAnchorWitnessStore>,
) -> anyhow::Result<(CircuitTaskReceiptV1, Arc<std::sync::atomic::AtomicUsize>)> {
    let model = cell::Model::new(/*latency*/ 20, /*lose_response*/ false);
    let calls = Arc::clone(&model.calls);
    let store = AutomationStore::open(&identity.layout).await?;
    let mut driver = CircuitTaskDriverV1 {
        store: store.clone(),
        fence,
        inputs: source,
        cells: AgentdCircuitCellOwnerV1::new(registry, cells, model, cell::Encoder),
    };
    let receipt = driver
        .execute(request, CircuitTaskModeV1::Drive, || Ok(time()))
        .await?;
    drop(driver);
    store.close().await;
    Ok((receipt, calls))
}
