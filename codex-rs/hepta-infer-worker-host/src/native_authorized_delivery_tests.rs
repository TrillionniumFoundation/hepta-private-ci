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

#[test]
fn signed_entry_rejects_observed_turn_export_before_authority_documents_or_stdin() -> Result<()> {
    let (journal, output) = if cfg!(windows) {
        (r"C:\journal", r"C:\observed-turn.json")
    } else {
        ("/journal", "/observed-turn.json")
    };
    let arguments: Vec<String> = [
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
        "--observed-turn-output",
        output,
    ]
    .into_iter()
    .map(str::to_string)
    .collect();
    let native_cli::Invocation::Run(options) = native_cli::parse(arguments.clone())? else {
        return Err("native parser did not accept the explicit export option".into());
    };
    assert_eq!(options.observed_turn_output, Some(PathBuf::from(output)));
    assert_eq!(
        parse_native_arguments(arguments.clone())
            .err()
            .ok_or("Observed turn export was not rejected")?
            .to_string(),
        "signed execution does not support observed turn export"
    );
    for (flag, value) in [
        ("--capture-native-turn-record", Some(output)),
        ("--remember-native-turn-with-dev-owner", None),
    ] {
        let mut record = arguments[..arguments.len() - 2].to_vec();
        record.push(flag.to_string());
        record.extend(value.map(str::to_string));
        assert!(matches!(
            native_cli::parse(record.clone())?,
            native_cli::Invocation::Run(_)
        ));
        assert_eq!(
            parse_native_arguments(record)
                .err()
                .ok_or("Native record persistence was not rejected")?
                .to_string(),
            "signed execution does not support native record persistence"
        );
    }
    Ok(())
}

#[test]
fn signed_entry_rejects_generation_before_authority_documents_or_stdin() -> Result<()> {
    let (journal, profile) = if cfg!(windows) {
        (r"C:\journal", r"C:\generation-profile.json")
    } else {
        ("/journal", "/generation-profile.json")
    };
    let arguments: Vec<String> = [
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
        "--output-generation-profile",
        profile,
        "--output-generation-session-id",
        "9",
    ]
    .into_iter()
    .map(str::to_string)
    .collect();
    let native_cli::Invocation::Run(options) = native_cli::parse(arguments.clone())? else {
        return Err("native parser did not accept the generation group".into());
    };
    assert_eq!(
        options
            .output_generation
            .as_ref()
            .map(|generation| generation.session_id),
        Some(9)
    );
    assert_eq!(
        parse_native_arguments(arguments).unwrap_err().to_string(),
        "signed execution does not support output generation"
    );
    Ok(())
}

#[test]
fn signed_entry_rejects_native_capture_before_authority_documents_or_stdin() -> Result<()> {
    let (journal, capture) = if cfg!(windows) {
        (r"C:\journal", r"C:\never-opened-capture.json")
    } else {
        ("/journal", "/never-opened-capture.json")
    };
    let arguments: Vec<String> = [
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
        "--intelligence-run-id",
        "run-1",
        "--intelligence-revision",
        "1",
        "--intelligence-context-digest",
        "context-digest",
        "--intelligence-envelope-digest",
        "envelope-digest",
        "--native-capture-config",
        capture,
        "--native-capture-config-digest",
        "capture-digest",
    ]
    .into_iter()
    .map(str::to_string)
    .collect();
    let native_cli::Invocation::Run(options) = native_cli::parse(arguments.clone())? else {
        return Err("native parser did not accept the capture owner".into());
    };
    assert_eq!(
        options.native_capture_config,
        Some((PathBuf::from(capture), "capture-digest".to_string()))
    );
    assert_eq!(
        parse_native_arguments(arguments).unwrap_err().to_string(),
        "signed execution does not support native capture"
    );
    Ok(())
}

#[test]
fn signed_entry_rejects_capture_decisions_before_authority_documents_or_stdin() -> Result<()> {
    let config = if cfg!(windows) {
        r"C:\never-opened-capture.json"
    } else {
        "/never-opened-capture.json"
    };
    for operation in ["admit", "history"] {
        let arguments: Vec<String> = [
            "capture-decision",
            "--operation",
            operation,
            "--config",
            config,
            "--config-digest",
            "capture-digest",
        ]
        .into_iter()
        .map(str::to_string)
        .collect();
        assert!(matches!(
            native_cli::parse(arguments.clone())?,
            native_cli::Invocation::Decision(_)
        ));
        assert_eq!(
            parse_native_arguments(arguments).unwrap_err().to_string(),
            "signed execution does not support native capture decisions"
        );
    }
    Ok(())
}
