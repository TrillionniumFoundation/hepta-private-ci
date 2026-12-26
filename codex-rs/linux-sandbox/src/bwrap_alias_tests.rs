//! Regression cases for restricted-root writable aliases.
//!
//! These call the production argument builder with actual filesystem symlinks.
//! They do not replace the existing Exec local/remote sandbox tests or claim
//! that matching an argv sequence proves a successful kernel mount operation.

use super::BwrapArgs;
use super::BwrapOptions;
use super::create_bwrap_command_args;
use super::path_to_string;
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
use std::path::PathBuf;
use tempfile::TempDir;

fn fixture() -> (TempDir, PathBuf) {
    let owner = TempDir::new().expect("temporary alias fixture");
    let root = owner
        .path()
        .canonicalize()
        .expect("canonical fixture parent");
    (owner, root)
}

fn entry(path: &Path, access: FileSystemAccessMode) -> FileSystemSandboxEntry {
    FileSystemSandboxEntry {
        path: AbsolutePathBuf::from_absolute_path(path)
            .expect("absolute fixture path")
            .into(),
        access,
        missing_path_behavior: None,
    }
}

fn args(cwd: &Path, entries: Vec<FileSystemSandboxEntry>, mount_proc: bool) -> BwrapArgs {
    create_bwrap_command_args(
        vec!["/bin/true".to_string()],
        &FileSystemSandboxPolicy::restricted(entries),
        cwd,
        cwd,
        BwrapOptions {
            mount_proc,
            ..Default::default()
        },
    )
    .expect("construct restricted alias arguments")
}

fn positions(args: &BwrapArgs, flag: &str, operands: &[&Path]) -> Vec<usize> {
    let mut expected = vec![flag.to_string()];
    expected.extend(operands.iter().map(|path| path_to_string(path)));
    args.args
        .windows(expected.len())
        .enumerate()
        .filter_map(|(index, window)| (window == expected.as_slice()).then_some(index))
        .collect()
}

fn one(args: &BwrapArgs, flag: &str, operands: &[&Path]) -> usize {
    let found = positions(args, flag, operands);
    assert_eq!(
        found.len(),
        1,
        "expected one {flag} {operands:?}; found {found:?}: {:#?}",
        args.args
    );
    found[0]
}

fn absent(args: &BwrapArgs, flag: &str, operands: &[&Path]) {
    assert!(
        positions(args, flag, operands).is_empty(),
        "unexpected {flag} {operands:?}: {:#?}",
        args.args
    );
}

fn canonical_write_only(args: &BwrapArgs, logical: &Path, canonical: &Path) -> usize {
    let index = one(args, "--bind", &[canonical, canonical]);
    absent(args, "--bind", &[logical, logical]);
    index
}

fn sealed_after_mounts(args: &BwrapArgs, mount_proc: bool) -> usize {
    let seal = one(args, "--remount-ro", &[Path::new("/")]);
    let cap_drop = one(args, "--cap-drop", &[Path::new("ALL")]);
    assert!(seal < cap_drop, "root must be sealed before cap-drop");
    if mount_proc {
        let proc_mount = one(args, "--proc", &[Path::new("/proc")]);
        assert!(proc_mount < seal, "/proc must exist before root sealing");
    } else {
        absent(args, "--proc", &[Path::new("/proc")]);
    }
    for (index, arg) in args.args.iter().enumerate().take(cap_drop) {
        if matches!(
            arg.as_str(),
            "--bind"
                | "--bind-try"
                | "--ro-bind"
                | "--ro-bind-data"
                | "--tmpfs"
                | "--dev"
                | "--proc"
                | "--dir"
                | "--symlink"
        ) {
            assert!(
                index < seal,
                "filesystem creation must precede the final root seal: {:#?}",
                args.args
            );
        }
    }
    seal
}

#[test]
fn restricted_alias_preserves_relative_readlink_and_single_canonical_bind() {
    let (_owner, root) = fixture();
    let real = root.join("real");
    let alias = root.join("alias");
    fs::create_dir(&real).expect("real directory");
    symlink("real", &alias).expect("relative alias");
    let original = fs::read_link(&alias).expect("original readlink");

    let plan = args(
        &root,
        vec![entry(&alias, FileSystemAccessMode::Write)],
        true,
    );

    assert_eq!(original, PathBuf::from("real"));
    let link = one(&plan, "--symlink", &[&original, &alias]);
    let write = canonical_write_only(&plan, &alias, &real);
    let read = one(&plan, "--ro-bind", &[&real, &real]);
    assert!(link < read && read < write);
    absent(&plan, "--dir", &[&alias]);
    sealed_after_mounts(&plan, true);
    assert_eq!(fs::read_link(&alias).expect("unchanged readlink"), original);
}

#[test]
fn restricted_alias_preserves_target_side_multihop_links() {
    let (_owner, root) = fixture();
    let home = root.join("home");
    let real = root.join("real");
    let leaf = real.join("data");
    let bridge = root.join("bridge");
    let alias = home.join("entry");
    let logical_leaf = alias.join("data");
    fs::create_dir(&home).expect("logical parent");
    fs::create_dir_all(&leaf).expect("real leaf");
    symlink("real", &bridge).expect("target-side link");
    symlink("../bridge", &alias).expect("relative first link");

    let plan = args(
        &root,
        vec![entry(&logical_leaf, FileSystemAccessMode::Write)],
        true,
    );

    let outer = one(&plan, "--symlink", &[Path::new("../bridge"), &alias]);
    let inner = one(&plan, "--symlink", &[Path::new("real"), &bridge]);
    let write = canonical_write_only(&plan, &logical_leaf, &leaf);
    assert!(outer < write && inner < write);
    absent(&plan, "--symlink", &[&leaf, &alias]);
    absent(&plan, "--bind", &[&real, &real]);
    sealed_after_mounts(&plan, true);
    assert_eq!(
        fs::read_link(&alias).expect("outer link"),
        PathBuf::from("../bridge")
    );
    assert_eq!(
        fs::read_link(&bridge).expect("inner link"),
        PathBuf::from("real")
    );
}

#[test]
fn restricted_alias_keeps_intermediate_directory_used_before_parent_component() {
    let (_owner, root) = fixture();
    let walk = root.join("walk");
    let real = root.join("real");
    let alias = root.join("alias");
    fs::create_dir(&walk).expect("existing intermediate directory");
    fs::create_dir(&real).expect("real root");
    symlink("walk/../real", &alias).expect("relative alias with parent component");
    assert_eq!(alias.canonicalize().expect("host resolution"), real);

    let plan = args(
        &root,
        vec![entry(&alias, FileSystemAccessMode::Write)],
        true,
    );

    let link = one(&plan, "--symlink", &[Path::new("walk/../real"), &alias]);
    let write = canonical_write_only(&plan, &alias, &real);
    assert!(
        positions(&plan, "--dir", &[&walk])
            .iter()
            .any(|index| *index < link)
    );
    assert!(link < write);
    absent(&plan, "--bind", &[&walk, &walk]);
    absent(&plan, "--ro-bind", &[&walk, &walk]);
    sealed_after_mounts(&plan, true);
}

#[test]
fn restricted_alias_maps_an_ancestor_to_its_own_target_not_the_writable_leaf() {
    let (_owner, root) = fixture();
    let real = root.join("real");
    let leaf = real.join("leaf");
    let alias = root.join("alias");
    let logical_leaf = alias.join("leaf");
    fs::create_dir_all(&leaf).expect("real leaf");
    symlink(&real, &alias).expect("absolute ancestor alias");

    let plan = args(
        &root,
        vec![entry(&logical_leaf, FileSystemAccessMode::Write)],
        true,
    );

    one(&plan, "--symlink", &[&real, &alias]);
    absent(&plan, "--symlink", &[&leaf, &alias]);
    canonical_write_only(&plan, &logical_leaf, &leaf);
    absent(&plan, "--bind", &[&real, &real]);
    sealed_after_mounts(&plan, true);
}

#[test]
fn restricted_alias_read_only_prefix_mount_does_not_target_a_symlink() {
    let (_owner, root) = fixture();
    let real = root.join("real");
    let public = real.join("public");
    let alias = root.join("alias");
    let logical_public = alias.join("public");
    fs::create_dir_all(&public).expect("public subtree");
    symlink(&real, &alias).expect("alias");

    let plan = args(
        &root,
        vec![
            entry(&alias, FileSystemAccessMode::Read),
            entry(&logical_public, FileSystemAccessMode::Write),
        ],
        true,
    );

    let link = one(&plan, "--symlink", &[&real, &alias]);
    let read = one(&plan, "--ro-bind", &[&real, &real]);
    let write = canonical_write_only(&plan, &logical_public, &public);
    assert!(link < read && read < write);
    absent(&plan, "--ro-bind", &[&alias, &alias]);
    absent(&plan, "--ro-bind", &[&logical_public, &logical_public]);
    sealed_after_mounts(&plan, true);
}

#[test]
fn restricted_alias_does_not_canonicalize_an_unrelated_read_only_symlink() {
    let (_owner, root) = fixture();
    let real = root.join("real");
    let alias = root.join("alias");
    let read_real = root.join("read-real");
    let read_alias = root.join("read-alias");
    fs::create_dir(&real).expect("write root");
    fs::create_dir(&read_real).expect("read root");
    symlink(&real, &alias).expect("write alias");
    symlink(&read_real, &read_alias).expect("unrelated read alias");

    let plan = args(
        &root,
        vec![
            entry(&alias, FileSystemAccessMode::Write),
            entry(&read_alias, FileSystemAccessMode::Read),
        ],
        true,
    );

    canonical_write_only(&plan, &alias, &real);
    one(&plan, "--ro-bind", &[&read_alias, &read_alias]);
    absent(&plan, "--ro-bind", &[&read_real, &read_real]);
    absent(&plan, "--symlink", &[&read_real, &read_alias]);
    sealed_after_mounts(&plan, true);
}

#[test]
fn restricted_alias_is_recreated_inside_a_denied_parent_before_its_seal() {
    let (_owner, root) = fixture();
    let denied = root.join("denied");
    let real = root.join("real");
    let leaf = real.join("allowed");
    let alias = denied.join("alias");
    let logical_leaf = alias.join("allowed");
    fs::create_dir(&denied).expect("denied parent");
    fs::create_dir_all(&leaf).expect("allowed target");
    fs::write(denied.join("secret"), b"must remain hidden").expect("denied sibling");
    symlink(&real, &alias).expect("alias inside denied parent");

    let plan = args(
        &root,
        vec![
            entry(&denied, FileSystemAccessMode::Deny),
            entry(&logical_leaf, FileSystemAccessMode::Write),
        ],
        true,
    );

    let mask = one(&plan, "--tmpfs", &[&denied]);
    assert!(
        mask >= 2 && plan.args[mask - 2] == "--perms" && plan.args[mask - 1] == "111",
        "denied parent remains traverse-only"
    );
    let parent_seal = one(&plan, "--remount-ro", &[&denied]);
    let link_positions = positions(&plan, "--symlink", &[&real, &alias]);
    assert!(
        link_positions
            .iter()
            .any(|index| mask < *index && *index < parent_seal),
        "the post-mask filesystem must contain the alias before its seal: {:#?}",
        plan.args
    );
    absent(&plan, "--dir", &[&alias]);
    let write = canonical_write_only(&plan, &logical_leaf, &leaf);
    assert!(parent_seal < write);
    absent(&plan, "--bind", &[&denied, &denied]);
    sealed_after_mounts(&plan, true);
    assert_eq!(
        fs::read(denied.join("secret")).expect("host secret"),
        b"must remain hidden"
    );
}

#[test]
fn restricted_alias_denied_parent_recreates_the_canonical_mount_scaffold() {
    let (_owner, root) = fixture();
    let denied = root.join("denied");
    let real = denied.join("real");
    let leaf = real.join("allowed");
    let alias = denied.join("alias");
    let logical_leaf = alias.join("allowed");
    fs::create_dir_all(&leaf).expect("target inside denied parent");
    symlink("real", &alias).expect("relative alias inside denied parent");

    let plan = args(
        &root,
        vec![
            entry(&denied, FileSystemAccessMode::Deny),
            entry(&logical_leaf, FileSystemAccessMode::Write),
        ],
        true,
    );

    let mask = one(&plan, "--tmpfs", &[&denied]);
    let seal = one(&plan, "--remount-ro", &[&denied]);
    for directory in [&real, &leaf] {
        assert!(
            positions(&plan, "--dir", &[directory])
                .iter()
                .any(|index| mask < *index && *index < seal),
            "canonical mount target must exist before denied-parent sealing: {:#?}",
            plan.args
        );
    }
    assert!(
        positions(&plan, "--symlink", &[Path::new("real"), &alias])
            .iter()
            .any(|index| mask < *index && *index < seal),
        "relative alias must be recreated in the masked parent"
    );
    absent(&plan, "--dir", &[&alias]);
    let write = canonical_write_only(&plan, &logical_leaf, &leaf);
    assert!(seal < write);
    sealed_after_mounts(&plan, true);
}

#[test]
fn restricted_alias_protected_and_denied_subpaths_share_the_canonical_mount() {
    let (_owner, root) = fixture();
    let real = root.join("real");
    let alias = root.join("alias");
    let metadata = real.join(".git");
    let denied = real.join("private");
    fs::create_dir_all(&metadata).expect("protected metadata");
    fs::create_dir(&denied).expect("denied directory");
    fs::write(metadata.join("config"), b"preserve").expect("metadata contents");
    fs::write(denied.join("secret"), b"hidden").expect("denied contents");
    symlink(&real, &alias).expect("alias");

    let plan = args(
        &root,
        vec![
            entry(&alias, FileSystemAccessMode::Write),
            entry(&alias.join(".git"), FileSystemAccessMode::Read),
            entry(&alias.join("private"), FileSystemAccessMode::Deny),
        ],
        true,
    );

    one(&plan, "--symlink", &[&real, &alias]);
    let write = canonical_write_only(&plan, &alias, &real);
    let reads = positions(&plan, "--ro-bind", &[&metadata, &metadata]);
    let mask = one(&plan, "--tmpfs", &[&denied]);
    let denied_seal = one(&plan, "--remount-ro", &[&denied]);
    assert!(reads.iter().any(|index| write < *index));
    assert!(write < mask && mask < denied_seal);
    assert!(
        mask >= 2 && plan.args[mask - 2] == "--perms" && plan.args[mask - 1] == "000",
        "the denied child must stay unreadable"
    );
    absent(&plan, "--bind", &[&metadata, &metadata]);
    absent(&plan, "--bind", &[&denied, &denied]);
    absent(
        &plan,
        "--ro-bind",
        &[&alias.join(".git"), &alias.join(".git")],
    );
    absent(&plan, "--tmpfs", &[&alias.join("private")]);
    sealed_after_mounts(&plan, true);
}

#[test]
fn restricted_alias_dangling_target_is_not_materialized_as_a_writable_root() {
    let (_owner, root) = fixture();
    let existing = root.join("existing");
    let missing = root.join("missing");
    let alias = root.join("dangling");
    fs::create_dir(&existing).expect("existing root");
    symlink(&missing, &alias).expect("dangling alias");

    let plan = args(
        &root,
        vec![
            entry(&existing, FileSystemAccessMode::Write),
            entry(&alias, FileSystemAccessMode::Write),
        ],
        true,
    );

    one(&plan, "--bind", &[&existing, &existing]);
    absent(&plan, "--symlink", &[&missing, &alias]);
    absent(&plan, "--bind", &[&alias, &alias]);
    absent(&plan, "--bind", &[&missing, &missing]);
    absent(&plan, "--dir", &[&missing]);
    absent(&plan, "--remount-ro", &[Path::new("/")]);
    assert!(
        !missing.exists(),
        "argument construction must not create the target"
    );
    assert!(
        fs::symlink_metadata(&alias)
            .expect("original dangling link")
            .is_symlink()
    );
}

#[test]
fn restricted_alias_reuses_a_shared_component_without_duplicate_alias_mounts() {
    let (_owner, root) = fixture();
    let real = root.join("real");
    let first = real.join("first");
    let second = real.join("second");
    let alias = root.join("alias");
    fs::create_dir_all(&first).expect("first leaf");
    fs::create_dir(&second).expect("second leaf");
    symlink(&real, &alias).expect("shared alias");

    let plan = args(
        &root,
        vec![
            entry(&alias.join("first"), FileSystemAccessMode::Write),
            entry(&alias.join("second"), FileSystemAccessMode::Write),
        ],
        true,
    );

    one(&plan, "--symlink", &[&real, &alias]);
    canonical_write_only(&plan, &alias.join("first"), &first);
    canonical_write_only(&plan, &alias.join("second"), &second);
    absent(&plan, "--bind", &[&real, &real]);
    sealed_after_mounts(&plan, true);
}

#[test]
fn restricted_alias_final_root_seal_follows_proc_when_enabled() {
    let (_owner, root) = fixture();
    let real = root.join("real");
    let alias = root.join("alias");
    fs::create_dir(&real).expect("real root");
    symlink(&real, &alias).expect("alias");

    for mount_proc in [false, true] {
        let plan = args(
            &root,
            vec![entry(&alias, FileSystemAccessMode::Write)],
            mount_proc,
        );
        canonical_write_only(&plan, &alias, &real);
        sealed_after_mounts(&plan, mount_proc);
        assert_eq!(&plan.args[plan.args.len() - 2..], ["--", "/bin/true"]);
    }
}

#[test]
fn restricted_alias_change_does_not_seal_an_ordinary_private_root() {
    let (_owner, root) = fixture();
    let real = root.join("real");
    fs::create_dir(&real).expect("ordinary writable root");

    let plan = args(&root, vec![entry(&real, FileSystemAccessMode::Write)], true);

    one(&plan, "--tmpfs", &[Path::new("/")]);
    one(&plan, "--bind", &[&real, &real]);
    absent(&plan, "--remount-ro", &[Path::new("/")]);
    assert!(!plan.args.iter().any(|arg| arg == "--symlink"));
}

#[test]
fn restricted_alias_change_leaves_the_full_read_root_branch_unchanged() {
    let (_owner, root) = fixture();
    let real = root.join("real");
    let alias = root.join("alias");
    fs::create_dir(&real).expect("real root");
    symlink(&real, &alias).expect("host-provided alias");

    let plan = args(
        &root,
        vec![
            FileSystemSandboxEntry {
                path: FileSystemPath::Special {
                    value: FileSystemSpecialPath::Root,
                },
                access: FileSystemAccessMode::Read,
                missing_path_behavior: None,
            },
            entry(&alias, FileSystemAccessMode::Write),
        ],
        true,
    );

    one(&plan, "--ro-bind", &[Path::new("/"), Path::new("/")]);
    canonical_write_only(&plan, &alias, &real);
    absent(&plan, "--symlink", &[&real, &alias]);
    absent(&plan, "--remount-ro", &[Path::new("/")]);
}

#[test]
fn restricted_alias_process_relative_proc_link_fails_closed() {
    let (_owner, root) = fixture();
    let process_alias = Path::new("/proc/self");
    assert!(
        fs::symlink_metadata(process_alias)
            .expect("Linux process-relative proc link")
            .is_symlink(),
        "this case requires the actual Linux proc link, not a fabricated path"
    );
    let policy = FileSystemSandboxPolicy::restricted(vec![entry(
        process_alias,
        FileSystemAccessMode::Write,
    )]);

    let error = create_bwrap_command_args(
        vec!["/bin/true".to_string()],
        &policy,
        &root,
        &root,
        BwrapOptions::default(),
    )
    .expect_err("the new proc/PID namespace must not reinterpret a synthesized writable alias");

    assert!(
        error.to_string().contains("/proc"),
        "the rejected virtual-root component must be identified: {error}"
    );
}

#[test]
fn restricted_alias_preserves_an_explicit_read_only_canonical_child() {
    let (_owner, root) = fixture();
    let real = root.join("real");
    let protected = real.join("protected");
    let alias = root.join("alias");
    fs::create_dir_all(&protected).expect("canonical read-only child");
    fs::write(protected.join("data"), b"preserve").expect("read-only contents");
    symlink(&real, &alias).expect("writable alias");

    let plan = args(
        &root,
        vec![
            entry(&alias, FileSystemAccessMode::Write),
            entry(&protected, FileSystemAccessMode::Read),
        ],
        true,
    );

    one(&plan, "--symlink", &[&real, &alias]);
    let write = canonical_write_only(&plan, &alias, &real);
    assert!(
        positions(&plan, "--ro-bind", &[&protected, &protected])
            .iter()
            .any(|index| write < *index),
        "the canonical read-only rule must be restored after the writable bind: {:#?}",
        plan.args
    );
    absent(&plan, "--bind", &[&protected, &protected]);
    absent(
        &plan,
        "--ro-bind",
        &[&alias.join("protected"), &alias.join("protected")],
    );
    sealed_after_mounts(&plan, true);
    assert_eq!(
        fs::read(protected.join("data")).expect("host contents"),
        b"preserve"
    );
}

#[test]
fn restricted_alias_rejects_two_logical_roots_for_one_canonical_root() {
    let (_owner, root) = fixture();
    let real = root.join("real");
    let first = root.join("first");
    let second = root.join("second");
    fs::create_dir(&real).expect("shared canonical directory");
    symlink(&real, &first).expect("first alias");
    symlink(&real, &second).expect("second alias");
    let policy = FileSystemSandboxPolicy::restricted(vec![
        entry(&first, FileSystemAccessMode::Write),
        entry(&second, FileSystemAccessMode::Write),
    ]);

    let error = create_bwrap_command_args(
        vec!["/bin/true".to_string()],
        &policy,
        &root,
        &root,
        BwrapOptions::default(),
    )
    .expect_err("a repeated canonical writable bind must not overwrite earlier masks");

    assert!(
        error
            .to_string()
            .contains("canonical permission reconciliation"),
        "canonical collisions must be rejected explicitly: {error}"
    );
}

#[test]
fn restricted_alias_rejects_changed_canonical_ancestor_relationships() {
    let (_owner, root) = fixture();
    let real = root.join("real");
    let child = real.join("child");
    let first = root.join("first");
    let second = root.join("second");
    fs::create_dir_all(&child).expect("nested canonical directories");
    symlink(&real, &first).expect("first logical root");
    symlink(&child, &second).expect("second sibling logical root");
    let policy = FileSystemSandboxPolicy::restricted(vec![
        entry(&first, FileSystemAccessMode::Write),
        entry(&second, FileSystemAccessMode::Write),
    ]);

    let error = create_bwrap_command_args(
        vec!["/bin/true".to_string()],
        &policy,
        &root,
        &root,
        BwrapOptions::default(),
    )
    .expect_err("logical depth ordering must not reorder canonical writable roots");

    assert!(
        error
            .to_string()
            .contains("canonical permission reconciliation"),
        "canonical ancestor collisions must be rejected explicitly: {error}"
    );
}
