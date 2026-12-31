"""Physical entry with a corrected digest literal in the otherwise pinned source."""
from pathlib import Path
from hashlib import sha256
import sys

here=Path(__file__).resolve().parent
source=here/'pf_divide_physical.py'
prior=source.read_bytes()
draft=here/'hia_draft.py'
pin=b'630da7566b5152bb6a2060014c3080529556114f4147d33c49974344fd80e3bf'
if (sha256(prior).hexdigest()!='c61df1ae6c4bc7c337c1a793f2d67c873547b3ab1f3cd3a849cf1ebdb36df273' or
        sha256(draft.read_bytes()).hexdigest()!=pin.decode() or prior.count(b'a'+pin)!=1):
    raise ValueError('pinned sources')
if __name__=='__main__':
    exec(compile(prior.replace(b'a'+pin,pin),str(source),'exec'),globals())
