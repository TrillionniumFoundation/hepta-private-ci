"""Decode original connector responses; no repository code is imported."""
import ast
import base64
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    plan = json.loads((ROOT / 'PLAN.json').read_bytes())
    entries, errors = [], []
    for expected in plan['selected']:
        original = ROOT / 'fetch' / ('F%03d.tool.json' % expected['id'])
        if not original.exists():
            continue
        item = json.loads(original.read_bytes())
        assert item['request'] == {'repository_full_name': 'TrillionniumFoundation/hepta-private-ci',
                                   'path': expected['path'], 'ref': plan['fixed_main'], 'encoding': 'base64'}
        result = item['result']
        if result.get('isError') or 'transport_error' in result:
            errors.append({'id': expected['id'], 'original': str(original), 'result': result})
            continue
        value = result['structuredContent']
        assert value['encoding'] == 'base64' and not value.get('git_lfs_pointer', False)
        assert value['sha'] == expected['blob_sha']
        raw = base64.b64decode(''.join(value['content'].split()), validate=True)
        assert len(raw) == expected['bytes'] <= plan['per_blob_cap']
        git_sha = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        assert git_sha == expected['blob_sha']
        rel = Path(expected['path'])
        assert not rel.is_absolute() and '..' not in rel.parts
        target = ROOT / 'canonical' / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            assert target.read_bytes() == raw
        else:
            with target.open('xb') as handle:
                handle.write(raw)
        extra = {}
        if target.suffix == '.py':
            tree = ast.parse(raw, filename=str(target))
            extra['AST_only'] = {'functions': sum(isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)) for x in ast.walk(tree)),
                                 'classes': sum(isinstance(x, ast.ClassDef) for x in ast.walk(tree))}
        entries.append({**expected, **identity(raw), 'local': str(target),
                        'original': {'path': str(original), **identity(original.read_bytes())}, **extra})
    assert sum(x['bytes'] for x in entries) <= plan['total_declared_body_bytes']
    report = {'schema': 'runtime-hia.remaining-main-exact-bodies.v1', 'fixed_main': plan['fixed_main'],
              'members': len(entries), 'bytes': sum(x['bytes'] for x in entries), 'errors': errors,
              'planned': 118, 'entries': entries, 'source_execution': 0, 'Git_writes': 0, 'H_calls': 0}
    data = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    path = ROOT / ('READBACK_%03d.json' % len(entries))
    if path.exists():
        assert path.read_bytes() == data
    else:
        with path.open('xb') as handle:
            handle.write(data)
    print(json.dumps({'members': len(entries), 'bytes': report['bytes'], 'errors': len(errors),
                      'index': str(path), **identity(data)}))


if __name__ == '__main__':
    main()
