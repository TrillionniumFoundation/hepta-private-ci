//! Isolate tests that intentionally retain or poison process-wide neural owners.
use std::ffi::OsStr;
use std::io::Write;
use std::process::Command;

use pretty_assertions::assert_eq;

const CHILD_TEST_ENV: &str = "HEPTA_SMOLLM_TEST_PROCESS_V1";
const ENTRY_PREFIX: &str = "HEPTA_SMOLLM_ISOLATED_TEST_ENTRY_V1:";

pub(crate) enum Isolation {
    ParentComplete,
    Child,
}

pub(crate) fn isolate_test(full_name: &str) -> Isolation {
    let (_, test_name) = full_name
        .split_once("::")
        .expect("module_path must include the crate prefix");
    assert!(!test_name.is_empty(), "an exact libtest name is required");
    let entry = format!("{ENTRY_PREFIX}{test_name}");

    if let Some(child_test) = std::env::var_os(CHILD_TEST_ENV) {
        assert_eq!(
            child_test.as_os_str(),
            OsStr::new(test_name),
            "an isolated child may enter only its exact test",
        );
        eprintln!("{entry}");
        return Isolation::Child;
    }

    let output = Command::new(std::env::current_exe().expect("current libtest executable"))
        .args([
            "--exact",
            test_name,
            "--include-ignored",
            "--nocapture",
            "--test-threads=1",
        ])
        .env(CHILD_TEST_ENV, test_name)
        .output()
        .expect("run the exact test in an isolated process");

    std::io::stdout()
        .write_all(&output.stdout)
        .expect("forward isolated test stdout");
    std::io::stderr()
        .write_all(&output.stderr)
        .expect("forward isolated test stderr");
    assert!(
        output.status.success(),
        "isolated test {test_name} failed: {}",
        output.status,
    );
    let entries = output
        .stdout
        .split(|byte| *byte == b'\n')
        .chain(output.stderr.split(|byte| *byte == b'\n'))
        .filter(|line| line.starts_with(ENTRY_PREFIX.as_bytes()))
        .collect::<Vec<_>>();
    assert_eq!(
        entries.as_slice(),
        &[entry.as_bytes()],
        "isolated test must report exactly one matching entry",
    );
    Isolation::ParentComplete
}
