//! Explicit account results belong on the controlling terminal, never in redirected logs.

use std::fmt;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::IsTerminal;
use std::io::Write;

use anyhow::Context;
use anyhow::Result;
use anyhow::bail;
use codex_app_server_protocol::GetAccountRateLimitsResponse;

pub(super) struct AccountTerminal {
    file: File,
}

impl AccountTerminal {
    pub(super) fn open() -> Result<Self> {
        #[cfg(unix)]
        let path = "/dev/tty";
        #[cfg(windows)]
        let path = "CONOUT$";

        #[cfg(any(unix, windows))]
        {
            let file = OpenOptions::new()
                .write(/*write*/ true)
                .open(path)
                .context("account results require an interactive controlling terminal")?;
            Self::from_file(file)
        }
        #[cfg(not(any(unix, windows)))]
        {
            bail!("account results require a supported interactive controlling terminal")
        }
    }

    fn from_file(file: File) -> Result<Self> {
        if !file.is_terminal() {
            bail!("account results cannot be written to a non-terminal destination");
        }
        Ok(Self { file })
    }

    pub(super) fn display(&mut self, message: AccountMessage<'_>) -> Result<()> {
        // Recheck the actual owned handle; there is no stdout/stderr or file fallback.
        if !self.file.is_terminal() {
            bail!("account results cannot be written to a non-terminal destination");
        }
        writeln!(self.file, "{message}").context("failed to display account result")?;
        self.file
            .flush()
            .context("failed to flush account terminal")
    }
}

pub(super) enum AccountMessage<'a> {
    BrowserLogin(&'a str),
    DeviceCode {
        verification_url: &'a str,
        user_code: &'a str,
    },
    RateLimits(&'a GetAccountRateLimitsResponse),
}

impl fmt::Display for AccountMessage<'_> {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::BrowserLogin(auth_url) => {
                write!(
                    formatter,
                    "Open the following URL in your browser to continue:\n{auth_url}"
                )
            }
            Self::DeviceCode {
                verification_url,
                user_code,
            } => write!(
                formatter,
                "Open the following URL and enter the code to continue:\n{verification_url}\n\nCode: {user_code}"
            ),
            Self::RateLimits(response) => {
                write!(
                    formatter,
                    "< account/rateLimits/read response: {response:?}"
                )
            }
        }
    }
}

#[cfg(test)]
#[path = "account_terminal_tests.rs"]
mod tests;
