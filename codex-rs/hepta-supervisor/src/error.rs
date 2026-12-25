use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::FleetRegistryError;
use thiserror::Error;

#[derive(Clone, Debug, Eq, Error, PartialEq)]
#[error("{message}")]
pub struct ProcessDriverError {
    message: String,
    no_child_created: bool,
    before_process_creation: bool,
}

impl ProcessDriverError {
    pub fn new(message: impl Into<String>) -> Self {
        Self {
            message: message.into(),
            no_child_created: false,
            before_process_creation: false,
        }
    }

    /// The failing spawn call is proven to have created no child.
    ///
    /// Use this only before a process is acquired. A failed signal or an
    /// initialization error after creation cannot establish this guarantee.
    pub fn before_spawn(message: impl Into<String>) -> Self {
        Self {
            message: message.into(),
            no_child_created: true,
            before_process_creation: false,
        }
    }

    /// Report a refusal before invoking any process-creation operation.
    ///
    /// A generic OS spawn error, a kill request, or a missing health response
    /// is not this proof. Drivers are trusted to uphold this explicit contract.
    pub fn before_process_creation(message: impl Into<String>) -> Self {
        Self {
            message: message.into(),
            no_child_created: true,
            before_process_creation: true,
        }
    }

    pub fn process_creation_was_not_attempted(&self) -> bool {
        self.before_process_creation
    }

    pub(crate) fn proves_no_spawn(&self) -> bool {
        self.no_child_created
    }
}

impl From<std::io::Error> for ProcessDriverError {
    fn from(error: std::io::Error) -> Self {
        Self::new(error.to_string())
    }
}

impl From<serde_json::Error> for ProcessDriverError {
    fn from(error: serde_json::Error) -> Self {
        Self::new(error.to_string())
    }
}

#[derive(Debug, Error)]
pub enum SupervisorError {
    #[error("invalid supervisor value: {0}")]
    Invalid(String),
    #[error("unknown fleet agent {0}")]
    UnknownAgent(AgentId),
    #[error("agent {0} already has an active child")]
    AlreadyActive(AgentId),
    #[error("agent {0} has no previous child command")]
    NoPreviousCommand(AgentId),
    #[error("agent {0} has no previous healthy release to roll back")]
    NoPreviousRelease(AgentId),
    #[error("agent {0} already has a release change in progress")]
    ReleaseChangePending(AgentId),
    #[error("agent {0} exhausted its restart budget")]
    RestartBudgetExhausted(AgentId),
    #[error("agent {0} already runs the selected release")]
    TargetReleaseUnchanged(AgentId),
    #[error("agent {0} has an unresolved process lease")]
    UnresolvedLease(AgentId),
    #[error("agent {0} has an unresolved main-child launch")]
    UnresolvedLaunch(AgentId),
    #[error("corrupt supervisor process lease: {0}")]
    CorruptLease(String),
    #[error("process driver failed for agent {agent_id}: {message}")]
    Driver { agent_id: AgentId, message: String },
    #[error("generation fence rejected agent {agent_id}: runtime {runtime}, registry {registry}")]
    GenerationFence {
        agent_id: AgentId,
        runtime: u64,
        registry: u64,
    },
    #[error(transparent)]
    Registry(#[from] FleetRegistryError),
    #[error("signed production authority rejected: {0}")]
    ProductionAuthority(String),
    #[error("signed production authority feature is disabled in this build")]
    ProductionAuthorityFeatureDisabled,
    #[error("agent {0} has an unresolved signed supervisor intent after recovery")]
    SignedIntentRecoveryRequired(AgentId),
    #[error(
        "signed mutation for agent {0} may have crossed its durable effect boundary and is indeterminate"
    )]
    SignedMutationIndeterminate(AgentId),
    #[error(transparent)]
    Io(#[from] std::io::Error),
}
