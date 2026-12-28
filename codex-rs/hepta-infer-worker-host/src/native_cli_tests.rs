use super::IntelligenceCliOptions;
use super::Invocation;
use super::NativeCliOptions;
use super::OutputGenerationCliOptions;
use super::parse;
use pretty_assertions::assert_eq;
use std::path::PathBuf;

// A rooted drive-less path is not absolute on Windows.
const ABSOLUTE_JOURNAL_PATH: &str = if cfg!(windows) {
    r"C:\journal"
} else {
    "/journal"
};

fn required_arguments() -> Vec<String> {
    [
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
        ABSOLUTE_JOURNAL_PATH,
        "--request-id",
        "request-1",
        "--maximum-in-flight",
        "2",
        "--final-use-authority-config",
        "/authority.json",
    ]
    .into_iter()
    .map(str::to_string)
    .collect()
}

#[test]
fn complete_invocation_is_parsed_before_external_io() {
    let mut arguments = required_arguments();
    arguments.extend(
        [
            "--intelligence-run-id",
            "run-1",
            "--intelligence-revision",
            "3",
            "--intelligence-context-digest",
            "context-digest",
            "--intelligence-envelope-digest",
            "envelope-digest",
            "--timeout-ms",
            "5000",
        ]
        .into_iter()
        .map(str::to_string),
    );
    assert_eq!(
        parse(arguments).unwrap(),
        Invocation::Run(Box::new(NativeCliOptions {
            agentd_socket: PathBuf::from("/agent.sock"),
            agent_id: "agent-1".into(),
            generation: 7,
            model: "model-1".into(),
            journal: PathBuf::from(ABSOLUTE_JOURNAL_PATH),
            request_id: "request-1".into(),
            maximum_in_flight: 2,
            context_query: None,
            context_delivery: super::NativeContextDelivery::Attach,
            final_use_authority_config: PathBuf::from("/authority.json"),
            native_capture_config: None,
            observed_turn_output: None,
            capture_record_path: None,
            remember_dev_owner: false,
            intelligence: Some(IntelligenceCliOptions {
                run_id: "run-1".into(),
                expected_revision: 3,
                context_digest: "context-digest".into(),
                envelope_digest: "envelope-digest".into(),
            }),
            output_generation: None,
            timeout_ms: 5000,
        }))
    );
}

#[test]
fn independent_context_and_intelligence_cannot_be_combined() {
    let mut arguments = required_arguments();
    arguments.extend(
        ["--context-query", "question"]
            .into_iter()
            .map(str::to_string),
    );
    let Invocation::Run(options) = parse(arguments.clone()).unwrap() else {
        panic!("memory-only invocation should run");
    };
    assert_eq!(options.context_query, Some("question".into()));
    assert_eq!(options.intelligence, None);
    arguments.extend(
        [
            "--intelligence-run-id",
            "run-1",
            "--intelligence-revision",
            "3",
            "--intelligence-context-digest",
            "context-digest",
            "--intelligence-envelope-digest",
            "envelope-digest",
        ]
        .into_iter()
        .map(str::to_string),
    );
    assert_eq!(
        parse(arguments).unwrap_err().to_string(),
        "optional context query with intelligence requires a combined owner final-use port"
    );
}

#[test]
fn every_partial_intelligence_group_is_rejected_before_external_io() {
    let fields = [
        ["--intelligence-run-id", "run-1"],
        ["--intelligence-revision", "3"],
        ["--intelligence-context-digest", "context-digest"],
        ["--intelligence-envelope-digest", "envelope-digest"],
    ];
    for mask in 1..15 {
        let mut arguments = required_arguments();
        for (index, field) in fields.iter().enumerate() {
            if mask & (1 << index) != 0 {
                arguments.extend(field.iter().map(|value| (*value).to_string()));
            }
        }
        assert_eq!(
            parse(arguments).unwrap_err().to_string(),
            "all four --intelligence-* arguments must be supplied together"
        );
    }
}

#[test]
fn missing_required_arguments_and_invalid_flags_fail_during_parsing() {
    for flag in [
        "--request-id",
        "--maximum-in-flight",
        "--final-use-authority-config",
    ] {
        let mut arguments = required_arguments();
        let position = arguments.iter().position(|value| value == flag).unwrap();
        arguments.drain(position..position + 2);
        assert_eq!(
            parse(arguments).unwrap_err().to_string(),
            format!("{flag} is required")
        );
    }
    let mut arguments = required_arguments();
    let journal_index = arguments
        .iter()
        .position(|value| value == "--journal")
        .unwrap()
        + 1;
    arguments[journal_index] = "relative-journal".to_string();
    assert_eq!(
        parse(arguments).unwrap_err().to_string(),
        "--journal must be absolute"
    );

    let mut arguments = required_arguments();
    arguments.extend(["--timeout-ms".to_string(), "invalid".to_string()]);
    assert!(parse(arguments).is_err());
    assert!(parse(["--unknown".to_string(), "value".to_string()]).is_err());
    assert_eq!(parse(["--help".to_string()]).unwrap(), Invocation::Help);
}

#[test]
fn signed_execution_and_writer_flags_are_rejected_before_external_io() {
    assert!(matches!(
        parse(required_arguments()).unwrap(),
        Invocation::Run(_)
    ));
    for (flag, value) in [
        ("--execution-trust-store", "/execution-trust.json"),
        ("--execution-authority-bundle", "/execution-bundle.json"),
        ("--output-protector-config", "/output-protector.json"),
        ("--writer-ordinary-capacity", "256"),
        ("--writer-terminal-capacity", "64"),
        ("--writer-record-observation-capacity", "1024"),
        ("--writer-reply-timeout-ms", "30000"),
        ("--writer-shutdown-timeout-ms", "30000"),
    ] {
        let mut arguments = required_arguments();
        arguments.extend([flag.to_string(), value.to_string()]);
        assert_eq!(
            parse(arguments).unwrap_err().to_string(),
            format!("unknown argument: {flag}")
        );
    }
}

#[test]
fn delivery_mode_is_checked_by_the_complete_parser_before_external_io() {
    let Invocation::Run(default) = parse(required_arguments()).unwrap() else {
        panic!("default invocation should run");
    };
    assert_eq!(
        default.context_delivery,
        super::NativeContextDelivery::Attach
    );
    let mut arguments = required_arguments();
    arguments.extend(["--context-delivery", "withhold"].map(str::to_string));
    assert_eq!(
        parse(arguments.clone()).unwrap_err().to_string(),
        "withhold requires a nonempty --context-query"
    );
    arguments.extend(["--context-query", "fixture nonce"].map(str::to_string));
    let Invocation::Run(withheld) = parse(arguments).unwrap() else {
        panic!("validated context intervention should run");
    };
    assert_eq!(withheld.context_query.as_deref(), Some("fixture nonce"));
    assert_eq!(
        withheld.context_delivery,
        super::NativeContextDelivery::Withhold
    );
    for (mode, query) in [("reader-off", "fixture nonce"), ("withhold", "")] {
        let mut arguments = required_arguments();
        arguments
            .extend(["--context-delivery", mode, "--context-query", query].map(str::to_string));
        assert!(parse(arguments).is_err());
    }
}

#[test]
fn observed_turn_export_requires_one_explicit_absolute_path() {
    let mut arguments = required_arguments();
    arguments.extend([
        "--observed-turn-output".to_string(),
        ABSOLUTE_JOURNAL_PATH.to_string(),
    ]);
    let Invocation::Run(options) = parse(arguments.clone()).unwrap() else {
        panic!("explicit observation export should run");
    };
    assert_eq!(
        options.observed_turn_output,
        Some(PathBuf::from(ABSOLUTE_JOURNAL_PATH))
    );
    arguments.extend([
        "--observed-turn-output".to_string(),
        ABSOLUTE_JOURNAL_PATH.to_string(),
    ]);
    assert_eq!(
        parse(arguments).unwrap_err().to_string(),
        "--observed-turn-output must be supplied at most once"
    );
    let mut relative = required_arguments();
    relative.extend([
        "--observed-turn-output".to_string(),
        "relative.json".to_string(),
    ]);
    assert_eq!(
        parse(relative).unwrap_err().to_string(),
        "--observed-turn-output must be absolute"
    );
}

#[test]
fn record_capture_and_dev_owner_flags_preserve_the_existing_export_option() {
    let record_path = PathBuf::from(ABSOLUTE_JOURNAL_PATH).with_file_name("record.json");
    let mut arguments = required_arguments();
    arguments.extend([
        "--capture-native-turn-record".to_string(),
        record_path.to_string_lossy().into_owned(),
        "--remember-native-turn-with-dev-owner".to_string(),
        "--observed-turn-output".to_string(),
        ABSOLUTE_JOURNAL_PATH.to_string(),
    ]);
    let Invocation::Run(options) = parse(arguments.clone()).unwrap() else {
        panic!("explicit record persistence should run");
    };
    assert_eq!(options.capture_record_path, Some(record_path));
    assert_eq!(
        options.observed_turn_output,
        Some(PathBuf::from(ABSOLUTE_JOURNAL_PATH))
    );
    assert!(options.remember_dev_owner);
    arguments.push("--remember-native-turn-with-dev-owner".to_string());
    assert_eq!(
        parse(arguments).unwrap_err().to_string(),
        "dev-owner persistence must be selected only once"
    );
}

#[test]
fn distinct_record_formats_cannot_reserve_the_same_destination() {
    let mut arguments = required_arguments();
    arguments.extend([
        "--capture-native-turn-record".to_string(),
        ABSOLUTE_JOURNAL_PATH.to_string(),
        "--observed-turn-output".to_string(),
        ABSOLUTE_JOURNAL_PATH.to_string(),
    ]);
    assert_eq!(
        parse(arguments).unwrap_err().to_string(),
        "native record and observed-turn output require distinct destinations"
    );
}

#[test]
fn output_generation_requires_a_complete_local_profile_group()
-> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let mut arguments = required_arguments();
    arguments.extend(
        [
            "--output-generation-profile",
            ABSOLUTE_JOURNAL_PATH,
            "--output-generation-session-id",
            "9",
        ]
        .into_iter()
        .map(str::to_string),
    );
    let Invocation::Run(options) = parse(arguments.clone())? else {
        return Err("expected run invocation".into());
    };
    assert_eq!(
        options.output_generation,
        Some(OutputGenerationCliOptions {
            profile: PathBuf::from(ABSOLUTE_JOURNAL_PATH),
            session_id: 9
        })
    );
    for additional in [
        vec!["--context-query", "query"],
        vec!["--output-generation-session-id", "10"],
        vec!["--output-generation-profile", ABSOLUTE_JOURNAL_PATH],
        vec![
            "--intelligence-run-id",
            "run",
            "--intelligence-revision",
            "1",
            "--intelligence-context-digest",
            "context",
            "--intelligence-envelope-digest",
            "envelope",
        ],
    ] {
        let mut incompatible = arguments.clone();
        incompatible.extend(additional.into_iter().map(str::to_string));
        assert!(parse(incompatible).is_err());
    }
    for additional in [
        vec!["--output-generation-profile", ABSOLUTE_JOURNAL_PATH],
        vec!["--output-generation-session-id", "9"],
        vec![
            "--output-generation-profile",
            "relative.json",
            "--output-generation-session-id",
            "9",
        ],
        vec![
            "--output-generation-profile",
            ABSOLUTE_JOURNAL_PATH,
            "--output-generation-session-id",
            "0",
        ],
    ] {
        let mut invalid = required_arguments();
        invalid.extend(additional.into_iter().map(str::to_string));
        assert!(parse(invalid).is_err());
    }
    Ok(())
}

#[test]
fn output_generation_does_not_consume_single_turn_capture_or_export_options() {
    let mut generation = required_arguments();
    generation.extend(
        [
            "--output-generation-profile",
            ABSOLUTE_JOURNAL_PATH,
            "--output-generation-session-id",
            "9",
        ]
        .map(str::to_string),
    );
    for additional in [
        vec!["--observed-turn-output", ABSOLUTE_JOURNAL_PATH],
        vec!["--capture-native-turn-record", ABSOLUTE_JOURNAL_PATH],
        vec!["--remember-native-turn-with-dev-owner"],
    ] {
        let mut arguments = generation.clone();
        arguments.extend(additional.into_iter().map(str::to_string));
        assert_eq!(
            parse(arguments).unwrap_err().to_string(),
            "output generation requires separate per-step observation/capture ownership"
        );
    }
}

#[test]
fn native_record_options_are_explicit_and_parsed_before_external_io() {
    for (capture, remember) in [(false, false), (true, false), (false, true), (true, true)] {
        let mut arguments = required_arguments();
        if capture {
            arguments.extend([
                "--capture-native-turn-record".to_string(),
                ABSOLUTE_JOURNAL_PATH.to_string(),
            ]);
        }
        if remember {
            arguments.push("--remember-native-turn-with-dev-owner".to_string());
        }
        let Invocation::Run(options) = parse(arguments).unwrap() else {
            panic!("complete native record options should parse");
        };
        assert_eq!(
            options.capture_record_path,
            capture.then(|| PathBuf::from(ABSOLUTE_JOURNAL_PATH))
        );
        assert_eq!(options.remember_dev_owner, remember);
    }
}

#[test]
fn duplicate_native_record_options_are_rejected_before_external_io() {
    for (extra, message) in [
        (
            vec![
                "--capture-native-turn-record",
                ABSOLUTE_JOURNAL_PATH,
                "--capture-native-turn-record",
                ABSOLUTE_JOURNAL_PATH,
            ],
            "capture record destination must be supplied only once",
        ),
        (
            vec![
                "--remember-native-turn-with-dev-owner",
                "--remember-native-turn-with-dev-owner",
            ],
            "dev-owner persistence must be selected only once",
        ),
    ] {
        let mut arguments = required_arguments();
        arguments.extend(extra.into_iter().map(str::to_string));
        assert_eq!(parse(arguments).unwrap_err().to_string(), message);
    }
}

#[test]
fn native_record_options_cannot_inherit_context_or_partial_intelligence() {
    for capture in [false, true] {
        for (flag, value) in [
            ("--context-query", "context"),
            ("--intelligence-run-id", "run"),
            ("--intelligence-revision", "1"),
            ("--intelligence-context-digest", "context"),
            ("--intelligence-envelope-digest", "envelope"),
        ] {
            let mut arguments = required_arguments();
            if capture {
                arguments.extend([
                    "--capture-native-turn-record".to_string(),
                    ABSOLUTE_JOURNAL_PATH.to_string(),
                ]);
            } else {
                arguments.push("--remember-native-turn-with-dev-owner".to_string());
            }
            arguments.extend([flag.to_string(), value.to_string()]);
            assert_eq!(
                parse(arguments).unwrap_err().to_string(),
                "native record export or persistence cannot inherit context or intelligence permission"
            );
        }
    }
}

fn intelligence_arguments() -> Vec<String> {
    let mut arguments = required_arguments();
    arguments.extend(
        [
            "--intelligence-run-id",
            "run-1",
            "--intelligence-revision",
            "3",
            "--intelligence-context-digest",
            "context-digest",
            "--intelligence-envelope-digest",
            "envelope-digest",
        ]
        .into_iter()
        .map(str::to_string),
    );
    arguments
}

#[test]
fn native_capture_options_require_complete_explicit_handoff() {
    let pair = [
        "--native-capture-config",
        ABSOLUTE_JOURNAL_PATH,
        "--native-capture-config-digest",
        "capture-digest",
    ];
    let mut arguments = intelligence_arguments();
    arguments.extend(pair.into_iter().map(str::to_string));
    let Invocation::Run(options) = parse(arguments).unwrap() else {
        panic!("explicit process capture should parse");
    };
    assert_eq!(
        options.native_capture_config,
        Some((
            PathBuf::from(ABSOLUTE_JOURNAL_PATH),
            "capture-digest".to_string()
        ))
    );
    let mut arguments = required_arguments();
    arguments.extend(pair.into_iter().map(str::to_string));
    assert_eq!(
        parse(arguments).unwrap_err().to_string(),
        "native capture requires an absolute configuration and intelligence handoff"
    );
    let mut arguments = intelligence_arguments();
    arguments.extend(
        [
            "--native-capture-config",
            "relative-config",
            "--native-capture-config-digest",
            "capture-digest",
        ]
        .into_iter()
        .map(str::to_string),
    );
    assert_eq!(
        parse(arguments).unwrap_err().to_string(),
        "native capture requires an absolute configuration and intelligence handoff"
    );
}

#[test]
fn native_capture_option_pairs_reject_missing_and_duplicates() {
    for (flag, value) in [
        ("--native-capture-config", ABSOLUTE_JOURNAL_PATH),
        ("--native-capture-config-digest", "capture-digest"),
    ] {
        let mut arguments = intelligence_arguments();
        arguments.extend([flag, value].into_iter().map(str::to_string));
        assert_eq!(
            parse(arguments.clone()).unwrap_err().to_string(),
            "--native-capture-config and its digest must be supplied together"
        );
        arguments.extend([flag, value].into_iter().map(str::to_string));
        assert_eq!(
            parse(arguments).unwrap_err().to_string(),
            format!("duplicate {flag}")
        );
    }
}

#[test]
fn native_capture_cannot_inherit_plain_record_or_dev_owner_permission() {
    for capture in [true, false] {
        let mut arguments = intelligence_arguments();
        arguments.extend(
            [
                "--native-capture-config",
                ABSOLUTE_JOURNAL_PATH,
                "--native-capture-config-digest",
                "capture-digest",
            ]
            .into_iter()
            .map(str::to_string),
        );
        if capture {
            arguments.extend(
                ["--capture-native-turn-record", ABSOLUTE_JOURNAL_PATH]
                    .into_iter()
                    .map(str::to_string),
            );
        } else {
            arguments.push("--remember-native-turn-with-dev-owner".to_string());
        }
        assert_eq!(
            parse(arguments).unwrap_err().to_string(),
            "native record export or persistence cannot inherit context or intelligence permission"
        );
    }
}

#[test]
fn capture_decision_parses_both_operations_without_native_run_arguments() {
    use codex_hepta_infer_worker_host::NativeCaptureDecisionOperationV1;
    for (operation, expected) in [
        ("admit", NativeCaptureDecisionOperationV1::Admit),
        ("history", NativeCaptureDecisionOperationV1::History),
    ] {
        let Invocation::Decision(options) = parse(
            [
                "capture-decision",
                "--operation",
                operation,
                "--config",
                ABSOLUTE_JOURNAL_PATH,
                "--config-digest",
                "original-digest",
            ]
            .into_iter()
            .map(str::to_string),
        )
        .unwrap() else {
            panic!("decision operation must remain separate from model dispatch");
        };
        assert_eq!(options.operation, expected);
        assert_eq!(options.config, PathBuf::from(ABSOLUTE_JOURNAL_PATH));
        assert_eq!(options.digest, "original-digest");
    }
}

#[test]
fn capture_decision_rejects_partial_duplicate_relative_or_unknown_arguments() {
    let complete = [
        "capture-decision",
        "--operation",
        "history",
        "--config",
        ABSOLUTE_JOURNAL_PATH,
        "--config-digest",
        "original-digest",
    ];
    for flag in ["--operation", "--config", "--config-digest"] {
        let mut arguments: Vec<String> = complete.into_iter().map(str::to_string).collect();
        let position = arguments.iter().position(|value| value == flag).unwrap();
        arguments.drain(position..position + 2);
        assert_eq!(
            parse(arguments).unwrap_err().to_string(),
            format!("capture-decision {flag} is required")
        );
        let mut arguments: Vec<String> = complete.into_iter().map(str::to_string).collect();
        arguments.extend([flag.to_string(), complete[position + 1].to_string()]);
        assert_eq!(
            parse(arguments).unwrap_err().to_string(),
            format!("capture-decision unknown or duplicate argument: {flag}")
        );
    }
    let mut arguments: Vec<String> = complete.into_iter().map(str::to_string).collect();
    arguments[4] = "relative-config".to_string();
    assert_eq!(
        parse(arguments).unwrap_err().to_string(),
        "capture-decision config must be absolute"
    );
    let mut arguments: Vec<String> = complete.into_iter().map(str::to_string).collect();
    arguments[2] = "retry".to_string();
    assert_eq!(
        parse(arguments).unwrap_err().to_string(),
        "capture-decision operation must be admit or history"
    );
    let mut arguments: Vec<String> = complete.into_iter().map(str::to_string).collect();
    arguments.extend(["--profile".to_string(), "native-app-server".to_string()]);
    assert_eq!(
        parse(arguments).unwrap_err().to_string(),
        "capture-decision unknown or duplicate argument: --profile"
    );
    assert_eq!(
        parse(
            ["capture-decision", "--operation"]
                .into_iter()
                .map(str::to_string)
        )
        .unwrap_err()
        .to_string(),
        "capture-decision missing argument value"
    );
}

#[test]
fn native_process_capture_does_not_inherit_generation_or_withheld_context() {
    let capture = [
        "--native-capture-config",
        ABSOLUTE_JOURNAL_PATH,
        "--native-capture-config-digest",
        "capture-digest",
    ];
    let mut generation = intelligence_arguments();
    generation.extend(capture.into_iter().map(str::to_string));
    generation.extend(
        [
            "--output-generation-profile",
            ABSOLUTE_JOURNAL_PATH,
            "--output-generation-session-id",
            "9",
        ]
        .into_iter()
        .map(str::to_string),
    );
    assert_eq!(
        parse(generation).unwrap_err().to_string(),
        "output generation requires separate per-step intelligence/context bindings"
    );

    let mut withheld = intelligence_arguments();
    withheld.extend(capture.into_iter().map(str::to_string));
    withheld.extend(
        ["--context-delivery", "withhold", "--context-query", "query"]
            .into_iter()
            .map(str::to_string),
    );
    assert_eq!(
        parse(withheld).unwrap_err().to_string(),
        "optional context query with intelligence requires a combined owner final-use port"
    );
}
