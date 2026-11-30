"""Prepare the registered new image IDs with the original training-only transformations."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import sys

import numpy as np
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;sys.path.insert(0,str(ROOT))
from inputs import fetch,ORIGIN,patches
from binding import digest

def file_hash(a):return hashlib.sha256(a.tobytes()).hexdigest()

def main():
    work=ROOT/'working';first=np.load(work/'train_dev.npz');source=json.loads((ROOT/'source.json').read_text())
    raw=(work/'captions.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=source['member_sha256']:raise ValueError('wrong official captions')
    obj=json.loads(raw);ids=sorted([r['id'] for r in obj['images']],key=lambda i:hashlib.sha256(f'hcsn-coco-037661:{i}'.encode()).digest())
    assert np.array_equal(first['image_ids'],ids[:2304])
    with np.load(work/'cohort.npz') as all_original:
        assert np.array_equal(all_original['image_ids'],ids[:2816])
    new=ids[3328:3840];caps={i:[] for i in [*ids[:2304],*new]}
    for row in sorted(obj['annotations'],key=lambda a:a['id']):
        i=row['image_id']
        if i in caps:caps[i].append((row['id'],re.findall(r"[a-z0-9]+(?:'[a-z]+)?",row['caption'].lower())[:24]))
    counts=Counter(w for i in ids[:2048] for _,cap in caps[i] for w in cap)
    table={w:j+2 for j,(w,_) in enumerate(sorted(counts.items(),key=lambda a:(-a[1],a[0]))[:2048])}
    def text_arrays(subset):
        tokens=[];owners=[];keys=[]
        for j,i in enumerate(subset):
            for cid,cap in caps[i]:
                row=[table.get(w,1) for w in cap] or [1]
                tokens.append(row+[0]*(24-len(row)));owners.append(j);keys.append(cid)
        return np.asarray(tokens,np.int16),np.asarray(owners,dtype=np.int64),np.asarray(keys,dtype=np.int64)
    test=text_arrays(ids[:2304])
    assert all(np.array_equal(first[k],v) for k,v in zip(('captions','owners','caption_ids'),test))
    rawtrain=[]
    for i in ids[:2048]:
        with np.load(work/'patch'/f'{i:012d}.npz') as v:rawtrain.append(v['patch'])
    train_array=np.stack(rawtrain);mean=train_array.mean((0,1));sd=np.maximum(train_array.std((0,1)),1e-6)
    assert np.array_equal((train_array-mean)/sd,first['images'][:2048])
    cache=HERE/'working/patch';cache.mkdir(exist_ok=True)
    def one(i):
        target=cache/f'{i:012d}.npz'
        if not target.is_file():
            jpeg=fetch(ORIGIN+f'/val2017/{i:012d}.jpg');arr=patches(jpeg);h=hashlib.sha256(jpeg).hexdigest()
            tmp=target.with_suffix('.tmp')
            with tmp.open('wb') as f:np.savez_compressed(f,patch=arr,sha=h,n=len(jpeg))
            tmp.replace(target)
        with np.load(target) as v:return v['patch'],v['sha'].item(),v['n'].item()
    with ThreadPoolExecutor(4) as pool:rows=list(pool.map(one,new))
    im=(np.stack([r[0] for r in rows])-mean)/sd;captions,owners,cids=text_arrays(new)
    dest=HERE/'working/third_512.npz';np.savez_compressed(dest,images=im,captions=captions,owners=owners,image_ids=new,caption_ids=cids)
    ledger=''.join(f'{i}\t{r[1]}\t{r[2]}\n' for i,r in zip(new,rows));(HERE/'image-evidence.tsv').write_text(ledger)
    meta=dict(images=len(new),captions=len(cids),jpeg_bytes=sum(r[2] for r in rows),source_sha=digest(work/'captions.json'),
        prepared_sha=digest(dest),image_ledger_sha=hashlib.sha256(ledger.encode()).hexdigest(),disjoint_from_entire_original=not bool(set(new)&set(ids[:3328])))
    assert meta['disjoint_from_entire_original']
    (HERE/'external_source.json').write_text(json.dumps(meta,indent=2)+'\n');print(meta)
if __name__=='__main__':main()
