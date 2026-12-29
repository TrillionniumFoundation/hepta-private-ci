// Compiled only in the isolated test crate. No unsafe FFI in the Rust host.
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use serde_json::{Value, json};
use std::cell::RefCell;
use std::io::{Read, Write};
use std::process::{Child, Command, Stdio};

struct Bridge {
    child: Child,
    artifact: String,
    transcript: Vec<u8>,
    batches: Vec<String>,
    decisions: Vec<usize>,
}

impl Drop for Bridge {
    fn drop(&mut self) {
        if self.child.try_wait().ok().flatten().is_none() {
            let _ = self.child.kill();
        }
        let _ = self.child.wait();
    }
}

std::thread_local! {
    static BRIDGE: RefCell<Option<Bridge>> = const { RefCell::new(None) };
}

pub(crate) fn start() {
    let mut child = Command::new("python3").args(["-I", "-B", "../service.py"])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().expect("HIA worker");
    let mut artifact = [0_u8; 32];
    child.stdout.as_mut().unwrap().read_exact(&mut artifact).expect("verified HIA library");
    let artifact = artifact.iter().map(|b| format!("{b:02x}")).collect::<String>();
    assert_eq!(artifact, "0e44cf874c9d1a246cfe5390457887d8f1fede1cc41b061aa53f6c38200769e8");
    let value = Bridge { child, artifact, transcript: vec![], batches: vec![], decisions: vec![] };
    BRIDGE.with(|b| assert!(b.replace(Some(value)).is_none()));
}

pub(crate) fn count() -> usize {
    BRIDGE.with(|b| b.borrow().as_ref().unwrap().batches.len())
}

pub(crate) fn after_decision(before: usize, update: bool) {
    BRIDGE.with(|b| {
        let mut borrow = b.borrow_mut();
        let bridge = borrow.as_mut().unwrap();
        assert_eq!(before + if update { 1 } else { 0 }, bridge.batches.len());
        if update {
            bridge.decisions.push(before);
        }
    })
}

pub(super) fn evaluate(old: &[i128], drive: &[i64], tau: u64, dt: u64)
    -> Option<(Vec<i128>, Vec<i64>)> {
    BRIDGE.with(|b| {
        let mut borrow = b.borrow_mut();
        let bridge = borrow.as_mut()?;
        assert_eq!((old.len(), drive.len()), (8, 8));
        let mut batch = Vec::with_capacity(512);
        for (x, d) in old.iter().zip(drive) {
            batch.extend_from_slice(&x.to_be_bytes());
            batch.extend_from_slice(&d.to_be_bytes());
            batch.extend_from_slice(&tau.to_be_bytes());
            batch.extend_from_slice(&dt.to_be_bytes());
        }
        assert_eq!(batch.len(), 320);
        let output = bridge.child.stdin.as_mut().unwrap();
        output.write_all(&batch).expect("HIA request");
        output.flush().expect("flush HIA request");
        let mut response = [0_u8; 192];
        bridge.child.stdout.as_mut().unwrap().read_exact(&mut response).expect("HIA reply");
        batch.extend_from_slice(&response);
        bridge.transcript.extend_from_slice(&batch);
        bridge.batches.push(Digest32::of_bytes(&batch).to_string());
        let mut states = Vec::with_capacity(8);
        let mut projections = Vec::with_capacity(8);
        for row in response.chunks_exact(24) {
            states.push(i128::from_be_bytes(row[..16].try_into().unwrap()));
            projections.push(i64::from_be_bytes(row[16..].try_into().unwrap()));
        }
        Some((states, projections))
    })
}

pub(crate) fn finish() -> Value {
    let mut bridge = BRIDGE.with(|b| b.take().unwrap());
    drop(bridge.child.stdin.take());
    let mut footer = [0_u8; 40];
    let source = bridge.child.stdout.as_mut().unwrap();
    source.read_exact(&mut footer).expect("HIA footer");
    assert_eq!(source.read(&mut [0; 1]).unwrap(), 0);
    assert!(bridge.child.wait().unwrap().success());
    let calls = u64::from_be_bytes(footer[..8].try_into().unwrap());
    let transcript = Digest32::of_bytes(&bridge.transcript);
    assert_eq!(transcript.as_array().as_slice(), &footer[8..]);
    assert_eq!(calls, (8 * bridge.batches.len()) as u64);
    assert!(!bridge.decisions.is_empty());
    json!({"artifact": bridge.artifact, "calls": calls, "transcript": transcript.to_string(),
           "batches": bridge.batches, "decisions": bridge.decisions})
}
