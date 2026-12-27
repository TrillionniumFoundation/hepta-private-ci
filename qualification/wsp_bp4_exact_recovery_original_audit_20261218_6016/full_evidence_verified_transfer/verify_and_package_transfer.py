"""Read-only archive integrity check; never imports or executes archived code."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import stat
import zipfile

ROOT = Path(__file__).resolve().parent
NAME = 'Hepta_Fit53_BP4_Centered_Pair_Original_Actor_Full_Evidence_20261218.private.zip'
EXPECTED_SHA = 'ed93abae4d6bd4bb725c6463daad95a712616b9c5e074798587fe685fe9374c0'
EXPECTED_BYTES = 7466777

def dump(name, obj):
    data = (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    p = ROOT / name
    if p.exists():
        assert p.read_bytes() == data, name
    else:
        p.write_bytes(data)
    return p

def unpack(r):
    if isinstance(r, dict) and r.get('structuredContent') is not None:
        return r['structuredContent']
    for item in r.get('content', []):
        if item.get('type') == 'text':
            try:
                return json.loads(item['text'])
            except (ValueError, TypeError):
                pass
    return None

archive = ROOT / NAME
raw = archive.read_bytes()
assert len(raw) == EXPECTED_BYTES
assert hashlib.sha256(raw).hexdigest() == EXPECTED_SHA
extracted = ROOT / 'verified_extracted'
extracted.mkdir(exist_ok=True)
checked = []
with zipfile.ZipFile(archive) as z:
    infos = z.infolist()
    assert len(infos) == 728 and len({i.filename for i in infos}) == 728
    assert sum(i.file_size for i in infos) <= 512 * 1024 * 1024
    for info in infos:
        rel = PurePosixPath(info.filename)
        assert not rel.is_absolute() and all(p not in ('', '..') for p in rel.parts)
        assert '\\' not in info.filename and not info.is_dir()
        assert not stat.S_ISLNK(info.external_attr >> 16)
    manifest_raw = z.read('ALL_EVIDENCE_MANIFEST.json')
    manifest = json.loads(manifest_raw)
    rows = manifest['files']
    assert len(rows) == 727
    assert len({r['path'] for r in rows}) == 727
    assert {r['path'] for r in rows} | {'ALL_EVIDENCE_MANIFEST.json'} == set(z.namelist())
    for row in rows:
        b = z.read(row['path'])
        assert len(b) == row['bytes'], row['path']
        assert hashlib.sha256(b).hexdigest() == row['sha256'], row['path']
        checked.append({'path': row['path'], 'bytes': len(b), 'sha256': row['sha256']})
    for name in z.namelist():
        dst = extracted.joinpath(*PurePosixPath(name).parts)
        dst.parent.mkdir(parents=True, exist_ok=True)
        b = z.read(name)
        if dst.exists():
            assert dst.is_file() and not dst.is_symlink() and dst.read_bytes() == b, name
        else:
            with dst.open('xb') as f:
                f.write(b)
        os.chmod(dst, 0o600)
    uncompressed = sum(i.file_size for i in infos)

attempts = []
for p in sorted(ROOT.glob('read_batch_*.private.json')):
    for entry in json.loads(p.read_text()):
        response = entry['response']
        parsed = unpack(response)
        metadata = dict(parsed) if isinstance(parsed, dict) else None
        if metadata is not None:
            metadata.pop('data_base64', None)
        attempts.append({
            'batch': p.name,
            'chunk_index': entry['chunk_index'],
            'attempt': entry.get('attempt', 1),
            'request': entry['request'],
            'is_error': bool(response.get('isError')),
            'response_metadata': metadata,
            'raw_response_canonical_sha256': hashlib.sha256(json.dumps(response, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest(),
            'raw_failure_response': response if response.get('isError') else None,
            'success_payload_reconstructible_from_verified_archive': not bool(response.get('isError')),
        })
assert len(attempts) == 137
dump('READ_ATTEMPTS.private.json', {'schema': 'hepta.archive-transfer-attempts.v1', 'attempts': attempts})
receipt = {
    'schema': 'hepta.original-actor-archive-manifest-verification.v1',
    'archive_name': NAME, 'archive_bytes': len(raw), 'archive_sha256': EXPECTED_SHA,
    'manifest_sha256': hashlib.sha256(manifest_raw).hexdigest(),
    'manifest_bytes': len(manifest_raw), 'manifest_rows': len(rows),
    'manifest_files_passed': len(checked), 'zip_file_count': len(infos),
    'total_uncompressed_bytes': uncompressed,
    'only_unlisted_member': 'ALL_EVIDENCE_MANIFEST.json',
    'all_paths_safe': True, 'all_member_sizes_and_sha256_match': True,
    'read_attempts': len(attempts), 'failed_reads': sum(x['is_error'] for x in attempts),
    'model_forwards': 0, 'dynamic_programming_evaluations': 0, 'optimizer_calls': 0,
    'archived_source_executed': False, 'scientific_results_recomputed': False,
    'verified_files': checked,
}
dump('MANIFEST_VERIFICATION.json', receipt)
readme = '''# Original Actor audit: verified full evidence transfer\n\nThis package preserves the exact 7,466,777-byte desktop evidence ZIP, SHA256\ned93abae4d6bd4bb725c6463daad95a712616b9c5e074798587fe685fe9374c0.\nThe original ZIP contains 728 files: its 727 manifest-listed files and the manifest itself.\nAll listed sizes and SHA256 digests were checked after fixed-version transfer.\n\nThe transfer made 137 bounded reads (114 successful chunks, 23 failed reads).\nAll requests, attempt identities, response metadata, and complete failure responses\nare retained. Successful base64 payloads are omitted from the compact ledger because\nthe exact verified archive reconstructs their bytes; their response hashes are retained.\nThe original raw successful tool responses remain in the working transfer directory.\n\nThis operation only transferred, hashed, and extracted files. It executed no archived\nsource and performed no model forward, optimization, or dynamic programming.\nThe transfer adds no new scientific quality result.\n'''
readme_path = ROOT / 'README_TRANSFER.md'
if readme_path.exists():
    assert readme_path.read_text() == readme
else:
    readme_path.write_text(readme)
members = [NAME, 'README_TRANSFER.md', 'TRANSFER_PROTOCOL.json', 'INFO_ATTEMPTS.private.json',
           'TRANSFER_ASSEMBLY.json', 'READ_FAILURES.private.json', 'READ_ATTEMPTS.private.json',
           'MANIFEST_VERIFICATION.json', 'assemble_verified_archive.py', Path(__file__).name]
outer = ROOT / 'Hepta_Fit53_BP4_Centered_Pair_Full_Evidence_Verified_Transfer_20261218.private.zip'
assert not outer.exists(), 'Do not rebuild or overwrite a completed Library payload'
with zipfile.ZipFile(outer, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for name in members:
        info = zipfile.ZipInfo(name, (2026, 12, 18, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o600 << 16
        z.writestr(info, (ROOT / name).read_bytes())
outer_bytes = outer.read_bytes()
summary = {k: v for k, v in receipt.items() if k != 'verified_files'}
summary.update({'library_payload_path': str(outer), 'library_payload_bytes': len(outer_bytes),
                'library_payload_sha256': hashlib.sha256(outer_bytes).hexdigest(),
                'library_payload_members': len(members), 'library_save_started': False})
dump('DELIVERY_MANIFEST.json', summary)
print(json.dumps(summary, ensure_ascii=False, indent=2))
