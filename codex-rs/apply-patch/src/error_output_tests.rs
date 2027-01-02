use super::AppliedPatchChange;
use super::AppliedPatchDelta;
use super::AppliedPatchFileChange;
use super::ApplyPatchError;
use super::apply_patch;
use codex_exec_server::LOCAL_FS;
use codex_utils_path_uri::PathUri;
use pretty_assertions::assert_eq;
use std::fs;

#[tokio::test]
async fn write_failure_stderr_preserves_the_actual_io_cause() -> anyhow::Result<()> {
    let temp = tempfile::tempdir()?;
    let target = temp.path().join("existing-directory");
    fs::create_dir(&target)?;
    let marker = target.join("marker.txt");
    fs::write(&marker, "unchanged\n")?;
    let cwd = PathUri::from_host_native_path(temp.path())?;
    let target_uri = PathUri::from_host_native_path(&target)?;
    let mut stdout = Vec::new();
    let mut stderr = Vec::new();

    let failure = apply_patch(
        "*** Begin Patch\n*** Add File: existing-directory\n+cannot replace a directory\n*** End Patch",
        &cwd,
        &mut stdout,
        &mut stderr,
        LOCAL_FS.as_ref(),
        /*sandbox*/ None,
    )
    .await
    .expect_err("writing a file over the existing directory must fail");
    let (error, delta) = failure.into_parts();
    let ApplyPatchError::IoError(error) = error else {
        panic!("the physical write failure must retain its I/O error: {error:?}");
    };

    assert_eq!(stdout, Vec::<u8>::new());
    assert_eq!(delta, AppliedPatchDelta::new(Vec::new(), /*exact*/ false));
    assert_eq!(error.context, "I/O error");
    assert!(fs::metadata(&target)?.is_dir());
    assert_eq!(fs::read_to_string(&marker)?, "unchanged\n");
    assert_eq!(
        String::from_utf8(stderr)?,
        format!(
            "Failed to write file {}: {}\n",
            target_uri.inferred_native_path_string(),
            error.source
        )
    );
    Ok(())
}

#[tokio::test]
async fn replacement_failure_preserves_error_and_committed_delta() -> anyhow::Result<()> {
    let temp = tempfile::tempdir()?;
    let original = temp.path().join("original.txt");
    fs::write(&original, "old\n")?;
    let cwd = PathUri::from_host_native_path(temp.path())?;
    let original_uri = PathUri::from_host_native_path(&original)?;
    let original_path = original_uri.inferred_native_path_string();
    let mut stdout = Vec::new();
    let mut stderr = Vec::new();

    let failure = apply_patch(
        "*** Begin Patch\n*** Add File: committed.txt\n+committed\n*** Update File: original.txt\n@@ absent context\n-old\n+new\n*** End Patch",
        &cwd,
        &mut stdout,
        &mut stderr,
        LOCAL_FS.as_ref(),
        /*sandbox*/ None,
    )
    .await
    .expect_err("unmatched context must fail after the preceding add is committed");
    let (error, delta) = failure.into_parts();
    let message = format!("Failed to find context 'absent context' in {original_path}");

    assert_eq!(
        delta,
        AppliedPatchDelta::new(
            vec![AppliedPatchChange {
                path: cwd.join("committed.txt")?,
                change: AppliedPatchFileChange::Add {
                    content: "committed\n".to_string(),
                    overwritten_content: None,
                },
            }],
            /*exact*/ true,
        )
    );
    assert_eq!(
        fs::read_to_string(temp.path().join("committed.txt"))?,
        "committed\n"
    );
    assert_eq!(fs::read_to_string(&original)?, "old\n");
    assert_eq!(stdout, Vec::<u8>::new());
    assert_eq!(String::from_utf8(stderr)?, format!("{message}\n"));
    assert_eq!(error.io_error_kind(), None);
    assert_eq!(error, ApplyPatchError::ComputeReplacements(message));
    Ok(())
}

#[tokio::test]
async fn read_failure_preserves_io_kind_and_committed_delta() -> anyhow::Result<()> {
    let temp = tempfile::tempdir()?;
    let cwd = PathUri::from_host_native_path(temp.path())?;
    let missing_uri = cwd.join("missing.txt")?;
    let missing_path = missing_uri.inferred_native_path_string();
    let mut stdout = Vec::new();
    let mut stderr = Vec::new();

    let failure = apply_patch(
        "*** Begin Patch\n*** Add File: committed.txt\n+committed\n*** Update File: missing.txt\n@@\n-old\n+new\n*** End Patch",
        &cwd,
        &mut stdout,
        &mut stderr,
        LOCAL_FS.as_ref(),
        /*sandbox*/ None,
    )
    .await
    .expect_err("a missing update target must fail after the preceding add is committed");
    let (error, delta) = failure.into_parts();

    assert_eq!(
        delta,
        AppliedPatchDelta::new(
            vec![AppliedPatchChange {
                path: cwd.join("committed.txt")?,
                change: AppliedPatchFileChange::Add {
                    content: "committed\n".to_string(),
                    overwritten_content: None,
                },
            }],
            /*exact*/ true,
        )
    );
    assert_eq!(
        fs::read_to_string(temp.path().join("committed.txt"))?,
        "committed\n"
    );
    assert!(!temp.path().join("missing.txt").exists());
    assert_eq!(stdout, Vec::<u8>::new());
    assert_eq!(error.io_error_kind(), Some(std::io::ErrorKind::NotFound));
    let ApplyPatchError::IoError(error) = error else {
        panic!("a failed filesystem read must retain its I/O error: {error:?}");
    };
    assert_eq!(error.source.kind(), std::io::ErrorKind::NotFound);
    assert_eq!(
        error.context,
        format!("Failed to read file to update {missing_path}")
    );
    assert_eq!(String::from_utf8(stderr)?, format!("{error}\n"));
    Ok(())
}
