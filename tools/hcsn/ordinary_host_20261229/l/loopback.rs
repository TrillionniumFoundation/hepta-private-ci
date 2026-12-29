async fn local_server() -> TestResult<wiremock::MockServer> {
    use std::net::{Ipv4Addr, TcpListener};
    use codex_protocol::openai_models::ModelsResponse;
    let selected: u16 = std::env::var("INT02_LOOPBACK_PORT")?.parse()?;
    if selected < 1024 { return Err("expected unprivileged test port".into()); }
    let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, selected))?;
    let expected = format!("http://127.0.0.1:{selected}");
    let server = wiremock::MockServer::builder().listener(listener).start().await;
    if server.uri() != expected { return Err("loopback binding mismatch".into()); }
    let _ = responses::mount_models_once(&server, ModelsResponse { models: Vec::new() }).await;
    Ok(server)
}
