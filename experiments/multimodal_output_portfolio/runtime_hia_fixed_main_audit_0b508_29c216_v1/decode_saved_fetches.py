"""Decode pinned GitHub originals; no candidate imports or network."""
import base64
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLAN = json.loads((ROOT / 'FETCH_PLAN.json').read_bytes())

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def main():
    entries = []
    for expected in PLAN['selected']:
        original = ROOT / 'fetch' / ('F%03d.tool.json' % expected['id'])
        if not original.exists():
            continue
        item = json.loads(original.read_bytes())
        req, result = item['request'], item['result']
        assert req == dict(repository_full_name=PLAN['repository'], path=expected['path'], ref=PLAN['fixed_main'], encoding='base64')
        assert result.get('isError') is False, (original, result)
        value = result['structuredContent']
        assert value['encoding'] == 'base64' and value['sha'] == expected['blob_sha']
        assert not value.get('git_lfs_pointer', False)
        raw = base64.b64decode(''.join(value['content'].split()), validate=True)
        assert len(raw) == expected['bytes'] <= PLAN['per_blob_cap']
        git_sha = hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw).hexdigest()
        assert git_sha == expected['blob_sha']
        rel = Path(expected['path'])
        assert not rel.is_absolute() and '..' not in rel.parts
        target = ROOT / 'canonical' / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            assert target.read_bytes() == raw
        else:
            with target.open('xb') as out:
                out.write(raw)
        entries.append(dict(**expected, sha256=digest(raw), local=str(target), raw_tool=dict(path=str(original), bytes=original.stat().st_size, sha256=digest(original.read_bytes()))))
    assert sum(x['bytes'] for x in entries) <= PLAN['total_selected_cap']
    record = dict(schema='runtime-hia.pinned-main-body-readback.v1', fixed_main=PLAN['fixed_main'], source_execution=0, planned_members=len(PLAN['selected']), verified_members=len(entries), verified_bytes=sum(x['bytes'] for x in entries), entries=entries)
    data=(json.dumps(record,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    output=ROOT / ('FETCH_READBACK_%03d.json' % len(entries))
    if output.exists():
        assert output.read_bytes() == data
    else:
        with output.open('xb') as out:
            out.write(data)
    print(json.dumps(dict(passed=True, members=len(entries), bytes=record['verified_bytes'], index=str(output), sha256=digest(data))))

if __name__ == '__main__':
    main()
