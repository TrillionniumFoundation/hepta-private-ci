"""Join retained semantic-read ledgers by exact path and Git object identity."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'ROOT_JOINED_COVERAGE'


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def package(name):
    raw = (ROOT / name).read_bytes()
    result = {}
    for item in json.loads(raw)['files']:
        content = item['content'].encode()
        if pin(content) != {k: item[k] for k in ('bytes', 'sha256')}:
            raise ValueError('retained member identity: ' + item['filename'])
        if item['filename'] in result:
            raise ValueError('duplicate retained member')
        result[item['filename']] = item['content']
    return result, pin(raw)


def main():
    baseline, baseline_pin = package('CHECKPOINT_230.original.json')
    scope = json.loads(baseline['SCOPE.json'])
    inherited = json.loads(baseline['FULL_TEXT_CUMULATIVE.json'])
    remaining = json.loads(baseline['CANONICAL_REMAINING.json'])
    old_read = {row['path']: row for row in inherited}
    old_remaining = {row['path']: row for row in remaining}
    assert len(old_read) == 1428 and len(old_remaining) == 2684
    assert scope['canonical_full_text_exact'] == 1214
    assert scope['original_canonical_candidates'] == 3898
    assert not (old_read.keys() & old_remaining.keys())
    names = ['RESTORED_GIT_CONTINUATION_A%02d.json' % n for n in range(1, 10)]
    names += ['current_capacity_b336/COMPLETE_READONLY_REVIEW.json']
    added, sources, duplicates = {}, [], []
    for name in names:
        files, file_pin = package(name)
        key = ('NEW_FIXED85_FULL_TEXT_READ.json' if name.startswith('current_capacity')
               else 'NEW_FULL_TEXT_READ.json')
        rows = json.loads(files[key])
        sources.append(dict(path=name, **file_pin, semantic_rows=len(rows)))
        for row in rows:
            path = row['path']
            source = files['source/' + path].encode()
            actual = pin(source)
            git_blob = hashlib.sha1(b'blob ' + str(len(source)).encode() + b'\0' + source).hexdigest()
            assert actual == {k: row[k] for k in ('bytes', 'sha256')}
            assert git_blob == row['git_blob']
            assert row.get('semantic_status', row.get('status')) == 'FULL_TEXT_SOURCE_SEMANTIC_READ'
            assert path in old_remaining and old_remaining[path]['sha'] == git_blob
            assert old_remaining[path]['size'] == len(source)
            if path in added:
                assert added[path]['git_blob'] == git_blob
                duplicates.append(dict(path=path, repeated_in=name))
            else:
                added[path] = dict(row, retained_package=name)
    new_remaining = [row for row in remaining if row['path'] not in added]
    total = scope['canonical_full_text_exact'] + len(added)
    assert total + len(new_remaining) == 3898
    result = dict(schema='hepta.fixed85.retained-coverage-join.v1',
        fixed_commit=scope['fixed_main'], fixed_tree=scope['fixed_tree'],
        inherited_checkpoint=230, inherited_original=baseline_pin,
        inherited_canonical_semantic_reads=1214, inherited_all_semantic_rows=1428,
        added_exact_remaining_paths=len(added), retained_duplicates=duplicates,
        canonical_semantic_reads=total, canonical_remaining=len(new_remaining),
        canonical_denominator=3898, inherited_noncanonical_rows=214,
        retained_semantic_rows=1428+len(added), complete_repository_audit=False,
        latest_main_full_audit=False, missing_231_to_297_not_reconstructed=True,
        recovered_bytes_alone_receive_semantic_credit=False,
        original_sources=sources, new_rows=list(added.values()),
        scope='Identity join of original full-text semantic-read records; not a new source review or execution')
    OUT.mkdir(exist_ok=False)
    for name, value in [('JOINED_COVERAGE.json', result), ('CANONICAL_REMAINING.json', new_remaining)]:
        raw=(json.dumps(value,ensure_ascii=False,separators=(',',':'))+'\n').encode()
        with (OUT/name).open('xb') as f:f.write(raw)
        assert (OUT/name).read_bytes()==raw
    print(json.dumps({k:v for k,v in result.items() if k not in ('original_sources','new_rows')},ensure_ascii=False))


if __name__ == '__main__':
    main()
