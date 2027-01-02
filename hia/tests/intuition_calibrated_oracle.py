"""Compile the fixed c9ae numeric decision body and its original helper functions."""
import hashlib
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / 'fixtures/intuition_calibrated/manifest.json'
REVISION = 'c9aecced79779485e57883d3e967137e7a887612'


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest['schema'] == 'codex.hia.intuition-calibrated-original.v1'
    assert manifest['revision'] == REVISION
    assert set(manifest['files']) == {
        'calibrated', 'intuition_lib', 'types_fixed', 'types_identity',
        'types_bounded', 'types_digest',
    }
    originals = {}
    for name, row in manifest['files'].items():
        path = ROOT / row['path']
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ('bytes', 'sha256', 'git_blob')), path
        originals[name] = path.read_bytes()
    blocks = {}
    for name, row in manifest['blocks'].items():
        raw = originals[row['file']][row['byte_start']:row['byte_end']]
        assert len(raw) == row['bytes'] == row['byte_end'] - row['byte_start']
        assert hashlib.sha256(raw).hexdigest() == row['sha256'], name
        assert hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == row['git_blob'], name
        blocks[name] = raw.decode('utf-8')
    assert manifest['original_numeric_blocks'] == [
        'reduction', 'validate_assignment', 'select', 'output_distribution',
    ]
    assert blocks['max_candidates'] == 'const MAX_CANDIDATES: usize = 128;\n'
    frame = ROOT / manifest['framing']['path']
    actual_frame = identity(frame)
    assert all(actual_frame[key] == manifest['framing'][key]
               for key in ('bytes', 'sha256', 'git_blob'))
    generated = 'use std::collections::BTreeSet;\nuse std::fmt;\nuse std::io::{self, Read, Write};\n'
    generated += 'mod bounded {\n' + originals['types_bounded'].decode() + '\n}\n'
    generated += 'pub use bounded::{BoundedText, BoundedValueError};\n'
    generated += 'mod identity {\n' + originals['types_identity'].decode() + '\n}\n'
    generated += 'use identity::{AuthorityPosture, StableId};\n'
    generated += 'mod fixed {\n' + originals['types_fixed'].decode() + '\n}\n'
    generated += 'use fixed::{FixedQ32, ProbabilityQ32};\n'
    generated += blocks['digest_definition'] + '\nimpl Digest32 {\n'
    generated += blocks['digest_zero_and_from_array'] + blocks['digest_is_zero'] + '\n}\n'
    generated += blocks['digest_debug_display'] + '\n'
    generated += blocks['max_candidates'] + blocks['types'] + blocks['routing']
    generated += '''
type NumericResult = (
    CalibratedDispositionV1,
    Vec<CalibratedCandidatePropensityV1>,
    ProbabilityQ32,
    ProbabilityQ32,
);
fn original_reduce(
    request: CalibratedDecisionRequestV1,
    routing: KernelRiskRouting,
) -> Result<NumericResult, CalibratedError> {
'''
    generated += blocks['reduction']
    generated += '    Ok((disposition, propensities, abstain_probability, slow_path_probability))\n}\n'
    for name in ['validate_assignment', 'select', 'output_distribution']:
        generated += blocks[name] + '\n'
    generated += frame.read_text(encoding='utf-8')
    return generated, manifest


def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file(), 'explicit Rust compiler required'
    generated, manifest = source()
    source_path = work / 'original_oracle.rs'
    source_path.write_text(generated, encoding='utf-8')
    report['original_source'] = identity(source_path)
    report['original_source_authority'] = manifest
    report['inputs'][str(source_path)] = report['original_source']['sha256']
    version = command([rustc, '--version', '--verbose'], work, 'rustc-version', report).read_text()
    assert version.splitlines()[0].split()[1] == '1.96.0', version
    sysroot_path = command([rustc, '--print', 'sysroot'], work, 'rustc-sysroot', report)
    sysroot = Path(sysroot_path.read_text().strip()).resolve(strict=True)
    paths = {rustc.resolve(strict=True), (sysroot / 'bin/rustc').resolve(strict=True)}
    paths.update(p.resolve(strict=True) for p in (sysroot / 'lib').glob('*rustc_driver*'))
    paths.update(p.resolve(strict=True) for p in (sysroot / 'lib').glob('*LLVM*'))
    assert any('rustc_driver' in str(p) for p in paths), 'actual compiler driver missing'
    report['original_tool_inputs'] = {str(p): identity(p) for p in sorted(paths)}
    report['inputs'].update({p: row['sha256'] for p, row in report['original_tool_inputs'].items()})
    binaries = {}
    for name, opt, checks in [('checked', '0', 'yes'), ('optimized', '2', 'no')]:
        binary = work / f'original-{name}'
        command([rustc, '--edition=2024', '--crate-name', 'intuition_calibrated_original',
                 '-C', f'opt-level={opt}', '-C', f'overflow-checks={checks}',
                 source_path, '-o', binary], work, f'compile-{name}', report)
        binaries[name] = binary
        report['inputs'][str(binary)] = identity(binary)['sha256']
    report['original_binaries'] = {name: identity(path) for name, path in binaries.items()}
    return binaries
