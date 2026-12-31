use super::DispatchRoute;
use super::select;
use std::ffi::OsStr;
use std::ffi::OsString;
use std::path::Path;

use codex_apply_patch::CODEX_CORE_APPLY_PATCH_ARG1;
#[cfg(unix)]
use codex_exec_server::CODEX_ARG0_EXEC_HELPER_ARG1;
use codex_exec_server::CODEX_FS_HELPER_ARG1;
use codex_sandboxing::landlock::CODEX_LINUX_SANDBOX_ARG0;
#[cfg(target_os = "windows")]
use codex_windows_sandbox::CODEX_WINDOWS_SANDBOX_ARG1;
use pretty_assertions::assert_eq;

const ALL_HIDDEN_FLAGS: [&str; 6] = [
    "",
    "ordinary-argument",
    "--codex-run-as-arg0-exec-helper",
    "--codex-run-as-fs-helper",
    "--run-as-windows-sandbox",
    "--codex-run-as-apply-patch",
];

#[test]
fn basename_aliases_take_precedence_over_hidden_flags() {
    let aliases = [
        ("apply_patch", DispatchRoute::ApplyPatchAlias),
        ("applypatch", DispatchRoute::ApplyPatchAlias),
        (CODEX_LINUX_SANDBOX_ARG0, DispatchRoute::LinuxSandbox),
        #[cfg(unix)]
        ("codex-execve-wrapper", DispatchRoute::ExecveWrapper),
    ];
    for (alias, expected) in aliases {
        for argv1 in ALL_HIDDEN_FLAGS {
            let argv0 = Path::new("parent").join(alias);
            assert_eq!(select(argv0.as_os_str(), OsStr::new(argv1)), Ok(expected));
        }
    }
}

#[test]
fn hidden_flags_are_exact_and_platform_scoped() {
    let cases = [
        (CODEX_FS_HELPER_ARG1, DispatchRoute::FsHelper),
        (
            CODEX_CORE_APPLY_PATCH_ARG1,
            DispatchRoute::ApplyPatchArgument,
        ),
        #[cfg(unix)]
        (CODEX_ARG0_EXEC_HELPER_ARG1, DispatchRoute::ExecHelper),
        #[cfg(target_os = "windows")]
        (CODEX_WINDOWS_SANDBOX_ARG1, DispatchRoute::WindowsSandbox),
    ];
    for (flag, expected) in cases {
        assert_eq!(select(OsStr::new("codex"), OsStr::new(flag)), Ok(expected));
        for near_match in [
            format!("x{flag}"),
            format!("{flag}x"),
            format!("{flag}=value"),
            flag.to_ascii_uppercase(),
        ] {
            assert_eq!(
                select(OsStr::new("codex"), OsStr::new(&near_match)),
                Ok(DispatchRoute::Regular),
            );
        }
    }
    #[cfg(not(unix))]
    assert_eq!(
        select(
            OsStr::new("codex"),
            OsStr::new("--codex-run-as-arg0-exec-helper")
        ),
        Ok(DispatchRoute::Regular),
    );
    #[cfg(not(target_os = "windows"))]
    assert_eq!(
        select(OsStr::new("codex"), OsStr::new("--run-as-windows-sandbox")),
        Ok(DispatchRoute::Regular),
    );
}

#[test]
fn ordinary_names_and_partial_aliases_keep_the_regular_cli() {
    for argv0 in [
        "",
        "codex",
        "apply_patch.exe",
        "apply_patch.bat",
        "APPLY_PATCH",
        "prefixapply_patch",
        "applypatch-suffix",
        "codex-linux-sandbox.exe",
        "codex-execve-wrapper-extra",
    ] {
        assert_eq!(
            select(OsStr::new(argv0), OsStr::new("ordinary-argument")),
            Ok(DispatchRoute::Regular),
        );
        assert_eq!(
            select(OsStr::new(argv0), OsStr::new(CODEX_FS_HELPER_ARG1)),
            Ok(DispatchRoute::FsHelper),
        );
    }
}

#[cfg(unix)]
#[test]
fn invalid_utf8_preserves_os_argument_semantics() {
    use std::os::unix::ffi::OsStringExt;

    let invalid = OsString::from_vec(vec![0xff]);
    assert_eq!(
        select(&invalid, OsStr::new(CODEX_FS_HELPER_ARG1)),
        Ok(DispatchRoute::FsHelper),
    );
    assert_eq!(
        select(OsStr::new("codex"), &invalid),
        Ok(DispatchRoute::Regular),
    );
    assert_eq!(
        select(OsStr::new("apply_patch"), &invalid),
        Ok(DispatchRoute::ApplyPatchAlias),
    );
    let invalid_parent = OsString::from_vec([b"\xff/".as_slice(), b"apply_patch"].concat());
    assert_eq!(
        select(&invalid_parent, OsStr::new(CODEX_FS_HELPER_ARG1)),
        Ok(DispatchRoute::ApplyPatchAlias),
    );
    let invalid_basename = OsString::from_vec([b"apply_patch".as_slice(), b"\xff"].concat());
    assert_eq!(
        select(&invalid_basename, OsStr::new(CODEX_FS_HELPER_ARG1)),
        Ok(DispatchRoute::FsHelper),
    );
    let invalid_flag = OsString::from_vec([CODEX_FS_HELPER_ARG1.as_bytes(), b"\xff"].concat());
    assert_eq!(
        select(OsStr::new("codex"), &invalid_flag),
        Ok(DispatchRoute::Regular),
    );
}

#[cfg(target_os = "windows")]
#[test]
fn unpaired_utf16_preserves_os_argument_semantics() {
    use std::os::windows::ffi::OsStringExt;

    let invalid = OsString::from_wide(&[0xd800]);
    assert_eq!(
        select(&invalid, OsStr::new(CODEX_FS_HELPER_ARG1)),
        Ok(DispatchRoute::FsHelper),
    );
    assert_eq!(
        select(OsStr::new("codex"), &invalid),
        Ok(DispatchRoute::Regular),
    );
    assert_eq!(
        select(OsStr::new("apply_patch"), &invalid),
        Ok(DispatchRoute::ApplyPatchAlias),
    );
}

#[cfg(feature = "hia-native")]
#[test]
fn native_routes_match_rust_dispatch_for_all_input_classes() {
    let mut argv0s = [
        "",
        "codex",
        "apply_patch",
        "applypatch",
        "codex-linux-sandbox",
        "codex-execve-wrapper",
        "apply_patch.exe",
        "APPLY_PATCH",
    ]
    .into_iter()
    .map(OsString::from)
    .collect::<Vec<_>>();
    argv0s.push(Path::new("parent").join("apply_patch").into_os_string());
    let mut argv1s = ALL_HIDDEN_FLAGS
        .into_iter()
        .map(OsString::from)
        .collect::<Vec<_>>();
    for flag in ALL_HIDDEN_FLAGS {
        argv1s.push(OsString::from(format!("{flag}suffix")));
        argv1s.push(OsString::from(format!("prefix{flag}")));
    }
    #[cfg(unix)]
    {
        use std::os::unix::ffi::OsStringExt;

        argv0s.push(OsString::from_vec(vec![0xff]));
        argv1s.push(OsString::from_vec(vec![0xff]));
    }
    for argv0 in argv0s {
        let exe_name = Path::new(&argv0)
            .file_name()
            .and_then(OsStr::to_str)
            .unwrap_or("");
        for argv1 in &argv1s {
            assert_eq!(
                select(&argv0, argv1),
                Ok(super::select_rust(exe_name, argv1)),
            );
        }
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn native_output_requires_exact_version_size_and_available_route() {
    let valid = [1, 0, 0, 0, 0, 0, 0, 0];
    assert_eq!(
        super::decode_native_result(/*produced*/ 8, &valid),
        Ok(DispatchRoute::Regular),
    );
    for produced in [0, 1, 7, 9, u32::MAX] {
        assert_eq!(
            super::decode_native_result(produced, &valid),
            Err(super::DispatchError::InvalidOutputLength(produced)),
        );
    }
    for output in [
        [0, 0, 0, 0, 0, 0, 0, 0],
        [2, 0, 0, 0, 0, 0, 0, 0],
        [1, 0, 0, 0, 8, 0, 0, 0],
        [1, 0, 0, 0, 255, 255, 255, 255],
    ] {
        assert!(super::decode_native_result(/*produced*/ 8, &output).is_err());
    }
    #[cfg(not(unix))]
    for route in [1, 4] {
        assert!(
            super::decode_native_result(/*produced*/ 8, &[1, 0, 0, 0, route, 0, 0, 0]).is_err()
        );
    }
    #[cfg(not(target_os = "windows"))]
    assert!(super::decode_native_result(/*produced*/ 8, &[1, 0, 0, 0, 6, 0, 0, 0]).is_err());
}
