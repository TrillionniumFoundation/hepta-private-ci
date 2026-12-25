//! Explicit Source16d qualification entry for the original exec CLI cases.
//! This binary is not built by default and does not select the ordinary CLI profile.
use clap::Parser;
use codex_arg0::Arg0DispatchPaths;
use codex_arg0::arg0_dispatch_or_else;
use codex_exec::Cli;
use codex_utils_cli::CliConfigOverrides;

#[derive(Parser, Debug)]
struct QualificationCli {
    #[command(subcommand)]
    command: QualificationCommand,
}

#[derive(clap::Subcommand, Debug)]
enum QualificationCommand {
    Exec(ExecArguments),
}

#[derive(clap::Args, Debug)]
struct ExecArguments {
    #[clap(flatten)]
    config_overrides: CliConfigOverrides,
    #[clap(flatten)]
    inner: Cli,
}

fn main() -> anyhow::Result<()> {
    arg0_dispatch_or_else(|arg0_paths: Arg0DispatchPaths| async move {
        let QualificationCommand::Exec(top_cli) = QualificationCli::parse().command;
        let mut inner = top_cli.inner;
        inner
            .config_overrides
            .prepend_root_overrides(top_cli.config_overrides);
        codex_exec::run_main_source16d_v1(inner, arg0_paths).await?;
        Ok(())
    })
}
