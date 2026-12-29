use super::PreparedRead;
use super::bytes;
use serde_json::json;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::Write;
use std::os::unix::fs::symlink;
use std::path::PathBuf;
use std::sync::mpsc;
use std::thread;
use std::time::Duration;

fn directory(name: &str) -> PathBuf {
    let root = std::env::var_os("HEPTA_BRIDGE_HARDENING_EVIDENCE")
        .map(PathBuf::from)
        .unwrap_or_else(|| std::env::temp_dir().join(format!("bridge-io-{}", std::process::id())));
    fs::create_dir_all(&root).expect("evidence parent");
    let path = root.join(name);
    fs::create_dir(&path).expect("create-only control evidence");
    path
}

fn record(path: &std::path::Path, value: serde_json::Value) {
    let raw = serde_json::to_vec_pretty(&value).expect("control JSON");
    let mut out = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path.join("RESULT.json"))
        .expect("create-only control receipt");
    out.write_all(&raw).expect("receipt write");
    out.sync_all().expect("receipt sync");
    println!(
        "HEPTA_BRIDGE_IO_CONTROL {}",
        String::from_utf8(raw).expect("UTF-8")
    );
}

#[test]
fn r01_exact_limit_file_is_accepted() {
    let path = directory("R01");
    let expected = vec![b'a'; 32];
    fs::write(path.join("fixture"), &expected).expect("fixture");
    let actual = bytes(&path, "fixture", 32).expect("bounded read");
    record(
        &path,
        json!({"case":"R01","returned_bytes":actual.len(),"limit":32}),
    );
    assert_eq!(actual, expected);
}

#[test]
fn r02_growth_after_open_is_limited_to_one_sentinel() {
    let path = directory("R02");
    let fixture = path.join("fixture");
    fs::write(&fixture, b"seed").expect("fixture");
    let prepared = PreparedRead::open(&path, "fixture", 32).expect("frozen descriptor");
    let initial = prepared.initial.clone();
    let (sent, received) = mpsc::channel();
    let writer = thread::spawn(move || {
        let outcome = (|| -> std::io::Result<()> {
            let mut file = OpenOptions::new().append(true).open(fixture)?;
            file.write_all(&vec![b'g'; 8192])?;
            file.sync_all()
        })();
        let _ = sent.send(outcome);
    });
    let grown = match received.recv_timeout(Duration::from_secs(10)) {
        Ok(outcome) => outcome,
        Err(error) => {
            record(
                &path,
                json!({"case":"R02","status":"writer-completion-unknown",
                "writer_joined":false,"error":error.to_string()}),
            );
            drop(writer);
            panic!("writer completion unknown; preserve prefix and fail this control");
        }
    };
    writer.join().expect("writer terminated");
    grown.expect("actual append");
    let failure = prepared.read().expect_err("post-fstat growth rejected");
    record(
        &path,
        json!({"case":"R02","initial_bytes":initial.len,
        "current_bytes":fs::metadata(path.join("fixture")).expect("grown metadata").len(),
        "phase":failure.phase,"observed_bytes":failure.observed_bytes,
        "buffer_bytes":failure.buffer_bytes,"writer_joined":true}),
    );
    assert_eq!(
        (failure.phase, failure.observed_bytes, failure.buffer_bytes),
        ("read-limit", 33, 33)
    );
}

#[test]
fn r03_replacement_keeps_old_descriptor_then_rejects_path_identity() {
    let path = directory("R03");
    fs::write(path.join("fixture"), b"seed").expect("fixture");
    let prepared = PreparedRead::open(&path, "fixture", 32).expect("frozen descriptor");
    fs::rename(path.join("fixture"), path.join("opened-original")).expect("replace original name");
    fs::write(path.join("fixture"), vec![b'n'; 8192]).expect("replacement");
    let failure = prepared.read().expect_err("replacement rejected");
    record(
        &path,
        json!({"case":"R03","phase":failure.phase,
        "observed_bytes":failure.observed_bytes,"buffer_bytes":failure.buffer_bytes,
        "original_retained":true,"replacement_bytes":8192}),
    );
    assert_eq!(
        (failure.phase, failure.observed_bytes, failure.buffer_bytes),
        ("final-lstat", 4, 33)
    );
}

#[test]
fn r04_last_component_symlink_is_not_followed() {
    let path = directory("R04");
    fs::write(path.join("target"), b"seed").expect("target");
    symlink(path.join("target"), path.join("fixture")).expect("symlink");
    let failure = match PreparedRead::open(&path, "fixture", 32) {
        Ok(_) => panic!("O_NOFOLLOW accepted a symlink"),
        Err(failure) => failure,
    };
    record(
        &path,
        json!({"case":"R04","phase":failure.phase,"detail":failure.detail,
        "observed_bytes":failure.observed_bytes,"buffer_bytes":failure.buffer_bytes}),
    );
    assert_eq!(
        (failure.phase, failure.observed_bytes, failure.buffer_bytes),
        ("open", 0, 0)
    );
}
