use std::ffi::OsStr;
#[cfg(feature = "hia-native")]
use std::fmt;
use std::path::Path;

#[cfg(any(not(feature = "hia-native"), test))]
use super::APPLY_PATCH_ARG0;
#[cfg(all(unix, any(not(feature = "hia-native"), test)))]
use super::EXECVE_WRAPPER_ARG0;
#[cfg(any(not(feature = "hia-native"), test))]
use super::MISSPELLED_APPLY_PATCH_ARG0;
#[cfg(any(not(feature = "hia-native"), test))]
use codex_apply_patch::CODEX_CORE_APPLY_PATCH_ARG1;
#[cfg(all(unix, any(not(feature = "hia-native"), test)))]
use codex_exec_server::CODEX_ARG0_EXEC_HELPER_ARG1;
#[cfg(any(not(feature = "hia-native"), test))]
use codex_exec_server::CODEX_FS_HELPER_ARG1;
#[cfg(any(not(feature = "hia-native"), test))]
use codex_sandboxing::landlock::CODEX_LINUX_SANDBOX_ARG0;
#[cfg(all(target_os = "windows", any(not(feature = "hia-native"), test)))]
use codex_windows_sandbox::CODEX_WINDOWS_SANDBOX_ARG1;

/// Startup routes shared by the Rust implementation and the checked HIA ABI.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum DispatchRoute {
    Regular,
    #[cfg(unix)]
    ExecveWrapper,
    LinuxSandbox,
    ApplyPatchAlias,
    #[cfg(unix)]
    ExecHelper,
    FsHelper,
    #[cfg(target_os = "windows")]
    WindowsSandbox,
    ApplyPatchArgument,
}

#[cfg(not(feature = "hia-native"))]
pub(super) type DispatchError = std::convert::Infallible;

#[cfg(feature = "hia-native")]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum DispatchError {
    FrameTooLarge,
    Native(codex_utils_hia_native::NativeAbiError),
    InvalidOutputLength(u32),
    UnsupportedVersion(u32),
    UnavailableRoute(u32),
}

#[cfg(feature = "hia-native")]
impl fmt::Display for DispatchError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::FrameTooLarge => {
                formatter.write_str("argument frame exceeds the HIA borrowed-buffer limit")
            }
            Self::Native(error) => fmt::Display::fmt(error, formatter),
            Self::InvalidOutputLength(length) => {
                write!(
                    formatter,
                    "HIA argument dispatch returned invalid output length {length}"
                )
            }
            Self::UnsupportedVersion(version) => {
                write!(
                    formatter,
                    "HIA argument dispatch returned unsupported version {version}"
                )
            }
            Self::UnavailableRoute(route) => {
                write!(
                    formatter,
                    "HIA argument dispatch returned unavailable route {route}"
                )
            }
        }
    }
}

pub(super) fn select(argv0: &OsStr, argv1: &OsStr) -> Result<DispatchRoute, DispatchError> {
    // Keep the original basename and invalid-UTF-8 behavior at the OS boundary.
    let exe_name = Path::new(argv0)
        .file_name()
        .and_then(OsStr::to_str)
        .unwrap_or("");

    #[cfg(feature = "hia-native")]
    {
        select_native(exe_name.as_bytes(), argv1.as_encoded_bytes())
    }
    #[cfg(not(feature = "hia-native"))]
    {
        Ok(select_rust(exe_name, argv1))
    }
}

#[cfg(any(not(feature = "hia-native"), test))]
fn select_rust(exe_name: &str, argv1: &OsStr) -> DispatchRoute {
    #[cfg(unix)]
    if exe_name == EXECVE_WRAPPER_ARG0 {
        return DispatchRoute::ExecveWrapper;
    }
    if exe_name == CODEX_LINUX_SANDBOX_ARG0 {
        return DispatchRoute::LinuxSandbox;
    }
    if exe_name == APPLY_PATCH_ARG0 || exe_name == MISSPELLED_APPLY_PATCH_ARG0 {
        return DispatchRoute::ApplyPatchAlias;
    }
    #[cfg(unix)]
    if argv1 == CODEX_ARG0_EXEC_HELPER_ARG1 {
        return DispatchRoute::ExecHelper;
    }
    if argv1 == CODEX_FS_HELPER_ARG1 {
        return DispatchRoute::FsHelper;
    }
    #[cfg(target_os = "windows")]
    if argv1 == CODEX_WINDOWS_SANDBOX_ARG1 {
        return DispatchRoute::WindowsSandbox;
    }
    if argv1 == CODEX_CORE_APPLY_PATCH_ARG1 {
        return DispatchRoute::ApplyPatchArgument;
    }
    DispatchRoute::Regular
}

#[cfg(feature = "hia-native")]
const ABI_VERSION: u32 = 1;
#[cfg(feature = "hia-native")]
const MAX_SOURCE_BYTES: usize = 1024 * 1024;
#[cfg(feature = "hia-native")]
const HEADER_BYTES: usize = 4 * std::mem::size_of::<u32>();
#[cfg(feature = "hia-native")]
const OUTPUT_BYTES: usize = 2 * std::mem::size_of::<u32>();

#[cfg(feature = "hia-native")]
fn select_native(argv0: &[u8], argv1: &[u8]) -> Result<DispatchRoute, DispatchError> {
    let argv0_len = u32::try_from(argv0.len()).map_err(|_| DispatchError::FrameTooLarge)?;
    let argv1_len = u32::try_from(argv1.len()).map_err(|_| DispatchError::FrameTooLarge)?;
    let source_len = HEADER_BYTES
        .checked_add(argv0.len())
        .and_then(|len| len.checked_add(argv1.len()))
        .filter(|len| *len <= MAX_SOURCE_BYTES)
        .ok_or(DispatchError::FrameTooLarge)?;
    let platform_flags = if cfg!(unix) {
        1_u32
    } else if cfg!(target_os = "windows") {
        2_u32
    } else {
        0_u32
    };
    let mut source = Vec::with_capacity(source_len);
    for field in [ABI_VERSION, platform_flags, argv0_len, argv1_len] {
        source.extend_from_slice(&field.to_le_bytes());
    }
    source.extend_from_slice(argv0);
    source.extend_from_slice(argv1);

    let mut output = [0_u8; OUTPUT_BYTES];
    let produced = codex_utils_hia_native::arg0_dispatch(&source, &mut output, &mut [])
        .map_err(DispatchError::Native)?;
    decode_native_result(produced, &output)
}

#[cfg(feature = "hia-native")]
fn decode_native_result(
    produced: u32,
    output: &[u8; OUTPUT_BYTES],
) -> Result<DispatchRoute, DispatchError> {
    if produced != OUTPUT_BYTES as u32 {
        return Err(DispatchError::InvalidOutputLength(produced));
    }
    let version = u32::from_le_bytes([output[0], output[1], output[2], output[3]]);
    if version != ABI_VERSION {
        return Err(DispatchError::UnsupportedVersion(version));
    }
    let route = u32::from_le_bytes([output[4], output[5], output[6], output[7]]);
    match route {
        0 => Ok(DispatchRoute::Regular),
        #[cfg(unix)]
        1 => Ok(DispatchRoute::ExecveWrapper),
        2 => Ok(DispatchRoute::LinuxSandbox),
        3 => Ok(DispatchRoute::ApplyPatchAlias),
        #[cfg(unix)]
        4 => Ok(DispatchRoute::ExecHelper),
        5 => Ok(DispatchRoute::FsHelper),
        #[cfg(target_os = "windows")]
        6 => Ok(DispatchRoute::WindowsSandbox),
        7 => Ok(DispatchRoute::ApplyPatchArgument),
        _ => Err(DispatchError::UnavailableRoute(route)),
    }
}

#[cfg(test)]
#[path = "dispatch_tests.rs"]
mod tests;
