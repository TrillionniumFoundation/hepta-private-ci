use codex_utils_cargo_bin::cargo_bin;
use codex_utils_cargo_bin::runfiles::Runfiles;
use pretty_assertions::assert_eq;
use std::env;
use std::error::Error;
use std::fs;
use std::io;
use std::process::Command;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

const CONTROL_NAME: &str =
    "manifest_only_runfiles_resolve_the_exact_helper_with_spaces_in_physical_path";
const CHILD_ENV: &str = "CODEX_RUNFILES_SPACES_CONTROL_CHILD";
const SETUP_BINARY: &str = "codex-windows-sandbox-setup";
const PRIMARY_ENV: &str = "CARGO_BIN_EXE_codex-windows-sandbox-setup";
const LOGICAL_PATH: &str = "_main/codex-rs/windows-sandbox-rs/codex-windows-sandbox-setup.exe";
const MISSING_PATH: &str = "_main/codex-rs/windows-sandbox-rs/nonexistent.exe";
const FIXTURE: &[u8] = b"test fixture (never used as a production binary)";

#[test]
fn manifest_only_runfiles_resolve_the_exact_helper_with_spaces_in_physical_path()
-> Result<(), Box<dyn Error>> {
    if env::var_os(CHILD_ENV).is_some() {
        let physical = fs::canonicalize(env::current_dir()?)?
            .join("with spaces")
            .join("codex-windows-sandbox-setup.exe");
        // Exercise the pinned public parser under both Cargo and Bazel. An
        // explicit source repository avoids the Bazel-only compile-time macro.
        let runfiles = Runfiles::create()?;
        assert_eq!(
            runfiles.rlocation_from(LOGICAL_PATH, /*source_repo*/ "_main"),
            Some(physical.clone()),
        );
        assert!(
            runfiles
                .rlocation_from(MISSING_PATH, /*source_repo*/ "_main")
                .is_none()
        );
        assert!(
            runfiles
                .rlocation_from(
                    "codex-windows-sandbox-setup.exe",
                    /*source_repo*/ "_main"
                )
                .is_none()
        );
        assert!(
            runfiles
                .rlocation_from(
                    "_main/codex-rs/windows-sandbox-rs/other-setup.exe.backup",
                    /*source_repo*/ "_main",
                )
                .is_none()
        );
        // Cargo supplies the declared absolute path. Bazel also exercises the
        // production helper's real manifest lookup with its repository identity.
        assert_eq!(cargo_bin(SETUP_BINARY)?, physical);
        assert_eq!(fs::read(&physical)?, FIXTURE);
        return Ok(());
    }

    // Keep the original space-containing file and exact-key assertions, while
    // giving the common runfiles helper an isolated process environment.
    let timestamp = SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos();
    let directory = env::temp_dir().join(format!(
        "codex-runfiles-spaces-{}-{timestamp}",
        std::process::id()
    ));
    fs::create_dir(&directory)?;
    let result = (|| -> Result<(), Box<dyn Error>> {
        let directory = fs::canonicalize(&directory)?;
        let physical_directory = directory.join("with spaces");
        fs::create_dir(&physical_directory)?;
        let physical = physical_directory.join("codex-windows-sandbox-setup.exe");
        fs::write(&physical, FIXTURE)?;
        let manifest = directory.join("MANIFEST");
        fs::write(
            &manifest,
            format!(
                "_main/codex-rs/windows-sandbox-rs/other-setup.exe {}\n{LOGICAL_PATH} {}\n",
                physical.display(),
                physical.display(),
            ),
        )?;

        // Execute this actual test binary, never the inert lookup fixture.
        let mut command = Command::new(env::current_exe()?);
        command
            .args(["--exact", CONTROL_NAME, "--nocapture", "--test-threads=1"])
            .current_dir(&directory);
        for (key, _) in env::vars_os() {
            let Some(name) = key.to_str() else {
                continue;
            };
            if name.starts_with("CARGO_BIN_EXE_")
                || (name.starts_with("CARGO_TARGET_") && name.ends_with("_RUNNER"))
                || matches!(
                    name,
                    "RUNFILES_MANIFEST_ONLY"
                        | "RUNFILES_MANIFEST_FILE"
                        | "RUNFILES_DIR"
                        | "TEST_SRCDIR"
                        | "CARGO_MANIFEST_DIR"
                )
            {
                command.env_remove(key);
            }
        }
        command
            .env(CHILD_ENV, "1")
            .env("RUNFILES_MANIFEST_FILE", &manifest);
        let manifest_resolution = option_env!("REPOSITORY_NAME").is_some();
        if manifest_resolution {
            command
                .env("RUNFILES_MANIFEST_ONLY", "1")
                .env(PRIMARY_ENV, LOGICAL_PATH);
        } else {
            command.env(PRIMARY_ENV, &physical);
        }
        let output = command.output()?;
        if !output.status.success() {
            return Err(io::Error::other(format!(
                "manifest space control failed with {}:\nstdout:\n{}\nstderr:\n{}",
                output.status,
                String::from_utf8_lossy(&output.stdout),
                String::from_utf8_lossy(&output.stderr),
            ))
            .into());
        }
        println!(
            "exact manifest space control passed; declared_manifest_resolution={manifest_resolution}"
        );
        Ok(())
    })();
    let cleanup = fs::remove_dir_all(&directory);
    result?;
    cleanup?;
    Ok(())
}
