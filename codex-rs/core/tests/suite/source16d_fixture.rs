use std::path::Path;

use anyhow::Result;
use codex_protocol::models::PermissionProfile;
use codex_protocol::protocol::AskForApproval;
use core_test_support::test_codex::TestCodex;
use core_test_support::zsh_fork::ZshForkRuntime;
use core_test_support::zsh_fork::zsh_fork_test_builder;

use core_test_support::test_codex::TestCodexBuilder;

/// Select the historical client before its real session is created.
pub(super) fn test_codex() -> TestCodexBuilder {
    core_test_support::test_codex::test_codex()
        .with_config(|config| config.source16d_client_v1 = true)
}

pub(super) async fn build_zsh_fork_test<F>(
    server: &wiremock::MockServer,
    runtime: ZshForkRuntime,
    approval_policy: AskForApproval,
    permission_profile: PermissionProfile,
    pre_build_hook: F,
) -> Result<TestCodex>
where
    F: FnOnce(&Path) + Send + 'static,
{
    let mut builder = zsh_fork_test_builder(runtime, approval_policy)
        .with_config(|config| config.source16d_client_v1 = true)
        .with_pre_build_hook(pre_build_hook)
        .with_config(move |config| {
            config
                .permissions
                .set_permission_profile(permission_profile)
                .expect("set permission profile");
        });
    builder.build(server).await
}
