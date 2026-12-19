use super::*;
use pretty_assertions::assert_eq;

#[test]
fn signed_entry_rejects_withhold_before_authority_documents_or_stdin() -> Result<()> {
    let journal = if cfg!(windows) {
        r"C:\journal"
    } else {
        "/journal"
    };
    let base: Vec<String> = [
        "--profile",
        "native-app-server",
        "--agentd-socket",
        "/agent.sock",
        "--agent-id",
        "agent-1",
        "--generation",
        "7",
        "--model",
        "model-1",
        "--journal",
        journal,
        "--request-id",
        "request-1",
        "--maximum-in-flight",
        "2",
        "--final-use-authority-config",
        "/never-opened-authority.json",
    ]
    .into_iter()
    .map(str::to_string)
    .collect();
    assert!(matches!(
        parse_native_arguments(base.clone())?,
        native_cli::Invocation::Run(_)
    ));
    let mut attach = base.clone();
    attach.extend(
        [
            "--context-query",
            "fixture nonce",
            "--context-delivery",
            "attach",
        ]
        .map(str::to_string),
    );
    assert!(matches!(
        parse_native_arguments(attach)?,
        native_cli::Invocation::Run(_)
    ));
    let mut withhold = base;
    withhold.extend(
        [
            "--context-query",
            "fixture nonce",
            "--context-delivery",
            "withhold",
        ]
        .map(str::to_string),
    );
    assert_eq!(
        parse_native_arguments(withhold)
            .err()
            .ok_or("Withhold was not rejected")?
            .to_string(),
        "signed execution does not support explicit context withholding"
    );
    Ok(())
}
