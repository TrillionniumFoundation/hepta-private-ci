"""Static-only source closure. This never imports or evaluates candidate functions."""
from pathlib import Path
import ast
import hashlib
import json
import os
import stat
import zipfile

ROOT = Path(__file__).resolve().parent


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(x):
    return (json.dumps(x, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()


def create(name, value):
    raw = encoded(value)
    p = ROOT / name
    with p.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    if p.read_bytes() != raw:
        raise IOError('static metadata readback')
    return pin(raw)


def main():
    py, identities = [], []
    for p in sorted(ROOT.rglob('*')):
        if p.is_dir():
            continue
        if p.is_symlink():
            raise ValueError('canonical source cannot be a symlink')
        raw = p.read_bytes()
        rel = p.relative_to(ROOT).as_posix()
        identities.append({'path': rel, **pin(raw)})
        if p.suffix == '.py':
            tree = ast.parse(raw, filename=rel)
            compile(tree, rel, 'exec', dont_inherit=True)
            py.append({'path': rel, **pin(raw)})
    core_raw = (ROOT/'core/text_q13_composed.core.json').read_bytes()
    core = json.loads(core_raw)
    assert core['schema'] == 'hepta.hia.program.v9' and core['exports'] == ['q13_compose']
    fs = {f['name']: f for f in core['functions']}
    assert set(fs) == {'q13_signed', 'q13_compose'}
    expected_params = {'q13_signed': ['u64', 'bool'], 'q13_compose': ['u64']*5+['bool']}
    allowed = {'const', 'int.add.wrap', 'int.sub.wrap', 'int.mul.wrap', 'bit.and', 'compare.ne', 'select', 'call'}
    counts = {}
    calls = 0
    for name, f in fs.items():
        assert f['effects'] == [] and f['returns'] == ['u64'] and len(f['blocks']) == 1
        assert [p['type'] for p in f['params']] == expected_params[name]
        b = f['blocks'][0]
        assert b['id'] == f['entry'] and b['params'] == f['params']
        known = {p['name']: p['type'] for p in f['params']}
        for op in b['ops']:
            assert op['op'] in allowed and all(a in known for a in op['args']) and len(op['out']) == 1
            out = op['out'][0]
            assert out['name'] not in known and out['type'] in ['bool', 'u64']
            if op['op'] == 'call':
                assert name == 'q13_compose' and op['attrs'] == {'function': 'q13_signed'}
                assert [known[a] for a in op['args']] == expected_params['q13_signed'] and out['type'] == 'u64'
                calls += 1
            elif op['op'] == 'select':
                assert [known[a] for a in op['args']] == ['bool', 'u64', 'u64'] and out['type'] == 'u64'
            elif op['op'] == 'const':
                assert not op['args'] and type(op['attrs']['value']) is int and 0 <= op['attrs']['value'] < 1 << 64
            else:
                assert [known[a] for a in op['args']] == ['u64', 'u64']
                assert out['type'] == ('bool' if op['op'] == 'compare.ne' else 'u64')
            known[out['name']] = out['type']
        assert b['term']['op'] == 'ret' and len(b['term']['values']) == 1 and known[b['term']['values'][0]] == 'u64'
        counts[name] = len(b['ops'])
    assert counts == {'q13_signed': 3, 'q13_compose': 25} and calls == 4
    expanded = counts['q13_compose'] - calls + calls*counts['q13_signed']
    assert expanded == 33 and sum(counts.values()) == 28
    lock = json.loads((ROOT/'contracts/INPUT_LOCK.json').read_bytes())
    for row in lock['copied_sources']:
        assert pin((ROOT/row['path']).read_bytes()) == {k: row[k] for k in ['bytes', 'sha256']}
    runtime_imports = {}
    for name in ['source/compose_saved.py', 'source/compose_io.py', 'source/run_once.py']:
        tree = ast.parse((ROOT/name).read_bytes(), filename=name)
        mods = []
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                mods.extend(a.name for a in n.names)
            elif isinstance(n, ast.ImportFrom):
                mods.append(n.module)
        assert not any(m and m.split('.')[0] in {'math', 'decimal', 'fractions', 'numpy', 'torch', 'q13_math', 'hia_safe_core', 'subprocess', 'socket', 'requests'} for m in mods)
        runtime_imports[name] = mods
    static = {'schema': 'ndu.q13-composed.static-review.v1', 'passed': True, 'scope': 'Source bytes, AST/compile-only, literal Core structure/counts; no candidate interpretation or saved-class extraction.',
              'python_files': py, 'core': pin(core_raw), 'source_operations': 28, 'expanded_operations_by_source_count': expanded,
              'source_callsites': calls, 'runtime_imports': runtime_imports, 'inherited_sources_unchanged': len(lock['copied_sources']),
              'official_checker_imports': 0, 'Core_or_quantizer_or_extractor_runs': 0, 'new_numeric_results': 0,
              'preparation': {'tool_chunk': 'a16a0e', 'exit_code': 0, 'kind': 'static Core construction and nine exact source copies'},
              'interrupted_authoring': 'Some patch submissions were explicitly aborted before dispatch; final files are only successful writes. These are not candidate execution attempts.'}
    create('STATIC_REVIEW.json', static)
    members = []
    for p in sorted(ROOT.rglob('*')):
        if p.is_file():
            members.append({'path': p.relative_to(ROOT).as_posix(), **pin(p.read_bytes())})
    mf = {'schema': 'ndu.q13-composed.source-manifest.v1', 'member_count': len(members), 'members': members}
    mfpin = create('SOURCE_MANIFEST.json', mf)
    handoff = {'schema': 'ndu.q13-composed.source-handoff.v1', 'status': 'SOURCE_ONLY', 'root': str(ROOT),
               'source_manifest': mfpin, 'member_count': len(members), 'core': {'path': 'core/text_q13_composed.core.json', **pin(core_raw)},
               'entry': 'source/run_once.py', 'argv_after_python_I_B': ['source/run_once.py', 'PACKAGE_ROOT', 'ROOT_BINDING.json', 'NEW_OUTPUT_DIR', mfpin['sha256']],
               'fixed_counts': {'classes': 752, 'planned_native_calls': 4512, 'metadata_calls': 777, 'batches': 24, 'cases_per_batch': 188},
               'resources': json.loads((ROOT/'contracts/COUNTS_AND_LIMITS.json').read_bytes()),
               'old_archive': lock['fixed']['archive'], 'dependencies': 'All source dependencies are in this manifest. Eight actual input descriptors remain external, with immutable length/SHA and path-only relocation.',
               'qualification_not_run': True, 'HIA_not_run': True, 'old_unsupported_preserved': True,
               'next_root_step': 'Review source; fill a separate actual binding; run the one metadata transform. New HIA admission/proof/execution is separate and must preserve all 4512 returns and MAP edges.'}
    hpin = create('HANDOFF.json', handoff)
    zip_path = ROOT/'SOURCE_ONLY.zip'
    names = [r['path'] for r in members] + ['SOURCE_MANIFEST.json', 'HANDOFF.json']
    with zip_path.open('xb') as f:
        with zipfile.ZipFile(f, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for n in names:
                z.writestr(n, (ROOT/n).read_bytes())
        f.flush(); os.fsync(f.fileno())
    with zipfile.ZipFile(zip_path) as z:
        assert z.namelist() == names
        for n in names:
            assert z.read(n) == (ROOT/n).read_bytes()
    bundle = {'members': len(names), 'archive': {'path': 'SOURCE_ONLY.zip', **pin(zip_path.read_bytes())},
              'handoff': hpin, 'source_manifest': mfpin, 'all_source_zip_members_readback': True,
              'actual_candidate_or_extractor_runs': 0}
    create('PACKAGE_INDEX.json', bundle)
    for p in ROOT.rglob('*'):
        if p.is_file():
            p.chmod(0o444)
    print(json.dumps(bundle, sort_keys=True))


if __name__ == '__main__':
    main()
