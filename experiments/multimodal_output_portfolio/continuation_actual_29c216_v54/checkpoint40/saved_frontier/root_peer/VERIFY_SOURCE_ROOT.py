"""Root exact source/archive relation only; no candidate or consumer import."""
from pathlib import Path
import ast, hashlib, io, json, zipfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'ndu_theory/four_modal_saved_frontier_consumer_v1'
DELIVERY = ROOT / 'ndu_theory/four_modal_saved_frontier_consumer_v1_delivery'
OUT = Path(__file__).resolve().parent

def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

def main():
    m = (SOURCE / 'SOURCE_MANIFEST.json').read_bytes()
    assert pin(m) == {'bytes': 11303, 'sha256': '7727c856953f5a59d6a3a3675a2589bf319578eb8abfbbbeec7754c8cf0b615d'}
    mf = json.loads(m)
    expect = dict(mf['files'], **{'SOURCE_MANIFEST.json': pin(m)})
    raw = (DELIVERY / 'SOURCE_ORIGINALS.zip').read_bytes()
    assert pin(raw) == {'bytes': 223801, 'sha256': '028782b6b2ab6342ceac1ba26581e941ae5915fbb62a6df08438ee64a0974955'}
    assert raw[-22:-18] == b'PK\x05\x06' and raw[-2:] == b'\0\0'
    total = ast_count = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert set(z.namelist()) == set(expect) and len(z.infolist()) == len(expect) == 65
        assert not z.comment
        for member in z.infolist():
            b = z.read(member); total += len(b)
            assert pin(b) == expect[member.filename] and b == (SOURCE / member.filename).read_bytes()
            assert not member.is_dir() and not member.flag_bits & 1
            if member.filename.endswith('.py'):
                ast.parse(b, filename=member.filename); ast_count += 1
    assert ast_count == 35
    names = ['INSTALL_SOURCE.py', 'source/RUN_FRONTIER.py'] + ['source/frontier_' + n + '.py' for n in (
        'contract', 'geometry', 'words', 'bound', 'retained', 'extract', 'origin', 'io')]
    result = {'schema': 'ndu.root.four-modal-saved-frontier.source-peer.v1', 'passed': True,
        'source_manifest': pin(m), 'source_zip': pin(raw), 'whole_archive_members': 65,
        'manifest_payloads': 64, 'expanded_bytes': total, 'source_python_AST': ast_count,
        'new_active_source_full_semantic_read': {n: expect[n] for n in names},
        'inherited_inert_semantics_rereviewed_here': False,
        'root_review': pin((OUT / 'REVIEW_ZH.md').read_bytes()),
        'actual_scientific_calls': 0, 'actual_consumer_calls': 0, 'install_authorized': False,
        'new_arithmetic_verifier_implementation': None, 'new_arithmetic_verifier_actual': None,
        'producer_actual_admitted': None, 'parent_full_reader_actual_admitted': None}
    data = (json.dumps(result, sort_keys=True, indent=2) + '\n').encode()
    p = OUT / 'ROOT_SOURCE_PEER.json'
    if p.exists():
        assert p.read_bytes() == data
    else:
        with p.open('xb') as f:
            f.write(data)
    print(json.dumps({'passed': True, 'record': pin(data), 'expanded_bytes': total, 'new_actual': None}))

if __name__ == '__main__':
    main()
