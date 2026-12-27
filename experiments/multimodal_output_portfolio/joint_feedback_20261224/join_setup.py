"""Stage pinned execution sources and parameter words, with no absolute path dependence."""
import ast
import base64
import json
import os
import sys
from pathlib import Path
import zipfile
import zlib
from prepare import bound,dump,sha,write,AFTER

SOURCE='698c175cd10f25b58c33d130fc0fb7f676de00a26f3270947bbad74129b115fe'
LAYOUT='6fc154e1b6c0dcbf2cab157723aa4ebc3eb36e9c9404f6ddf0f8e8279d8e106a'


def read_config(raw):
    encoded=next(n.value.value for n in ast.parse(raw).body if isinstance(n,ast.Assign)
                 and getattr(n.targets[0],'id','')=='CONFIG')
    cfg=json.loads(zlib.decompress(base64.b64decode(encoded,validate=True)))
    # The path-bearing transport receipt does not enter the model. Recheck all
    # imported source text, prices, roots, task, bank and input digests together.
    bound(dump({k:v for k,v in cfg.items() if k!='manifest'}),SOURCE)
    return cfg


def run(case,store):
    os.umask(0o077)
    entry=(case/'entry.py').read_bytes()
    cfg=read_config(entry)
    bound((case/'manifest.json').read_bytes(),cfg['manifest'])
    root=case/'inputs'
    for name,key in cfg['inputs'].items():
        bound((root/name).read_bytes(),key)
    raw=bound((root/'after.words').read_bytes(),AFTER)
    with zipfile.ZipFile(root/'panel.zip') as z:
        layout=bound(z.read('after.layout.json'),LAYOUT)
    write(store/'joined-transport.json',(case/'manifest.json').read_bytes())
    write(store/'joined-entry.py',entry)
    write(store/'joined-layout.json',layout)
    for j in range(4):
        write(store/f'joined-weight-{j}',raw[j*840000:(j+1)*840000])


if __name__=='__main__':
    run(*(Path(x) for x in sys.argv[1:]))
