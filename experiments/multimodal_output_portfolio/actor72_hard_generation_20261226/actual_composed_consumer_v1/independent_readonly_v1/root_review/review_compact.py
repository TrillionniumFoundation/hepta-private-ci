"""Root review of a full compact C audit plus authoritative remote identities.

The complete 28 MB remote audit archive remains remote. This program does not
claim to copy it; it fully checks the 59-member compact package and 72 original
gradient words, alongside the independent normal and complete archive identity.
"""
import ast
import hashlib
import json
from pathlib import Path
import struct
import sys
import zipfile

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from review_stage449_actuals import normal, tool, pin

ROOT = Path(__file__).resolve().parent
AUDIT = BASE / 'repo_audit_actor72_c_readonly_v1'


def main():
    streams = normal(tool(ROOT / 'STATUS_TOOL.original.json'), tool(ROOT / 'LOGS_TOOL.original.json'),
                     '1a2b58e47d5-d253-390ed', (982, 0))
    receipt = json.loads(streams['stdout'])
    assert receipt['passed']
    handoff = json.loads((AUDIT / 'FINAL_HANDOFF.json').read_text())
    assert handoff['passed'] and handoff['checks_passed'] == 858
    info = tool(ROOT / 'FULL_ARCHIVE_INFO_TOOL.original.json')
    assert {'bytes': info['size'], 'sha256': info['sha256']} == {k: handoff['archive'][k] for k in ['bytes', 'sha256']}
    assert handoff['archive']['not_in_compact_payload'] and handoff['archive']['members'] == 53
    cinfo = tool(ROOT / 'COMPACT_INFO_TOOL.original.json')
    compact = AUDIT / 'COMPACT_AUDIT.zip'; raw = compact.read_bytes()
    assert pin(raw) == {'bytes': cinfo['size'], 'sha256': cinfo['sha256']}
    eocd = raw.rfind(b'PK\x05\x06')
    assert eocd >= 0 and eocd + 22 + struct.unpack_from('<H', raw, eocd + 20)[0] == len(raw)
    checks, members, words = [], [], 0
    with zipfile.ZipFile(compact) as z:
        names = z.namelist(); assert len(names) == len(set(names)) == 59
        index = json.loads(z.read('COMPACT_PUBLICATION_INDEX.json'))
        rows = {v['publication_path']: v for v in index['files']}
        assert not index['complete_raw_archive_transferred']
        assert set(names) == set(rows) | {'COMPACT_PUBLICATION_INDEX.json', 'FINAL_HANDOFF.json'}
        for name in names:
            b = z.read(name)
            if name in rows:
                assert pin(b) == {k: rows[name][k] for k in ['bytes', 'sha256']}
            origin = Path(rows[name]['path']) if name in rows else AUDIT / name
            assert b == origin.read_bytes()
            members.append({'path': name, **pin(b)})
        result = json.loads(z.read('actual_originals/READBACK_RESULT.json'))
        assert result['passed'] and result['saved_returns_verified']
        assert result['original_C_job_id'] == '1a2b583302a-d253-38eca'
        assert result['original_G_status'] == 'FAILED' and not result['original_G_relabelled_success']
        for k, n in [('actual_named_calls', 35), ('actual_capture_count', 72), ('actual_event_count', 2),
                     ('actual_frame_count', 74), ('actual_ACK_groups', 4), ('parameter_bar_words', 72)]:
            assert result[k] == n
        checks = json.loads(z.read('actual_originals/CHECKS.json'))['checks']
        assert len(checks) == result['checks_passed'] == 858 and all(x['passed'] for x in checks)
        for name, meta in result['reports'].items():
            if 'actual_originals/' + name in names:
                assert pin(z.read('actual_originals/' + name)) == meta
        words_report = json.loads(z.read('actual_originals/C_GRADIENT_WORDS.json'))
        assert words_report['blocks'] == result['original_NPY_exports']
        assert words_report['new_FD_calls'] == words_report['new_gradient_computations'] == 0
        kernel = json.loads((BASE / 'root_actor72_actual_c1/originals/KERNEL_RESULT.original.json').read_text())
        assert words_report['external_ce'] == result['saved_external_ce'] == kernel['external_ce']
        for name, meta in words_report['blocks'].items():
            b = z.read('actual_originals/gradient_originals/' + name + '.npy')
            assert pin(b) == meta['npy_original']
            assert b[:8] == b'\x93NUMPY\x01\x00'
            header_bytes = struct.unpack_from('<H', b, 8)[0]
            header = ast.literal_eval(b[10:10 + header_bytes].decode())
            data = b[10 + header_bytes:]
            assert header == {'descr': '<f8', 'fortran_order': False, 'shape': tuple(meta['shape'])}
            assert pin(data) == meta['raw_f64']
            expected = b''.join(struct.pack('<d', float.fromhex(x)) for x in meta['word_hex'])
            assert data == expected and len(data) == 8 * meta['words']
            assert kernel['parameter_bars'][name] == {'shape': meta['shape'], 'words_digest': meta['typed_digest']}
            words += meta['words']
        assert words == 72
        mf = json.loads(z.read('actual_originals/FILE_MANIFEST.json'))
        assert len(mf['files']) + 1 == 53 and mf['inventory_errors'] == []
    out = {'schema': 'ndu.C-readonly.root-compact-review.v1', 'passed': True,
        'normal_job_id': '1a2b58e47d5-d253-390ed', 'normal_complete_durable_bytes': [982, 0],
        'independent_checks_passed': 858, 'complete_compact': pin(raw), 'compact_members': members,
        'original_gradient_words_checked': words, 'full_audit_archive': handoff['archive'],
        'complete_raw_archive_copied_to_root': False,
        'full_raw_member_validation': 'Performed by the separately completed pinned-source remote read-only audit; its complete normal, result, manifest and whole archive identity are directly verified here.',
        'root_new_scientific_calls': 0, 'gradient_FD_qualification_claimed': False}
    (ROOT / 'ROOT_COMPACT_REVIEW.json').write_text(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'passed': True, 'compact_members': len(members), 'checks': len(checks), 'gradient_words': words}))


if __name__ == '__main__':
    main()
