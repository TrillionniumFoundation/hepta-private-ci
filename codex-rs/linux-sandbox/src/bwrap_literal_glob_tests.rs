use super::MAX_UNREADABLE_GLOB_MATCHES;
use super::create_filesystem_args;
use super::expand_unreadable_globs_with_ripgrep;
use codex_protocol::protocol::FileSystemAccessMode;
use codex_protocol::protocol::FileSystemPath;
use codex_protocol::protocol::FileSystemSandboxEntry;
use codex_protocol::protocol::FileSystemSandboxPolicy;
use codex_protocol::protocol::FileSystemSpecialPath;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use std::fs;
use std::os::unix::fs::symlink;
use std::path::Path;
use tempfile::TempDir;

fn literal_deny_policy(path: &Path) -> FileSystemSandboxPolicy {
    FileSystemSandboxPolicy::restricted(vec![
        FileSystemSandboxEntry::new(
            FileSystemPath::Special {
                value: FileSystemSpecialPath::Root,
            },
            FileSystemAccessMode::Read,
        ),
        FileSystemSandboxEntry::new(
            FileSystemPath::GlobPattern {
                pattern: path.to_string_lossy().into_owned(),
            },
            FileSystemAccessMode::Deny,
        ),
    ])
}

#[test]
fn literal_glob_masks_only_the_exact_file() {
    let temp = TempDir::new().expect("temp dir");
    let secret = temp.path().join("secret.env");
    let other = temp.path().join("nested/secret.env");
    fs::create_dir(other.parent().expect("parent")).expect("nested dir");
    fs::write(&secret, "secret").expect("secret file");
    fs::write(&other, "other").expect("unrelated same basename");

    let policy = literal_deny_policy(&secret);
    for max_depth in [None, Some(0)] {
        let args = create_filesystem_args(&policy, temp.path(), max_depth)
            .expect("literal deny must construct a sandbox without scanning");
        assert!(args.args.windows(5).any(|args| {
            args[0] == "--perms"
                && args[1] == "000"
                && args[2] == "--ro-bind-data"
                && args[4] == secret.to_string_lossy()
        }));
        assert!(!args.args.iter().any(|arg| arg == &other.to_string_lossy()));
    }
}

#[test]
fn literal_glob_keeps_the_alias_and_canonical_target() {
    let temp = TempDir::new().expect("temp dir");
    let secret = temp.path().join("secret.env");
    let alias = temp.path().join("alias.env");
    fs::write(&secret, "secret").expect("secret file");
    symlink(&secret, &alias).expect("alias");
    let mut expected = vec![
        AbsolutePathBuf::from_absolute_path_checked(&alias).expect("absolute alias"),
        AbsolutePathBuf::from_absolute_path_checked(&secret).expect("absolute target"),
    ];
    expected.sort();
    let actual = expand_unreadable_globs_with_ripgrep(
        &[alias.to_string_lossy().into_owned()],
        temp.path(),
        /*max_depth*/ None,
    )
    .expect("expand literal alias");
    assert_eq!(actual, expected);

    let mut policy = literal_deny_policy(&alias);
    policy.entries.push(FileSystemSandboxEntry::new(
        AbsolutePathBuf::from_absolute_path_checked(temp.path())
            .expect("absolute writable root")
            .into(),
        FileSystemAccessMode::Write,
    ));
    let error = create_filesystem_args(&policy, temp.path(), /*glob_scan_max_depth*/ None)
        .expect_err("writable aliases must retain the owner-policy rejection");
    assert!(error.to_string().contains("crosses writable symlink"));
}

#[test]
fn missing_literal_targets_and_dangling_aliases_fail_closed() {
    let temp = TempDir::new().expect("temp dir");
    let missing = temp.path().join("missing.env");
    let dangling = temp.path().join("dangling.env");
    symlink(&missing, &dangling).expect("dangling alias");
    for path in [missing, dangling] {
        let error = create_filesystem_args(
            &literal_deny_policy(&path),
            temp.path(),
            /*glob_scan_max_depth*/ None,
        )
        .expect_err("a missing literal deny must not silently produce no mask");
        assert!(error.to_string().contains("cannot be resolved safely"));
    }
}

#[test]
fn root_relative_and_unsupported_patterns_keep_failing_closed() {
    let temp = TempDir::new().expect("temp dir");
    for pattern in ["/", "/tmp/..", "secret.env", "/secret.{env,key}", r"/secret\name"] {
        assert!(
            expand_unreadable_globs_with_ripgrep(
                &[pattern.to_string()],
                temp.path(),
                /*max_depth*/ None,
            )
            .is_err(),
            "unsupported pattern must remain rejected: {pattern}"
        );
    }
    let root_alias = temp.path().join("root-alias");
    symlink("/", &root_alias).expect("root alias");
    assert!(
        create_filesystem_args(
            &literal_deny_policy(&root_alias),
            temp.path(),
            /*glob_scan_max_depth*/ None,
        )
        .is_err()
    );
}

#[test]
fn zero_depth_keeps_wildcard_scanning_disabled() {
    let temp = TempDir::new().expect("temp dir");
    fs::write(temp.path().join("secret.env"), "secret").expect("secret file");
    let patterns = [format!("{}/*.env", temp.path().display())];
    let actual =
        expand_unreadable_globs_with_ripgrep(&patterns, temp.path(), Some(0)).expect("no scan");
    assert_eq!(actual, Vec::<AbsolutePathBuf>::new());
}

#[test]
fn literal_globs_preserve_the_mask_count_limit() {
    let temp = TempDir::new().expect("temp dir");
    let patterns = (0..=MAX_UNREADABLE_GLOB_MATCHES)
        .map(|index| {
            let path = temp.path().join(format!("secret-{index}.env"));
            fs::write(&path, "secret").expect("secret file");
            path.to_string_lossy().into_owned()
        })
        .collect::<Vec<_>>();
    let error = expand_unreadable_globs_with_ripgrep(&patterns, temp.path(), /*max_depth*/ None)
        .expect_err("literal paths must not bypass the glob mask bound");
    assert!(
        error
            .to_string()
            .contains(&format!("more than {MAX_UNREADABLE_GLOB_MATCHES} paths"))
    );
}
