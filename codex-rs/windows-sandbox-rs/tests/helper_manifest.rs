#![cfg(target_os = "windows")]

use anyhow::Context;
use anyhow::Result;
use std::io;
use std::os::windows::ffi::OsStrExt;
use std::path::Path;
use windows_sys::Win32::Foundation::FreeLibrary;
use windows_sys::Win32::System::LibraryLoader::FindResourceW;
use windows_sys::Win32::System::LibraryLoader::LOAD_LIBRARY_AS_DATAFILE;
use windows_sys::Win32::System::LibraryLoader::LOAD_LIBRARY_AS_IMAGE_RESOURCE;
use windows_sys::Win32::System::LibraryLoader::LoadLibraryExW;
use windows_sys::Win32::System::LibraryLoader::LoadResource;
use windows_sys::Win32::System::LibraryLoader::LockResource;
use windows_sys::Win32::System::LibraryLoader::SizeofResource;
use windows_sys::Win32::UI::WindowsAndMessaging::CREATEPROCESS_MANIFEST_RESOURCE_ID;
use windows_sys::Win32::UI::WindowsAndMessaging::RT_MANIFEST;

const MAX_RUNFILES_MANIFEST_BYTES: u64 = 32 * 1024 * 1024;

fn validate_runfiles_manifest(manifest_path: &Path) -> Result<()> {
    let metadata = std::fs::metadata(manifest_path)
        .with_context(|| format!("read Bazel runfiles manifest {}", manifest_path.display()))?;
    anyhow::ensure!(
        metadata.is_file() && metadata.len() <= MAX_RUNFILES_MANIFEST_BYTES,
        "runfiles manifest is missing, nonregular or exceeds its bound"
    );
    Ok(())
}

/// The setup executable must expose an asInvoker manifest through the Windows resource API.
#[test]
fn setup_helper_embeds_as_invoker_manifest() -> Result<()> {
    if codex_utils_cargo_bin::runfiles_available() {
        let manifest_path = std::env::var_os("RUNFILES_MANIFEST_FILE")
            .context("Bazel setup helper requires RUNFILES_MANIFEST_FILE")?;
        validate_runfiles_manifest(Path::new(&manifest_path))?;
    }
    let setup_executable = codex_utils_cargo_bin::cargo_bin("codex-windows-sandbox-setup")
        .context("locate the Windows sandbox setup executable")?;
    let setup_metadata = std::fs::metadata(&setup_executable)
        .with_context(|| format!("find setup helper {}", setup_executable.display()))?;
    anyhow::ensure!(
        setup_executable.is_absolute() && setup_metadata.is_file(),
        "declared helper runfile is not an existing absolute regular file: {}",
        setup_executable.display()
    );
    let setup_path = setup_executable
        .as_os_str()
        .encode_wide()
        .chain(std::iter::once(0))
        .collect::<Vec<_>>();
    let module = unsafe {
        LoadLibraryExW(
            setup_path.as_ptr(),
            /*hfile*/ 0,
            LOAD_LIBRARY_AS_DATAFILE | LOAD_LIBRARY_AS_IMAGE_RESOURCE,
        )
    };
    if module == 0 {
        return Err(io::Error::last_os_error())
            .with_context(|| format!("load setup helper {}", setup_executable.display()));
    }

    let resource = unsafe {
        FindResourceW(
            module,
            std::ptr::without_provenance(CREATEPROCESS_MANIFEST_RESOURCE_ID as usize),
            std::ptr::without_provenance(RT_MANIFEST as usize),
        )
    };
    if resource == 0 {
        return Err(io::Error::last_os_error()).context("find numeric RT_MANIFEST resource ID 1");
    }

    let resource_size = unsafe { SizeofResource(module, resource) };
    let loaded_resource = unsafe { LoadResource(module, resource) };
    if loaded_resource.is_null() {
        return Err(io::Error::last_os_error()).context("load setup helper manifest resource");
    }
    let resource_data = unsafe { LockResource(loaded_resource) };
    if resource_data.is_null() {
        return Err(io::Error::last_os_error()).context("read setup helper manifest resource");
    }
    let manifest_bytes =
        unsafe { std::slice::from_raw_parts(resource_data.cast::<u8>(), resource_size as usize) };
    let manifest = std::str::from_utf8(manifest_bytes).context("decode setup helper manifest")?;
    assert!(
        manifest.contains("requestedExecutionLevel level=\"asInvoker\""),
        "setup helper manifest does not request asInvoker: {manifest}",
    );
    assert!(
        manifest.contains("uiAccess=\"false\""),
        "setup helper manifest does not disable UI access: {manifest}",
    );

    if unsafe { FreeLibrary(module) } == 0 {
        return Err(io::Error::last_os_error()).context("unload setup helper resource module");
    }

    Ok(())
}

#[test]
fn runfiles_manifest_admission_accepts_small_and_exact_bound_regular_files() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let manifest_path = directory.path().join("MANIFEST");
    std::fs::write(
        &manifest_path,
        "_main/setup.exe C:/sandbox tools/setup.exe\n",
    )?;
    validate_runfiles_manifest(&manifest_path)?;

    std::fs::OpenOptions::new()
        .write(true)
        .open(&manifest_path)?
        .set_len(MAX_RUNFILES_MANIFEST_BYTES)?;
    validate_runfiles_manifest(&manifest_path)?;
    Ok(())
}

#[test]
fn runfiles_manifest_admission_rejects_a_file_larger_than_the_bound() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let manifest_path = directory.path().join("MANIFEST");
    std::fs::File::create(&manifest_path)?.set_len(MAX_RUNFILES_MANIFEST_BYTES + 1)?;

    let error = validate_runfiles_manifest(&manifest_path)
        .expect_err("an oversized manifest must fail before canonical parsing");
    assert_eq!(
        error.to_string(),
        "runfiles manifest is missing, nonregular or exceeds its bound"
    );
    Ok(())
}

#[test]
fn runfiles_manifest_admission_rejects_a_directory() -> Result<()> {
    let directory = tempfile::tempdir()?;

    let error = validate_runfiles_manifest(directory.path())
        .expect_err("a nonregular manifest must fail before canonical parsing");
    assert_eq!(
        error.to_string(),
        "runfiles manifest is missing, nonregular or exceeds its bound"
    );
    Ok(())
}
