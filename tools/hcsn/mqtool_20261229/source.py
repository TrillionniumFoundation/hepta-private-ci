"""Optional, pinned world import. Read only declared original triples or edit triples."""
from pathlib import Path
from io import BytesIO
import re

from ..multihop_20261229.facts import PINS,check,tables
from ..mqtext_20261228.dataset import ORIGIN,array
from .engine import sha

VALUE=re.compile(rb'^      "(triples|edit_triples)"\s*:\s*(\[.*)$')
EDITED={'CF-3k-v2':'f6bacd7150f3c700bdbce163bb22339ae2c191cfa699b548f074ed112e0ff098',
        'T':'9e4f5c37dbcd33bf2e5d4a8532f7955b2042d6792b79ab254f33905123757883'}


def load_world(folder,world,edited):
    check(world in PINS,'world')
    path=Path(folder)/('MQuAKE-'+world+'.json')
    _,digest,count=PINS[world]
    raw=path.read_bytes()
    check(sha(raw)==digest,'source hash')
    rows=[]
    with BytesIO(raw) as stream:
        inside=False
        for line in stream:
            if not inside:
                if ORIGIN.match(line):
                    inside=True
                    row={}
            elif line.startswith(b'    }'):
                check(set(row)=={'triples','edit_triples'},'origin fields')
                rows.append({'orig':row})
                inside=False
            elif m:=VALUE.match(line):
                row[m.group(1).decode('ascii')]=array(m.group(2),stream)
    check(len(rows)==count and not inside,'source length')
    keys,base,changes=tables(rows)
    check(all(base.values()) and all(changes.values()),'conflicting world')
    use={**base,**changes} if edited else base
    # Base leaves inserted slots empty, with their keys entirely disabled.
    return {i:(*k,use[k]) for i,k in enumerate(keys) if k in use}
