//! Real libtest cases used by the native workspace launcher contract.

use std::io::Write;

#[test]
fn keep() {}

#[test]
fn substring_target() {}

#[test]
fn alternate() {}

#[test]
#[ignore = "the launcher must preserve libtest's ignored default"]
fn ignored_case() {}

#[test]
fn fail_on_env() {
    if std::env::var_os("CODEX_LAUNCHER_FORCE_NEGATIVE_EXIT").is_some() {
        writeln!(std::io::stderr().lock(), "INTENTIONAL_NEGATIVE_EXIT").expect("write exit marker");
        std::process::exit(/*code*/ -1);
    }
    assert!(
        std::env::var_os("CODEX_LAUNCHER_FORCE_FAILURE").is_none(),
        "INTENTIONAL_TEST_FAILURE"
    );
}
