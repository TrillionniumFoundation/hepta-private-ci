"""Read only a complete journal181 run under the known audit base. Requires pre-bound base and device."""
import base64
import hashlib
import json
import zlib


def digest(data):
    return hashlib.sha256(data).hexdigest()


def collect(root,target):
    if target not in ('rog','desktop'):
        raise ValueError('unexpected target')
    case=(root/'r4' if target=='rog' else root)/'step181-journal'
    journal=(case/'attempts.jsonl').read_bytes()
    rows=[json.loads(line)for line in journal.splitlines()]
    expected=[f'{arm}-test-{i}' for i in range(13) for arm in (('wal','delete')if i%2 else ('delete','wal'))]
    if [r['label'] for r in rows]!=expected:
        raise ValueError('incomplete journal')
    pack=dict(attempts=journal.decode(),sha=digest(journal),logs={})
    for r,label in zip(rows,expected):
        name=label+'.log'
        path=case/name
        if name!=r['file'] or path.is_symlink() or not path.is_file():
            raise ValueError('log binding')
        output=path.read_bytes()
        if digest(output)!=r['output_sha256'] or len(output)!=r['bytes']:
            raise ValueError('log digest')
        pack['logs'][name]=output.decode()
    if (case/'attempts.jsonl').read_bytes()!=journal:
        raise ValueError('journal changed')
    data=json.dumps(pack,sort_keys=True).encode()
    if any(token in data for token in [b'/home/',b'/Users/']):
        raise ValueError('excluded path')
    archive=base64.b64encode(zlib.compress(data,9))
    print('seal',len(archive),digest(archive),len(data),digest(data))
    print(archive.decode())


if __name__=='__main__':
    collect(base,device)
