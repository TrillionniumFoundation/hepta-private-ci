//! Choose one original production entry before config access or FD adoption.
//! Each selected factory retains its own closed admission and capability checks.

use std::ffi::OsString;

use codex_arg0::Arg0DispatchPaths;
use codex_hepta_agentd::AgentdConfig;
use codex_hepta_agentd::AgentdError;
use codex_hepta_agentd::AgentdIdentity;
use codex_hepta_agentd::AgentdNotesProductionLaunch;
use codex_hepta_agentd::AgentdNotesProductionStartup;
use codex_hepta_agentd::AgentdProductionLaunch;
use codex_hepta_agentd::AgentdProductionStartup;

const PRODUCTION_FLAGS: [&str; 27] = [
    "--root-production-profile",
    "--q24-initial-deployment-fd",
    "--q24-post-a-deployment-fd",
    "--root-production-handoff-fd",
    "--root-learning-handoff-fd",
    "--root-q24-model-handoff-fd",
    "--root-independent-b-evaluation-handoff-fd",
    "--root-generation-publication-handoff-fd",
    "--root-generation-initial-handoff-fd",
    "--root-historical-task-read-handoff-fd",
    "--root-production-uid",
    "--root-production-gid",
    "--root-production-control-fd",
    "--root-production-app-server-fd",
    "--android-runtime-server",
    "--android-runtime-environment",
    "--android-original-payload-fd",
    "--android-original-deadline-ns",
    "--notes-production-handoff-fd",
    "--root-production-lifetime-ms",
    "--notes-literal-deployment-fd",
    "--notes-literal-ui-fd",
    "--notes-session-pidfd",
    "--desktop-production-handoff-fd",
    "--desktop-thread-deployment-fd",
    "--desktop-session-pidfd",
    "--notes-objective-profile-digest",
];

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum ProfileFamily {
    Ordinary,
    FiniteNotes,
    Original,
}

pub(super) enum ProductionStartup {
    Notes(AgentdNotesProductionStartup),
    Original(AgentdProductionStartup),
}

pub(super) enum ProductionLaunch {
    Notes(AgentdNotesProductionLaunch),
    Original(AgentdProductionLaunch),
}

impl ProductionStartup {
    pub(super) fn from_process_environment(
        arguments: Vec<OsString>,
    ) -> Result<(Self, Vec<OsString>), AgentdError> {
        match select_profile(&arguments)? {
            ProfileFamily::Ordinary | ProfileFamily::FiniteNotes => {
                let (startup, arguments) =
                    AgentdNotesProductionStartup::from_process_environment(arguments)?;
                Ok((Self::Notes(startup), arguments))
            }
            ProfileFamily::Original => {
                let (startup, arguments) =
                    AgentdProductionStartup::from_process_environment(arguments)?;
                Ok((Self::Original(startup), arguments))
            }
        }
    }

    pub(super) fn identity(&self) -> &AgentdIdentity {
        match self {
            Self::Notes(startup) => startup.identity(),
            Self::Original(startup) => startup.identity(),
        }
    }

    pub(super) async fn receive(
        self,
    ) -> Result<(AgentdConfig, Option<ProductionLaunch>), AgentdError> {
        match self {
            Self::Notes(startup) => {
                let (config, launch) = startup.receive().await?;
                Ok((config, launch.map(ProductionLaunch::Notes)))
            }
            Self::Original(startup) => {
                let (config, launch) = startup.receive().await?;
                Ok((config, launch.map(ProductionLaunch::Original)))
            }
        }
    }
}

impl ProductionLaunch {
    pub(super) async fn run(
        self,
        config: AgentdConfig,
        arg0_paths: Arg0DispatchPaths,
    ) -> Result<(), AgentdError> {
        match self {
            Self::Notes(launch) => launch.run(config).await,
            Self::Original(launch) => {
                let (launch, config) = launch.assemble_original_initial_q24(config).await?;
                let (launch, config) = launch.assemble_original_post_a_q24(config).await?;
                launch.run(config, arg0_paths).await
            }
        }
    }
}

fn select_profile(arguments: &[OsString]) -> Result<ProfileFamily, AgentdError> {
    let (pairs, remainder) = arguments.as_chunks::<2>();
    if !remainder.is_empty() {
        return Err(invalid("Agentd arguments require a value"));
    }
    let mut profile = None;
    let mut production_rights = false;
    let mut finite_notes_digest = false;
    for [flag, value] in pairs {
        if flag == "--root-production-profile" {
            if profile.replace(value).is_some() {
                return Err(invalid("duplicate explicit original production profile"));
            }
        } else if flag
            .to_str()
            .is_some_and(|flag| PRODUCTION_FLAGS.contains(&flag))
        {
            production_rights = true;
            finite_notes_digest |= flag == "--notes-objective-profile-digest";
        }
    }
    match profile {
        None if production_rights => Err(invalid(
            "original production capabilities require an explicit profile",
        )),
        None => Ok(ProfileFamily::Ordinary),
        Some(value) if value == "notes-organ-v1" => Ok(ProfileFamily::FiniteNotes),
        Some(value)
            if matches!(
                value.to_str(),
                Some("android" | "notes" | "desktop" | "q24-initial" | "q24-post-a")
            ) =>
        {
            if finite_notes_digest {
                return Err(invalid(
                    "finite Notes inputs cannot be combined with another original profile",
                ));
            }
            Ok(ProfileFamily::Original)
        }
        Some(_) => Err(invalid("unknown explicit original production profile")),
    }
}

fn invalid(message: &str) -> AgentdError {
    AgentdError::Invalid(message.to_owned())
}

#[cfg(test)]
#[path = "production_entry_tests.rs"]
mod tests;
