//! Explicit one-connection service for a host-selected local research plan.
#![forbid(unsafe_code)]

#[cfg(target_os = "linux")]
#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let [flag, path] = args.as_slice() else {
        return Err("usage: hepta-neuron-envelope-service --research-config ABSOLUTE_JSON".into());
    };
    if flag != "--research-config" {
        return Err("expected --research-config ABSOLUTE_JSON".into());
    }
    let report=codex_hepta_infer_worker_host::final_use_authorizer::neuron_envelope_delivery::local::serve_local_research_once(std::path::Path::new(path)).await?;
    println!("{}", serde_json::to_string(&report)?);
    if report.state != "response_flushed_peer_closed" {
        return Err("selected bytes were flushed; peer close could not be confirmed".into());
    }
    Ok(())
}

#[cfg(not(target_os = "linux"))]
fn main() -> std::process::ExitCode {
    eprintln!("local research envelope delivery requires Linux");
    std::process::ExitCode::FAILURE
}
