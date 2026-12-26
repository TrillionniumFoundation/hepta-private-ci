//! Private native child fixture for the supervisor paired-process tests.

#[cfg(unix)]
mod paired_fixture_support;

#[cfg(unix)]
fn main() -> anyhow::Result<()> {
    anyhow::ensure!(
        std::env::args_os()
            .skip(1)
            .eq(std::iter::once(std::ffi::OsString::from(
                "--paired-process-fixture"
            ))),
        "this binary is only a paired-process integration-test fixture"
    );
    paired_fixture_support::run()
}

#[cfg(not(unix))]
fn main() -> anyhow::Result<()> {
    anyhow::bail!("the paired-process integration-test fixture requires Unix")
}
