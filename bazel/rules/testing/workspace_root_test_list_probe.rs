//! Negative list/benchmark fixture and transparent real PowerShell recorder.

use std::env;
use std::fs::OpenOptions;
use std::io::Write;
use std::process::Command;

fn main() {
    let arguments: Vec<_> = env::args_os().skip(/*n*/ 1).collect();
    let executable = env::current_exe().expect("current executable");
    if executable
        .file_name()
        .is_some_and(|name| name == "powershell.exe")
    {
        let log = env::var_os("CODEX_LAUNCHER_POWERSHELL_LOG").expect("recorder log");
        writeln!(
            OpenOptions::new()
                .create(true)
                .append(true)
                .open(log)
                .expect("open log"),
            "powershell"
        )
        .expect("record invocation");
        let real = env::var_os("CODEX_LAUNCHER_REAL_POWERSHELL").expect("real PowerShell");
        let status = Command::new(real)
            .args(arguments)
            .status()
            .expect("real PowerShell");
        std::process::exit(status.code().unwrap_or(/*default*/ 1));
    }
    if arguments == ["--list", "--format", "terse"] {
        if env::var_os("CODEX_LAUNCHER_LIST_FAIL").is_some() {
            eprintln!("INTENTIONAL_LIST_FAILURE");
            std::process::exit(/*code*/ 23);
        }
        println!("keep: test");
        println!("bench_only: benchmark");
    } else if arguments == ["keep", "--exact"] {
        println!("BENCH_FALLBACK_TEST_RAN");
    } else {
        eprintln!("UNEXPECTED_PROBE_ARGUMENTS: {arguments:?}");
        std::process::exit(/*code*/ 93);
    }
}
