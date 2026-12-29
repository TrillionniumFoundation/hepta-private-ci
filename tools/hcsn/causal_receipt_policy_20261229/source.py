"""Load two pinned public Git trees from an offline clone or local object indexes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

HERE=Path(__file__).resolve().parent
OLD='f8348ee430fcb6ec201c673b10bda82125c4d060'
NEW='aa857ad8b1d6e908a1b58897bb03a54311026914'
INDEX={
    OLD:'2de4c5a5d075e061f746390812468938a84723760da10729e4150346600cabc2',
    NEW:'5562e81d03d9aac8bf6e327cbdbad4119c78e4cdee74141867e4ff8e0c7351bf'}
SCRIPT='scripts/hepta-docs.py'
HELPER='scripts/hepta_legacy_documents.py'
TEST='scripts/test_hepta_legacy_documents.py'
REGISTRY='docs/governance/DOCUMENT_SYSTEM.json'
CODE={
    (OLD,SCRIPT):'63adeefe7231e970b21b8d6a3014986fcb8cf16f1741f4a36b9dd4717196e33d',
    (NEW,SCRIPT):'63a97753f58571c66d947e6389332a6c82711d420f5e680400567ff74ed76924',
    (NEW,HELPER):'05007532bf7cd9dbb2edf5424a85239287d013622bd300dac01dcfbefbf1726e',
    (NEW,TEST):'d198fe2238611450c4160880b781a7c4f27df4d691d6153242f89aea9fb140c4',
    (OLD,REGISTRY):'d32339d469ad1f544b4acbb5e883c4c46303298ea2be9a5328246c37bd526f25',
    (NEW,REGISTRY):'d32339d469ad1f544b4acbb5e883c4c46303298ea2be9a5328246c37bd526f25'}


def require(x,reason):
    if not x:raise ValueError(reason)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git_id(b):
    return hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()


def checked(rows,commit):
    require(all(re.fullmatch('[a-f0-9]{40}',h) and not Path(k).is_absolute()
                and '..' not in Path(k).parts for k,h in rows.items()),'unsafe index')
    serialized=''.join(f'{p}\t{rows[p]}\n' for p in sorted(rows)).encode()
    require(sha(serialized)==INDEX[commit],'tree listing')
    return rows


def load_delta():
    raw=(HERE/'DELTA.json').read_bytes()
    require(sha(raw)=='a43687298364d9c0e30128d862727644a4692eae2acdb2ec46249cb9d8d950d8','delta')
    d=json.loads(raw)
    require(d['before']==OLD and d['after']==NEW and d['behind']==0 and
            d['ahead']==24 and len(d['files'])==118,'comparison')
    return d


class Archive:
    def __init__(self,repository=None,cache=None):
        self.repo=repository
        self.cache=cache
        d=load_delta()
        if repository:
            for rev,key in [(OLD,'before_tree'),(NEW,'after_tree')]:
                require(self.git('rev-parse',rev+'^{tree}').decode().strip()==d[key],'commit')
            before=self.listing(OLD)
        else:
            raw=(cache/'tree19.tsv').read_bytes()
            require(sha(raw)=='284863d9d5b2afa1809f2b65aa89c7e060843c75b35eed23f8f8b3c45e41fd13',
                    'old metadata')
            before={p:h for h,n,p in (line.split('\t') for line in raw.decode().splitlines())}
        after=before.copy()
        for rec in d['files']:
            name=rec['path']
            require(rec['change'] in ('added','modified') and
                    (name in after)==(rec['change']=='modified'),'changed path')
            after[name]=rec['oid']
        self.index={OLD:checked(before,OLD),NEW:checked(after,NEW)}
        if repository:require(self.listing(NEW)==after,'later listing')

    def git(self,*args):
        return subprocess.check_output(['git','--no-replace-objects','-C',str(self.repo),*args])

    def listing(self,rev):
        names={}
        for row in self.git('ls-tree','-rz',rev).split(b'\0'):
            if not row:continue
            meta,name=row.split(b'\t',1)
            mode,kind,oid=meta.decode().split()
            if kind=='blob':names[name.decode()]=oid
        return names

    def read(self,commit,path):
        h=self.index[commit][path]
        if self.repo:
            b=self.git('cat-file','blob',h)
        else:
            p=self.cache/'main_bodies'/h
            if not p.exists():
                p=self.cache/'private_receipt_policy'/('later_docs' if (commit,path)==(NEW,SCRIPT) else h)
            require(not p.is_symlink() and p.is_file(),'regular source')
            b=p.read_bytes()
        require(git_id(b)==h,'git blob')
        if (commit,path) in CODE:require(sha(b)==CODE[commit,path],'script pin')
        return b


def from_cli():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--repository',type=Path)
    group.add_argument('--cache',type=Path)
    return Archive(**vars(parser.parse_args()))
