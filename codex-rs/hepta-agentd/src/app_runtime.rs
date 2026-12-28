use std::collections::BTreeMap;
use std::num::NonZeroUsize;
use std::sync::Arc;

use codex_app_server::AppServerRuntimeOptions;
use codex_app_server::AppServerTransport;
use codex_app_server::AppServerWebsocketAuthSettings;
use codex_app_server::RemoteControlStartupMode;
use codex_app_server::ThreadStoreConfig;
use codex_arg0::Arg0DispatchPaths;
use codex_config::LoaderOverrides;
use codex_features::Feature;
use codex_hepta_memory::CognitiveRuntime;
use codex_protocol::protocol::SessionSource;
use codex_utils_absolute_path::AbsolutePathBuf;
use codex_utils_cli::CliConfigOverrides;

use crate::AgentdIdentity;
use crate::AgentdState;
use crate::error::contextual_io_error;
use crate::qualification_writer::qualification_turn_writer_host;

#[cfg(feature = "production-cognitive-write")]
const COGNITIVE_WRITE_ENABLED: bool = true;
#[cfg(not(feature = "production-cognitive-write"))]
const COGNITIVE_WRITE_ENABLED: bool = false;

#[cfg(feature = "qualification-cognitive-write")]
const QUALIFICATION_TURN_WRITER_ENABLED: bool = true;
#[cfg(not(feature = "qualification-cognitive-write"))]
const QUALIFICATION_TURN_WRITER_ENABLED: bool = false;

pub(crate) enum AppServerSocket {
    Bind,
    #[cfg(target_os = "linux")]
    RootBound(std::os::fd::OwnedFd),
}

/// Host-selected restrictions retain the original store and effect owner.
#[derive(Clone, Copy)]
pub(crate) enum AppServerModelToolProfile {
    Standard,
    ExplicitContextOnly,
    NotesSeedOnly,
    #[cfg(target_os = "linux")]
    OriginalNotes,
    #[cfg(target_os = "linux")]
    OriginalDesktop,
}

impl AppServerModelToolProfile {
    fn cognitive_tools_enabled(self) -> bool {
        match self {
            Self::Standard => true,
            Self::ExplicitContextOnly | Self::NotesSeedOnly => false,
            #[cfg(target_os = "linux")]
            Self::OriginalNotes | Self::OriginalDesktop => false,
        }
    }
}

/// Keep provider custody independent of the selected cognitive/tool profile.
pub(crate) struct AppServerStartupProfile {
    pub(crate) model_tools: AppServerModelToolProfile,
    pub(crate) borrowed_provider_auth_store: Option<codex_app_server::BorrowedProviderAuthStore>,
}

pub(crate) async fn run_app_server(
    identity: AgentdIdentity,
    arg0_paths: Arg0DispatchPaths,
    cognitive_runtime: CognitiveRuntime,
    state: Arc<AgentdState>,
    production_writer_host: Option<Arc<crate::AgentdProductionWriterHost>>,
    socket: AppServerSocket,
    model_tools: AppServerModelToolProfile,
) -> std::io::Result<()> {
    run_app_server_with_provider(
        identity,
        arg0_paths,
        cognitive_runtime,
        state,
        production_writer_host,
        socket,
        AppServerStartupProfile {
            model_tools,
            borrowed_provider_auth_store: None,
        },
    )
    .await
}

pub(crate) async fn run_app_server_with_provider(
    identity: AgentdIdentity,
    arg0_paths: Arg0DispatchPaths,
    cognitive_runtime: CognitiveRuntime,
    state: Arc<AgentdState>,
    production_writer_host: Option<Arc<crate::AgentdProductionWriterHost>>,
    socket: AppServerSocket,
    profile: AppServerStartupProfile,
) -> std::io::Result<()> {
    let AppServerStartupProfile {
        model_tools,
        borrowed_provider_auth_store,
    } = profile;
    let socket_path = AbsolutePathBuf::from_absolute_path(&identity.app_server_socket)?;
    let production_mutation: Option<Arc<dyn codex_hepta_memory::ProductionCognitiveMutation>> =
        production_writer_host.and_then(|host| host.production_mutation());
    let cognitive_write_enabled = model_tools.cognitive_tools_enabled()
        && (COGNITIVE_WRITE_ENABLED || production_mutation.is_some());
    let config_overrides =
        app_server_config_overrides_for_profile(cognitive_write_enabled, model_tools);
    // Retain the real prompt owner until the transport finishes draining.
    // Detached extension handles must not extend this lifetime themselves.
    let prompt_pipeline = state.prompt_pipeline_owner();
    let mut runtime_options = match model_tools {
        AppServerModelToolProfile::Standard => app_server_runtime_options_for_agent(
            &identity,
            state,
            cognitive_runtime,
            production_mutation,
        ),
        AppServerModelToolProfile::ExplicitContextOnly
        | AppServerModelToolProfile::NotesSeedOnly => {
            app_server_runtime_options_for_agent_with_profile(
                &identity,
                state,
                cognitive_runtime,
                production_mutation,
                model_tools,
            )
        }
        #[cfg(target_os = "linux")]
        AppServerModelToolProfile::OriginalNotes | AppServerModelToolProfile::OriginalDesktop => {
            app_server_runtime_options_for_agent_with_profile(
                &identity,
                state,
                cognitive_runtime,
                production_mutation,
                model_tools,
            )
        }
    }?;
    runtime_options.borrowed_provider_auth_store = borrowed_provider_auth_store;
    let result = match socket {
        AppServerSocket::Bind => {
            codex_app_server::run_main_with_transport_options(
                arg0_paths,
                config_overrides,
                LoaderOverrides::default(),
                /*strict_config*/ true,
                /*default_analytics_enabled*/ false,
                AppServerTransport::UnixSocket { socket_path },
                SessionSource::Custom("hepta-agentd".to_string()),
                AppServerWebsocketAuthSettings::default(),
                runtime_options,
            )
            .await
        }
        #[cfg(target_os = "linux")]
        AppServerSocket::RootBound(socket) => {
            let socket = crate::listen_root_bound_socket(socket, socket_path.as_path())
                .map_err(std::io::Error::other)?;
            let listener =
                codex_app_server::InheritedControlSocket::from_inherited(socket, socket_path)?;
            codex_app_server::run_main_with_inherited_unix_listener(
                codex_app_server::AppServerLaunchOptions {
                    arg0_paths,
                    cli_config_overrides: config_overrides,
                    loader_overrides: LoaderOverrides::default(),
                    strict_config: true,
                    default_analytics_enabled: false,
                    session_source: SessionSource::Custom("hepta-agentd".to_string()),
                    auth: AppServerWebsocketAuthSettings::default(),
                    runtime_options,
                },
                listener,
            )
            .await
        }
    };
    drop(prompt_pipeline);
    result.map_err(|error| {
        contextual_io_error(
            /* operation */ "run Codex App Server unix socket transport",
            /* path */ &identity.app_server_socket,
            /* source */ error,
        )
    })
}

#[cfg(test)]
fn app_server_config_overrides(cognitive_write_enabled: bool) -> CliConfigOverrides {
    app_server_config_overrides_for_profile(
        cognitive_write_enabled,
        AppServerModelToolProfile::Standard,
    )
}

fn app_server_config_overrides_for_profile(
    cognitive_write_enabled: bool,
    model_tools: AppServerModelToolProfile,
) -> CliConfigOverrides {
    CliConfigOverrides {
        raw_overrides: vec![
            "features.hepta_governance=true".to_string(),
            "features.hepta_turn_recovery=true".to_string(),
            format!(
                "features.hepta_memory={}",
                model_tools.cognitive_tools_enabled()
            ),
            "features.hepta_memory_read_only=true".to_string(),
            // Agentd exposes the product cognitive feature, while actual mutation
            // tools still require the externally verified production capability
            // or the explicitly compiled qualification witness profile.
            format!("features.hepta_cognitive_write={cognitive_write_enabled}"),
        ],
    }
}

#[cfg(test)]
pub(crate) fn app_server_runtime_options(
    identity: &AgentdIdentity,
    cognitive_runtime: CognitiveRuntime,
) -> std::io::Result<AppServerRuntimeOptions> {
    app_server_runtime_options_with_writer(
        identity,
        cognitive_runtime,
        /*production_cognitive_mutation*/ None,
        /*qualification_turn_writer*/ None,
        /*prompt_runtime_host*/ None,
        /*graceful_drain*/ None,
        AppServerModelToolProfile::Standard,
    )
}

pub(crate) fn app_server_runtime_options_for_agent(
    identity: &AgentdIdentity,
    state: Arc<AgentdState>,
    cognitive_runtime: CognitiveRuntime,
    production_cognitive_mutation: Option<Arc<dyn codex_hepta_memory::ProductionCognitiveMutation>>,
) -> std::io::Result<AppServerRuntimeOptions> {
    app_server_runtime_options_for_agent_with_profile(
        identity,
        state,
        cognitive_runtime,
        production_cognitive_mutation,
        AppServerModelToolProfile::Standard,
    )
}

#[cfg(test)]
#[path = "app_runtime_test_support.rs"]
mod test_support;
#[cfg(test)]
pub(crate) use test_support::app_server_runtime_options_for_agent_test_profile;

fn app_server_runtime_options_for_agent_with_profile(
    identity: &AgentdIdentity,
    state: Arc<AgentdState>,
    cognitive_runtime: CognitiveRuntime,
    production_cognitive_mutation: Option<Arc<dyn codex_hepta_memory::ProductionCognitiveMutation>>,
    model_tools: AppServerModelToolProfile,
) -> std::io::Result<AppServerRuntimeOptions> {
    let prompt_runtime_host = state
        .prompt_pipeline_owner()
        .app_server_host()
        .map_err(std::io::Error::other)?;
    let graceful_drain = state.app_server_drain_handle();
    let writer = qualification_turn_writer_host(identity, Arc::clone(&state), &cognitive_runtime);
    let mut options = app_server_runtime_options_with_writer(
        identity,
        cognitive_runtime,
        production_cognitive_mutation,
        writer,
        Some(prompt_runtime_host),
        Some(graceful_drain),
        model_tools,
    )?;
    // Use only the capability retained by the current host-selected profile.
    // Restricted model profiles must not gain a separate observation writer.
    if let Some(capability) = options.hepta_cognitive_production_mutation.as_ref() {
        if capability.owner_agent_id() != &identity.agent_id {
            return Err(std::io::Error::other(
                "ordinary observation writer owner mismatch",
            ));
        }
        let host = Arc::new(codex_app_server::OrdinaryMemoryHostV1::new(Arc::clone(
            capability,
        )));
        // This is the same embedding-owned capability in both real runtimes.
        // It is inert until an authenticated local operator explicitly enables
        // an existing thread; ordinary startup never manufactures a writer.
        state
            .ordinary_memory
            .set(Arc::clone(&host))
            .map_err(|_| std::io::Error::other("ordinary observation owner already installed"))?;
        options.hepta_ordinary_memory_host = Some(host);
    }
    Ok(options)
}

fn app_server_runtime_options_with_writer(
    identity: &AgentdIdentity,
    cognitive_runtime: CognitiveRuntime,
    production_cognitive_mutation: Option<Arc<dyn codex_hepta_memory::ProductionCognitiveMutation>>,
    qualification_turn_writer: Option<codex_hepta_memory_extension::QualificationTurnWriterHost>,
    prompt_runtime_host: Option<codex_hepta_codex_adapter::PromptRuntimeHost>,
    graceful_drain: Option<codex_app_server::AppServerDrainHandle>,
    model_tools: AppServerModelToolProfile,
) -> std::io::Result<AppServerRuntimeOptions> {
    let cognitive_tools_enabled = model_tools.cognitive_tools_enabled();
    let cognitive_write_enabled = cognitive_tools_enabled
        && (COGNITIVE_WRITE_ENABLED || production_cognitive_mutation.is_some());
    let production_cognitive_mutation =
        production_cognitive_mutation.filter(|_| cognitive_tools_enabled);
    let mut required_feature_states =
        BTreeMap::from([(Feature::HeptaCognitiveWrite, cognitive_write_enabled)]);
    if !cognitive_tools_enabled {
        // Applied after managed config and per-request feature overrides.
        required_feature_states.insert(Feature::HeptaMemory, false);
        #[cfg(target_os = "linux")]
        if matches!(
            model_tools,
            AppServerModelToolProfile::OriginalNotes | AppServerModelToolProfile::OriginalDesktop
        ) {
            required_feature_states.insert(Feature::HeptaFiniteApplicationTools, true);
        }
    }
    let isolated_model_profile = matches!(
        model_tools,
        AppServerModelToolProfile::ExplicitContextOnly | AppServerModelToolProfile::NotesSeedOnly
    );
    if isolated_model_profile {
        required_feature_states
            .extend([(Feature::MemoryTool, false), (Feature::TokenBudget, false)]);
    }
    let qualification_turn_writer_enabled =
        QUALIFICATION_TURN_WRITER_ENABLED && !isolated_model_profile;
    let qualification_turn_writer = qualification_turn_writer.filter(|_| !isolated_model_profile);
    let turn_queue_capacity = usize::try_from(identity.resources.turn_queue_capacity)
        .map_err(|_| std::io::Error::other("turn queue capacity does not fit this platform"))?;
    let turn_queue_capacity = NonZeroUsize::new(turn_queue_capacity).ok_or_else(|| {
        std::io::Error::other("agent manifest contains a zero turn queue capacity")
    })?;
    Ok(AppServerRuntimeOptions {
        codex_home: Some(AbsolutePathBuf::from_absolute_path(&identity.home_root)?),
        remote_control_startup_mode: RemoteControlStartupMode::DisabledEphemeral,
        install_shutdown_signal_handler: false,
        graceful_drain,
        turn_queue_capacity: Some(turn_queue_capacity),
        required_sqlite_home: Some(AbsolutePathBuf::from_absolute_path(&identity.home_root)?),
        required_thread_store_mode: Some(ThreadStoreConfig::Local),
        hepta_cognitive_runtime: cognitive_runtime,
        hepta_cognitive_production_mutation: production_cognitive_mutation,
        // The owning agent supplies the qualification-only policy to the
        // explicit host owner.  The legacy turn callback remains disabled:
        // policy-gated local witness writes must be host-invoked and must not
        // create an unbound lease implicitly during turn startup.
        hepta_local_turn_lifecycle_enabled: false,
        hepta_local_development_policy: qualification_turn_writer_enabled
            .then_some(codex_hepta_memory::LocalDevelopmentLifecyclePolicy::qualification_only()),
        hepta_qualification_turn_writer_enabled: qualification_turn_writer_enabled,
        hepta_qualification_turn_writer: qualification_turn_writer,
        hepta_prompt_runtime_host: prompt_runtime_host,
        // This embedding-owned product capability is applied after managed
        // config and per-request overrides. Agentd therefore selects the
        // scoped cognitive mutation profile; ordinary Codex does not.
        required_feature_states,
        ..Default::default()
    })
}

#[cfg(test)]
mod tests {
    use codex_features::Feature;
    use codex_hepta_contracts::AgentId;
    use codex_hepta_fleet::ResourceBudget;
    use codex_hepta_paths::HeptaFleetRoot;

    use super::COGNITIVE_WRITE_ENABLED;
    use super::QUALIFICATION_TURN_WRITER_ENABLED;
    use super::app_server_config_overrides;
    use super::app_server_runtime_options;
    use crate::AgentdIdentity;

    const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";

    #[test]
    fn agentd_forces_hepta_turn_recovery_on() {
        let overrides = app_server_config_overrides(COGNITIVE_WRITE_ENABLED);
        assert!(
            overrides
                .raw_overrides
                .iter()
                .any(|value| value == "features.hepta_turn_recovery=true")
        );
    }

    #[test]
    fn agentd_forces_explicit_cognitive_write_profile_state() {
        let overrides = app_server_config_overrides(COGNITIVE_WRITE_ENABLED);
        assert!(overrides.raw_overrides.iter().any(|value| {
            value == &format!("features.hepta_cognitive_write={COGNITIVE_WRITE_ENABLED}")
        }));
    }

    #[test]
    fn manifest_queue_capacity_reaches_app_server_runtime_options_exactly() {
        let agent_id = AgentId::parse(AGENT_ID).expect("valid agent id");
        let fleet_root_path = std::env::temp_dir().join("hepta-agentd-capacity-test");
        let fleet_root = HeptaFleetRoot::parse(fleet_root_path).expect("valid fleet root");
        let layout = fleet_root.layout().agent(&agent_id);
        let mut resources = ResourceBudget::local_default();
        resources.turn_queue_capacity = 37;
        let identity = AgentdIdentity {
            agent_id,
            workspace: std::env::temp_dir().join("hepta-agentd-capacity-workspace"),
            home_root: layout.home_root().to_path_buf(),
            run_root: layout.run_root().to_path_buf(),
            control_socket: layout.agentd_control_socket().to_path_buf(),
            app_server_socket: layout.app_server_socket().to_path_buf(),
            layout,
            spawn_generation: 1,
            fleet_root: fleet_root.as_path().to_path_buf(),
            resources,
        };

        let options =
            app_server_runtime_options(&identity, codex_hepta_memory::CognitiveRuntime::Absent)
                .expect("valid runtime options");
        assert_eq!(
            Some(37),
            options.turn_queue_capacity.map(std::num::NonZeroUsize::get)
        );
        assert_eq!(
            Some(identity.home_root.as_path()),
            options
                .codex_home
                .as_ref()
                .map(codex_utils_absolute_path::AbsolutePathBuf::as_path)
        );
        assert_eq!(
            Some(identity.home_root.as_path()),
            options
                .required_sqlite_home
                .as_ref()
                .map(codex_utils_absolute_path::AbsolutePathBuf::as_path)
        );
        assert_eq!(
            Some(&codex_app_server::ThreadStoreConfig::Local),
            options.required_thread_store_mode.as_ref()
        );
        assert!(!options.hepta_local_turn_lifecycle_enabled);
        assert_eq!(
            QUALIFICATION_TURN_WRITER_ENABLED.then_some(
                codex_hepta_memory::LocalDevelopmentLifecyclePolicy::qualification_only()
            ),
            options.hepta_local_development_policy
        );
        assert_eq!(
            QUALIFICATION_TURN_WRITER_ENABLED,
            options.hepta_qualification_turn_writer_enabled
        );
        assert_eq!(
            Some(&COGNITIVE_WRITE_ENABLED),
            options
                .required_feature_states
                .get(&Feature::HeptaCognitiveWrite)
        );
    }
}

#[cfg(all(test, target_os = "linux"))]
#[path = "app_runtime_finite_tests.rs"]
mod finite_tests;

#[cfg(all(test, target_os = "linux"))]
#[path = "app_runtime_isolated_tests.rs"]
mod isolated_tests;
