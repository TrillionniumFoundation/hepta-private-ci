"""Rebuild original training-only tokenizer/scaler, then acquire the frozen 1024 IDs."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib,json,re,sys,os
from pathlib import Path
import numpy as np
H=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('root',type=Path);opt=ap.parse_args()
root=opt.root.resolve();sys.path.insert(0,str(root))
from inputs import fetch,ORIGIN,patches
sha=lambda b:hashlib.sha256(b).hexdigest()
seal=json.loads((H/'seal.json').read_text())
raw=(root/'working/captions.json').read_bytes();assert sha(raw)==seal['annotations_sha256']
obj=json.loads(raw);ids=sorted((r['id'] for r in obj['images']),key=lambda i:hashlib.sha256(f'hcsn-coco-037661:{i}'.encode()).digest())
new=seal['panels']['novel_full']['ids'];assert new==ids[3840:4864]
cache=H/'patch';cache.mkdir(exist_ok=True)
def one(i):
    p=cache/f'{i:012d}.npz'
    if not p.exists():
        raw=fetch(ORIGIN+f'/val2017/{i:012d}.jpg')
        assert raw.startswith(b'\xff\xd8')
        with p.with_suffix('.tmp').open('wb') as f:np.savez_compressed(f,patch=patches(raw),sha=sha(raw),n=len(raw))
        p.with_suffix('.tmp').replace(p)
    with np.load(p) as a:return a['patch'],a['sha'].item(),int(a['n'])
with ThreadPoolExecutor(20) as ex:
    jobs={ex.submit(one,i):i for i in new};by={}
    for fut in as_completed(jobs):
        try:by[jobs[fut]]=fut.result()
        except Exception as e:print('failed',jobs[fut],str(e)[:250],flush=True)
        if len(by)%100==0:print('retrieved',len(by),flush=True)
if len(by)!=len(new):raise RuntimeError(f'need {len(new)-len(by)} more exact images, rerun same frozen roster')
rows=[by[i] for i in new];old=np.load(root/'working/train_dev.npz')
assert np.array_equal(old['image_ids'],ids[:2304])
a=np.stack([np.load(root/'working/patch'/f'{i:012d}.npz')['patch'] for i in ids[:2048]])
mean=a.mean((0,1));sd=np.maximum(a.std((0,1)),1e-6);assert np.array_equal((a-mean)/sd,old['images'][:2048])
caps={i:[] for i in ids[:2304]+new}
for row in sorted(obj['annotations'],key=lambda a:a['id']):
    if row['image_id'] in caps:caps[row['image_id']].append((row['id'],re.findall(r"[a-z0-9]+(?:'[a-z]+)?",row['caption'].lower())[:24]))
counter=Counter(w for i in ids[:2048] for _,c in caps[i] for w in c)
table={w:i+2 for i,(w,_) in enumerate(sorted(counter.items(),key=lambda x:(-x[1],x[0]))[:2048])}
def tokenize(ids):
    tok=[];own=[];cap=[]
    for j,i in enumerate(ids):
        for cid,words in caps[i]:
            c=[table.get(w,1) for w in words] or [1]
            tok.append(c+[0]*(24-len(c)));own.append(j);cap.append(cid)
    return np.asarray(tok,np.int16),np.array(own),np.array(cap)
assert all(np.array_equal(old[k],v) for k,v in zip(('captions','owners','caption_ids'),tokenize(ids[:2304])))
tok,own,cid=tokenize(new);im=(np.stack([r[0] for r in rows])-mean)/sd
np.savez_compressed(H/'novel_features.npz',images=im,captions=tok,image_ids=new,caption_ids=cid)
np.savez_compressed(H/'novel_labels.npz',owners=own)
ledger=''.join(f'{i}\t{r[1]}\t{r[2]}\n' for i,r in zip(new,rows));(H/'novel_jpeg_sha.tsv').write_text(ledger)
bind=dict(images=len(new),captions=len(cid),jpeg_bytes=sum(r[2] for r in rows),original_url=ORIGIN+'/val2017/{image_id:012d}.jpg',orig_captions_sha=sha(raw),jpeg_ledger_sha=sha(ledger.encode()),blind_features_sha=sha((H/'novel_features.npz').read_bytes()),labels_sha=sha((H/'novel_labels.npz').read_bytes()),seal_sha=sha((H/'seal.json').read_bytes()))
(H/'novel_source.json').write_text(json.dumps(bind,indent=2)+'\n');print(bind,flush=True)
