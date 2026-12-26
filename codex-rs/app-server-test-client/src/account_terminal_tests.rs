use std::fs;

use anyhow::Result;
use pretty_assertions::assert_eq;

use super::AccountMessage;
use super::AccountTerminal;

#[test]
fn regular_file_is_rejected_without_writing_account_data() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("captured-output");
    fs::write(&path, b"existing log bytes")?;
    let file = fs::OpenOptions::new().write(/*write*/ true).open(&path)?;
    assert!(AccountTerminal::from_file(file).is_err());
    assert_eq!(fs::read(&path)?, b"existing log bytes");
    Ok(())
}

#[cfg(any(unix, windows))]
#[test]
fn non_terminal_device_is_rejected() -> Result<()> {
    #[cfg(unix)]
    let path = "/dev/null";
    #[cfg(windows)]
    let path = "NUL";
    let file = fs::OpenOptions::new().write(/*write*/ true).open(path)?;
    assert!(AccountTerminal::from_file(file).is_err());
    Ok(())
}

#[test]
fn browser_instructions_preserve_the_complete_authorization_url() {
    let message = AccountMessage::BrowserLogin(
        "https://auth.example.test/authorize?state=test-state&code_challenge=test-challenge",
    );
    insta::assert_snapshot!(message.to_string(), @r#"
    Open the following URL in your browser to continue:
    https://auth.example.test/authorize?state=test-state&code_challenge=test-challenge
    "#);
}

#[test]
fn device_instructions_preserve_the_verification_url_and_one_time_code() {
    let message = AccountMessage::DeviceCode {
        verification_url: "https://auth.example.test/device",
        user_code: "TEST-CODE",
    };
    insta::assert_snapshot!(message.to_string(), @r#"
    Open the following URL and enter the code to continue:
    https://auth.example.test/device

    Code: TEST-CODE
    "#);
}

#[test]
fn rate_limits_preserve_the_requested_account_result() -> Result<()> {
    let response = serde_json::from_value(serde_json::json!({
        "rateLimits": {
            "limitId": "account-bucket",
            "limitName": "Account usage",
            "spendControlReached": false
        }
    }))?;
    insta::assert_snapshot!(AccountMessage::RateLimits(&response).to_string(), @r#"< account/rateLimits/read response: GetAccountRateLimitsResponse { rate_limits: RateLimitSnapshot { limit_id: Some("account-bucket"), limit_name: Some("Account usage"), primary: None, secondary: None, credits: None, individual_limit: None, spend_control_reached: Some(false), plan_type: None, rate_limit_reached_type: None }, rate_limits_by_limit_id: None, rate_limit_reset_credits: None }"#);
    Ok(())
}
