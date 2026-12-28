use std::collections::HashMap;
use std::io;
use std::io::IsTerminal;
use std::io::Write;

use anyhow::Context;
use anyhow::Result;
use anyhow::bail;
use codex_app_server_protocol::GetAccountRateLimitsResponse;
use codex_app_server_protocol::LoginAccountResponse;
use codex_app_server_protocol::RateLimitWindow;
use serde::Serialize;

#[derive(Clone, Copy)]
pub(super) enum LoginOutput {
    TerminalOnly,
    AllowSensitiveStdout,
}

#[derive(Clone, Copy)]
struct Terminals {
    stdout: bool,
    stderr: bool,
}

impl Terminals {
    fn current() -> Self {
        Self {
            stdout: io::stdout().is_terminal(),
            stderr: io::stderr().is_terminal(),
        }
    }
}

enum Destination {
    Stdout,
    Stderr,
}

impl LoginOutput {
    fn destination(self, terminals: Terminals) -> Result<Destination> {
        match self {
            Self::AllowSensitiveStdout => Ok(Destination::Stdout),
            Self::TerminalOnly if terminals.stdout => Ok(Destination::Stdout),
            Self::TerminalOnly if terminals.stderr => Ok(Destination::Stderr),
            Self::TerminalOnly => bail!(
                "login instructions require a terminal; use --allow-sensitive-output to explicitly permit authorization URLs or device codes on redirected stdout"
            ),
        }
    }

    pub(super) fn ensure_available(self) -> Result<()> {
        self.destination(Terminals::current())?;
        Ok(())
    }

    pub(super) fn write_instructions(self, response: &LoginAccountResponse) -> Result<&str> {
        // Check the actual destinations again immediately before writing the secrets.
        let terminals = Terminals::current();
        write_login_instructions(
            response,
            self,
            terminals,
            &mut io::stdout(),
            &mut io::stderr(),
        )
    }
}

fn write_login_instructions<'a>(
    response: &'a LoginAccountResponse,
    mode: LoginOutput,
    terminals: Terminals,
    stdout: &mut impl Write,
    stderr: &mut impl Write,
) -> Result<&'a str> {
    let output: &mut dyn Write = match mode.destination(terminals)? {
        Destination::Stdout => stdout,
        Destination::Stderr => stderr,
    };
    let login_id = match response {
        LoginAccountResponse::Chatgpt { login_id, auth_url } => {
            writeln!(
                output,
                "Open the following URL in your browser to continue:\n{auth_url}"
            )?;
            login_id
        }
        LoginAccountResponse::ChatgptDeviceCode {
            login_id,
            verification_url,
            user_code,
        } => {
            writeln!(
                output,
                "Open the following URL and enter the code to continue:\n{verification_url}\n\nCode: {user_code}"
            )?;
            login_id
        }
        LoginAccountResponse::ApiKey {}
        | LoginAccountResponse::ChatgptAuthTokens {}
        | LoginAccountResponse::AmazonBedrock {} => bail!("expected chatgpt login response"),
    };
    output
        .flush()
        .context("failed to flush login instructions")?;
    Ok(login_id)
}

pub(super) enum RateLimitOutput {
    Summary,
    Details,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct RateLimitsSummary {
    primary: Option<WindowSummary>,
    secondary: Option<WindowSummary>,
    bucket_count: Option<usize>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct WindowSummary {
    used_percent: i32,
    window_duration_mins: Option<i64>,
    resets_at: Option<i64>,
}

impl From<&RateLimitWindow> for WindowSummary {
    fn from(window: &RateLimitWindow) -> Self {
        Self {
            used_percent: window.used_percent,
            window_duration_mins: window.window_duration_mins,
            resets_at: window.resets_at,
        }
    }
}

pub(super) fn write_rate_limits(
    output: &mut impl Write,
    response: &GetAccountRateLimitsResponse,
    mode: RateLimitOutput,
) -> Result<()> {
    match mode {
        RateLimitOutput::Summary => {
            // Project numeric fields explicitly so new protocol fields cannot leak by default.
            let summary = RateLimitsSummary {
                primary: response
                    .rate_limits
                    .primary
                    .as_ref()
                    .map(WindowSummary::from),
                secondary: response
                    .rate_limits
                    .secondary
                    .as_ref()
                    .map(WindowSummary::from),
                bucket_count: response.rate_limits_by_limit_id.as_ref().map(HashMap::len),
            };
            let summary = serde_json::to_string(&summary)?;
            writeln!(output, "< account/rateLimits/read summary: {summary}")?;
        }
        RateLimitOutput::Details => {
            // --details is the caller's explicit opt-in to the historical complete result.
            writeln!(output, "< account/rateLimits/read response: {response:?}")?;
        }
    }
    output
        .flush()
        .context("failed to flush account rate limits")
}

#[cfg(test)]
#[path = "account_output_tests.rs"]
mod tests;
