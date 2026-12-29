"""Recompute the exact before/after Git trees from the recorded base and an anchored delta."""
from hashlib import sha1,sha256
import gzip
import json
import re
import ast
from pathlib import Path,PurePosixPath

BASE='b46b15eb8009597e4dda0f06fd6603537869bed5'
START='ffe9a3ccd20aa854107941954ede7a2dab4b53f8'
HEAD='4da9b93f48fae5ded3c5ff7b4f44aa4b63fca3a5'
END='8890f272e70429b82ab6e2a2f36e367bb250f655'
INDEX='research/cell_system_review_20261229/inventory/'
PARTS='4f9e065857956b9e7369b3903eca6c4fa4da514b04b096ab0588650bbbb76c5a'
SCRIPT='scripts/hepta-docs.py'
RULES='docs/governance/DOCUMENT_SYSTEM.json'
PINS={SCRIPT:'63adeefe7231e970b21b8d6a3014986fcb8cf16f1741f4a36b9dd4717196e33d',
      RULES:'d32339d469ad1f544b4acbb5e883c4c46303298ea2be9a5328246c37bd526f25'}
HERE=Path(__file__).resolve().parent


def digest(b):
    return sha256(b).hexdigest()


def oid(kind,raw):
    return sha1(kind.encode()+b' '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def relative(p):
    parts=PurePosixPath(p)
    if not p or parts.is_absolute() or '..' in parts.parts or str(parts)!=p or '\\' in p or '\0' in p:
        raise ValueError('not a normalized repository path')
    return p


def tree(index):
    folders={}
    for name,(mode,blob) in index.items():
        branch=folders
        parts=relative(name).split('/')
        for w in parts[:-1]:
            branch=branch.setdefault(w,{})
        assert parts[-1] not in branch
        branch[parts[-1]]=(mode,blob)

    def fold(entries):
        items=[]
        for part,child in entries.items():
            sub=isinstance(child,dict)
            mode,blob=('40000',fold(child)) if sub else child
            b=part.encode()
            items.append((b+b'/' if sub else b,
                          mode.encode()+b' '+b+b'\0'+bytes.fromhex(blob)))
        return oid('tree',b''.join(block for _,block in sorted(items)))
    return fold(folders)


def history(root):
    folder=root/INDEX
    pieces=[folder/f'TRACKED_FILES.jsonl.gz.part-{k:03}' for k in range(4)]
    assert sum(p.stat().st_size for p in pieces)==1796139
    zipped=b''.join(p.read_bytes() for p in pieces)
    assert digest(zipped)==PARTS
    rows=[json.loads(v) for v in gzip.decompress(zipped).splitlines()]
    index={v['path']:(v['mode'],v['git_blob']) for v in rows}
    assert len(index)==len(rows)==22747 and tree(index)==START
    return index


def update(before,changes):
    result=before.copy()
    assert len(set(p for p,_,_,_ in changes))==len(changes)==107
    for p,state,mode,blob in changes:
        assert state==('modified' if p in before else 'added')
        result[p]=(mode,blob)
    assert len(result)==22843 and tree(result)==END
    return result
