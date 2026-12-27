"""Read complete preserved originals and archive; no scientific execution."""
import hashlib
import json
from pathlib import Path
import zipfile

root = Path('/workspace/scratch/29c21622cfa1/ndu_gaussian_psd_boundary_v1')
out = Path(__file__).resolve().parent
index = json.loads((root/'COMPLETE_ORIGINAL_INDEX.json').read_bytes())
checked = []
for entry in index['members']:
    data = (root/entry['name']).read_bytes()
    assert len(data) == entry['bytes']
    assert hashlib.sha256(data).hexdigest() == entry['sha256']
    checked.append(entry['name'])
archive_report = json.loads((root/'ARCHIVE_REPORT.json').read_bytes())
expected_archive = {e['name']:e for e in archive_report['members']}
archived = []
with zipfile.ZipFile(root/'ACTUAL.original.zip') as archive:
    assert len(archive.namelist()) == len(set(archive.namelist())) == len(expected_archive)
    for info in archive.infolist():
        data = archive.read(info.filename)
        expected = expected_archive[info.filename]
        assert data == (root/'actual_v1'/info.filename).read_bytes()
        assert len(data) == expected['bytes']
        assert hashlib.sha256(data).hexdigest() == expected['sha256']
        assert info.CRC == expected['crc32']
        archived.append(info.filename)
    assert archive.testzip() is None
result = json.loads((root/'actual_v1/returns/RESULT.json').read_bytes())
assert result['passed'] is True and result['attempted'] == 8 and result['predicate_count'] == 55
status = json.loads((root/'actual_v1/STATUS.original.json').read_bytes())
review = {
    'schema':'ndu.gaussian-psd.root-original-readback.v1',
    'indexed_originals':checked, 'archive_members':archived,
    'archive_root':'actual_v1', 'complete_sha_crc_eof':True,
    'saved_actual_status':status, 'saved_cases':8, 'saved_internal_predicates':55,
    'peer_theory':'repo_audit_gaussian_psd_peer_v1',
    'required_textual_corrigendum':'repo_audit_gaussian_psd_corrigendum_v1',
    'new_scientific_runs':0,
    'prior_readonly_attempt':{'status':'FAILED_ARCHIVE_PATH_MAPPING',
        'exception':'FileNotFoundError: Gaussian project root INPUT_AFTER.json',
        'correction':'Archive members are relative to actual_v1; no original changed or qualification replayed.'}
}
(out/'ROOT_REVIEW.json').write_text(json.dumps(review,indent=2,sort_keys=True)+'\n')
print(json.dumps({'passed':True,'indexed_originals':len(checked),'archive_members':len(archived),'new_scientific_runs':0}))
