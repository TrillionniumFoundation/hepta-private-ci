use super::ConfigManager;
use codex_core::config::ConfigOverrides;

#[tokio::test]
async fn source16d_selection_survives_repeated_thread_config_loads() -> anyhow::Result<()> {
    let home = tempfile::tempdir()?;
    let manager = ConfigManager::without_managed_config_for_tests(home.path().to_path_buf())
        .with_source16d_client_v1(true);
    for _ in 0..2 {
        let config = manager
            .load_with_overrides(None, ConfigOverrides::default())
            .await?;
        assert!(config.source16d_client_v1);
        let refreshed = manager.load_latest_config_for_thread(&config).await?;
        assert!(refreshed.source16d_client_v1);
        let defaults = manager.load_default_config().await?;
        assert!(defaults.source16d_client_v1);
    }
    Ok(())
}

#[tokio::test]
async fn current_constructor_does_not_accept_source16d_from_request_configuration()
-> anyhow::Result<()> {
    let home = tempfile::tempdir()?;
    let manager = ConfigManager::without_managed_config_for_tests(home.path().to_path_buf());
    let overrides = std::collections::HashMap::from([(
        "source16d_client_v1".to_owned(),
        serde_json::json!(true),
    )]);
    let config = manager
        .load_with_overrides(Some(overrides), ConfigOverrides::default())
        .await?;
    assert!(!config.source16d_client_v1);
    assert!(
        !manager
            .load_latest_config_for_thread(&config)
            .await?
            .source16d_client_v1
    );
    assert!(!manager.load_default_config().await?.source16d_client_v1);
    Ok(())
}
