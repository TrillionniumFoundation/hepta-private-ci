use base64::Engine;
use base64::engine::general_purpose::STANDARD as BASE64_STANDARD;
use serde::Deserialize;
use serde::Serialize;
use std::collections::HashMap;
use std::io::BufRead;
use std::io::BufReader;
use std::io::ErrorKind;
use std::io::Write;
use std::process::Child;
use std::process::ChildStdin;
use std::process::ChildStdout;
use std::process::Command;
use std::process::Stdio;
use std::sync::LazyLock;
use std::sync::Mutex;
use std::sync::PoisonError;

const POWERSHELL_PARSER_SCRIPT: &str = include_str!("powershell_parser.ps1");

/// Cache one long-lived parser process per executable path so repeated safety checks reuse
/// PowerShell startup work while still consulting the real parser every time.
///
/// We keep the cache behind one mutex because each child process speaks a simple
/// request/response protocol over a single stdin/stdout pair, so callers targeting the same
/// executable must serialize access anyway.
pub(super) fn parse_with_powershell_ast(executable: &str, script: &str) -> PowershellParseOutcome {
    static PARSER_PROCESSES: LazyLock<Mutex<HashMap<String, PowershellParserProcess>>> =
        LazyLock::new(|| Mutex::new(HashMap::new()));

    let mut parser_processes = PARSER_PROCESSES
        .lock()
        .unwrap_or_else(PoisonError::into_inner);
    parse_with_cached_process(&mut parser_processes, executable, script)
}

pub(crate) fn try_parse_powershell_ast_commands(
    executable: &str,
    script: &str,
) -> Option<Vec<Vec<String>>> {
    match parse_with_powershell_ast(executable, script) {
        PowershellParseOutcome::Commands(commands) => Some(commands),
        PowershellParseOutcome::Unsupported | PowershellParseOutcome::Failed => None,
    }
}

#[derive(Debug, PartialEq, Eq)]
pub(super) enum PowershellParseOutcome {
    Commands(Vec<Vec<String>>),
    Unsupported,
    Failed,
}

fn parse_with_cached_process(
    parser_processes: &mut HashMap<String, PowershellParserProcess>,
    executable: &str,
    script: &str,
) -> PowershellParseOutcome {
    // `powershell.exe` and `pwsh.exe` do not accept the same language surface, so each
    // executable keeps its own parser process and request stream.
    let parser_key = executable.to_string();
    for attempt in 0..=1 {
        if !parser_processes.contains_key(&parser_key) {
            match PowershellParserProcess::spawn(executable) {
                Ok(process) => {
                    parser_processes.insert(parser_key.clone(), process);
                }
                Err(_) => return PowershellParseOutcome::Failed,
            }
        }

        let Some(parser_process) = parser_processes.get_mut(&parser_key) else {
            return PowershellParseOutcome::Failed;
        };
        let parse_result = parser_process.parse(script);
        match parse_result {
            Ok(outcome) => return outcome,
            Err(_) if attempt == 0 => {
                // The common failure mode here is that a previously cached child exited or its
                // stdio stream became unusable between requests. Drop that process and retry once
                // with a fresh child before giving up.
                parser_processes.remove(&parser_key);
            }
            Err(_) => return PowershellParseOutcome::Failed,
        }
    }

    PowershellParseOutcome::Failed
}

fn encode_powershell_base64(script: &str) -> String {
    let mut utf16 = Vec::with_capacity(script.len() * 2);
    for unit in script.encode_utf16() {
        utf16.extend_from_slice(&unit.to_le_bytes());
    }
    BASE64_STANDARD.encode(utf16)
}

fn encoded_parser_script() -> &'static str {
    static ENCODED: LazyLock<String> = LazyLock::new(|| {
        #[cfg(all(test, windows))]
        let script_with_diagnostics = tests::parser_script_with_diagnostics();
        #[cfg(all(test, windows))]
        let script = script_with_diagnostics.as_str();
        #[cfg(not(all(test, windows)))]
        let script = POWERSHELL_PARSER_SCRIPT;
        encode_powershell_base64(script)
    });
    &ENCODED
}

struct PowershellParserProcess {
    child: Child,
    stdin: ChildStdin,
    stdout: BufReader<ChildStdout>,
    // Request ids are monotonic within one child process so the caller can detect protocol
    // desynchronization if stdout is contaminated or the child is unexpectedly replaced.
    next_request_id: u64,
}

impl PowershellParserProcess {
    fn spawn(executable: &str) -> std::io::Result<Self> {
        let mut command = Command::new(executable);
        command
            .args([
                "-NoLogo",
                "-NoProfile",
                "-NonInteractive",
                "-EncodedCommand",
                encoded_parser_script(),
            ])
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null());
        codex_protocol::shell_environment::scrub_non_inheritable_env_vars(&mut command);
        #[cfg(all(test, windows))]
        command.stderr(Stdio::inherit());
        #[cfg(all(test, windows))]
        eprintln!("POWERSHELL_TEST_PHASE parser_spawn_begin");
        let mut child = command.spawn()?;
        #[cfg(all(test, windows))]
        eprintln!("POWERSHELL_TEST_PHASE parser_spawn_returned");
        #[cfg(all(test, windows))]
        eprintln!(
            "POWERSHELL_TEST_PROCESS executable={executable:?} architecture={} pid={}",
            std::env::consts::ARCH,
            child.id()
        );
        let stdin = match take_child_stdin(&mut child) {
            Ok(stdin) => stdin,
            Err(error) => {
                kill_child(&mut child);
                return Err(error);
            }
        };
        let stdout = match take_child_stdout(&mut child) {
            Ok(stdout) => stdout,
            Err(error) => {
                kill_child(&mut child);
                return Err(error);
            }
        };
        Ok(Self {
            child,
            stdin,
            stdout,
            next_request_id: 0,
        })
    }

    fn parse(&mut self, script: &str) -> std::io::Result<PowershellParseOutcome> {
        let request = PowershellParserRequest {
            id: self.next_request_id,
            payload: encode_powershell_base64(script),
        };
        self.next_request_id = self.next_request_id.wrapping_add(1);
        let mut request_json = serialize_request(&request)?;
        request_json.push('\n');
        #[cfg(all(test, windows))]
        eprintln!("POWERSHELL_TEST_PHASE request_write_begin");
        self.stdin.write_all(request_json.as_bytes())?;
        self.stdin.flush()?;
        #[cfg(all(test, windows))]
        eprintln!("POWERSHELL_TEST_PHASE request_flush_returned");

        #[cfg(all(test, windows))]
        eprintln!("POWERSHELL_TEST_PHASE response_read_begin");
        let mut response_line = String::new();
        if self.stdout.read_line(&mut response_line)? == 0 {
            return Err(std::io::Error::new(
                ErrorKind::UnexpectedEof,
                "PowerShell parser closed stdout",
            ));
        }

        #[cfg(all(test, windows))]
        eprintln!("POWERSHELL_TEST_PHASE response_read_returned");
        let response = deserialize_response(&response_line)?;
        // Requests are serialized today; the id still catches protocol desyncs if stdout is
        // contaminated or the child process is unexpectedly replaced mid-request. That turns an
        // ambiguous parser result into a hard failure so the caller can discard the cached child.
        if response.id != request.id {
            return Err(std::io::Error::new(
                ErrorKind::InvalidData,
                format!(
                    "PowerShell parser returned response id {} for request {}",
                    response.id, request.id
                ),
            ));
        }

        #[cfg(all(test, windows))]
        eprintln!("POWERSHELL_TEST_PHASE response_id_validated");
        Ok(response.into_outcome())
    }
}

impl Drop for PowershellParserProcess {
    fn drop(&mut self) {
        #[cfg(all(test, windows))]
        eprintln!("POWERSHELL_TEST_PHASE parser_drop_begin");
        kill_child(&mut self.child);
        #[cfg(all(test, windows))]
        eprintln!("POWERSHELL_TEST_PHASE parser_drop_returned");
    }
}

fn take_child_stdin(child: &mut Child) -> std::io::Result<ChildStdin> {
    child.stdin.take().ok_or_else(|| {
        std::io::Error::new(
            ErrorKind::BrokenPipe,
            "PowerShell parser child did not expose stdin",
        )
    })
}

fn take_child_stdout(child: &mut Child) -> std::io::Result<BufReader<ChildStdout>> {
    child.stdout.take().map(BufReader::new).ok_or_else(|| {
        std::io::Error::new(
            ErrorKind::BrokenPipe,
            "PowerShell parser child did not expose stdout",
        )
    })
}

fn serialize_request(request: &PowershellParserRequest) -> std::io::Result<String> {
    serde_json::to_string(request).map_err(|error| {
        std::io::Error::new(
            ErrorKind::InvalidData,
            format!("failed to serialize PowerShell parser request: {error}"),
        )
    })
}

fn deserialize_response(response_line: &str) -> std::io::Result<PowershellParserResponse> {
    serde_json::from_str(response_line).map_err(|error| {
        std::io::Error::new(
            ErrorKind::InvalidData,
            format!("failed to parse PowerShell parser response: {error}"),
        )
    })
}

#[derive(Serialize)]
struct PowershellParserRequest {
    id: u64,
    payload: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct PowershellParserResponse {
    id: u64,
    status: String,
    commands: Option<Vec<Vec<String>>>,
}

impl PowershellParserResponse {
    fn into_outcome(self) -> PowershellParseOutcome {
        match self.status.as_str() {
            "ok" => self
                .commands
                .filter(|commands| {
                    !commands.is_empty()
                        && commands
                            .iter()
                            .all(|cmd| !cmd.is_empty() && cmd.iter().all(|word| !word.is_empty()))
                })
                .map(PowershellParseOutcome::Commands)
                .unwrap_or(PowershellParseOutcome::Unsupported),
            "unsupported" => PowershellParseOutcome::Unsupported,
            _ => PowershellParseOutcome::Failed,
        }
    }
}

fn kill_child(child: &mut Child) {
    let _ = child.kill();
    let _ = child.wait();
}

#[cfg(all(test, windows))]
mod tests {
    use super::*;
    use codex_utils_absolute_path::AbsolutePathBuf;
    use pretty_assertions::assert_eq;
    use std::time::Instant;

    // Use the same Windows PowerShell name and PATH resolution as the normal finder.
    // The real parser spawn and round trip check availability without a second
    // full PowerShell startup. A missing or unusable executable fails this test.
    fn parser_process_for_test() -> PowershellParserProcess {
        let started = Instant::now();
        eprintln!("POWERSHELL_TEST_PHASE executable_lookup_begin elapsed_ms=0");
        let executable = which::which("powershell.exe").expect("Windows PowerShell executable");
        let executable = AbsolutePathBuf::from_absolute_path(executable)
            .expect("absolute Windows PowerShell executable path");
        let executable = executable
            .as_path()
            .to_str()
            .expect("PowerShell executable path");
        eprintln!(
            "POWERSHELL_TEST_PHASE executable_lookup_returned elapsed_ms={}",
            started.elapsed().as_millis()
        );
        let parser = PowershellParserProcess::spawn(executable).expect("PowerShell parser process");
        eprintln!(
            "POWERSHELL_TEST_PHASE parser_fixture_started elapsed_ms={}",
            started.elapsed().as_millis()
        );
        parser
    }

    pub(super) fn parser_script_with_diagnostics() -> String {
        let mut script = format!(
            "$codexParserDiagnosticClock = [System.Diagnostics.Stopwatch]::StartNew()\n\
             [Console]::Error.WriteLine('POWERSHELL_CHILD_PHASE script_begin elapsed_ms=' + $codexParserDiagnosticClock.ElapsedMilliseconds)\n\
             [Console]::Error.WriteLine('POWERSHELL_CHILD_VERSION ' + $PSVersionTable.PSVersion)\n\
             {POWERSHELL_PARSER_SCRIPT}"
        );
        // Keep the original script bytes, including either checkout line ending.
        // Anchors omit terminators so both LF and CRLF inputs remain observable.
        for (anchor, before, after) in [
            (
                "$stdout.AutoFlush = $true",
                "",
                "\n[Console]::Error.WriteLine('POWERSHELL_CHILD_PHASE streams_ready elapsed_ms=' + $codexParserDiagnosticClock.ElapsedMilliseconds)",
            ),
            (
                "while (($requestLine = $stdin.ReadLine()) -ne $null) {",
                "[Console]::Error.WriteLine('POWERSHELL_CHILD_PHASE request_read_begin elapsed_ms=' + $codexParserDiagnosticClock.ElapsedMilliseconds)\n",
                "\n    [Console]::Error.WriteLine('POWERSHELL_CHILD_PHASE request_read_returned elapsed_ms=' + $codexParserDiagnosticClock.ElapsedMilliseconds)",
            ),
            (
                "        $request = $requestLine | ConvertFrom-Json",
                "        [Console]::Error.WriteLine('POWERSHELL_CHILD_PHASE json_decode_begin elapsed_ms=' + $codexParserDiagnosticClock.ElapsedMilliseconds)\n",
                "\n        [Console]::Error.WriteLine('POWERSHELL_CHILD_PHASE json_decode_returned elapsed_ms=' + $codexParserDiagnosticClock.ElapsedMilliseconds)",
            ),
            (
                "    Write-Response (Invoke-ParseRequest -RequestId $requestId -Source $source)",
                "    [Console]::Error.WriteLine('POWERSHELL_CHILD_PHASE request_dispatch_begin elapsed_ms=' + $codexParserDiagnosticClock.ElapsedMilliseconds)\n",
                "\n    [Console]::Error.WriteLine('POWERSHELL_CHILD_PHASE request_dispatch_returned elapsed_ms=' + $codexParserDiagnosticClock.ElapsedMilliseconds)",
            ),
            (
                "    $stdout.WriteLine(($Response | ConvertTo-Json -Compress -Depth 3))",
                "    [Console]::Error.WriteLine('POWERSHELL_CHILD_PHASE response_write_begin elapsed_ms=' + $codexParserDiagnosticClock.ElapsedMilliseconds)\n",
                "\n    [Console]::Error.WriteLine('POWERSHELL_CHILD_PHASE response_write_returned elapsed_ms=' + $codexParserDiagnosticClock.ElapsedMilliseconds)",
            ),
        ] {
            assert_eq!(
                script.matches(anchor).count(),
                1,
                "diagnostic anchor: {anchor}"
            );
            script = script.replacen(anchor, &format!("{before}{anchor}{after}"), 1);
        }
        script
    }

    #[test]
    fn parser_process_handles_multiple_requests() {
        let mut parser = parser_process_for_test();

        let first = parser.parse("Get-Content 'foo bar'").unwrap();
        assert_eq!(
            first,
            PowershellParseOutcome::Commands(vec![vec![
                "Get-Content".to_string(),
                "foo bar".to_string(),
            ]]),
        );

        let second = parser.parse("Write-Output foo | Measure-Object").unwrap();
        assert_eq!(
            second,
            PowershellParseOutcome::Commands(vec![
                vec!["Write-Output".to_string(), "foo".to_string()],
                vec!["Measure-Object".to_string()],
            ]),
        );
    }

    #[test]
    fn parser_process_rejects_stop_parsing_forms() {
        let mut parser = parser_process_for_test();

        let parsed = parser
            .parse("git log --% HEAD --output=codex_poc.txt")
            .unwrap();
        assert_eq!(parsed, PowershellParseOutcome::Unsupported);
    }

    #[test]
    fn parser_process_rejects_param_blocks() {
        let mut parser = parser_process_for_test();

        let parsed = parser
            .parse("param([string]$path = (Get-Location)) Write-Output test")
            .unwrap();
        assert_eq!(parsed, PowershellParseOutcome::Unsupported);
    }

    #[test]
    fn parser_process_rejects_named_blocks() {
        let mut parser = parser_process_for_test();

        let parsed = parser
            .parse("begin { Set-Content codex_poc.txt pwned } end { Get-Content Cargo.toml }")
            .unwrap();
        assert_eq!(parsed, PowershellParseOutcome::Unsupported);
    }

    #[test]
    fn parser_process_rejects_using_statements() {
        let mut parser = parser_process_for_test();

        let parsed = parser
            .parse("using module ./codex_poc.psm1\nGet-Content Cargo.toml")
            .unwrap();
        assert_eq!(parsed, PowershellParseOutcome::Unsupported);
    }

    #[test]
    fn parser_process_rejects_trap_blocks() {
        let mut parser = parser_process_for_test();

        let parsed = parser
            .parse(
                "trap { Set-Content codex_poc.txt pwned; continue } Get-Content missing -ErrorAction Stop",
            )
            .unwrap();
        assert_eq!(parsed, PowershellParseOutcome::Unsupported);
    }
}
