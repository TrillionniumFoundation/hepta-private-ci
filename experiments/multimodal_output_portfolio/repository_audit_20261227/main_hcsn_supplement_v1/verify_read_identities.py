"""Read existing text/JSON metadata only. No candidate import or numeric replay."""
from pathlib import Path
import hashlib
import json

ROOT = Path('/workspace/scratch/29c21622cfa1/repo_audit_main_complete_delta_v1')
SOURCE = ROOT / 'read_sources'
OUT = Path('/workspace/scratch/29c21622cfa1/ndu_main_hcsn_supplement_review_v1')
HEAD = '1dc642a0fa2ed57099c962476e4bbdd75de66ce9'
FOLDERS = ('moving_contraction_20261227', 'scaled_cascade_20261227',
           'sequential_preserved_edit_20261227', 'supervised_target_edit_20261227',
           'temporal_target_edit_20261227')
RECEIPTS = (
    'tools/hcsn/sequential_preserved_edit_20261227/QUALIFICATION.json',
    'tools/hcsn/moving_contraction_20261227/results/final_verified/QUALIFICATION.json',
    'tools/hcsn/supervised_target_edit_20261227/QUALIFICATION_current.json',
    'tools/hcsn/temporal_target_edit_20261227/QUALIFICATION_recovered.json',
    'tools/hcsn/scaled_cascade_20261227/results/local/QUALIFICATION.json',
)


def raw(path):
    b = path.read_bytes()
    if len(b) > 256 * 1024:
        raise ValueError('metadata file over fixed 256 KiB bound')
    return b


def identity(path):
    b = raw(path)
    return dict(path=str(path.relative_to(SOURCE)), bytes=len(b),
                sha256=hashlib.sha256(b).hexdigest(),
                git_blob_sha1=hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest())


def save(name, value):
    b = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with (OUT / name).open('xb') as f:
        f.write(b)


def main():
    census = json.loads(raw(ROOT / 'CONTENT_CENSUS.json'))
    fetched = json.loads(raw(ROOT / 'FETCH_IDENTITY_RESULT.json'))
    assert census['head'] == HEAD and fetched['passed'] is True
    c = {x['path']: x for x in census['paths']}
    f = {x['path']: x for x in fetched['files']}
    selected = []
    for folder in FOLDERS:
        for path in sorted((SOURCE / 'tools/hcsn' / folder).iterdir()):
            if path.is_file() and (path.name in ('README.md', 'THEORY.md', 'qualify.py')
                                   or path.name.startswith('test')):
                selected.append(path)
    selected += [SOURCE / 'research/hcsn_audit_20261227' / x for x in
                 ('README.md', 'RESEARCH_ZH.md', 'WEIGHT_EDITING_RESEARCH_ZH.md', 'INDEPENDENT_REVIEW.md')]
    assert len(selected) == 19
    rows = []
    for path in selected:
        b = raw(path)
        b.decode('utf8', errors='strict')
        pin = identity(path)
        for k in ('bytes', 'git_blob_sha1'):
            assert pin[k] == c[pin['path']][k]
        for k in ('bytes', 'sha256', 'git_blob_sha1'):
            assert pin[k] == f[pin['path']][k]
        pin.update(full_semantic_read=True, fetch_original=f[pin['path']]['fetch_original'])
        rows.append(pin)
    assert sum(x['bytes'] for x in rows) == 175667
    read_map = {r['path']: r for r in rows}
    evidence = []
    for name in RECEIPTS:
        path = SOURCE / name
        item = identity(path)
        for k in ('bytes', 'sha256', 'git_blob_sha1'):
            assert item[k] == f[name][k]
        data = json.loads(raw(path))
        fields = {k: data[k] for k in ('schema', 'passed', 'tests', 'failures', 'errors',
                  'skipped', 'checks', 'actual', 'target', 'admission', 'work', 'scope',
                  'environment', 'elapsed_seconds', 'wall_seconds') if k in data}
        comparisons = []
        for member, h in data.get('source_hashes', data.get('source_identities', {})).items():
            candidate = 'tools/hcsn/' + member
            if candidate in read_map:
                comparisons.append(dict(member=candidate, saved_sha256=h,
                    current_sha256=read_map[candidate]['sha256'],
                    equal=h == read_map[candidate]['sha256']))
        item.update(inspected_fields=fields, source_pins_in_full_read_scope=comparisons,
                    read_scope='JSON metadata/result summary only; no independent trajectory/archive audit')
        evidence.append(item)
    save('READ_LIST.json', dict(schema='ndu.hcsn-main-supplement.read-list.v1',
         fixed_main=HEAD, source_root=str(SOURCE), files=rows, count=19, total_bytes=175667,
         verification='Local bytes against peer fixed Git-fetch identity and content census; no new remote Git reads'))
    save('SAVED_RECEIPT_METADATA.json', dict(schema='ndu.hcsn-main-supplement.receipt-metadata.v1',
         files=evidence, count=5, candidate_imports=0, qualification_replays=0,
         scope='Original metadata inspected; historical success remains attributed to its original receipt'))
    print(json.dumps(dict(full_read_files=len(rows), full_read_bytes=sum(x['bytes'] for x in rows),
        receipt_metadata_files=len(evidence), selected_source_pin_comparisons=sum(len(x['source_pins_in_full_read_scope']) for x in evidence),
        selected_source_pin_mismatches=[y for x in evidence for y in x['source_pins_in_full_read_scope'] if not y['equal']],
        candidate_imports=0, science=0)))


if __name__ == '__main__':
    main()
