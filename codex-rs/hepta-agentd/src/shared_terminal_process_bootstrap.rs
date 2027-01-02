//! Same-process composition using Agentd's already opened local Memory owner.
//! Activation delivers only the real runtime handle; it grants no readiness,
//! source permission, signature, model selection or effect authority.

use std::io::Read;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use tokio::sync::oneshot;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::AgentdSharedReplayHostV1;
use crate::IntuitionPolicyLearningSink;
use crate::SharedTerminalRuntimeBootstrapV1;
use crate::SharedTerminalRuntimeHandleV1;
use crate::shared_terminal_process_ledger::trust::parse;

#[path = "shared_terminal_process_pins.rs"]
mod pins;

#[path = "selected_startup.rs"]
mod selected;
pub use selected::load_selected_shared_terminal_process_v2;

/// Consumed once by AgentdConfig; Memory is attached by the existing runtime.
pub struct SharedTerminalProcessBootstrapV1 {
    identity: AgentdIdentity,
    pub(crate) host: Arc<AgentdIntuitionPolicyHostV1>,
    learning: Arc<IntuitionPolicyLearningSink>,
    artifacts: LearningArtifactOwnerService,
    parameter_scope: String,
    capacity: usize,
    activation: oneshot::Sender<SharedTerminalRuntimeHandleV1>,
}

/// One-shot handoff to a colocated worker. Dropping the receiver does not cancel
/// owner startup, admitted durable operations or the daemon's supervised lifetime.
pub struct SharedTerminalProcessActivationV1 {
    receiver: oneshot::Receiver<SharedTerminalRuntimeHandleV1>,
}

impl SharedTerminalProcessActivationV1 {
    pub async fn wait(self) -> Result<SharedTerminalRuntimeHandleV1, AgentdError> {
        self.receiver.await.map_err(|_| {
            AgentdError::Invalid("shared terminal process failed before owner activation".into())
        })
    }
}

impl SharedTerminalProcessBootstrapV1 {
    pub(crate) fn require_identity(&self, identity: &AgentdIdentity) -> Result<(), AgentdError> {
        if &self.identity != identity {
            return Err(AgentdError::Invalid(
                "shared process identity changed".into(),
            ));
        }
        Ok(())
    }

    /// Derive retrieval's adapter from this exact recovered writer. This does
    /// not open a file, create trust or provide a retrieval currentness source.
    pub(crate) fn retrieval_learning_for(
        &self,
        identity: &AgentdIdentity,
    ) -> Result<Arc<crate::CognitiveRetrievalLearningSink>, AgentdError> {
        self.require_identity(identity)?;
        self.host
            .require_learning_sink(&self.learning)
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        Ok(Arc::new(
            crate::CognitiveRetrievalLearningSink::from_shared(Arc::clone(&self.learning)),
        ))
    }

    pub(crate) fn compose(
        self,
        source: Arc<CognitiveStore>,
        identity: &AgentdIdentity,
    ) -> Result<crate::shared_terminal_runtime::SharedTerminalRuntimeOwnerV1, AgentdError> {
        self.require_identity(identity)?;
        if source.owner_agent_id() != &identity.agent_id {
            return Err(AgentdError::Invalid(
                "shared process requires its live local Memory".into(),
            ));
        }
        let replay = AgentdSharedReplayHostV1::new(
            source,
            FederationConsumerAccess::new(
                identity.agent_id.clone(),
                codex_hepta_memory::workspace_binding_digest(&identity.workspace),
            ),
            self.parameter_scope,
            identity.agent_id.clone(),
        )
        .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        let (bootstrap, handle) = SharedTerminalRuntimeBootstrapV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            replay,
            self.learning,
            self.artifacts,
            self.capacity,
        )
        .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        bootstrap.require_policy_host(&self.host)?;
        let _ = self.activation.send(handle);
        Ok(bootstrap.into_owner())
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Descriptor {
    schema: String,
    agent_id: String,
    spawn_generation: u64,
    workspace: PathBuf,
    queue_capacity: usize,
    parameter_scope: String,
    learning: OwnerFile,
    artifacts: OwnerFile,
    #[serde(with = "pins::Pins")]
    intuition: AgentdIntuitionPolicyPinsV2,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct OwnerFile {
    path: PathBuf,
    #[serde(deserialize_with = "parse")]
    digest: Digest32,
}

/// Restore explicit owner inputs. Runtime later supplies its exact live Memory
/// Arc; this function does not open another agent's source store or run a task.
pub fn load_shared_terminal_process_bootstrap_v1(
    path: &Path,
    expected_digest: Digest32,
    identity: &AgentdIdentity,
) -> Result<
    (
        SharedTerminalProcessBootstrapV1,
        SharedTerminalProcessActivationV1,
    ),
    AgentdError,
> {
    let mut bytes = Vec::new();
    crate::shared_terminal_process_ledger::open_existing(path, false)?
        .take(1_048_577)
        .read_to_end(&mut bytes)?;
    if bytes.len() > 1_048_576
        || expected_digest.is_zero()
        || Digest32::of_bytes(&bytes) != expected_digest
    {
        return Err(AgentdError::Invalid(
            "shared process descriptor bytes".into(),
        ));
    }
    let descriptor: Descriptor = serde_json::from_slice(&bytes)
        .map_err(|error| AgentdError::Invalid(format!("shared process descriptor: {error}")))?;
    if descriptor.schema != "hepta.agentd.shared-terminal-process.v1"
        || descriptor.agent_id != identity.agent_id.as_str()
        || descriptor.spawn_generation != identity.spawn_generation
        || descriptor.workspace != identity.workspace
        || !(1..=64).contains(&descriptor.queue_capacity)
        || descriptor.parameter_scope.trim().is_empty()
        || descriptor.parameter_scope.len() > 128
        || descriptor.parameter_scope.as_bytes().contains(&0)
    {
        return Err(AgentdError::Invalid(
            "shared process identity or bounds".into(),
        ));
    }
    let (learning, verifier) = crate::load_shared_terminal_learning_owner_v1(
        &descriptor.learning.path,
        descriptor.learning.digest,
        identity,
    )?;
    let host = Arc::new(
        AgentdIntuitionPolicyHostV1::new_product(
            identity.agent_id.clone(),
            identity.spawn_generation,
            verifier,
            descriptor.intuition,
            Arc::clone(&learning),
        )
        .map_err(|error| AgentdError::Invalid(error.to_string()))?,
    );
    let artifacts = crate::load_shared_terminal_artifact_owner_v1(
        &descriptor.artifacts.path,
        descriptor.artifacts.digest,
        identity,
    )?;
    let (activation, receiver) = oneshot::channel();
    Ok((
        SharedTerminalProcessBootstrapV1 {
            identity: identity.clone(),
            host,
            learning,
            artifacts,
            parameter_scope: descriptor.parameter_scope,
            capacity: descriptor.queue_capacity,
            activation,
        },
        SharedTerminalProcessActivationV1 { receiver },
    ))
}
