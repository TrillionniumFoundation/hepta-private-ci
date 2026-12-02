use anyhow::Result;
use chrono::Utc;
use pretty_assertions::assert_eq;

use super::cached_remote_catalog_plugin_ids;
use super::rewrite_cached_remote_catalog_fetched_at;

#[test]
fn catalog_fixture_temp_not_published() -> Result<()> {
    let home = tempfile::tempdir()?;
    let dir = home.path().join("cache/remote_plugin_catalog");
    std::fs::create_dir_all(&dir)?;
    let committed = dir.join("0123456789abcdef.json");
    std::fs::write(&committed, r#"{"plugins":[{"id":"old"}]}"#)?;
    let temp = dir.join(".tmpUnpublished");
    let pending = r#"{"plugins":[{"id":"new"}],"fetched_at":"2026-12-02T00:00:00Z"}"#;
    std::fs::write(&temp, pending)?;
    assert_eq!(cached_remote_catalog_plugin_ids(home.path())?, vec!["old"]);
    let at = "2026-12-01T00:00:00Z".parse::<chrono::DateTime<Utc>>()?;
    rewrite_cached_remote_catalog_fetched_at(home.path(), at)?;
    assert_eq!(std::fs::read_to_string(&temp)?, pending);
    let committed: serde_json::Value = serde_json::from_slice(&std::fs::read(committed)?)?;
    assert_eq!(committed["fetched_at"], "2026-12-01T00:00:00Z");
    Ok(())
}
#[test]
fn catalog_fixture_partial_temp_not_parsed() -> Result<()> {
    let home = tempfile::tempdir()?;
    let dir = home.path().join("cache/remote_plugin_catalog");
    std::fs::create_dir_all(&dir)?;
    std::fs::write(
        dir.join("0123456789abcdef.json"),
        r#"{"plugins":[{"id":"old"}]}"#,
    )?;
    let temp = dir.join(".tmpPartial");
    std::fs::write(&temp, b"{")?;
    assert_eq!(cached_remote_catalog_plugin_ids(home.path())?, vec!["old"]);
    rewrite_cached_remote_catalog_fetched_at(home.path(), Utc::now())?;
    assert_eq!(std::fs::read(&temp)?, b"{");
    Ok(())
}
#[test]
fn catalog_fixture_committed_corrupt_still_rejected() -> Result<()> {
    let home = tempfile::tempdir()?;
    let dir = home.path().join("cache/remote_plugin_catalog");
    std::fs::create_dir_all(&dir)?;
    std::fs::write(dir.join("0123456789abcdef.json"), b"{")?;
    assert!(cached_remote_catalog_plugin_ids(home.path()).is_err());
    assert!(rewrite_cached_remote_catalog_fetched_at(home.path(), Utc::now()).is_err());
    Ok(())
}
