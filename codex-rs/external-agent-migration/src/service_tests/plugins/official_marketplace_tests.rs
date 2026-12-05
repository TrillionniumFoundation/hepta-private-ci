//! Run the real inferred Git import against a deterministic local repository.
//!
//! Only the child test receives the URL rewrite. Git still clones and validates
//! the marketplace, while every network transport is explicitly unavailable.

use super::EXTERNAL_AGENT_DIR;
use super::EXTERNAL_OFFICIAL_MARKETPLACE_NAME;
use pretty_assertions::assert_eq;
use std::fs;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use tempfile::TempDir;

const FIXTURE_ROOT: &str = "CODEX_MIGRATION_OFFICIAL_MARKETPLACE_FIXTURE_ROOT";
const OFFICIAL_URL: &str = "https://github.com/anthropics/claude-plugins-official.git";
const TEST_NAME: &str = "service::tests::plugins::marketplaces::import_plugins_infers_external_official_marketplace_when_missing_from_settings";

pub(super) fn local_remote_fixture() -> Option<(PathBuf, PathBuf)> {
    if let Some(root) = std::env::var_os(FIXTURE_ROOT) {
        let root = PathBuf::from(root);
        assert!(root.join("git.conf").is_file());
        return Some((root.join(EXTERNAL_AGENT_DIR), root.join(".codex")));
    }

    let root = TempDir::new().expect("create isolated official marketplace fixture");
    let remote = root.path().join("remote");
    let empty_config = root.path().join("empty.conf");
    let git_config = root.path().join("git.conf");
    let template = root.path().join("empty-template");
    fs::write(&empty_config, "").expect("write isolated Git defaults");
    fs::create_dir(&template).expect("create empty Git template");
    fs::create_dir_all(remote.join(".claude-plugin")).expect("create marketplace source");
    fs::write(
        remote.join(".claude-plugin/marketplace.json"),
        serde_json::to_vec(&serde_json::json!({
            "name": EXTERNAL_OFFICIAL_MARKETPLACE_NAME,
            "plugins": [],
        }))
        .expect("encode marketplace manifest"),
    )
    .expect("write marketplace manifest");
    fixture_git(
        &remote,
        &empty_config,
        &[
            "init",
            "--quiet",
            "--template",
            template.to_str().expect("template path"),
        ],
    );
    fixture_git(&remote, &empty_config, &["add", "."]);
    fixture_git(
        &remote,
        &empty_config,
        &[
            "-c",
            "user.name=Codex Test",
            "-c",
            "user.email=codex-test@example.com",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "--quiet",
            "-m",
            "local marketplace",
        ],
    );
    let expected_commit = fixture_git(&remote, &empty_config, &["rev-parse", "HEAD"]);
    let rewrite = format!("url.{}.insteadOf", remote.display());
    fixture_git(
        root.path(),
        &empty_config,
        &[
            "config",
            "--file",
            git_config.to_str().expect("Git config path"),
            &rewrite,
            OFFICIAL_URL,
        ],
    );
    let mut child = Command::new(std::env::current_exe().expect("locate migration test binary"));
    isolate_git(&mut child, &git_config);
    let output = child
        .args(["--exact", TEST_NAME, "--nocapture"])
        .current_dir(root.path())
        .env(FIXTURE_ROOT, root.path())
        .output()
        .expect("run official marketplace import with isolated Git transport");
    assert!(
        output.status.success(),
        "inferred marketplace import failed: {}{}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr),
    );
    assert!(String::from_utf8_lossy(&output.stdout).contains("1 passed; 0 failed"));

    let codex_home = root.path().join(".codex");
    let installed =
        codex_core_plugins::installed_marketplaces::marketplace_install_root(&codex_home)
            .join(EXTERNAL_OFFICIAL_MARKETPLACE_NAME);
    assert!(
        installed.join(".git").is_dir(),
        "the real clone must have run"
    );
    assert_eq!(
        fixture_git(&installed, &empty_config, &["rev-parse", "HEAD"]),
        expected_commit
    );
    let config: toml::Value = toml::from_str(
        &fs::read_to_string(codex_home.join("config.toml")).expect("read imported marketplace"),
    )
    .expect("decode imported configuration");
    assert_eq!(
        config["marketplaces"][EXTERNAL_OFFICIAL_MARKETPLACE_NAME]["source_type"].as_str(),
        Some("git")
    );
    assert_eq!(
        config["marketplaces"][EXTERNAL_OFFICIAL_MARKETPLACE_NAME]["source"].as_str(),
        Some(OFFICIAL_URL)
    );
    None
}

fn fixture_git(directory: &Path, config: &Path, arguments: &[&str]) -> String {
    let mut command = Command::new("git");
    isolate_git(&mut command, config);
    let output = command
        .current_dir(directory)
        .args(arguments)
        .output()
        .expect("run fixture Git");
    assert!(
        output.status.success(),
        "fixture Git {arguments:?}: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    String::from_utf8(output.stdout)
        .expect("Git output is UTF-8")
        .trim()
        .to_string()
}

fn isolate_git(command: &mut Command, config: &Path) {
    for name in [
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_COMMON_DIR",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_NAMESPACE",
        "GIT_SHALLOW_FILE",
        "GIT_CONFIG",
        "GIT_CONFIG_COUNT",
        "GIT_CONFIG_PARAMETERS",
    ] {
        command.env_remove(name);
    }
    command
        .env("GIT_CONFIG_NOSYSTEM", "1")
        .env("GIT_CONFIG_GLOBAL", config)
        .env("GIT_ALLOW_PROTOCOL", "file")
        .env("GIT_TERMINAL_PROMPT", "0");
}
