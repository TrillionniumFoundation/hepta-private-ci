"""Build the exact comparator from the frozen pre-migration Agentd source."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / 'hia/tests/fixtures/cognitive_learned_order/cognitive_ranker.rs.txt'
FIXTURE_SHA = '31ba564230f41353c4402155c6ea61e9be9f18fe1c1b851f38ba4befabdc920e'
FIXTURE_OID = 'cd0a1860b11c33c152b3d59ad331c3bb311924fc'


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build_original(work, report):
    work.mkdir(parents=True, exist_ok=False)
    original = FIXTURE.read_bytes()
    require(hashlib.sha256(original).hexdigest() == FIXTURE_SHA
            and hashlib.sha1(b'blob ' + str(len(original)).encode() + b'\0' + original).hexdigest() == FIXTURE_OID,
            'frozen original Agentd source changed')
    matches = re.findall(r'^\s*(scored\.sort_by\([^\n]+\);)$', original.decode(), re.M)
    require(len(matches) == 1, 'original learned-ranking comparator is ambiguous')
    harness = r'''
use std::io::{Read, Write};
fn main() {
    let mut data = Vec::new();
    std::io::stdin().read_to_end(&mut data).unwrap();
    let mut cursor = 0;
    let mut output = std::io::stdout().lock();
    while cursor < data.len() {
        let length = u64::from_le_bytes(data[cursor..cursor+8].try_into().unwrap()) as usize;
        cursor += 8;
        let source = &data[cursor..cursor+length];
        cursor += length;
        assert_eq!(u64::from_le_bytes(source[..8].try_into().unwrap()), 1);
        let count = u64::from_le_bytes(source[8..16].try_into().unwrap()) as usize;
        assert!(count <= 1024);
        assert_eq!(source.len(), 16 + count * 8);
        let mut scored: Vec<(usize, i64)> = source[16..].chunks_exact(8).enumerate()
            .map(|(index, value)| (index, i64::from_le_bytes(value.try_into().unwrap()))).collect();
        ORIGINAL_COMPARATOR
        output.write_all(&((16 + count * 8) as u64).to_le_bytes()).unwrap();
        output.write_all(&1_u64.to_le_bytes()).unwrap();
        output.write_all(&(count as u64).to_le_bytes()).unwrap();
        for (index, _) in scored {
            output.write_all(&(index as u64).to_le_bytes()).unwrap();
        }
    }
}
'''.replace('ORIGINAL_COMPARATOR', matches[0])
    source, binary = work / 'original.rs', work / 'original'
    source.write_text(harness)
    requested = os.environ.get('HIA_ORACLE_RUSTC', 'rustc')
    selected = Path(shutil.which(requested) or requested).absolute()
    sysroot = subprocess.run([str(selected), '--print', 'sysroot'], capture_output=True, timeout=30)
    (work / 'rustc-sysroot.stdout').write_bytes(sysroot.stdout)
    (work / 'rustc-sysroot.stderr').write_bytes(sysroot.stderr)
    require(sysroot.returncode == 0, 'selected Rust compiler sysroot unavailable')
    compiler = (Path(sysroot.stdout.decode().strip()) / 'bin/rustc').resolve(strict=True)
    command = [str(compiler), '--edition=2024', '-C', 'opt-level=2', str(source), '-o', str(binary)]
    compiled = subprocess.run(command, capture_output=True, timeout=120)
    (work / 'original-build.stdout').write_bytes(compiled.stdout)
    (work / 'original-build.stderr').write_bytes(compiled.stderr)
    report['original'] = {'fixture_sha256': FIXTURE_SHA, 'fixture_git_oid': FIXTURE_OID,
                          'source_commit': 'bb66dbde4c2188167064b68c67ae201c9d8fdacf',
                          'comparator': matches[0], 'selected_rustc': str(selected), 'compiler': str(compiler),
                          'compiler_sha256': sha(compiler), 'command': command,
                          'compile_returncode': compiled.returncode, 'harness_sha256': sha(source)}
    require(compiled.returncode == 0, 'original Rust comparator build failed')
    report['original']['binary_sha256'] = sha(binary)
    return binary, {str(p): sha(p) for p in (FIXTURE, Path(__file__).resolve(), source, binary, compiler)}
