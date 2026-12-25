use codex_hepta_matrixd::source16d_v1::MatrixdConfig;

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let config = MatrixdConfig::from_process_environment()?;
    codex_hepta_matrixd::source16d_v1::run(config).await?;
    Ok(())
}
