"""Retain the original Rust cell update and ties-to-even ratio as the oracle."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[2]
FIXTURE=ROOT/'hia/tests/fixtures/tabular_statistics/learned.rs.txt'
FIXTURE_SHA='096e386bfb85559d91886a1bf7c3ca85166d7d4100661238680cb3077fbfd41c'
FIXTURE_OID='d3c69947553c8c108c7c7dc3cfc33ee1ccb40f22'

def require(value,message):
    if not value:raise ValueError(message)

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def build_original(work,report):
    work.mkdir(parents=True,exist_ok=False)
    raw=FIXTURE.read_bytes()
    require(sha(FIXTURE)==FIXTURE_SHA and hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==FIXTURE_OID,'original learner source changed')
    source=raw.decode()
    updates=re.findall(r'(        group\.count = group\n.*?)(?=        group\.evidence\.push)',source,re.S)
    ratios=re.findall(r'^fn round_ratio\(.*?^}\n',source,re.M|re.S)
    require(len(updates)==len(ratios)==1,'original numeric extraction is ambiguous')
    harness=r'''
use std::io::{Read, Write};
#[derive(Clone, Copy, Debug, Ord, PartialOrd, Eq, PartialEq)]
struct FixedQ32(i64);
impl FixedQ32 { fn raw(self) -> i64 { self.0 } }
#[derive(Debug)]
enum LearnedOperatorError { Arithmetic }
struct CellAccumulator { count: usize, sum: i128, minimum: Option<FixedQ32>, maximum: Option<FixedQ32> }
struct Sample { target: FixedQ32 }
ORIGINAL_RATIO
fn step(raw: &[u8]) -> Result<[u8;64], LearnedOperatorError> {
    assert_eq!(raw.len(),72);
    let word=|offset:usize| u64::from_le_bytes(raw[offset..offset+8].try_into().unwrap());
    assert_eq!(word(0),1);assert!(word(8)<=1);assert_eq!(word(64),0);
    let count=usize::try_from(word(16)).unwrap();assert!(count<=1_000_000);
    let mut group=CellAccumulator { count, sum:i128::from_le_bytes(raw[24..40].try_into().unwrap()),
        minimum:if count==0 {None} else {Some(FixedQ32(word(40) as i64))},
        maximum:if count==0 {None} else {Some(FixedQ32(word(48) as i64))} };
    let mean=if word(8)==0 {
        assert!(count<1_000_000);
        let sample=Sample { target:FixedQ32(word(56) as i64) };
ORIGINAL_UPDATE
        0_i64
    } else {
        assert!(count>0);assert_eq!(word(56),0);
        i64::try_from(round_ratio(group.sum,i128::try_from(group.count).unwrap())?).unwrap()
    };
    let mut out=[0_u8;64];
    out[0..8].copy_from_slice(&1_u64.to_le_bytes());
    out[8..16].copy_from_slice(&(group.count as u64).to_le_bytes());
    out[16..32].copy_from_slice(&group.sum.to_le_bytes());
    out[32..40].copy_from_slice(&group.minimum.unwrap().raw().to_le_bytes());
    out[40..48].copy_from_slice(&group.maximum.unwrap().raw().to_le_bytes());
    out[48..56].copy_from_slice(&mean.to_le_bytes());
    Ok(out)
}
fn main() {
    let mut raw=Vec::new();std::io::stdin().read_to_end(&mut raw).unwrap();
    assert_eq!(raw.len()%72,0);
    let mut output=std::io::BufWriter::new(std::io::stdout().lock());
    for frame in raw.chunks_exact(72) { output.write_all(&step(frame).unwrap()).unwrap(); }
    output.flush().unwrap();
}
'''.replace('ORIGINAL_RATIO',ratios[0]).replace('ORIGINAL_UPDATE',updates[0])
    rs=work/'original.rs';binary=work/'original';rs.write_text(harness)
    selected=Path(shutil.which(os.environ.get('HIA_ORACLE_RUSTC','rustc')) or os.environ.get('HIA_ORACLE_RUSTC','rustc')).absolute()
    sysroot=subprocess.run([str(selected),'--print','sysroot'],capture_output=True,timeout=30)
    (work/'rustc-sysroot.stdout').write_bytes(sysroot.stdout);(work/'rustc-sysroot.stderr').write_bytes(sysroot.stderr)
    require(sysroot.returncode==0,'original Rust toolchain unavailable')
    compiler=(Path(sysroot.stdout.decode().strip())/'bin/rustc').resolve(strict=True)
    command=[str(compiler),'--edition=2024','-C','opt-level=2',str(rs),'-o',str(binary)]
    result=subprocess.run(command,capture_output=True,timeout=120)
    (work/'original-build.stdout').write_bytes(result.stdout);(work/'original-build.stderr').write_bytes(result.stderr)
    report['original']={'fixture_sha256':FIXTURE_SHA,'fixture_git_oid':FIXTURE_OID,'source_commit':'3240ae3b1ed365970078f0468959c294617d3cce','update':updates[0],'round_ratio':ratios[0],'compiler':str(compiler),'compiler_sha256':sha(compiler),'command':command,'compile_returncode':result.returncode,'harness_sha256':sha(rs),'transparent_fixture_type':'FixedQ32(i64), derived signed ordering; original checked i128 update and ratio statements copied verbatim'}
    require(result.returncode==0,'original Rust cell-statistics oracle did not compile')
    report['original']['binary_sha256']=sha(binary)
    return binary,{str(p):sha(p) for p in (FIXTURE,Path(__file__).resolve(),rs,binary,compiler)}
