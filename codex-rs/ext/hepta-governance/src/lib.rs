#![forbid(unsafe_code)]

mod admission;
mod authorization;
mod binding;
mod install;
mod provider_binding;
mod provider_error;
mod provider_lease;
mod provider_policy;
mod state;
mod terminal;
mod terminal_observation;

pub use codex_hepta_contracts::GovernanceMode;
pub use install::install;
pub use install::install_with_mode;
pub use install::install_with_terminal_observations_v1;
pub use state::GovernanceState;
pub use terminal_observation::TOOL_TERMINAL_OBSERVATION_PROFILE_V1;
pub use terminal_observation::ToolTerminalObservationAuthorityV1;
pub use terminal_observation::ToolTerminalObservationHandleV1;
pub use terminal_observation::ToolTerminalObservationV1;
pub use terminal_observation::ToolTerminalProjectionV1;

#[cfg(test)]
use binding::handler_outcome;
#[cfg(test)]
use install::HeptaGovernanceExtension;
#[cfg(test)]
use install::governance_state;

#[cfg(test)]
#[path = "tests.rs"]
mod tests;

#[cfg(test)]
#[path = "provider_policy_tests.rs"]
mod provider_policy_tests;

#[cfg(test)]
#[path = "terminal_observation_tests.rs"]
mod terminal_observation_tests;
