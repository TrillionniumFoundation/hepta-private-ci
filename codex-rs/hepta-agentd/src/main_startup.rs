//! Dispatch to one complete startup owner without retrying another profile.
use std::ffi::OsString;

use codex_arg0::Arg0DispatchPaths;
use codex_hepta_agentd::AgentdConfig;
use codex_hepta_agentd::AgentdError;
use codex_hepta_agentd::AgentdIdentity;
use codex_hepta_agentd::AgentdNotesProductionLaunch;
use codex_hepta_agentd::AgentdNotesProductionStartup;
use codex_hepta_agentd::AgentdProductionLaunch;
use codex_hepta_agentd::AgentdProductionStartup;

#[path = "main_startup_route.rs"]
mod route;

use route::StartupRoute;

pub(crate) enum AgentdStartup {
    Current(Box<AgentdNotesProductionStartup>),
    Original(Box<AgentdProductionStartup>),
}

pub(crate) enum AgentdLaunch {
    Current(Box<AgentdNotesProductionLaunch>),
    Original(Box<AgentdProductionLaunch>),
}

impl AgentdStartup {
    pub(crate) fn from_process_environment(
        arguments: Vec<OsString>,
    ) -> Result<(Self, Vec<OsString>), AgentdError> {
        match route::select_route(&arguments)
            .map_err(|error| AgentdError::Invalid(error.to_owned()))?
        {
            StartupRoute::Current => {
                let (startup, arguments) =
                    AgentdNotesProductionStartup::from_process_environment(arguments)?;
                Ok((Self::Current(Box::new(startup)), arguments))
            }
            StartupRoute::Original => {
                let (startup, arguments) =
                    AgentdProductionStartup::from_process_environment(arguments)?;
                Ok((Self::Original(Box::new(startup)), arguments))
            }
        }
    }

    pub(crate) fn identity(&self) -> &AgentdIdentity {
        match self {
            Self::Current(startup) => startup.identity(),
            Self::Original(startup) => startup.identity(),
        }
    }

    pub(crate) async fn receive(self) -> Result<(AgentdConfig, Option<AgentdLaunch>), AgentdError> {
        match self {
            Self::Current(startup) => {
                let (config, launch) = startup.receive().await?;
                Ok((
                    config,
                    launch.map(|launch| AgentdLaunch::Current(Box::new(launch))),
                ))
            }
            Self::Original(startup) => {
                let (config, launch) = startup.receive().await?;
                Ok((
                    config,
                    launch.map(|launch| AgentdLaunch::Original(Box::new(launch))),
                ))
            }
        }
    }
}

impl AgentdLaunch {
    pub(crate) async fn run(
        self,
        config: AgentdConfig,
        arg0_paths: Arg0DispatchPaths,
    ) -> Result<(), AgentdError> {
        match self {
            Self::Current(launch) => launch.run(config).await,
            Self::Original(launch) => {
                let (launch, config) = launch.assemble_original_initial_q24(config).await?;
                let (launch, config) =
                    AgentdProductionLaunch::assemble_original_post_a_q24(launch, config).await?;
                launch.run(config, arg0_paths).await
            }
        }
    }
}
