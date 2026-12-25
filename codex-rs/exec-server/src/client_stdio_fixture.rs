//! A real native child process for stdio JSON-RPC initialization tests.
//! The constructor dispatch retains the current test executable on every platform
//! and keeps protocol deadlines independent of shell runtime startup.

use std::collections::HashMap;
use std::ffi::OsStr;
use std::io;
use std::io::BufRead;
use std::io::Read as _;
use std::io::Write as _;

use anyhow::Context;
use anyhow::ensure;
use serde_json::Value;
use serde_json::json;

use crate::client_api::StdioExecServerCommand;

pub(crate) const ARGUMENT: &str = "--codex-test-stdio-initialize-fixture";
const MAX_FRAME_BYTES: usize = 4_096;

pub(crate) fn command() -> anyhow::Result<StdioExecServerCommand> {
    let program = std::env::current_exe()?
        .into_os_string()
        .into_string()
        .map_err(|_| anyhow::anyhow!("stdio fixture executable path is not UTF-8"))?;
    Ok(StdioExecServerCommand {
        program,
        args: vec![ARGUMENT.to_owned()],
        env: HashMap::new(),
        cwd: None,
    })
}

#[ctor::ctor]
fn dispatch_fixture_child() {
    if std::env::args_os().nth(1).as_deref() != Some(OsStr::new(ARGUMENT)) {
        return;
    }
    if let Err(error) = run_fixture() {
        let _ = writeln!(io::stderr().lock(), "{error:#}");
        std::process::exit(1);
    }
    std::process::exit(0);
}

fn run_fixture() -> anyhow::Result<()> {
    let mut input = io::stdin().lock();
    let request = read_message(&mut input)?;
    ensure!(
        request["method"] == crate::protocol::INITIALIZE_METHOD,
        "expected the initialize request"
    );
    let id = request.get("id").context("initialize request has no id")?;
    let response =
        json!({"id": id, "result": {"sessionId": "stdio-test", "processExitObservation": true}});
    let mut output = io::stdout().lock();
    writeln!(output, "{response}").context("write the initialize reply")?;
    output.flush().context("flush the initialize reply")?;

    let initialized = read_message(&mut input)?;
    ensure!(
        initialized["method"] == crate::protocol::INITIALIZED_METHOD,
        "expected the initialized notification"
    );
    io::copy(&mut input, &mut io::sink()).context("wait for the client to close stdin")?;
    Ok(())
}

fn read_message(input: &mut impl BufRead) -> anyhow::Result<Value> {
    let mut line = String::new();
    let bytes = input
        .take((MAX_FRAME_BYTES + 1) as u64)
        .read_line(&mut line)
        .context("read the stdio fixture message")?;
    ensure!(
        bytes > 0 && bytes <= MAX_FRAME_BYTES && line.ends_with('\n'),
        "expected one bounded newline-delimited fixture message"
    );
    serde_json::from_str(&line).context("parse the stdio fixture message")
}
