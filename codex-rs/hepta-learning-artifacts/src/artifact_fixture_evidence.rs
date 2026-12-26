//! Test-only completion records for the two existing process parent fixtures.
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::process::ExitStatus;
use std::process::Output;

use super::FixtureValue;
use codex_hepta_types::Digest32;

const PREFIX_ENV: &str = "HEPTA_ARTIFACT_FIXTURE_REPORT_PREFIX";

fn record(name: &str, executable: &Path, fields: &str) {
    let Some(mut prefix) = std::env::var_os(PREFIX_ENV) else {
        return;
    };
    assert!(matches!(name, "owner-host" | "sharded-cold"));
    prefix.push(format!("-{name}.json"));
    let path = PathBuf::from(prefix);
    assert!(path.is_absolute());
    let digest = Digest32::of_reader(
        File::open(executable).fixture("executed fixture binary"),
        /*maximum_bytes*/ u64::MAX,
    )
    .fixture("fixture binary digest");
    let body = format!(
        "{{\"schema\":\"codex.hia.artifact-child-completion.v1\",\"name\":\"{name}\",\"binary_sha256\":\"{digest}\",{fields}}}\n"
    );
    let mut options = OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(/*mode*/ 0o600);
    }
    let mut file = options.open(path).fixture("fresh child completion record");
    file.write_all(body.as_bytes())
        .fixture("write child completion");
    file.sync_all().fixture("sync child completion");
}

pub(crate) fn owner_stage(
    stage: &str,
    child_pid: u32,
    status: ExitStatus,
    marker: &[u8],
    recovered_phase: u8,
) -> String {
    #[cfg(unix)]
    let signal = {
        use std::os::unix::process::ExitStatusExt;
        status.signal().unwrap_or(0)
    };
    #[cfg(not(unix))]
    let signal = 0;
    let marker_sha256 = Digest32::of_bytes(marker);
    format!(
        "{{\"stage\":\"{stage}\",\"child_pid\":{child_pid},\"exit_success\":{},\"signal\":{signal},\"marker_sha256\":\"{marker_sha256}\",\"recovered_phase\":{recovered_phase}}}",
        status.success(),
    )
}

pub(crate) fn owner_host(executable: &Path, observations: &[String]) {
    record(
        "owner-host",
        executable,
        &format!("\"stages\":[{}]", observations.join(",")),
    );
}

pub(crate) fn sharded_cold(executable: &Path, child_pid: u32, output: &Output) {
    let success = output.status.success();
    let code = output.status.code().unwrap_or(-1);
    let marker_seen = String::from_utf8_lossy(&output.stdout).contains("COLD_OWNER_ACK_RECHECKED");
    let stdout_sha256 = Digest32::of_bytes(&output.stdout);
    let stdout_hex: String = output
        .stdout
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    record(
        "sharded-cold",
        executable,
        &format!(
            "\"child_pid\":{child_pid},\"exit_success\":{success},\"exit_code\":{code},\"marker_seen\":{marker_seen},\"stdout_sha256\":\"{stdout_sha256}\",\"stdout_hex\":\"{stdout_hex}\""
        ),
    );
}
