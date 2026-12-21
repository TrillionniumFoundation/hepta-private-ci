// This executable is a controlled integration-test fixture. It does not
// register a production service or admit work.
#[cfg(unix)]
#[path = "../../tests/support/paired_fixture.rs"]
mod paired_fixture;

#[cfg(unix)]
fn main() {
    assert!(
        std::env::args_os().skip(1).eq([
            "--exact",
            "paired_child_process",
            "--ignored",
            "--nocapture",
        ]
        .into_iter()
        .map(std::ffi::OsString::from)),
        "paired fixture requires its exact controlled child arguments"
    );
    let result = if std::env::var_os("HEPTA_MATRIXD_CONTROL_SOCKET").is_some() {
        paired_fixture::run_matrix_child()
    } else {
        paired_fixture::run_agent_child()
    };
    if let Err(error) = result {
        panic!("paired child failed: {error:#}");
    }
}

#[cfg(not(unix))]
fn main() {
    panic!("paired process fixtures require Unix");
}
