use super::DEV_BUILD_VERSION_SENTINEL;
use super::RESOURCES_DIRNAME;
use super::bundled_executable_path_for_exe;
use anyhow::Result;
use pretty_assertions::assert_eq;
use std::fs;

#[test]
fn cargo_test_executable_resolves_both_original_profile_helpers() -> Result<()> {
    let fixture = tempfile::tempdir()?;
    let profile = fixture.path().join("ci-test");
    let deps = profile.join("deps");
    fs::create_dir_all(&deps)?;
    let exe = deps.join("codex_windows_sandbox-test.exe");
    fs::write(&exe, b"test executable")?;
    let mut actual = Vec::new();
    let mut expected = Vec::new();
    for name in [
        "codex-command-runner.exe",
        "codex-windows-sandbox-setup.exe",
    ] {
        let helper = profile.join(name);
        fs::write(&helper, name.as_bytes())?;
        actual.push(bundled_executable_path_for_exe(&exe, name));
        expected.push((env!("CARGO_PKG_VERSION") == DEV_BUILD_VERSION_SENTINEL).then_some(helper));
    }
    assert_eq!(actual, expected);
    Ok(())
}

#[test]
fn cargo_profile_fallback_preserves_existing_helper_precedence() -> Result<()> {
    let fixture = tempfile::tempdir()?;
    let deps = fixture.path().join("ci-test/deps");
    let resources = deps.join(RESOURCES_DIRNAME);
    fs::create_dir_all(&resources)?;
    let exe = deps.join("owner-tests.exe");
    let name = "codex-command-runner.exe";
    let sibling = deps.join(name);
    let resource = resources.join(name);
    let profile = fixture.path().join("ci-test").join(name);
    fs::write(&exe, b"test executable")?;
    fs::write(&sibling, b"direct")?;
    fs::write(&resource, b"resource")?;
    fs::write(&profile, b"profile")?;
    let first = bundled_executable_path_for_exe(&exe, name);
    fs::remove_file(&sibling)?;
    let second = bundled_executable_path_for_exe(&exe, name);
    fs::remove_file(&resource)?;
    let third = bundled_executable_path_for_exe(&exe, name);
    assert_eq!(
        (first, second, third),
        (
            Some(sibling),
            Some(resource),
            (env!("CARGO_PKG_VERSION") == DEV_BUILD_VERSION_SENTINEL).then_some(profile)
        )
    );
    Ok(())
}

#[test]
fn cargo_profile_fallback_rejects_unrelated_parent_and_directory_helpers() -> Result<()> {
    let fixture = tempfile::tempdir()?;
    let unrelated = fixture.path().join("unrelated");
    let deps = fixture.path().join("deps");
    fs::create_dir_all(&unrelated)?;
    fs::create_dir_all(&deps)?;
    let name = "codex-command-runner.exe";
    let helper = fixture.path().join(name);
    fs::write(&helper, b"parent")?;
    let exe = unrelated.join("owner-tests.exe");
    fs::write(&exe, b"test executable")?;
    let unrelated_result = bundled_executable_path_for_exe(&exe, name);
    let exe = deps.join("owner-tests.exe");
    fs::write(&exe, b"test executable")?;
    fs::remove_file(&helper)?;
    let missing_result = bundled_executable_path_for_exe(&exe, name);
    fs::create_dir(&helper)?;
    let directory_result = bundled_executable_path_for_exe(&exe, name);
    assert_eq!(
        (unrelated_result, missing_result, directory_result),
        (None, None, None)
    );
    Ok(())
}

#[test]
fn cargo_profile_helper_lookup_follows_the_original_executable_junction() -> Result<()> {
    let fixture = tempfile::tempdir()?;
    let profile = fixture.path().join("ci-test");
    let deps = profile.join("deps");
    fs::create_dir_all(&deps)?;
    let name = "codex-command-runner.exe";
    let helper = profile.join(name);
    fs::write(&helper, b"profile helper")?;
    fs::write(deps.join("owner-tests.exe"), b"test executable")?;
    let junction = fixture.path().join("test-link");
    let output = std::process::Command::new("cmd")
        .args(["/c", "mklink", "/J"])
        .arg(&junction)
        .arg(&deps)
        .output()?;
    assert!(
        output.status.success(),
        "junction creation failed: {output:?}"
    );
    assert_eq!(
        bundled_executable_path_for_exe(&junction.join("owner-tests.exe"), name),
        (env!("CARGO_PKG_VERSION") == DEV_BUILD_VERSION_SENTINEL)
            .then_some(dunce::canonicalize(helper)?)
    );
    Ok(())
}
