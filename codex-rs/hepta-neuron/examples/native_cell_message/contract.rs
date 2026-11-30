//! Recovery revision R1. Local numerical observations confer no authority.
use std::cell::RefCell;
use std::collections::BTreeMap;
use std::error::Error;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;
use std::rc::Rc;
use std::time::Instant;

use codex_hepta_types::Digest32;
use serde::Serialize;

pub type Result<T> = std::result::Result<T, Box<dyn Error>>;
pub type Times = BTreeMap<String, u128>;
pub const Q: i64 = 1 << 24;
pub const PROFILE: &str = concat!(
    "hepta.native-cell-message.math.recovery-r1;tree=10c6f026f5f85d1e8b95d218538391c71f1935bc;",
    "Atrain=[-7,-5,-3,-1,1,3,5,7]/8:A=a;",
    "Btrain=cartesian([-4,-3,-2,-1,0,1,2,3,4]/4):B=abs(a-b);",
    "heldout=cartesian([-13,-9,-5,-1,1,5,9,13]/16);a-outer,b-inner;",
    "Q24;Awidth=1;Bwidth=2;action=1,value=0,uncertainty=frozen0,abstain=0;",
    "SUM-ridge=1/4096;zero-parent1,candidate2;maxrows256,maxwidth64;",
    "delta=8Q,solver-payload4096,solver-terms10000;",
    "scalar=identity;pair=identity;sparse=[m-b,b-m,0,0,0],prediction=zeros;",
    "sparse-width5,top1,rates0,thresholds0,inhibition-empty,previous-none,seq1,time1;",
    "features=activation[0..2];abs(m)<=2Q,abs(b)<=Q;",
    "intact,cut-A-still-runs,mismatch=(37i+17)%N,flat-same-sparse;",
    "same-trained-B-zero-message-intervention;dyadic-A=a/2,B=2m+b,flat=a+b;",
    "fixed-topology,known-math,no-selection,DENY_ALL"
);

pub fn identity(label: &str) -> Digest32 {
    Digest32::of_parts(&[
        PROFILE.as_bytes(),
        &(label.len() as u64).to_be_bytes(),
        label.as_bytes(),
    ])
}

#[derive(Clone, Default)]
pub struct Meter(Rc<RefCell<BTreeMap<String, u64>>>);
impl Meter {
    pub fn hit(&self, name: &str) {
        *self.0.borrow_mut().entry(name.to_owned()).or_default() += 1;
    }
    pub fn snapshot(&self) -> BTreeMap<String, u64> {
        self.0.borrow().clone()
    }
}

pub fn timed<T>(times: &mut Times, name: &str, action: impl FnOnce() -> Result<T>) -> Result<T> {
    let started = Instant::now();
    let result = action();
    *times.entry(name.to_owned()).or_default() += started.elapsed().as_nanos();
    result
}

pub fn write_bytes(path: &Path, bytes: &[u8]) -> Result<Digest32> {
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    Ok(Digest32::of_bytes(bytes))
}

pub fn write_json<T: Serialize + ?Sized>(path: &Path, value: &T) -> Result<Digest32> {
    let mut bytes = serde_json::to_vec_pretty(value)?;
    bytes.push(b'\n');
    write_bytes(path, &bytes)
}
