"""Fetch verified Open Images validation assets and locally derive the blind eval tensors."""
import argparse,collections,concurrent.futures,csv,hashlib,io,json,re,time
from pathlib import Path
from urllib.request import Request,urlopen
import numpy as np
from PIL import Image
H=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
def words(s):return re.findall(r"[a-z0-9]+(?:'[a-z]+)?",s.lower())
def patches(raw):
    with Image.open(io.BytesIO(raw)) as im:
        dim=im.size;a=np.asarray(im.convert('RGB').resize((64,64),Image.Resampling.BILINEAR),dtype=np.float32)/255
    a=a.reshape(4,16,4,16,3).transpose(0,2,1,3,4).reshape(16,16,16,3)
    return np.concatenate([a.mean((1,2)),a.std((1,2)),np.abs(np.diff(a,axis=1)).mean((1,2)),np.abs(np.diff(a,axis=2)).mean((1,2))],1),dim
def pack(root):
    first=np.load(root/'working/train_dev.npz');ann=json.loads((root/'working/captions.json').read_text());cap=collections.defaultdict(list)
    for r in sorted(ann['annotations'],key=lambda x:x['id']):cap[r['image_id']].append(words(r['caption'])[:24])
    ids=first['image_ids'];counts=collections.Counter(w for i in ids[:2048] for c in cap[i] for w in c)
    vocab={w:k+2 for k,(w,n) in enumerate(sorted(counts.items(),key=lambda q:(-q[1],q[0]))[:2048])}
    tokens=[]
    for i in ids:
        for c in cap[i]:
            seq=[vocab.get(w,1) for w in c] or [1];tokens.append(seq+[0]*(24-len(seq)))
    assert np.array_equal(first['captions'],tokens)
    raw=np.stack([np.load(root/'working/patch'/f'{i:012d}.npz')['patch'] for i in ids[:2048]])
    mean=raw.mean((0,1));sd=np.maximum(raw.std((0,1)),1e-6)
    assert np.array_equal((raw-mean)/sd,first['images'][:2048])
    (H/'coco_transform.json').write_text(json.dumps(dict(mean=mean.tolist(),sd=sd.tolist(),vocab=vocab,train_source=sha((root/'working/train_dev.npz').read_bytes())),sort_keys=True)+'\n')
def prepare(w,old):
    a=json.loads((H/'coco_transform.json').read_text());vocab=a['vocab'];mean=np.asarray(a['mean'],np.float32);sd=np.asarray(a['sd'],np.float32)
    roster=json.loads((H/'roster.json').read_text());assert sha((H/'roster.json').read_bytes())=='8926de30599868cae0487089a136ed5e715b18264dc611c91436bb0e9d3ff3fb'
    obj=json.loads((w/'nocaps.json').read_text());assert sha((w/'nocaps.json').read_bytes())==roster['sources']['nocaps.json'][1]
    specs={r['id']:r for r in obj['images']};oldhash=set()
    for path in old.glob('*_jpeg_sha.tsv'):oldhash.update(l.split('\t')[1] for l in path.read_text().splitlines())
    assert len(oldhash)==4864
    oldp=set()
    for name in ['train_dev.npz','previous_features.npz','cache_disjoint_features.npz','novel_features.npz']:
        with np.load(old/name) as d:oldp.update(sha(x.tobytes()) for x in d['images'])
    assert len(oldp)==4864
    cache=w/'patch';cache.mkdir(exist_ok=True)
    def one(i):
        r=specs[i];oi=r['open_images_id'];path=cache/(oi+'.npz')
        if not path.exists():
            url='https://s3.amazonaws.com/open-images-dataset/validation/'+oi+'.jpg'
            for attempt in range(4):
                try:
                    with urlopen(Request(url,headers={'User-Agent':'HCSN-research/1'}),timeout=35) as resp:raw=resp.read()
                    x,dim=patches(raw)
                    assert raw[:2]==b'\xff\xd8' and dim==(r['width'],r['height']),(dim,r['width'],r['height'])
                    with path.with_suffix('.tmp').open('wb') as f:np.savez_compressed(f,x=x,jpeg=sha(raw),n=len(raw))
                    path.with_suffix('.tmp').replace(path);break
                except Exception:
                    if attempt==3:raise
                    time.sleep(1+attempt)
        with np.load(path) as a:return a['x'],a['jpeg'].item(),int(a['n'])
    with concurrent.futures.ThreadPoolExecutor(16) as ex:
        jobs={ex.submit(one,i):i for i in roster['ids']};result={}
        for f in concurrent.futures.as_completed(jobs):
            result[jobs[f]]=f.result()
            if len(result)%64==0:print('verified images',len(result),flush=True)
    rows=[result[i] for i in roster['ids']];assert len(rows)==512
    hset={r[1] for r in rows};assert len(hset)==512 and hset.isdisjoint(oldhash)
    im=(np.stack([t[0] for t in rows])-mean)/sd;desc={sha(x.tobytes()) for x in im};assert len(desc)==512 and oldp.isdisjoint(desc)
    cap=collections.defaultdict(list)
    for r in sorted(obj['annotations'],key=lambda a:a['id']):cap[r['image_id']].append((r['id'],words(r['caption'])))
    tokens=[];owner=[];capids=[];rawlen=[];unk=[]
    for j,i in enumerate(roster['ids']):
        for cid,wds in cap[i]:
            vt=[vocab.get(w,1) for w in wds[:24]] or [1]
            rawlen.append(len(wds));unk.append(vt.count(1));tokens.append(vt+[0]*(24-len(vt)));owner.append(j);capids.append(cid)
    tok=np.asarray(tokens,np.int16);cids=np.array(capids);owners=np.array(owner)
    np.savez_compressed(w/'blind.npz',images=im,captions=tok,image_ids=roster['ids'],caption_ids=cids);np.savez_compressed(w/'labels.npz',owners=owners)
    target=np.array([capids.index(i) for i in roster['supplied_caption_ids']]);oldtok=np.load(old/'train_dev.npz');train={x.tobytes() for x in oldtok['captions'][oldtok['owners']<2048].astype(np.int16)}
    def stats(mask):
        t=tok[mask];raw=np.asarray(rawlen)[mask];u=np.sum(t==1,axis=1);n=np.sum(t!=0,axis=1)
        return dict(captions=len(t),tokens=int(n.sum()),oov_tokens=int(u.sum()),any_oov=int(np.count_nonzero(u)),all_oov=int(np.sum(u==n)),truncated=int(np.sum(raw>24)),empty_raw=int(np.sum(raw==0)),full_tokens_seen_in_coco_train=sum(x.tobytes() in train for x in t))
    prior_tokens=np.array([r.tobytes() for r in tok],dtype=object);supplied={r.tobytes() for r in tok[target]}
    m=np.isin(np.arange(len(tok)),target)
    meta=dict(all=stats(np.ones(len(tok),bool)),supplied=stats(m),alternative=stats(np.isin(owners,[roster['ids'].index(i) for i in roster['requests']])&~m),distinct_supplied_sequences=len(supplied),distinct_candidate_sequences=len(set(x.tobytes() for x in tok)),unsupplied_sequence_matches_any_supplied=sum(x.tobytes() in supplied for x in tok[~m]),jpeg_bytes=sum(t[2] for t in rows),jpeg_count=len(rows),unique_descriptors=len(desc),official_dimensions_agree=len(rows),old_sha_or_visual_exact_overlaps=0,raw_photo_source='https://s3.amazonaws.com/open-images-dataset/validation/{open_images_id}.jpg',blind_sha=sha((w/'blind.npz').read_bytes()),label_sha=sha((w/'labels.npz').read_bytes()),source_image_credit_sha=roster['attribution'])
    (H/'acquisition.json').write_text(json.dumps(meta,indent=2)+'\n')
    with (H/'jpeg_receipts.tsv').open('w') as out:
        out.write('open_images_id\tsha256\tbytes\n');out.writelines(f'{oi}\t{r[1]}\t{r[2]}\n' for oi,r in zip(roster['oi'],rows))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=('pack','fetch'));p.add_argument('root',type=Path);p.add_argument('old_coco_packet',type=Path,nargs='?');o=p.parse_args()
    pack(o.root) if o.mode=='pack' else prepare(o.root,o.old_coco_packet)
