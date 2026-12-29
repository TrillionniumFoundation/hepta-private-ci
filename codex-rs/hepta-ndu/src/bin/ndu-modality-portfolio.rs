//! Separately versioned MP1 research executable; never a production dispatcher.

#[path = "../decoder_completion_join_v1.rs"]
mod decoder_completion_join_v1;
#[path = "../modality_portfolio.rs"]
mod modality_portfolio;
#[path = "../modality_portfolio_protocol.rs"]
mod modality_portfolio_protocol;

fn main() -> std::io::Result<()> {
    if std::env::args_os().nth(1).as_deref()
        == Some(std::ffi::OsStr::new("--captured-task-loss-v1"))
    {
        return codex_hepta_ndu::run_task_loss_capture_cli_v1(
            std::env::args_os().skip(2),
            std::io::stdout().lock(),
        );
    }
    modality_portfolio_protocol::run(std::io::stdin().lock(), std::io::stdout().lock())
}
