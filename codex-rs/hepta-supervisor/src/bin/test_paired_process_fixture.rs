//! Controlled child executable for the native supervisor pair tests.

#[cfg(unix)]
#[path = "test_paired_process_fixture/unix.rs"]
mod paired_fixture;

#[cfg(unix)]
fn main() -> anyhow::Result<()> {
    paired_fixture::run()
}

#[cfg(not(unix))]
fn main() -> Result<(), &'static str> {
    Err("the controlled supervisor pair fixture requires Unix sockets")
}
