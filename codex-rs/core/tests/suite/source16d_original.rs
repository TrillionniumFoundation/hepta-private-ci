// Aggregates all former standalone integration tests as modules.
use codex_apply_patch::CODEX_CORE_APPLY_PATCH_ARG1;
#[cfg(unix)]
use codex_exec_server::CODEX_ARG0_EXEC_HELPER_ARG1;
use codex_exec_server::CODEX_FS_HELPER_ARG1;
use codex_sandboxing::landlock::CODEX_LINUX_SANDBOX_ARG0;
use codex_test_binary_support::TestBinaryDispatchGuard;
use codex_test_binary_support::TestBinaryDispatchMode;
use codex_test_binary_support::configure_test_binary_dispatch;
use ctor::ctor;

// This code runs before any other tests are run.
// It allows the test binary to behave like codex and dispatch to apply_patch and codex-linux-sandbox
// based on the arg0.
// NOTE: this doesn't work on ARM
#[ctor]
pub static CODEX_ALIASES_TEMP_DIR: Option<TestBinaryDispatchGuard> = {
    configure_test_binary_dispatch("codex-core-tests", |exe_name, argv1| {
        if argv1 == Some(CODEX_CORE_APPLY_PATCH_ARG1) {
            return TestBinaryDispatchMode::DispatchArg0Only;
        }
        #[cfg(unix)]
        if argv1 == Some(CODEX_ARG0_EXEC_HELPER_ARG1) {
            return TestBinaryDispatchMode::DispatchArg0Only;
        }
        if argv1 == Some(CODEX_FS_HELPER_ARG1) {
            return TestBinaryDispatchMode::DispatchArg0Only;
        }
        if exe_name == CODEX_LINUX_SANDBOX_ARG0 {
            return TestBinaryDispatchMode::DispatchArg0Only;
        }
        TestBinaryDispatchMode::InstallAliases
    })
};

#[path = "durable_history.rs"]
mod durable_history;
#[path = "source16d_rmcp_fixture.rs"]
mod rmcp_client;
#[path = "source16d_fixture.rs"]
mod source16d_fixture;

#[path = "agent_websocket_source16d_original.rs"]
mod agent_websocket;

#[cfg(not(target_os = "windows"))]
#[path = "approvals_source16d_original.rs"]
mod approvals;

#[path = "cli_stream_source16d_original.rs"]
mod cli_stream;

#[path = "client_source16d_original.rs"]
mod client;

#[path = "code_mode_source16d_original.rs"]
mod code_mode;

#[path = "compact_source16d_original.rs"]
mod compact;

#[path = "compact_remote_source16d_original.rs"]
mod compact_remote;

#[path = "git_enrichment_source16d_original.rs"]
mod git_enrichment;

#[cfg(not(target_os = "windows"))]
#[path = "hooks_source16d_original.rs"]
mod hooks;

#[path = "multi_agent_resume_source16d_original.rs"]
mod multi_agent_resume;

#[path = "network_approval_source16d_original.rs"]
mod network_approval;

#[path = "responses_lite_source16d_original.rs"]
mod responses_lite;

#[path = "rollout_budget_source16d_original.rs"]
mod rollout_budget;

#[path = "turn_input_submission_source16d_original.rs"]
mod turn_input_submission;

#[path = "turn_state_source16d_original.rs"]
mod turn_state;

#[cfg(unix)]
#[path = "unified_exec_zsh_fork_approvals_source16d_original.rs"]
mod unified_exec_zsh_fork_approvals;

#[path = "workspace_roots_source16d_original.rs"]
mod workspace_roots;
