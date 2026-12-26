//! One-shot access to the existing authenticated Objective publication/read route.
//! Submission keeps the RunStart journal and its ordinary restart semantics.
//! Returned candidates are observations, not Context, FinalUse or task utility.

use std::fs::File;
use std::io::Read;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use serde::Deserialize;

use crate::AgentdClient;
use crate::AgentdConfig;
use crate::AgentdError;
use crate::AgentdObjectiveInputOwnerV1;
use crate::AuthBusObjectiveIngress;
use crate::MAX_COGNITIVE_CONTEXT_BYTES;
use crate::MAX_CONTROL_FRAME_BYTES;
use crate::ObjectiveInputCapacityV1;
use crate::ObjectiveMemoryQueryV1;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Command {
    schema_version: u16,
    control_socket: PathBuf,
    expected_agent_id: String,
    spawn_generation: u64,
    operation: Operation,
}

#[derive(Deserialize)]
#[serde(tag = "method", rename_all = "snake_case", deny_unknown_fields)]
enum Operation {
    Read {
        objective_id: String,
        objective_revision: u64,
        publication_digest: Option<String>,
        query: String,
        limit: u16,
    },
    Submit {
        request: AuthBusObjectiveIngress,
        memory: ObjectiveMemoryQueryV1,
    },
}

impl AgentdConfig {
    /// Enable a bounded observation cache for this already locked Fleet owner.
    /// These paths are configuration, not authentication; the existing runtime
    /// still opens and verifies AuthBus, its external checkpoint and the profile.
    /// Production builds also require the separately attached, identity-bound
    /// writer host. This does not manufacture an invocation provider or CURRENT.
    pub fn with_bounded_objective_input_owner(
        self,
        capacity: ObjectiveInputCapacityV1,
    ) -> Result<Self, AgentdError> {
        if self.authbus_trust_file().is_none()
            || self.authbus_checkpoint_file().is_none()
            || self.objective_profile_file().is_none()
        {
            return Err(AgentdError::Invalid(
                "Objective input observation requires explicit AuthBus trust, checkpoint and Objective profile"
                    .to_string(),
            ));
        }
        if cfg!(feature = "production-cognitive-write") && self.production_writer_host().is_none() {
            return Err(AgentdError::Invalid(
                "Objective input observation requires the attached production writer host"
                    .to_string(),
            ));
        }
        let owner = AgentdObjectiveInputOwnerV1::new(
            self.identity().agent_id.clone(),
            self.identity().spawn_generation,
            capacity,
        )?;
        self.with_objective_input_owner(Arc::new(owner))
    }
}

/// Execute the Agentd binary's `objective-memory REQUEST.json` command once.
/// Uses the original client's two-second request bound and response validation.
/// A successful publication with a refused candidate read remains that original
/// typed outcome; no retry, run start or fallback provider is introduced here.
pub async fn run_objective_memory_command_v1(path: &Path) -> Result<Vec<u8>, AgentdError> {
    let metadata = std::fs::metadata(path)?;
    if !metadata.is_file() || metadata.len() > MAX_CONTROL_FRAME_BYTES {
        return Err(AgentdError::Invalid(
            "objective-memory requires a bounded regular request file".to_string(),
        ));
    }
    let file = File::open(path)?;
    if !file.metadata()?.is_file() {
        return Err(AgentdError::Invalid(
            "objective-memory request is not a regular file".to_string(),
        ));
    }
    let mut bytes = Vec::new();
    file.take(MAX_CONTROL_FRAME_BYTES + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX_CONTROL_FRAME_BYTES {
        return Err(AgentdError::Invalid(
            "objective-memory request exceeds the control frame bound".to_string(),
        ));
    }
    let command: Command = serde_json::from_slice(&bytes)?;
    if command.schema_version != 1 {
        return Err(AgentdError::Invalid(
            "unsupported objective-memory command schema".to_string(),
        ));
    }
    let agent_id = AgentId::parse(command.expected_agent_id)
        .map_err(|error| AgentdError::Invalid(error.to_string()))?;
    let client = AgentdClient::new(command.control_socket, agent_id, command.spawn_generation)?;
    // Do not pre-validate signed bodies or query semantics ahead of the server:
    // its existing authentication, publication and refusal order is authoritative.
    let mut output = match command.operation {
        Operation::Read {
            objective_id,
            objective_revision,
            publication_digest,
            query,
            limit,
        } => serde_json::to_vec(
            &client
                .cognitive_candidates_for_objective_v1(
                    objective_id,
                    objective_revision,
                    publication_digest,
                    query,
                    limit,
                )
                .await?,
        )?,
        Operation::Submit { request, memory } => serde_json::to_vec(
            &client
                .submit_objective_with_candidates_v1(request, memory)
                .await?,
        )?,
    };
    output.push(b'\n');
    if output.len() > MAX_COGNITIVE_CONTEXT_BYTES {
        return Err(AgentdError::Protocol(
            "objective-memory response exceeds the original 8192-byte bound".to_string(),
        ));
    }
    Ok(output)
}
