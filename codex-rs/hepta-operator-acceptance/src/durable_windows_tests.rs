use super::FileSnapshot;
use super::open_without_following;
use super::verify_unchanged;
use crate::durable::secure_hash;
use crate::durable::secure_read;
use crate::durable::write_private_atomic_replace;
use crate::durable::write_private_new;
use crate::test_support::TestMust;
use crate::test_support::private_tempdir;
use pretty_assertions::assert_eq;

#[test]
fn hardlinked_artifacts_are_rejected_before_reading_or_hashing() {
    let temporary = private_tempdir("temporary artifact directory");
    let artifact = temporary.path().join("artifact");
    write_private_new(&artifact, b"sealed").must("write private artifact");
    assert_eq!(
        secure_read(&artifact, 64).must("valid private input"),
        b"sealed"
    );
    assert!(secure_hash(&artifact).is_ok());
    std::fs::hard_link(&artifact, temporary.path().join("alias")).must("create hardlink");

    assert!(secure_read(&artifact, /*max_bytes*/ 64).is_err());
    assert!(secure_hash(&artifact).is_err());
}

#[test]
fn hardlinks_added_after_open_are_rejected() {
    let temporary = private_tempdir("temporary artifact directory");
    let artifact = temporary.path().join("artifact");
    write_private_new(&artifact, b"sealed").must("write private artifact");
    let file = open_without_following(&artifact).must("open artifact");
    let before = FileSnapshot::capture(&file, "artifact").must("capture original handle");
    std::fs::hard_link(&artifact, temporary.path().join("alias")).must("create hardlink");

    assert!(verify_unchanged(&file, &artifact, &before, "artifact").is_err());
}

#[test]
fn private_creation_replacement_and_reopen_preserve_bytes_and_collisions() {
    let temporary = private_tempdir("durable Windows publication");
    let artifact = temporary.path().join("receipt");
    let staged = temporary.path().join("receipt.next");
    write_private_new(&artifact, b"first").must("durable create");
    assert!(write_private_new(&artifact, b"overwrite").is_err());
    assert_eq!(
        secure_read(&artifact, 64).must("test fixture result"),
        b"first"
    );
    crate::durable::write_private_atomic_replace(&artifact, &staged, b"second")
        .must("durable replacement");
    assert!(!staged.exists());
    assert_eq!(
        secure_read(&artifact, 64).must("test fixture result"),
        b"second"
    );
    assert_eq!(
        secure_hash(&artifact).must("test fixture result"),
        (crate::durable::sha256(b"second"), 6)
    );

    write_private_new(&staged, b"occupied").must("occupied stage");
    assert!(crate::durable::write_private_atomic_replace(&artifact, &staged, b"third").is_err());
    assert_eq!(
        secure_read(&artifact, 64).must("test fixture result"),
        b"second"
    );
    assert_eq!(
        secure_read(&staged, 64).must("test fixture result"),
        b"occupied"
    );
    let absent = temporary.path().join("absent").join("receipt");
    assert!(write_private_new(&absent, b"must not create a parent").is_err());
    assert!(!absent.parent().must("test fixture result").exists());
}

#[test]
fn frozen_inputs_exclude_live_writers_and_namespace_replacement() {
    let temporary = private_tempdir("frozen Windows input");
    let artifact = temporary.path().join("artifact");
    let moved = temporary.path().with_extension("moved");
    write_private_new(&artifact, b"sealed").must("test fixture result");
    let (file, directory) = super::open_input(&artifact).must("frozen input");
    assert!(
        std::fs::OpenOptions::new()
            .write(true)
            .open(&artifact)
            .is_err()
    );
    assert!(std::fs::rename(&artifact, temporary.path().join("replacement")).is_err());
    assert!(std::fs::rename(temporary.path(), &moved).is_err());
    drop(file);
    drop(directory);
    drop(
        std::fs::OpenOptions::new()
            .write(true)
            .open(&artifact)
            .must("released writer"),
    );
    std::fs::rename(temporary.path(), &moved).must("released directory");
    std::fs::rename(&moved, temporary.path()).must("restore owned fixture path");
    assert_eq!(
        secure_read(&artifact, 64).must("test fixture result"),
        b"sealed"
    );
}

fn icacls(path: &std::path::Path, grant: bool) -> Vec<u8> {
    let executable = std::path::PathBuf::from(std::env::var_os("SystemRoot").must("SystemRoot"))
        .join("System32")
        .join("icacls.exe");
    let mut command = std::process::Command::new(executable);
    command.arg(path);
    if grant {
        command.args(["/grant", "*S-1-1-0:(R)"]);
    }
    let output = command.output().must("run native ACL control");
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    output.stdout
}

#[test]
fn publicly_readable_file_is_rejected_without_repairing_its_acl() {
    let temporary = private_tempdir("private artifact ACL control");
    let artifact = temporary.path().join("artifact");
    write_private_new(&artifact, b"sealed").must("test fixture result");
    assert_eq!(
        secure_read(&artifact, 64).must("test fixture result"),
        b"sealed"
    );
    icacls(&artifact, true);
    let exposed = icacls(&artifact, false);
    assert!(secure_read(&artifact, 64).is_err());
    assert!(secure_hash(&artifact).is_err());
    assert_eq!(icacls(&artifact, false), exposed);
    assert_eq!(
        std::fs::read(&artifact).must("test fixture result"),
        b"sealed"
    );
}

#[test]
fn publicly_readable_parent_is_rejected_without_repair_or_creation() {
    let temporary = private_tempdir("private parent ACL control");
    let artifact = temporary.path().join("new-artifact");
    crate::durable::verify_secure_directory(temporary.path(), "valid parent")
        .must("test fixture result");
    icacls(temporary.path(), true);
    let exposed = icacls(temporary.path(), false);
    assert!(crate::durable::verify_secure_directory(temporary.path(), "unsafe parent").is_err());
    assert!(write_private_new(&artifact, b"forbidden").is_err());
    assert!(!artifact.exists());
    assert_eq!(icacls(temporary.path(), false), exposed);
}

#[test]
fn sidecar_lock_excludes_a_second_process_and_releases_for_recovery() {
    const CHILD_MODE: &str = "HEPTA_OPERATOR_LOCK_PROBE_MODE";
    const CHILD_ROOT: &str = "HEPTA_OPERATOR_LOCK_PROBE_ROOT";
    if let Ok(mode) = std::env::var(CHILD_MODE) {
        let root = std::path::PathBuf::from(std::env::var_os(CHILD_ROOT).must("probe root"));
        let result = crate::durable::lock_existing_sidecar(&root);
        match mode.as_str() {
            "held" => assert!(result.is_err(), "a second process acquired the held lock"),
            "released" => assert!(
                result.is_ok(),
                "recovery could not acquire the released lock"
            ),
            _ => panic!("unknown lock probe mode"),
        }
        println!("operator-lock-probe:{}:{mode}", std::process::id());
        return;
    }

    let temporary = private_tempdir("cross-process Windows sidecar lock");
    assert!(crate::durable::lock_existing_sidecar(temporary.path()).is_err());
    assert!(!temporary.path().join(".operator-acceptance.lock").exists());
    let lock = crate::durable::lock_sidecar(temporary.path()).must("first process lock");
    assert!(
        std::fs::rename(
            temporary.path().join(".operator-acceptance.lock"),
            temporary.path().join("replacement.lock"),
        )
        .is_err()
    );
    assert!(std::fs::rename(temporary.path(), temporary.path().with_extension("moved"),).is_err());

    let run_child = |mode: &str| {
        let executable = std::env::current_exe().must("native test executable");
        let mut child = std::process::Command::new(executable)
            .args([
                "--exact",
                "durable::windows::tests::sidecar_lock_excludes_a_second_process_and_releases_for_recovery",
                "--nocapture",
            ])
            .env(CHILD_MODE, mode)
            .env(CHILD_ROOT, temporary.path())
            .stdout(std::process::Stdio::piped())
            .stderr(std::process::Stdio::piped())
            .spawn()
            .must("spawn independent lock probe");
        let child_pid = child.id();
        let deadline = std::time::Instant::now() + std::time::Duration::from_secs(5);
        while child.try_wait().must("poll owned lock probe").is_none() {
            if std::time::Instant::now() >= deadline {
                child.kill().must("terminate only this owned probe");
                child.wait().must("reap owned probe");
                panic!("independent lock probe exceeded its 5-second budget");
            }
            std::thread::sleep(std::time::Duration::from_millis(10));
        }
        let output = child.wait_with_output().must("collect owned probe");
        assert!(
            output.status.success(),
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
        let stdout = String::from_utf8(output.stdout).must("probe output");
        assert!(stdout.contains("running 1 test"), "{stdout}");
        assert!(
            stdout.contains(&format!("operator-lock-probe:{child_pid}:{mode}")),
            "{stdout}"
        );
    };

    run_child("held");
    drop(lock);
    run_child("released");
    drop(crate::durable::lock_existing_sidecar(temporary.path()).must("parent recovery lock"));
}

#[test]
fn path_replacement_after_open_is_rejected() {
    let temporary = private_tempdir("temporary artifact directory");
    let artifact = temporary.path().join("artifact");
    write_private_new(&artifact, b"sealed").must("write private artifact");
    let file = open_without_following(&artifact).must("open artifact");
    let before = FileSnapshot::capture(&file, "artifact").must("capture original handle");
    std::fs::rename(&artifact, temporary.path().join("original")).must("move original artifact");
    write_private_new(&artifact, b"sealed").must("replace artifact with the same private bytes");

    assert!(verify_unchanged(&file, &artifact, &before, "artifact").is_err());
}

#[test]
fn durable_publication_distinguishes_create_from_replace() {
    let directory = private_tempdir("temporary artifact directory");
    let artifact = directory.path().join("artifact");
    let staging = directory.path().join("staging");

    write_private_new(&artifact, b"first").must("publish the new artifact");
    assert!(write_private_new(&artifact, b"second").is_err());
    assert_eq!(
        secure_read(&artifact, 16).must("test fixture result"),
        b"first"
    );
    write_private_atomic_replace(&artifact, &staging, b"second")
        .must("durably replace the old artifact");
    assert_eq!(
        secure_read(&artifact, 16).must("test fixture result"),
        b"second"
    );
    assert_eq!(
        std::fs::read_dir(directory.path())
            .must("test fixture result")
            .count(),
        1
    );
}

#[test]
fn durable_sidecar_publication_requires_a_real_directory() {
    let temporary = private_tempdir("temporary state directory");
    let artifact = temporary.path().join("sidecar");
    let directory = super::DirectoryGuard::open(temporary.path(), /*writable*/ false)
        .must("retain directory identity");
    write_private_new(&artifact, b"durable").must("write state fixture");
    directory.verify().must("preserve directory identity");
    assert_eq!(std::fs::read(&artifact).must("read state"), b"durable");
    assert!(super::DirectoryGuard::open(&artifact, /*writable*/ false).is_err());
    assert!(
        crate::durable::verify_secure_directory(&artifact, "state artifact is not a directory")
            .is_err()
    );
    assert!(write_private_new(&artifact.join("child"), b"invalid").is_err());
    assert_eq!(std::fs::read(&artifact).must("read state"), b"durable");
}
