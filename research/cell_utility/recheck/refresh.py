"""Repeat the main-branch inventory at a pinned pair of revisions."""
from collections import Counter
from pathlib import Path
import json
import sys

from audit_trees import inspect,git,REVISIONS
from .variants import OWNER
from .verify import require

HEAD='5bb826a44b29a15edfb3edafcae25be5f0c24461'
BASE=Path(__file__).parent
HEPTA='hepta-private-ci'


def refresh(root):
    old=json.loads((BASE.parent/'inventory.json').read_bytes())
    latest={name:inspect(root/name,HEAD if name==HEPTA else version)
            for name,version in REVISIONS.items()}
    require(latest['Trillionnium-Chain']==old['Trillionnium-Chain'],'Chain inventory')
    repo=root/HEPTA
    require(git(repo,'rev-parse','HEAD').decode().strip()==HEAD,'use the pinned checkout')
    owners=Counter()
    candidates=[]
    for row in git(repo,'ls-tree','-rz','--full-tree',HEAD).split(b'\0')[:-1]:
        meta,file=row.split(b'\t',1)
        if meta.split()[0] in (b'100644',b'100755') and file.endswith(b'.rs'):
            path=repo/file.decode()
            data=path.read_bytes()
            require(not path.is_symlink() and git_hash(data)==meta.split()[-1],'identity')
            if b'ExternalSessionObservationOwner' in data:
                candidates.append(str(path.relative_to(repo)))
                owners.update(x.decode() for x in OWNER.findall(data))
    return dict(roots=latest,owner_mentions=candidates,impl_names=dict(owners))


def git_hash(data):
    import hashlib
    return hashlib.sha1(b'blob %d\0'%len(data)+data).hexdigest().encode()


if __name__=='__main__':
    print(json.dumps(refresh(Path(sys.argv[1])),indent=2,sort_keys=True))
