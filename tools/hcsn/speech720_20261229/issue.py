"""Issue eight equal batches without using speaker IDs or digit labels in the model."""
from pathlib import Path
from hashlib import sha1
import json,sys
import numpy as np
from ..spoken_digits_20261229 import front,edit
from ..spoken_digits_20261229.front import digest,need,save

PIN='417d5db494f87997c792d0b43cc8768f3b01f8672fa3a7b298f18435772ba6f9'
PREVIOUS='1da883117f95638842dca1caa372c1ec0e9cf50bcf386daa9a9b3c69e999fba3'
FRONT='f748d2a8d105838552139e439b3924e48d26b35bdf1d304fe8ce3a689221180f'
EDIT='387532114d20cf29ca0414781fab889a94c410ea4701d6a2dcf0d354de922ec5'
STREAM={
    "0.1B": "a0f6aebc5584e6dfc89e4c23de3c7af024dab4515ffc78bb85eddfbd41129eca",
    "0.5B": "e37d5c0381f4dcdf7fdad3d2a3ca958b1ee7f4b7f0136094ddd8dc01278b54a4",
    "1B": "460582ee4c9795bc4a8103e26544b4bccd129b5087468dcbe14134ce5dfe5878",
    "original": "d3968a3fe59cae347683c3e441c0467b9b0d0de8e66408de8850ff232b1c2a66"
}

def prepare(index,source,root):
    raw=index.read_bytes()
    need(digest(raw)==PIN,'new selection')
    old=(front.DOC/'INDEX.json').read_bytes()
    need(digest(old)==PREVIOUS,'former list')
    occupied={r[2] for r in json.loads(old)['rows']}
    rows=json.loads(raw)['rows']
    need(len(rows)==len({r[2] for r in rows})==720,'720 unique')
    need(not (occupied & {r[2] for r in rows}),'intersection')
    need(digest(Path(front.__file__).read_bytes())==FRONT,'front changed')
    frames=[]
    for file,n,h in rows:
        need(Path(file).name==file and file.endswith('.wav'),'file')
        b=(source/'recordings'/file).read_bytes()
        need(n==len(b) and h==sha1(f'blob {n}'.encode()+bytes([0])+b).hexdigest(),'sample')
        frames.append(front.front(b))
    a=np.stack(frames)
    need(a.shape==(720,32,16) and np.isfinite(a).all(),'features')
    root.mkdir()
    np.save(root/'front.npy',a,allow_pickle=False)
    save(root/'INPUT.json',dict(count=len(rows),index=PIN,features=digest(a.data),front=FRONT,
         source_bytes=sum(r[1] for r in rows),issuance=digest(Path(__file__).read_bytes())))


def read(root):
    spec=json.loads((root/'INPUT.json').read_bytes())
    a=np.load(root/'front.npy',allow_pickle=False)
    need(spec['index']==PIN and spec['front']==FRONT and spec['count']==len(a)==720 and
        a.shape==(720,32,16) and a.dtype==np.dtype('<f4') and digest(a.data)==spec['features']
        and spec['issuance']==digest(Path(__file__).read_bytes()),'front drift')
    return a


def issue(tag,weights,root):
    need(tag in STREAM and digest(Path(edit.__file__).read_bytes())==EDIT,'implementation')
    # Use exactly the old physical edit. Only the checked input loader and
    # batch shape change. Restore the module even on a failed assertion.
    loader,batch=edit.load,edit.BATCH
    try:
        edit.load,edit.BATCH=read,90
        edit.run(weights,root,'0.1B' if tag=='original' else tag,tag=='original')
    finally:
        edit.load,edit.BATCH=loader,batch
    info=json.loads((root/tag/'MODEL.json').read_bytes())
    y=np.load(root/tag/'codes.npy',allow_pickle=False)
    need(len(info['receipts'])==8 and info['label']==tag and info['actual']==STREAM[tag]
         and info['output']==digest(y.data) and np.isfinite(y).all() and y.shape==(720,32,32),'stream')
    need(info['front']==digest(read(root).data),'front')
    print(json.dumps(dict(label=tag,stream=info['actual'],features=info['output'],seconds=info['seconds'],
        parameters=info['parameters'],changed=info['changed'],rss_kib=info['rss_kib'])),flush=True)


if __name__=='__main__':
    if sys.argv[1]=='prepare':
        prepare(*map(Path,sys.argv[2:]))
    else:
        issue(sys.argv[1],*map(Path,sys.argv[2:]))
