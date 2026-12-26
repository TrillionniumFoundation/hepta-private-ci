use super::*;
use crate::elevated_admission_tests::assert_unavailable as assert_elevated_unavailable;
use crate::legacy_admission_tests::snapshot;
use pretty_assertions::assert_eq;

#[test]
fn elevated_non_tty_cmd_refuses_before_env_output_or_exit() {
    let _guard = legacy_process_test_guard();
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let cwd = sandbox_cwd();
        let codex_home = sandbox_home("elevated-non-tty-cmd");
        let permission_profile = PermissionProfile::workspace_write();
        let before = snapshot(codex_home.path()).expect("snapshot elevated home");
        let env_map = HashMap::from([
            (
                "CODEX_ELEVATED_TEST".to_owned(),
                "ELEVATED-ENV-OK".to_owned(),
            ),
            (
                "SPAWN_MARKER".to_owned(),
                codex_home
                    .path()
                    .join("process-started")
                    .display()
                    .to_string(),
            ),
        ]);
        let refused = spawn_windows_sandbox_session_elevated_for_permission_profile(
            &permission_profile,
            workspace_roots_for(cwd.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_string(),
                "/d".to_string(),
                "/c".to_string(),
                "echo %CODEX_ELEVATED_TEST% & echo started>\"%SPAWN_MARKER%\" & exit /b 23"
                    .to_owned(),
            ],
            cwd.as_path(),
            env_map,
            /*proxy_enforced*/ false,
            /*network_proxy_restricting_sid*/ None,
            Some(5_000),
            /*read_roots_override*/ None,
            /*read_roots_include_platform_defaults*/ true,
            /*write_roots_override*/ None,
            &[],
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await;
        assert_elevated_unavailable(refused);
        assert_eq!(
            snapshot(codex_home.path()).expect("read back elevated home"),
            before
        );
    });
}

#[test]
fn legacy_and_elevated_non_tty_refuse_before_cmd_emits_output() {
    let _guard = legacy_process_test_guard();
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let cwd = sandbox_cwd();
        let codex_home = sandbox_home("legacy-non-tty-cmd");
        println!("cmd codex_home={}", codex_home.path().display());
        let permission_profile = PermissionProfile::workspace_write();
        let before = snapshot(codex_home.path()).expect("snapshot legacy home");
        let refused = spawn_windows_sandbox_session_legacy(
            &permission_profile,
            workspace_roots_for(cwd.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_string(),
                "/c".to_string(),
                "echo LEGACY-NONTTY-CMD & echo started>\"%SPAWN_MARKER%\"".to_string(),
            ],
            cwd.as_path(),
            HashMap::from([(
                "SPAWN_MARKER".to_owned(),
                codex_home
                    .path()
                    .join("legacy-process-started.txt")
                    .display()
                    .to_string(),
            )]),
            Some(5_000),
            &[],
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await;
        assert_unavailable(refused);
        assert_eq!(
            snapshot(codex_home.path()).expect("read back legacy home"),
            before
        );
        let refused = spawn_windows_sandbox_session_elevated_for_permission_profile(
            &permission_profile,
            workspace_roots_for(cwd.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_owned(),
                "/c".to_owned(),
                "echo LEGACY-NONTTY-CMD & echo started>\"%SPAWN_MARKER%\"".to_owned(),
            ],
            cwd.as_path(),
            HashMap::from([(
                "SPAWN_MARKER".to_owned(),
                codex_home
                    .path()
                    .join("elevated-process-started.txt")
                    .display()
                    .to_string(),
            )]),
            /*proxy_enforced*/ false,
            /*network_proxy_restricting_sid*/ None,
            Some(5_000),
            /*read_roots_override*/ None,
            /*read_roots_include_platform_defaults*/ true,
            /*write_roots_override*/ None,
            &[],
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await;
        assert_elevated_unavailable(refused);
        assert_eq!(
            snapshot(codex_home.path()).expect("read back elevated home"),
            before
        );
    });
}

#[test]
fn legacy_and_elevated_refuse_before_deleting_owned_roots() {
    let _guard = legacy_process_test_guard();
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        // Keep writable roots out of USERPROFILE exclusions such as AppData.
        let test_root = TempDir::new_in(sandbox_cwd()).expect("create legacy delete test root");
        let codex_home = sandbox_home("legacy-delete-writable-roots");
        let workspace = test_root.path().join("workspace");
        let temp_root = test_root.path().join("temp");
        let tmp_root = test_root.path().join("tmp");
        let outside_root = test_root.path().join("outside");
        for directory in [&workspace, &temp_root, &tmp_root, &outside_root] {
            fs::create_dir_all(directory).expect("create legacy delete test directory");
        }
        let protected_git_dir = workspace.join(".git");
        fs::create_dir(&protected_git_dir).expect("create protected .git directory");

        let workspace_file = workspace.join("workspace-delete.txt");
        let temp_file = temp_root.join("temp-delete.txt");
        let tmp_file = tmp_root.join("tmp-delete.txt");
        let outside_file = outside_root.join("outside-delete.txt");
        fs::write(&workspace_file, "workspace").expect("seed workspace file");
        fs::write(&temp_file, "temp").expect("seed TEMP file");
        fs::write(&tmp_file, "tmp").expect("seed TMP file");
        fs::write(&outside_file, "outside").expect("seed outside file");

        let script = workspace.join("delete-fixtures.cmd");
        fs::write(
            &script,
            concat!(
                "@echo off\r\n",
                "del /f /q \"%WORKSPACE_DELETE%\" 2>&1\r\n",
                "echo delete-workspace-error=%errorlevel%\r\n",
                "del /f /q \"%TEMP_DELETE%\" 2>&1\r\n",
                "echo delete-temp-error=%errorlevel%\r\n",
                "del /f /q \"%TMP_DELETE%\" 2>&1\r\n",
                "echo delete-tmp-error=%errorlevel%\r\n",
                "del /f /q \"%OUTSIDE_DELETE%\" 2>&1\r\n",
                "echo delete-outside-error=%errorlevel%\r\n",
                "rmdir \"%PROTECTED_GIT_DIR%\" 2>&1\r\n",
                "echo delete-protected-error=%errorlevel%\r\n",
                "exit /b 0\r\n",
            ),
        )
        .expect("write delete script");

        let env_map = HashMap::from([
            ("TEMP".to_string(), temp_root.to_string_lossy().into_owned()),
            ("TMP".to_string(), tmp_root.to_string_lossy().into_owned()),
            (
                "WORKSPACE_DELETE".to_string(),
                workspace_file.to_string_lossy().into_owned(),
            ),
            (
                "TEMP_DELETE".to_string(),
                temp_file.to_string_lossy().into_owned(),
            ),
            (
                "TMP_DELETE".to_string(),
                tmp_file.to_string_lossy().into_owned(),
            ),
            (
                "OUTSIDE_DELETE".to_string(),
                outside_file.to_string_lossy().into_owned(),
            ),
            (
                "PROTECTED_GIT_DIR".to_string(),
                protected_git_dir.to_string_lossy().into_owned(),
            ),
        ]);

        let permission_profile = PermissionProfile::workspace_write();
        let before = snapshot(test_root.path()).expect("snapshot delete fixture");
        let home_before = snapshot(codex_home.path()).expect("snapshot legacy home");
        let refused = spawn_windows_sandbox_session_legacy(
            &permission_profile,
            workspace_roots_for(workspace.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_string(),
                "/d".to_string(),
                "/c".to_string(),
                script.display().to_string(),
            ],
            workspace.as_path(),
            env_map.clone(),
            /*timeout_ms*/ Some(5_000),
            &[],
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await;
        assert_unavailable(refused);
        assert_eq!(
            snapshot(test_root.path()).expect("read back delete fixture"),
            before
        );
        assert_eq!(
            snapshot(codex_home.path()).expect("read back legacy home"),
            home_before
        );
        let refused = spawn_windows_sandbox_session_elevated_for_permission_profile(
            &permission_profile,
            workspace_roots_for(workspace.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_owned(),
                "/d".to_owned(),
                "/c".to_owned(),
                script.display().to_string(),
            ],
            workspace.as_path(),
            env_map,
            /*proxy_enforced*/ false,
            /*network_proxy_restricting_sid*/ None,
            /*timeout_ms*/ Some(5_000),
            /*read_roots_override*/ None,
            /*read_roots_include_platform_defaults*/ true,
            /*write_roots_override*/ None,
            &[],
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await;
        assert_elevated_unavailable(refused);
        assert_eq!(
            snapshot(test_root.path()).expect("read back delete fixture after elevated refusal"),
            before
        );
        assert_eq!(
            snapshot(codex_home.path()).expect("read back elevated home"),
            home_before
        );
    });
}
