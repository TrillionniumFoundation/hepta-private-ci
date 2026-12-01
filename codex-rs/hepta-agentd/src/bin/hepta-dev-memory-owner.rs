//! Explicit operator utility; ordinary Agentd never launches this process.

#[cfg(unix)]
fn main() -> anyhow::Result<()> {
    use codex_hepta_agentd::DevMemoryOwnerStartupV1;
    use codex_hepta_agentd::prepare_dev_memory_current_owner_v1;
    let arguments: Vec<_> = std::env::args_os().skip(1).collect();
    anyhow::ensure!(
        arguments.len() == 2,
        "use --initialize or --status with one absolute owner root"
    );
    let startup = if arguments[0] == "--initialize" {
        DevMemoryOwnerStartupV1::Initialize
    } else if arguments[0] == "--status" {
        DevMemoryOwnerStartupV1::Reopen
    } else {
        anyhow::bail!("expected --initialize or --status");
    };
    let status = prepare_dev_memory_current_owner_v1(std::path::Path::new(&arguments[1]), startup)?;
    println!("{}", serde_json::to_string(&status)?);
    Ok(())
}

#[cfg(not(unix))]
fn main() -> anyhow::Result<()> {
    anyhow::bail!("the development Memory owner requires Unix");
}
