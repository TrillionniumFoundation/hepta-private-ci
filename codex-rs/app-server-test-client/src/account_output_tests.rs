use std::io;
use std::io::Write;

use anyhow::Result;
use clap::Parser;
use codex_app_server_protocol::GetAccountRateLimitsResponse;
use codex_app_server_protocol::LoginAccountResponse;
use pretty_assertions::assert_eq;
use serde_json::json;

use super::LoginOutput;
use super::RateLimitOutput;
use super::Terminals;
use super::write_login_instructions;
use super::write_rate_limits;
use crate::Cli;
use crate::CliCommand;

fn login_responses() -> [(LoginAccountResponse, &'static str); 2] {
    [
        (
            LoginAccountResponse::Chatgpt {
                login_id: "fixture-login".to_string(),
                auth_url: "https://example.invalid/authorize?state=fixture-browser-secret"
                    .to_string(),
            },
            "Open the following URL in your browser to continue:\nhttps://example.invalid/authorize?state=fixture-browser-secret\n",
        ),
        (
            LoginAccountResponse::ChatgptDeviceCode {
                login_id: "fixture-login".to_string(),
                verification_url: "https://example.invalid/device".to_string(),
                user_code: "fixture-device-secret".to_string(),
            },
            "Open the following URL and enter the code to continue:\nhttps://example.invalid/device\n\nCode: fixture-device-secret\n",
        ),
    ]
}

#[test]
fn default_login_instructions_only_reach_an_available_terminal() -> Result<()> {
    for (response, expected) in login_responses() {
        for terminals in [
            Terminals {
                stdout: true,
                stderr: true,
            },
            Terminals {
                stdout: true,
                stderr: false,
            },
            Terminals {
                stdout: false,
                stderr: true,
            },
        ] {
            let mut stdout = Vec::new();
            let mut stderr = Vec::new();
            let login_id = write_login_instructions(
                &response,
                LoginOutput::TerminalOnly,
                terminals,
                &mut stdout,
                &mut stderr,
            )?;
            let expected_streams = if terminals.stdout {
                (expected.as_bytes(), b"".as_slice())
            } else {
                (b"".as_slice(), expected.as_bytes())
            };
            assert_eq!((stdout.as_slice(), stderr.as_slice()), expected_streams);
            assert_eq!(login_id, "fixture-login");
        }
    }
    Ok(())
}

#[test]
fn redirected_login_without_opt_in_writes_no_secret_to_either_stream() {
    for (response, _) in login_responses() {
        let mut stdout = Vec::new();
        let mut stderr = Vec::new();
        let error = write_login_instructions(
            &response,
            LoginOutput::TerminalOnly,
            Terminals {
                stdout: false,
                stderr: false,
            },
            &mut stdout,
            &mut stderr,
        )
        .unwrap_err();
        assert_eq!((stdout, stderr), (Vec::<u8>::new(), Vec::<u8>::new()));
        assert_eq!(
            error.to_string(),
            "login instructions require a terminal; use --allow-sensitive-output to explicitly permit authorization URLs or device codes on redirected stdout"
        );
    }
}

#[test]
fn explicit_sensitive_output_preserves_login_instructions_on_a_pipe() -> Result<()> {
    for (response, expected) in login_responses() {
        let (mut reader, mut writer) = io::pipe()?;
        let mut stderr = Vec::new();
        let login_id = write_login_instructions(
            &response,
            LoginOutput::AllowSensitiveStdout,
            Terminals {
                stdout: false,
                stderr: true,
            },
            &mut writer,
            &mut stderr,
        )?;
        drop(writer);
        assert_eq!(io::read_to_string(&mut reader)?, expected);
        assert_eq!(stderr, Vec::<u8>::new());
        assert_eq!(login_id, "fixture-login");
    }
    Ok(())
}

#[test]
fn non_chatgpt_response_does_not_write_login_instructions() {
    let mut stdout = Vec::new();
    let mut stderr = Vec::new();
    let error = write_login_instructions(
        &LoginAccountResponse::AmazonBedrock {},
        LoginOutput::AllowSensitiveStdout,
        Terminals {
            stdout: false,
            stderr: false,
        },
        &mut stdout,
        &mut stderr,
    )
    .unwrap_err();
    assert_eq!(error.to_string(), "expected chatgpt login response");
    assert_eq!((stdout, stderr), (Vec::<u8>::new(), Vec::<u8>::new()));
}

struct FlushFailure(Vec<u8>);

impl Write for FlushFailure {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        self.0.extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> io::Result<()> {
        Err(io::Error::other("fixture flush failure"))
    }
}

#[test]
fn login_flush_failure_is_returned_without_echoing_the_instructions() {
    let [(response, _), _] = login_responses();
    let mut stdout = FlushFailure(Vec::new());
    let mut stderr = Vec::new();
    let error = write_login_instructions(
        &response,
        LoginOutput::AllowSensitiveStdout,
        Terminals {
            stdout: false,
            stderr: false,
        },
        &mut stdout,
        &mut stderr,
    )
    .unwrap_err();
    assert_eq!(
        format!("{error:#}"),
        "failed to flush login instructions: fixture flush failure"
    );
    assert_eq!(stderr, Vec::<u8>::new());
}

fn account_response() -> Result<GetAccountRateLimitsResponse> {
    let bucket = json!({
        "limitId": "fixture-account-limit-id",
        "limitName": "fixture-account-limit-name",
        "primary": { "usedPercent": 25, "windowDurationMins": 300, "resetsAt": 123456 },
        "secondary": { "usedPercent": 50, "windowDurationMins": null, "resetsAt": null },
        "credits": { "hasCredits": true, "unlimited": false, "balance": "fixture-credit-balance" },
        "individualLimit": { "limit": "fixture-budget", "used": "fixture-spend", "remainingPercent": 75, "resetsAt": 123456 },
        "spendControlReached": false,
        "planType": null,
        "rateLimitReachedType": null
    });
    Ok(serde_json::from_value(json!({
        "rateLimits": bucket,
        "rateLimitsByLimitId": { "fixture-bucket-key": bucket },
        "rateLimitResetCredits": {
            "availableCount": 1,
            "credits": [{
                "id": "fixture-reset-credit-id",
                "resetType": "codexRateLimits",
                "status": "available",
                "grantedAt": 123000,
                "expiresAt": null,
                "title": "fixture-account-title",
                "description": "fixture-account-description"
            }]
        }
    }))?)
}

#[test]
fn default_rate_limits_emit_only_the_complete_numeric_allowlist() -> Result<()> {
    let response = account_response()?;
    let mut output = Vec::new();
    write_rate_limits(&mut output, &response, RateLimitOutput::Summary)?;
    assert_eq!(
        String::from_utf8(output)?,
        "< account/rateLimits/read summary: {\"primary\":{\"usedPercent\":25,\"windowDurationMins\":300,\"resetsAt\":123456},\"secondary\":{\"usedPercent\":50,\"windowDurationMins\":null,\"resetsAt\":null},\"bucketCount\":1}\n"
    );
    Ok(())
}

#[test]
fn summary_keeps_missing_windows_and_unknown_bucket_count_distinct_from_zero() -> Result<()> {
    let mut response = account_response()?;
    response.rate_limits.primary = None;
    response.rate_limits.secondary = None;
    response.rate_limits_by_limit_id = None;
    let mut output = Vec::new();
    write_rate_limits(&mut output, &response, RateLimitOutput::Summary)?;
    assert_eq!(
        String::from_utf8(output)?,
        "< account/rateLimits/read summary: {\"primary\":null,\"secondary\":null,\"bucketCount\":null}\n"
    );
    response.rate_limits_by_limit_id = Some(Default::default());
    let mut output = Vec::new();
    write_rate_limits(&mut output, &response, RateLimitOutput::Summary)?;
    assert_eq!(
        String::from_utf8(output)?,
        "< account/rateLimits/read summary: {\"primary\":null,\"secondary\":null,\"bucketCount\":0}\n"
    );
    Ok(())
}

#[test]
fn details_explicitly_preserve_the_original_complete_account_result() -> Result<()> {
    let response = account_response()?;
    let mut output = Vec::new();
    write_rate_limits(&mut output, &response, RateLimitOutput::Details)?;
    assert_eq!(
        String::from_utf8(output)?,
        format!("< account/rateLimits/read response: {response:?}\n")
    );
    Ok(())
}

#[test]
fn cli_requires_explicit_sensitive_output_and_details_flags() -> Result<()> {
    for args in [
        vec!["client", "test-login"],
        vec!["client", "test-login", "--device-code"],
        vec![
            "client",
            "test-login",
            "--amazon-bedrock",
            "--api-key",
            "fixture-key",
            "--region",
            "fixture-region",
        ],
    ] {
        let CliCommand::TestLogin {
            allow_sensitive_output,
            ..
        } = Cli::try_parse_from(args)?.command
        else {
            panic!("expected test-login");
        };
        assert!(!allow_sensitive_output);
    }
    let CliCommand::TestLogin {
        allow_sensitive_output,
        ..
    } = Cli::try_parse_from(["client", "test-login", "--allow-sensitive-output"])?.command
    else {
        panic!("expected test-login");
    };
    assert!(allow_sensitive_output);
    let CliCommand::GetAccountRateLimits { details } =
        Cli::try_parse_from(["client", "get-account-rate-limits"])?.command
    else {
        panic!("expected account rate limits");
    };
    assert!(!details);
    let CliCommand::GetAccountRateLimits { details } =
        Cli::try_parse_from(["client", "get-account-rate-limits", "--details"])?.command
    else {
        panic!("expected account rate limits");
    };
    assert!(details);
    Ok(())
}
