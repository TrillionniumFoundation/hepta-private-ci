//! Shared original registration values and canonical identity checks.
//! This module creates no service, issuer, lease or process authority.
use crate::AgentdIdentity;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_paths::HeptaFleetRoot;
use serde::Deserialize;
use serde::Serialize;
use std::io;
use std::path::PathBuf;

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct HostAuthorityRegistration {
    pub schema_version: u32,
    pub peer_pid: u32,
    pub boot_id: String,
    pub process_start_ticks: u64,
    pub registered_identity: HostAuthorityRegisteredIdentity,
    pub checkpoint_owner_agent_id: AgentId,
    pub publisher_epoch: u64,
}

/// Exact original identity fields attested by the root launcher. Derived layout
/// paths come from HeptaFleetRoot; opening AgentdConfig here would incorrectly
/// compete with the actual daemon's exclusive original writer lock.
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct HostAuthorityRegisteredIdentity {
    pub agent_id: AgentId,
    pub spawn_generation: u64,
    pub fleet_root: PathBuf,
    pub workspace: PathBuf,
    pub resources: ResourceBudget,
}

impl HostAuthorityRegisteredIdentity {
    pub(super) fn identity(&self) -> io::Result<AgentdIdentity> {
        if self.spawn_generation == 0
            || self.fleet_root.canonicalize()? != self.fleet_root
            || self.workspace.canonicalize()? != self.workspace
        {
            return Err(io::Error::other("invalid registered identity"));
        }
        let layout = HeptaFleetRoot::parse(self.fleet_root.clone())
            .map_err(io::Error::other)?
            .layout()
            .agent(&self.agent_id);
        Ok(AgentdIdentity {
            agent_id: self.agent_id.clone(),
            spawn_generation: self.spawn_generation,
            fleet_root: self.fleet_root.clone(),
            workspace: self.workspace.clone(),
            resources: self.resources.clone(),
            home_root: layout.home_root().to_path_buf(),
            run_root: layout.run_root().to_path_buf(),
            control_socket: layout.agentd_control_socket().to_path_buf(),
            app_server_socket: layout.app_server_socket().to_path_buf(),
            layout,
        })
    }
}

