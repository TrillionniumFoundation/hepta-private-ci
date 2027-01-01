"""Execute the original Rust artifact validator and ratio as the reference."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / 'hia/tests/fixtures/tabular_cell_bounds/learned.rs.txt'
FIXTURE_SHA = '096e386bfb85559d91886a1bf7c3ca85166d7d4100661238680cb3077fbfd41c'
FIXTURE_OID = 'd3c69947553c8c108c7c7dc3cfc33ee1ccb40f22'


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def original_source():
    raw = FIXTURE.read_bytes()
    require(sha(FIXTURE) == FIXTURE_SHA and hashlib.sha1(
        b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == FIXTURE_OID,
        'original artifact validator fixture changed')
    text = raw.decode()
    snippets = {}
    for name, pattern in (
        ('ratio', r'^fn round_ratio\(.*?^}\n'),
        ('validator', r'^pub\(crate\) fn validate_tabular_artifact\(.*?^}\n'),
        ('cell', r'^pub struct TabularOperatorCellV1 \{.*?^}\n'),
        ('artifact', r'^pub struct TabularOperatorArtifactV1 \{.*?^}\n'),
    ):
        matches = re.findall(pattern, text, re.M | re.S)
        require(len(matches) == 1, 'ambiguous original extraction: ' + name)
        snippets[name] = matches[0]
    return snippets


def build_original(work, report):
    work.mkdir(parents=True, exist_ok=False)
    snippets = original_source()
    harness = r'''
#![allow(dead_code, private_interfaces)]
use std::collections::{BTreeMap, BTreeSet};
use std::io::{Read, Write};
#[derive(Clone, Copy, Debug, Ord, PartialOrd, Eq, PartialEq)]
struct FixedQ32(i64);
impl FixedQ32 { fn raw(self) -> i64 { self.0 } }
#[derive(Clone, Copy, Debug, Ord, PartialOrd, Eq, PartialEq)]
struct StableId(u64);
#[derive(Clone, Copy, Debug, Ord, PartialOrd, Eq, PartialEq)]
struct Digest32(u64);
impl Digest32 { fn is_zero(self) -> bool { self.0 == 0 } }
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Generation(u64);
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct AuthorityPosture;
impl AuthorityPosture { fn grants_any(self) -> bool { false } }
#[derive(Debug)]
enum LearnedOperatorError { Arithmetic }
#[derive(Debug)]
enum TabularPayloadError { Authority, Binding, Bounds, Grid }
const MAX_ACTIONS: usize = 128;
const MAX_CELLS: usize = 262_144;
const MAX_QUALIFIED_SAMPLES: usize = 1_000_000;
const MAX_SENSORS: usize = 4_096;
ORIGINAL_CELL
ORIGINAL_ARTIFACT
ORIGINAL_RATIO
ORIGINAL_VALIDATOR
fn answer(raw: &[u8]) -> [u8; 16] {
    assert_eq!(raw.len(), 48);
    let word = |offset: usize| u64::from_le_bytes(raw[offset..offset+8].try_into().unwrap());
    assert_eq!(word(0), 1);
    assert_eq!(word(40), 0);
    let accepted = if let Ok(count) = u32::try_from(word(8)) {
        let artifact = TabularOperatorArtifactV1 {
            artifact_id: StableId(1), producer_id: StableId(2), generation: Generation(1),
            objective_digest: Digest32(1), dataset_digest: Digest32(2),
            sensor_core_digest: Digest32(3), training_profile_digest: Digest32(4),
            artifact_digest: Digest32(5), authority: AuthorityPosture,
            cells: vec![TabularOperatorCellV1 {
                sensor_id: StableId(3), action_id: StableId(4), sample_count: count,
                minimum_target: FixedQ32(word(16) as i64),
                maximum_target: FixedQ32(word(24) as i64),
                mean_target: FixedQ32(word(32) as i64), evidence_digest: Digest32(6),
            }],
        };
        validate_tabular_artifact(&artifact).is_ok()
    } else { false };
    let mut result = [0_u8; 16];
    result[0..8].copy_from_slice(&1_u64.to_le_bytes());
    result[8..16].copy_from_slice(&u64::from(accepted).to_le_bytes());
    result
}
fn main() {
    let mut input = Vec::new(); std::io::stdin().read_to_end(&mut input).unwrap();
    assert_eq!(input.len() % 48, 0);
    let mut output = std::io::BufWriter::new(std::io::stdout().lock());
    for frame in input.chunks_exact(48) { output.write_all(&answer(frame)).unwrap(); }
    output.flush().unwrap();
}
'''
    for name in ('cell', 'artifact', 'ratio', 'validator'):
        harness = harness.replace('ORIGINAL_' + name.upper(), snippets[name])
    source, binary = work / 'original.rs', work / 'original'
    source.write_text(harness)
    requested = os.environ.get('HIA_ORACLE_RUSTC', 'rustc')
    selected = Path(shutil.which(requested) or requested).absolute()
    sysroot = subprocess.run([str(selected), '--print', 'sysroot'], capture_output=True, timeout=30)
    (work / 'rustc-sysroot.stdout').write_bytes(sysroot.stdout)
    (work / 'rustc-sysroot.stderr').write_bytes(sysroot.stderr)
    require(sysroot.returncode == 0, 'original Rust toolchain unavailable')
    compiler = (Path(sysroot.stdout.decode().strip()) / 'bin/rustc').resolve(strict=True)
    command = [str(compiler), '--edition=2024', '-C', 'opt-level=2', str(source), '-o', str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=120)
    (work / 'original-build.stdout').write_bytes(result.stdout)
    (work / 'original-build.stderr').write_bytes(result.stderr)
    report['original'] = {
        'fixture_sha256': FIXTURE_SHA, 'fixture_git_oid': FIXTURE_OID,
        'source_commit': '3240ae3b1ed365970078f0468959c294617d3cce',
        'verbatim_snippets': snippets, 'compiler': str(compiler), 'compiler_sha256': sha(compiler),
        'command': command, 'compile_returncode': result.returncode, 'harness_sha256': sha(source),
        'fixture_context': 'Original full artifact validator and ratio, executed on a single-cell artifact. Transparent signed FixedQ32, ordered identities and nonzero digest fixtures keep all nonnumerical bindings valid. Counts outside u32 return false before constructing the original u32 field.',
    }
    require(result.returncode == 0, 'original full artifact validator did not compile')
    report['original']['binary_sha256'] = sha(binary)
    return binary, {str(p): sha(p) for p in (FIXTURE, Path(__file__).resolve(), source, binary, compiler)}
