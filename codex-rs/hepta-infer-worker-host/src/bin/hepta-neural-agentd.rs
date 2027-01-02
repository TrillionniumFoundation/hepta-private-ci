//! Linux receiver for the original selected neural read owner.
#[cfg(target_os = "linux")]
#[path = "../smollm_cognitive_daemon.rs"]
mod daemon;

fn main() -> anyhow::Result<()> {
    // Real helper re-execs must run before daemon flags, environment or owners.
    codex_arg0::dispatch_helper_mode();
    #[cfg(target_os = "linux")]
    {
        daemon::run(std::env::args_os().skip(1))
    }
    #[cfg(not(target_os = "linux"))]
    {
        anyhow::bail!("the selected neural Agentd receiver requires Linux")
    }
}
