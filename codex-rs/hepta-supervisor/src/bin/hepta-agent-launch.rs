#[cfg(unix)]
#[tokio::main]
async fn main() -> anyhow::Result<()> {
    codex_hepta_supervisor::run_isolated_agent_launcher(std::env::args_os().skip(/*n*/ 1)).await
}

#[cfg(not(unix))]
fn main() -> anyhow::Result<()> {
    anyhow::bail!("isolated agent launch requires Unix process ownership")
}
