// Test-only paired execution. Both endpoints use the same pinned native export.
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use serde_json::{Value, json};
use std::cell::RefCell;
use std::io::{Read, Write};
use std::process::{Child, Command, Stdio};
use std::time::Instant;

const ARTIFACT: &str = "0e44cf874c9d1a246cfe5390457887d8f1fede1cc41b061aa53f6c38200769e8";

struct Endpoint {
    child: Child,
    elapsed: [u64; 2],
    hits: usize,
    capacity: usize,
    served_first: usize,
}

impl Drop for Endpoint {
    fn drop(&mut self) {
        if self.child.try_wait().ok().flatten().is_none() {
            let _ = self.child.kill();
        }
        let _ = self.child.wait();
    }
}

impl Endpoint {
    fn launch(capacity: usize) -> Self {
        let mut child = Command::new("python3").args(["-I", "-B", "../service.py"])
            .arg(capacity.to_string()).stdin(Stdio::piped()).stdout(Stdio::piped())
            .spawn().expect("HIA endpoint");
        let mut digest = [0_u8; 32];
        child.stdout.as_mut().unwrap().read_exact(&mut digest).unwrap();
        assert_eq!(digest.iter().map(|b|format!("{b:02x}")).collect::<String>(), ARTIFACT);
        Self { child, elapsed:[0,0], hits:0, capacity, served_first:0 }
    }
    fn swap(&mut self, epoch: usize) {
        let tag = [match epoch {1=>b'1', 2=>b'2', _=>panic!("unexpected epoch")}];
        let input = self.child.stdin.as_mut().unwrap();
        input.write_all(&tag).unwrap();
        input.flush().unwrap();
        let mut confirmation = [0_u8; 1];
        self.child.stdout.as_mut().unwrap().read_exact(&mut confirmation).unwrap();
        assert_eq!(confirmation, tag);
    }
    fn invoke(&mut self, batch: &[u8], direct: bool, first: bool) -> [u8;192] {
        if first { self.served_first+=1; }
        let mut wire = [0_u8; 321];
        wire[0] = if direct {b'D'} else {b'R'};
        wire[1..].copy_from_slice(batch);
        let mut reply = [0_u8;193];
        let begin = Instant::now();
        let input = self.child.stdin.as_mut().unwrap();
        input.write_all(&wire).unwrap();
        input.flush().unwrap();
        self.child.stdout.as_mut().unwrap().read_exact(&mut reply).unwrap();
        self.elapsed[if direct {0} else {1}] += u64::try_from(begin.elapsed().as_nanos()).unwrap();
        let expected = if direct || self.capacity == 0 {0_u8} else {1_u8};
        assert_eq!(reply[0], expected, "unexpected cache bypass or hit");
        self.hits += usize::from(reply[0]);
        reply[1..].try_into().unwrap()
    }
    fn close(&mut self, vectors: usize, transcript: Digest32) -> Value {
        drop(self.child.stdin.take());
        let mut buf = Vec::new();
        self.child.stdout.take().unwrap().take(2048).read_to_end(&mut buf).unwrap();
        assert!(self.child.wait().unwrap().success());
        assert!(buf.len() > 40 && buf.len() < 2048);
        assert_eq!(u64::from_be_bytes(buf[..8].try_into().unwrap()), (vectors * 8) as u64);
        assert_eq!(transcript.as_array().as_slice(), &buf[8..40]);
        let stats: Value = serde_json::from_slice(&buf[40..]).unwrap();
        assert_eq!(stats["batches"], vectors);
        assert_eq!(stats["capacity"], self.capacity);
        assert_eq!(stats["hits"], self.hits);
        assert_eq!(stats["scalar_calls"], 8*(vectors-self.hits));
        json!({"service":stats,"round_trip_ns":self.elapsed,"served_first":self.served_first})
    }
}

struct Bridge {
    control: Endpoint,
    active: Endpoint,
    transcript: Vec<u8>,
    batches: Vec<String>,
    decisions: Vec<usize>,
    armed: bool,
    phases: [usize;2],
}

std::thread_local! {
    static BRIDGE: RefCell<Option<Bridge>> = const { RefCell::new(None) };
}

pub(crate) fn start() {
    let pair = Bridge {
        control:Endpoint::launch(0), active:Endpoint::launch(30),
        transcript:vec![], batches:vec![], decisions:vec![], armed:false, phases:[0,0],
    };
    BRIDGE.with(|b| assert!(b.replace(Some(pair)).is_none()));
}

pub(crate) fn begin_generation(epoch: usize) {
    BRIDGE.with(|b| {
        let mut borrow=b.borrow_mut();
        let pair=borrow.as_mut().unwrap();
        assert!(!pair.armed);
        pair.control.swap(epoch);
        pair.active.swap(epoch);
    });
}

pub(crate) fn arm(update: bool) {
    BRIDGE.with(|b| {
        let mut borrow=b.borrow_mut();
        let pair=borrow.as_mut().unwrap();
        assert!(!pair.armed);
        pair.armed=update;
    });
}

pub(crate) fn count() -> usize {
    BRIDGE.with(|b| b.borrow().as_ref().unwrap().batches.len())
}

pub(crate) fn after_decision(before: usize, update: bool) {
    BRIDGE.with(|b| {
        let mut borrow=b.borrow_mut();
        let pair=borrow.as_mut().unwrap();
        assert!(!pair.armed);
        assert_eq!(before + if update {1} else {0}, pair.batches.len());
        if update { pair.decisions.push(before); }
    })
}

pub(super) fn evaluate(old: &[i128], drive: &[i64], tau: u64, dt: u64)
    -> Option<(Vec<i128>, Vec<i64>)> {
    BRIDGE.with(|b| {
        let mut borrow=b.borrow_mut();
        let bridge=borrow.as_mut()?;
        assert_eq!((old.len(),drive.len()),(8,8));
        let mut batch=Vec::with_capacity(512);
        for (x,d) in old.iter().zip(drive) {
            batch.extend_from_slice(&x.to_be_bytes());
            batch.extend_from_slice(&d.to_be_bytes());
            batch.extend_from_slice(&tau.to_be_bytes());
            batch.extend_from_slice(&dt.to_be_bytes());
        }
        let direct=std::mem::take(&mut bridge.armed);
        let phase=if direct {0} else {1};
        let control_first=bridge.phases[phase] % 2 == 0;
        bridge.phases[phase]+=1;
        let response;
        let reference;
        if control_first {
            reference=bridge.control.invoke(&batch,direct,true);
            response=bridge.active.invoke(&batch,direct,false);
        } else {
            response=bridge.active.invoke(&batch,direct,true);
            reference=bridge.control.invoke(&batch,direct,false);
        }
        assert_eq!(response,reference,"cached HIA disagrees with uncached HIA");
        batch.extend_from_slice(&response);
        bridge.transcript.extend_from_slice(&batch);
        bridge.batches.push(Digest32::of_bytes(&batch).to_string());
        let mut states=Vec::with_capacity(8);
        let mut projections=Vec::with_capacity(8);
        for row in response.chunks_exact(24) {
            states.push(i128::from_be_bytes(row[..16].try_into().unwrap()));
            projections.push(i64::from_be_bytes(row[16..].try_into().unwrap()));
        }
        Some((states,projections))
    })
}

pub(crate) fn finish() -> Value {
    let mut pair=BRIDGE.with(|b| b.take().unwrap());
    assert!(!pair.armed && !pair.decisions.is_empty());
    let transcript=Digest32::of_bytes(&pair.transcript);
    let batches=pair.batches.len();
    let control=pair.control.close(batches,transcript);
    let active=pair.active.close(batches,transcript);
    json!({"artifact": ARTIFACT, "calls": batches*8, "transcript": transcript.to_string(),
           "batches": pair.batches, "decisions": pair.decisions,
           "paired": {"control":control,"active":active}})
}
