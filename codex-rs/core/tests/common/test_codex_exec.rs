use codex_login::CODEX_API_KEY_ENV_VAR;
use std::path::Path;
use tempfile::TempDir;
use wiremock::MockServer;

pub struct TestCodexExecBuilder {
    home: TempDir,
    cwd: TempDir,
}

impl TestCodexExecBuilder {
    pub fn cmd(&self) -> assert_cmd::Command {
        let mut cmd = assert_cmd::Command::new(
            codex_utils_cargo_bin::cargo_bin("codex-exec")
                .expect("should find binary for codex-exec"),
        );
        cmd.current_dir(self.cwd.path())
            .env("CODEX_HOME", self.home.path())
            .env("CODEX_SQLITE_HOME", self.home.path())
            .env(CODEX_API_KEY_ENV_VAR, "dummy");
        cmd
    }
    pub fn cmd_with_server(&self, server: &MockServer) -> assert_cmd::Command {
        let mut cmd = self.cmd();
        let base = format!("{}/v1", server.uri());
        cmd.arg("-c")
            .arg(format!("openai_base_url={}", toml_string_literal(&base)));
        cmd
    }

    pub fn cwd_path(&self) -> &Path {
        self.cwd.path()
    }
    pub fn home_path(&self) -> &Path {
        self.home.path()
    }

    /// Exposes the actual fixture owners for explicit, checked cleanup in lifecycle tests.
    pub fn into_temp_dirs(self) -> (TempDir, TempDir) {
        (self.home, self.cwd)
    }
}

fn toml_string_literal(value: &str) -> String {
    serde_json::to_string(value).expect("serialize TOML string literal")
}

pub fn test_codex_exec() -> TestCodexExecBuilder {
    let mut home = tempfile::Builder::new();
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        // State storage rejects group-writable owners. Do not let the invoking
        // shell's umask turn a private test home into an invalid storage owner.
        home.permissions(std::fs::Permissions::from_mode(/*mode*/ 0o700));
    }
    home.prefix("codex-exec-home-");
    TestCodexExecBuilder {
        home: home.tempdir().expect("create private temp home"),
        cwd: TempDir::new().expect("create temp cwd"),
    }
}

#[cfg(all(test, unix))]
#[path = "test_codex_exec_tests.rs"]
mod tests;
