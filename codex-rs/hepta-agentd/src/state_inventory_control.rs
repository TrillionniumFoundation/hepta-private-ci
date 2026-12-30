//! Inventory transport retains the actual writer and current Agentd readiness.

use std::sync::Arc;

use codex_hepta_cognitive_types::InventoryCellRequestV1;
use codex_hepta_cognitive_types::hnmf::ContractDigestV1;
use codex_hepta_memory::ProductionDurableWriter;

use crate::AgentdError;
use crate::AgentdInventoryCellRuntimeV1;
use crate::AgentdPayload;

use super::AgentdState;
use super::control::require_cognitive_control_ready;
use super::poisoned_state;

impl AgentdState {
    pub(crate) fn attach_inventory_cells(
        &self,
        cells: Arc<AgentdInventoryCellRuntimeV1>,
        writer: &Arc<ProductionDurableWriter>,
    ) -> Result<(), AgentdError> {
        cells.require_identity(
            &self.identity.agent_id,
            self.identity.spawn_generation,
            &self.identity.workspace,
        )?;
        if !cells.is_bound_to_writer(writer) {
            return Err(AgentdError::GenerationFenced(
                "inventory owner differs from the recovered writer".to_string(),
            ));
        }
        self.inventory_cells
            .set(cells)
            .map_err(|_| AgentdError::Invalid("inventory cells already attached".to_string()))
    }

    async fn require_inventory_control_ready(&self) -> Result<(), AgentdError> {
        self.refresh_generation_async().await?;
        let runtime = self.runtime.lock().map_err(poisoned_state)?;
        require_cognitive_control_ready(
            runtime.lifecycle,
            runtime.app_server_ready,
            runtime.critical_stores_ready,
            runtime.revocation_ready,
            runtime.required_ports_ready,
            runtime.admission_open,
            runtime.fenced,
        )
    }

    pub(super) async fn inventory_snapshot_response(
        &self,
        after: Option<ContractDigestV1>,
        expected_owner_cut: Option<ContractDigestV1>,
        limit: u16,
    ) -> Result<AgentdPayload, AgentdError> {
        self.require_inventory_control_ready().await?;
        let Some(host) = self.inventory_cells.get() else {
            return Ok(unavailable(AgentdError::Protocol(
                "this Agent has no recovered inventory owner".to_string(),
            )));
        };
        let result = crate::inventory_cell_runtime::snapshot::export_page(
            host.owner(),
            host.access(),
            host.scope(),
            after,
            expected_owner_cut,
            limit,
        )
        .await;
        // As on the current CognitiveContext path, a post-I/O generation or
        // readiness failure discards the complete response, including rows.
        self.require_inventory_control_ready().await?;
        Ok(result.unwrap_or_else(unavailable))
    }

    pub(super) async fn inventory_read_response(
        &self,
        request: &InventoryCellRequestV1,
    ) -> Result<AgentdPayload, AgentdError> {
        self.require_inventory_control_ready().await?;
        let Some(host) = self.inventory_cells.get() else {
            return Ok(unavailable(AgentdError::Protocol(
                "this Agent has no selected inventory host".to_string(),
            )));
        };
        let result = host
            .read(request)
            .await
            .and_then(|readout| crate::inventory_cell_runtime::snapshot::readout_payload(&readout));
        self.require_inventory_control_ready().await?;
        Ok(result.unwrap_or_else(unavailable))
    }
}

fn unavailable(error: AgentdError) -> AgentdPayload {
    AgentdPayload::Error {
        code: "memory_cells_unavailable".to_string(),
        message: error.to_string(),
    }
}
