//! Isolated test. The controller outlives the workers and retains the exact
//! fixture pins. This is neither a production publisher nor a power-loss test.
use super::*;
use pretty_assertions::assert_eq;
use std::mem::ManuallyDrop;
use std::path::Path;
use std::process::{Command, Stdio};
use std::io::{Read, Write};

const WORKER: &str = "HEPTA_INT01_COLD_TEST_ONLY";

fn source() -> Vec<Part> {
    (0..7).map(|i| config(i, 1, 0, d("parent"))).collect()
}

fn identity(base: &Path, old: bool) -> Digest32 {
    let mut ids = vec![];
    for key in ["typed", "witness"] {
        ids.push(Digest32::of_bytes(&checked(std::fs::read(base.join(key)))));
    }
    if old {
        for i in 0..7 {
            let data = checked(std::fs::read(base.join(format!("cold-{i}"))));
            assert_eq!(data.len(), 8);
            ids.push(Digest32::of_bytes(&data));
        }
    }
    hash_words(if old {b"source"} else {b"target"}, &ids)
}

fn files(path: &Path, name: &str) -> ManuallyDrop<Fixture> {
    // One temporary test directory belongs to the controller. Workers never
    // recursively delete it. Only the original Fixture in the controller can.
    let dir = path.join(name);
    assert!(dir.is_dir() && !dir.is_symlink());
    ManuallyDrop::new(Fixture(dir))
}

fn create_source(path: &Path) {
    let parent = files(path, "source");
    let parts = source();
    let mut j = checked(connect(&parent, parts.clone()));
    let mut m = BiasPort { value: 0, calls: 0 };
    for (i, p) in parts.iter().enumerate() {
        observe(&mut j, p, i, &mut m);
    }
    assert_eq!(m.calls, 7);
    for (i, p) in parts.iter().enumerate() {
        let approved = checked(prepare_preview(&j, p, i, false));
        let mut f = parent.file(&format!("cold-{i}"));
        checked(f.write_all(&approved.bytes));
        checked(f.sync_all());
    }
}

fn reconstruct(path: &Path, old: Digest32, withdrawn: bool)
-> Result<(Vec<Part>, Vec<i64>), CellExecutionError> {
    let parent = files(path, "source");
    if withdrawn || identity(&parent.0, true) != old {
        return Err(CellExecutionError::StaleSource);
    }
    let parts = source();
    let j = connect(&parent, parts.clone())?;
    let mut next = vec![];
    let mut values = vec![];
    for (i, p) in parts.iter().enumerate() {
        let seal = prepare_preview(&j, p, i, withdrawn)?;
        let data = checked(std::fs::read(parent.0.join(format!("cold-{i}"))));
        let child = preview(&j, p, i, &seal, &data, withdrawn)?;
        assert_eq!(child.definition.runtime.weights_digest, Digest32::of_bytes(&data));
        next.push(child);
        values.push(i64::from_le_bytes(checked(data.try_into())));
    }
    drop(j);
    assert_eq!(identity(&parent.0, true), old);
    Ok((next, values))
}

fn restore(path: &Path, old: Digest32, new: Digest32, create_target: bool, withdrawn: bool)
-> Result<(), CellExecutionError> {
    let (table, values) = reconstruct(path, old, withdrawn)?;
    let child = files(path, "target");
    if create_target {
        if new != Digest32::ZERO || checked(std::fs::read_dir(&child.0)).next().is_some() {
            return Err(CellExecutionError::OperationConflict);
        }
    } else if new == Digest32::ZERO || identity(&child.0, false) != new {
        return Err(CellExecutionError::StaleSource);
    }
    let mut j = connect(&child, table.clone())?;
    for (i, p) in table.iter().enumerate() {
        let mut m = BiasPort {value: values[i], calls: 0};
        assert_eq!(j.snapshot(&p.scope)?.revision, if create_target {0} else {1});
        let observed = observe(&mut j, p, i, &mut m);
        assert_eq!(m.calls, if create_target {1} else {0});
        assert!(!observed.authority.grants_any());
        assert_eq!(observed.representation.prediction_q24[0], values[i]);
        assert_eq!(observed.checkpoint_before, Digest32::ZERO);
        let actual = j.witnessed_checkpoint(
            &p.scope, &observed.operation_id, observed.semantic_request_digest,
        )?;
        assert_eq!(actual.receipt, observed);
        assert_eq!(actual.partition_snapshot.revision, 1);
        let cp = actual.partition_snapshot.checkpoint;
        assert!(cp.is_some());
        assert_eq!(matches!(cp, Some(CellMixedCheckpointV1::Temporal(_))), temporal(i));
    }
    drop(j);
    if !create_target {
        assert_eq!(identity(&child.0, false), new);
    }
    Ok(())
}

fn dispatch() {
    let here = checked(std::env::current_dir());
    assert_eq!(here.parent(), Some(checked(std::env::temp_dir().canonicalize()).as_path()));
    assert!(here.file_name().unwrap().to_string_lossy().starts_with("hepta-cell-journal-"));
    let mut msg = [0u8; 65];
    checked(std::io::stdin().read_exact(&mut msg));
    let old = Digest32::from_array(checked(msg[1..33].try_into()));
    let new = Digest32::from_array(checked(msg[33..].try_into()));
    match msg[0] {
        1 => create_source(&here),
        2 => checked(restore(&here, old, new, true, false)),
        3 => checked(restore(&here, old, new, false, false)),
        4 | 5 => assert_eq!(
            restore(&here, old, new, false, msg[0] == 5), Err(CellExecutionError::StaleSource)
        ),
        6 => assert_eq!(
            restore(&here, old, new, true, false), Err(CellExecutionError::OperationConflict)
        ),
        _ => panic!("unknown exercise"),
    }
    println!("checked-worker-{}", msg[0]);
}

fn run(path: &Path, phase: u8, old: Digest32, new: Digest32) {
    let module = checked(module_path!().split_once("::").ok_or("missing module")).1;
    let case = format!("{module}::rebuild_mixed_successor_in_independent_processes");
    let mut proc = checked(Command::new(checked(std::env::current_exe()))
        .args(["--exact", &case, "--test-threads=1", "--nocapture"])
        .current_dir(path)
        .env(WORKER, "1")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn());
    let mut port = proc.stdin.take().unwrap();
    checked(port.write_all(&[phase]));
    checked(port.write_all(old.as_array()));
    checked(port.write_all(new.as_array()));
    drop(port);
    let start = std::time::Instant::now();
    while checked(proc.try_wait()).is_none() {
        if start.elapsed().as_secs() >= 15 {
            let _ = proc.kill();
            let _ = proc.wait();
            panic!("fixture worker timed out");
        }
        std::thread::sleep(std::time::Duration::from_millis(5));
    }
    let out = checked(proc.wait_with_output());
    let text = String::from_utf8_lossy(&out.stdout);
    assert!(out.status.success(), "{text} {}", String::from_utf8_lossy(&out.stderr));
    assert!(text.contains(&format!("checked-worker-{phase}")));
    assert!(text.contains("test result: ok. 1 passed; 0 failed"));
}

#[test]
fn rebuild_mixed_successor_in_independent_processes() {
    if std::env::var_os(WORKER).is_some() {
        return dispatch();
    }
    let lab = Fixture::new();
    let old_dir = lab.0.join("source");
    let new_dir = lab.0.join("target");
    checked(std::fs::create_dir(&old_dir));
    checked(std::fs::create_dir(&new_dir));
    let zero = Digest32::ZERO;
    // Validate both handoffs in the controller before allowing another worker.
    run(&lab.0, 1, zero, zero);
    let old = identity(&old_dir, true);
    checked(reconstruct(&lab.0, old, false));
    run(&lab.0, 2, old, zero);
    let new = identity(&new_dir, false);
    checked(restore(&lab.0, old, new, false, false));
    run(&lab.0, 3, old, new);
    run(&lab.0, 4, new, old);
    run(&lab.0, 4, old, zero);
    run(&lab.0, 5, old, new);
    run(&lab.0, 6, old, zero);
    let payload = old_dir.join("cold-1");
    let original = checked(std::fs::read(&payload));
    let mut altered = original.clone();
    altered[0] ^= 1;
    checked(std::fs::write(&payload, &altered));
    run(&lab.0, 4, old, new);
    assert_eq!(checked(std::fs::read(&payload)), altered);
    checked(std::fs::write(&payload, original));
    // Restore the fixture and require the original pair to replay again.
    run(&lab.0, 3, old, new);
    assert_eq!(old, identity(&old_dir, true));
    assert_eq!(new, identity(&new_dir, false));
}
