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

#[track_caller]
fn parsed<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("called `Result::unwrap()` on an `Err` value: {error:?}"),
    }
}

#[track_caller]
fn parse_error<T: std::fmt::Debug, E>(result: Result<T, E>) -> E {
    match result {
        Err(error) => error,
        Ok(value) => panic!("called `Result::unwrap_err()` on an `Ok` value: {value:?}"),
    }
}

#[track_caller]
fn flag_position(index: Option<usize>) -> usize {
    match index {
        Some(value) => value,
        None => panic!("called `Option::unwrap()` on a `None` value"),
    }
}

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
        parsed(parse(arguments)),
        Invocation::Run(Box::new(NativeCliOptions {
            agentd_socket: PathBuf::from("/agent.sock"),
            agent_id: "agent-1".into(),
            generation: 7,
            model: "model-1".into(),
            journal: PathBuf::from(ABSOLUTE_JOURNAL_PATH),
            request_id: "request-1".into(),
            maximum_in_flight: 2,
            context_query: None,
            capture_record_path: None,
            remember_dev_owner: false,
            final_use_authority_config: PathBuf::from("/authority.json"),
            intelligence: Some(IntelligenceCliOptions {
                run_id: "run-1".into(),
                expected_revision: 3,
                context_digest: "context-digest".into(),
                envelope_digest: "envelope-digest".into(),
            }),
            output_generation: None,
            timeout_ms: 5000,
            shared_learning: None,
        }))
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
        vec!["--capture-native-turn-record", ABSOLUTE_JOURNAL_PATH],
        vec!["--remember-native-turn-with-dev-owner"],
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
fn independent_context_and_intelligence_cannot_be_combined() {
    let mut arguments = required_arguments();
    arguments.extend(
        ["--context-query", "question"]
            .into_iter()
            .map(str::to_string),
    );
    let Invocation::Run(options) = parsed(parse(arguments.clone())) else {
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
        parse_error(parse(arguments)).to_string(),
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
            parse_error(parse(arguments)).to_string(),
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
        let position = flag_position(arguments.iter().position(|value| value == flag));
        arguments.drain(position..position + 2);
        assert_eq!(
            parse_error(parse(arguments)).to_string(),
            format!("{flag} is required")
        );
    }
    let mut arguments = required_arguments();
    let journal_index = flag_position(arguments.iter().position(|value| value == "--journal")) + 1;
    arguments[journal_index] = "relative-journal".to_string();
    assert_eq!(
        parse_error(parse(arguments)).to_string(),
        "--journal must be absolute"
    );

    let mut arguments = required_arguments();
    arguments.extend(["--timeout-ms".to_string(), "invalid".to_string()]);
    assert!(parse(arguments).is_err());
    assert!(parse(["--unknown".to_string(), "value".to_string()]).is_err());
    assert_eq!(parsed(parse(["--help".to_string()])), Invocation::Help);
}

#[test]
fn shared_learning_requires_complete_pinned_explicit_composition() {
    let mut arguments = required_arguments();
    arguments.extend(
        [
            "--intelligence-run-id",
            "run-1",
            "--intelligence-revision",
            "3",
            "--intelligence-context-digest",
            "context",
            "--intelligence-envelope-digest",
            "envelope",
            "--shared-learning-config",
            ABSOLUTE_JOURNAL_PATH,
            "--shared-learning-config-digest",
            "0101010101010101010101010101010101010101010101010101010101010101",
        ]
        .into_iter()
        .map(str::to_string),
    );
    let Invocation::Run(options) = parse(arguments.clone()).expect("complete shared composition")
    else {
        panic!("run expected");
    };
    assert_eq!(
        options.shared_learning,
        Some(super::SharedLearningCliOptions {
            path: PathBuf::from(ABSOLUTE_JOURNAL_PATH),
            digest: "0101010101010101010101010101010101010101010101010101010101010101"
                .parse()
                .expect("pin"),
        })
    );
    for variant in 0..5 {
        let mut invalid = arguments.clone();
        match variant {
            0 => {
                let i = invalid
                    .iter()
                    .position(|v| v == "--shared-learning-config-digest")
                    .expect("flag");
                invalid.drain(i..i + 2);
            }
            1 => invalid.extend([
                "--shared-learning-config".into(),
                ABSOLUTE_JOURNAL_PATH.into(),
            ]),
            2 => {
                let i = invalid
                    .iter()
                    .position(|v| v == "--shared-learning-config")
                    .expect("flag");
                invalid[i + 1] = "relative".into();
            }
            3 => {
                let i = invalid
                    .iter()
                    .position(|v| v == "--shared-learning-config-digest")
                    .expect("flag");
                invalid[i + 1] = "00".repeat(32);
            }
            4 => {
                let i = invalid
                    .iter()
                    .position(|v| v == "--intelligence-run-id")
                    .expect("flag");
                invalid.drain(i..i + 8);
            }
            _ => unreachable!(),
        }
        assert!(parse(invalid).is_err());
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
