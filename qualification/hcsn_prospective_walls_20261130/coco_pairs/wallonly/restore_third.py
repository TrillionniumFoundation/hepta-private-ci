"""Reconstitute the prospective gallery from the archived visuals and official annotations."""
import json
import hashlib
import re
import sys
from collections import Counter
import numpy as np
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent;sys.path.insert(0,str(ROOT))

def main():
    expected=json.loads((HERE/'external_source.json').read_text())
    src=ROOT/'working/captions.json'
    if src.is_file():raw=src.read_bytes()
    else:
        from inputs import annotations
        raw=annotations()
    assert hashlib.sha256(raw).hexdigest()==expected['source_sha']
    info=json.loads(raw);ids=sorted((r['id'] for r in info['images']),key=lambda n:hashlib.sha256(('hcsn-coco-037661:'+str(n)).encode()).digest())
    vis=np.load(HERE/'third_visuals.npz')
    assert np.array_equal(vis['image_ids'],ids[3328:3840])
    train=set(ids[:2048]);target={n:i for i,n in enumerate(ids[3328:3840])}
    terms=Counter();docs=[]
    for a in info['annotations']:
        n=a['image_id']
        if n not in train and n not in target:continue
        text=re.findall(r"[a-z0-9]+(?:'[a-z]+)?",a['caption'].lower())[:24]
        if n in train:terms.update(text)
        else:docs.append((target[n],a['id'],text))
    vocab={w:i+2 for i,w in enumerate(sorted(terms,key=lambda w:(-terms[w],w))[:2048])}
    compiled=np.zeros((len(docs),24),np.int16);owner=np.empty(len(docs),np.int64);caption=np.empty(len(docs),np.int64)
    for j,(q,id_,words) in enumerate(sorted(docs)):
        row=[vocab.get(w,1) for w in words] or [1]
        owner[j]=q;caption[j]=id_;compiled[j,:len(row)]=row
    dst=HERE/'working/third_512.npz';dst.parent.mkdir(exist_ok=True,parents=True)
    from io import BytesIO
    h=BytesIO();np.savez_compressed(h,images=vis['images'],captions=compiled,owners=owner,image_ids=vis['image_ids'],caption_ids=caption)
    data=h.getvalue();assert hashlib.sha256(data).hexdigest()==expected['prepared_sha']
    if dst.exists():assert dst.read_bytes()==data
    else:dst.write_bytes(data)
    print('Restored exactly',expected['prepared_sha'])
if __name__=='__main__':main()
