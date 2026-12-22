use super::write_all;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use std::fs;
use std::fs::OpenOptions;
use std::io;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::os::fd::AsRawFd;
use std::path::Path;
use std::process::Command;
use tempfile::TempDir;

const FIXTURE_ARG: &str = "--codex-test-hia-fd-write-oracle";

fn error_observation(result: io::Result<()>) -> Value {
    match result {
        Ok(()) => json!({"ok": true}),
        Err(error) => json!({
            "kind": format!("{:?}", error.kind()),
            "raw": error.raw_os_error(),
            "display": error.to_string(),
        }),
    }
}

#[ctor::ctor]
fn dispatch_transfer_fixture() {
    let args: Vec<_> = std::env::args_os().collect();
    if args.get(1).and_then(|arg| arg.to_str()) != Some(FIXTURE_ARG) {
        return;
    }
    let run = || -> anyhow::Result<Value> {
        anyhow::ensure!(args.len() == 4, "mode and existing file path required");
        let path = Path::new(&args[3]);
        let mut file = OpenOptions::new().write(true).open(path)?;
        file.seek(SeekFrom::Start(4))?;
        let payload: Vec<u8> = (0..131_083).map(|index| (index % 256) as u8).collect();
        let result = match args[2].to_str() {
            Some("original") => file.write_all(&payload),
            Some("hia") => write_all(&mut file, &payload),
            _ => anyhow::bail!("unknown transfer fixture mode"),
        };
        let offset = file.stream_position()?;
        let valid_after_call = file.metadata().is_ok();
        let descriptor = file.as_raw_fd();
        drop(file);
        let closed_after_drop = fs::read_link(format!("/proc/self/fd/{descriptor}")).is_err();
        Ok(json!({
            "result": error_observation(result),
            "offset": offset,
            "valid_after_call": valid_after_call,
            "closed_after_drop": closed_after_drop,
        }))
    };
    match run() {
        Ok(report) => {
            println!("{report}");
            std::process::exit(0);
        }
        Err(error) => {
            eprintln!("{error:#}");
            std::process::exit(2);
        }
    }
}

#[derive(Clone, Copy, Debug)]
enum Fault {
    Interrupted,
    Zero,
    FileLimit,
}

fn isolated_transfer(root: &Path, mode: &str, fault: Fault) -> anyhow::Result<Value> {
    let path = root.join("data");
    fs::write(&path, b"old-data-that-can-be-partly-replaced")?;
    let executable = std::env::current_exe()?;
    let trace = root.join("trace");
    let mut command = match fault {
        Fault::Interrupted | Fault::Zero => {
            let mut command = Command::new("strace");
            command.args(["-f", "-qq", "-yy", "-e", "trace=write", "-e"]);
            command.arg(match fault {
                Fault::Interrupted => "inject=write:error=EINTR:when=1",
                Fault::Zero => "inject=write:retval=0:when=1",
                Fault::FileLimit => unreachable!(),
            });
            command.arg("-o").arg(&trace).arg(&executable);
            command
        }
        Fault::FileLimit => {
            let mut command = Command::new("prlimit");
            command
                .arg("--fsize=17:17")
                .arg("/bin/sh")
                .arg("-c")
                .arg("trap '' XFSZ; exec \"$@\"")
                .arg("fd-transfer-fixture")
                .arg(&executable);
            command
        }
    };
    let output = command.arg(FIXTURE_ARG).arg(mode).arg(&path).output()?;
    anyhow::ensure!(
        output.status.success(),
        "isolated {mode} {fault:?} failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    anyhow::ensure!(output.stderr.is_empty(), "unexpected fixture stderr");
    if matches!(fault, Fault::Interrupted | Fault::Zero) {
        let log = fs::read_to_string(&trace)?;
        let first = log
            .lines()
            .next()
            .ok_or_else(|| anyhow::anyhow!("missing actual write syscall"))?;
        anyhow::ensure!(
            first.contains(&path.display().to_string()) && first.contains("(INJECTED)"),
            "fault must reach the opened data descriptor: {first}"
        );
    }
    Ok(json!({
        "report": serde_json::from_slice::<Value>(&output.stdout)?,
        "bytes": fs::read(path)?,
    }))
}

#[test]
fn inherited_file_keeps_offset_append_and_borrow_lifetime() -> anyhow::Result<()> {
    for append in [false, true] {
        for length in [0, 1, 65_536, 65_537, 131_083] {
            let root = TempDir::new()?;
            let reference_path = root.path().join("original");
            let current_path = root.path().join("hia");
            for path in [&reference_path, &current_path] {
                fs::write(path, b"unchanged-prefix-and-suffix")?;
            }
            let mut original = OpenOptions::new()
                .write(true)
                .append(append)
                .open(&reference_path)?;
            let mut current = OpenOptions::new()
                .write(true)
                .append(append)
                .open(&current_path)?;
            original.seek(SeekFrom::Start(4))?;
            current.seek(SeekFrom::Start(4))?;
            let payload: Vec<u8> = (0..length).map(|index| (index % 256) as u8).collect();
            let expected = error_observation(original.write_all(&payload));
            let actual = error_observation(write_all(&mut current, &payload));
            assert_eq!(
                (
                    actual,
                    current.stream_position()?,
                    current.metadata()?.len(),
                    fs::read(current_path)?
                ),
                (
                    expected,
                    original.stream_position()?,
                    original.metadata()?.len(),
                    fs::read(reference_path)?
                ),
                "append={append}, length={length}"
            );
        }
    }
    Ok(())
}

#[test]
fn inherited_read_only_file_preserves_empty_success_and_native_os_error() -> anyhow::Result<()> {
    let root = TempDir::new()?;
    let path = root.path().join("data");
    fs::write(&path, b"unchanged")?;
    let mut original = fs::File::open(&path)?;
    let mut current = fs::File::open(&path)?;
    for input in [b"".as_slice(), b"x".as_slice()] {
        assert_eq!(
            error_observation(write_all(&mut current, input)),
            error_observation(original.write_all(input))
        );
        assert_eq!(
            (current.stream_position()?, fs::read(&path)?),
            (0, b"unchanged".to_vec())
        );
    }
    Ok(())
}

#[test]
fn actual_eintr_write_zero_and_partial_error_match_frozen_rust_write_all() -> anyhow::Result<()> {
    for fault in [Fault::Interrupted, Fault::Zero, Fault::FileLimit] {
        let reference = TempDir::new()?;
        let current = TempDir::new()?;
        let expected = isolated_transfer(reference.path(), "original", fault)?;
        let actual = isolated_transfer(current.path(), "hia", fault)?;
        assert_eq!(actual, expected, "{fault:?}");
        assert_eq!(
            (
                &actual["report"]["valid_after_call"],
                &actual["report"]["closed_after_drop"]
            ),
            (&json!(true), &json!(true))
        );
        match fault {
            Fault::Interrupted => {
                assert_eq!(actual["report"]["result"], json!({"ok": true}));
                assert_eq!(actual["report"]["offset"], json!(131_087));
            }
            Fault::Zero => {
                assert_eq!(
                    actual["report"]["result"],
                    json!({"kind": "WriteZero", "raw": null, "display": "failed to write whole buffer"})
                );
                assert_eq!(actual["report"]["offset"], json!(4));
            }
            Fault::FileLimit => {
                assert_eq!(actual["report"]["result"]["raw"], json!(libc::EFBIG));
                assert_eq!(actual["report"]["offset"], json!(17));
            }
        }
    }
    Ok(())
}
