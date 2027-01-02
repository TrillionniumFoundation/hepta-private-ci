use codex_config::McpServerTransportConfig;
use codex_core::config::Config;
use codex_core::config::ConfigBuilder;
use codex_exec_server::EnvironmentManager;
use codex_exec_server::LOCAL_ENVIRONMENT_ID;
use codex_extension_api::ExtensionData;
use codex_extension_api::ExtensionDataInit;
use codex_extension_api::ExtensionRegistry;
use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::McpServerContribution;
use codex_extension_api::McpServerContributionContext;
use codex_protocol::capabilities::CapabilityRootLocation;
use codex_protocol::capabilities::SelectedCapabilityRoot;
use codex_utils_path_uri::PathUri;
use pretty_assertions::assert_eq;
use std::sync::Arc;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

const BOTH_COMPONENTS: &str =
    r#"{"name":"demo","mcpServers":"./servers.json","apps":"./apps.json"}"#;
const SERVERS: &str = r#"{"mcpServers":{"demo":{"command":"original-command"}}}"#;
const APPS: &str = r#"{"apps":{"calendar":{"id":"calendar-id"}}}"#;

#[derive(Debug, PartialEq, Eq)]
struct Snapshot {
    servers: Vec<(String, String)>,
    packages: Vec<(String, Vec<String>)>,
}

struct Fixture {
    _codex_home: tempfile::TempDir,
    plugin_root: tempfile::TempDir,
    config: Config,
    registry: ExtensionRegistry<Config>,
    thread_init: ExtensionDataInit,
    thread_store: ExtensionData,
    roots: Vec<SelectedCapabilityRoot>,
}

impl Fixture {
    async fn new(manifest: &str) -> TestResult<Self> {
        let codex_home = tempfile::tempdir()?;
        let plugin_root = tempfile::tempdir()?;
        std::fs::create_dir_all(plugin_root.path().join(".codex-plugin"))?;
        std::fs::write(
            plugin_root.path().join(".codex-plugin/plugin.json"),
            manifest,
        )?;
        let config = ConfigBuilder::default()
            .codex_home(codex_home.path().to_path_buf())
            .fallback_cwd(Some(codex_home.path().to_path_buf()))
            .build()
            .await?;
        let mut builder = ExtensionRegistryBuilder::new();
        codex_mcp_extension::install_executor_plugins(
            &mut builder,
            Arc::new(EnvironmentManager::default_for_tests()),
        );
        let roots = vec![SelectedCapabilityRoot {
            id: "selected-root".to_string(),
            location: CapabilityRootLocation::Environment {
                environment_id: LOCAL_ENVIRONMENT_ID.to_string(),
                path: PathUri::from_host_native_path(plugin_root.path())?,
            },
        }];
        let thread_init = ExtensionDataInit::new();
        let thread_store = ExtensionData::new_with_init("retry-test", thread_init.clone());
        Ok(Self {
            _codex_home: codex_home,
            plugin_root,
            config,
            registry: builder.build(),
            thread_init,
            thread_store,
            roots,
        })
    }

    fn write(&self, path: &str, contents: &str) -> std::io::Result<()> {
        std::fs::write(self.plugin_root.path().join(path), contents)
    }

    async fn snapshot(&self) -> Snapshot {
        let contributions = self.registry.mcp_server_contributors()[0]
            .contribute(McpServerContributionContext::for_step(
                &self.config,
                &self.thread_init,
                &self.thread_store,
                "retry-test",
                &self.roots,
                /*executor_capability_discovery*/ None,
            ))
            .await;
        let mut snapshot = Snapshot {
            servers: Vec::new(),
            packages: Vec::new(),
        };
        for contribution in contributions {
            match contribution {
                McpServerContribution::SelectedPlugin { name, config, .. } => {
                    let McpServerTransportConfig::Stdio { command, .. } = config.transport else {
                        panic!("fixture declares only stdio servers");
                    };
                    snapshot.servers.push((name, command));
                }
                McpServerContribution::SelectedPluginPackage {
                    plugin_id,
                    connector_ids,
                    ..
                } => snapshot.packages.push((plugin_id, connector_ids)),
                McpServerContribution::Set { .. }
                | McpServerContribution::HostedApps { .. }
                | McpServerContribution::Remove { .. } => {
                    panic!("expected selected plugin contributions");
                }
            }
        }
        snapshot
    }
}

#[tokio::test]
async fn missing_declared_mcp_file_is_retried_without_losing_apps() -> TestResult {
    let fixture = Fixture::new(BOTH_COMPONENTS).await?;
    fixture.write("apps.json", APPS)?;
    assert_eq!(
        fixture.snapshot().await,
        Snapshot {
            servers: Vec::new(),
            packages: vec![("selected-root".to_string(), vec!["calendar-id".to_string()])],
        }
    );

    fixture.write("servers.json", SERVERS)?;
    assert_eq!(
        fixture.snapshot().await,
        Snapshot {
            servers: vec![("demo".to_string(), "original-command".to_string())],
            packages: vec![("selected-root".to_string(), vec!["calendar-id".to_string()])],
        }
    );
    Ok(())
}

#[tokio::test]
async fn malformed_apps_file_is_retried_without_losing_mcp_servers() -> TestResult {
    let fixture = Fixture::new(BOTH_COMPONENTS).await?;
    fixture.write("servers.json", SERVERS)?;
    fixture.write("apps.json", "{not-json")?;
    assert_eq!(
        fixture.snapshot().await,
        Snapshot {
            servers: vec![("demo".to_string(), "original-command".to_string())],
            packages: vec![("selected-root".to_string(), Vec::new())],
        }
    );

    fixture.write("apps.json", APPS)?;
    assert_eq!(
        fixture.snapshot().await,
        Snapshot {
            servers: vec![("demo".to_string(), "original-command".to_string())],
            packages: vec![("selected-root".to_string(), vec!["calendar-id".to_string()])],
        }
    );
    Ok(())
}

#[tokio::test]
async fn successful_missing_default_mcp_file_remains_frozen() -> TestResult {
    let fixture = Fixture::new(r#"{"name":"empty"}"#).await?;
    let expected = Snapshot {
        servers: Vec::new(),
        packages: vec![("selected-root".to_string(), Vec::new())],
    };
    assert_eq!(fixture.snapshot().await, expected);

    fixture.write(".mcp.json", SERVERS)?;
    assert_eq!(fixture.snapshot().await, expected);
    Ok(())
}

#[tokio::test]
async fn successful_component_metadata_remains_frozen() -> TestResult {
    let fixture = Fixture::new(BOTH_COMPONENTS).await?;
    fixture.write("servers.json", SERVERS)?;
    fixture.write("apps.json", APPS)?;
    let expected = Snapshot {
        servers: vec![("demo".to_string(), "original-command".to_string())],
        packages: vec![("selected-root".to_string(), vec!["calendar-id".to_string()])],
    };
    assert_eq!(fixture.snapshot().await, expected);

    fixture.write(
        "servers.json",
        r#"{"mcpServers":{"replacement":{"command":"replacement-command"}}}"#,
    )?;
    fixture.write("apps.json", r#"{"apps":{"other":{"id":"other-id"}}}"#)?;
    assert_eq!(fixture.snapshot().await, expected);
    Ok(())
}
