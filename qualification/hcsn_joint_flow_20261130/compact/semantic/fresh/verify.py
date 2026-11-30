"""Independently cross-check identifiers, official annotation ownership and result denominators."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
p=argparse.ArgumentParser();p.add_argument('--official-captions',type=Path);opt=p.parse_args();h=Path(__file__).resolve().parent
read=lambda n:json.loads((h/n).read_text());sha=lambda pp:hashlib.sha256(pp.read_bytes()).hexdigest()
seal=read('seal.json');assert sha(h/'seal.json')=='6aa5e448894f7d82095aba886295bb64dc3436127be24c4272d8a67cb3c0da89'
train=np.load(h/'train_dev.npz')['image_ids'].tolist();seen=set(train);r={}
if opt.official_captions:
    assert sha(opt.official_captions)==seal['annotations_sha256']
    o=json.loads(opt.official_captions.read_text());by={a['id']:a['image_id'] for a in o['annotations']}
    order=sorted((a['id'] for a in o['images']),key=lambda i:hashlib.sha256(f'hcsn-coco-037661:{i}'.encode()).digest())
    assert train==order[:2304];assert seal['panels']['previous']['ids']==order[2304:3328]
    assert seal['panels']['cache_disjoint']['ids']==order[3328:3840];assert seal['panels']['novel_full']['ids']==order[3840:4864]
for panel in ['previous','cache_disjoint','novel_full']:
    base='novel' if panel=='novel_full' else panel
    fp=h/(base+'_features.npz');lp=h/(base+'_labels.npz')
    d=np.load(fp);owners=np.load(lp)['owners'];idx=d['image_ids'];cids=d['caption_ids'];s=seal['panels'][panel]
    assert len(set(idx))==len(idx) and seen.isdisjoint(idx);seen.update(idx)
    assert len(set(cids))==len(cids) and np.all(np.bincount(owners)>=2)
    assert idx.tolist()==s['ids'];exp=sorted(idx[:512],key=lambda i:hashlib.sha256(f'hepta-view-1130:{i}'.encode()).digest())[:128]
    assert exp==s['requests'] and len(exp)==128
    assert [int(cids[idx[owners]==i].min()) for i in exp]==s['supplied_caption_ids']
    if opt.official_captions:assert np.array_equal(idx[owners],[by[int(c)] for c in cids])
    sc=read(panel+'_scored.json');me=read(panel+'_results.json')
    assert sha(fp)==sc['bindings']['input'] and sha(h/(panel+'_rank.npz'))==sc['bindings']['rank']==me['binding']
    assert sha(h/(panel+'_weights.npz'))==sc['bindings']['weights']
    so=read(base+'_source.json')
    if panel=='novel_full':assert sha(fp)==so['blind_features_sha'] and sha(lp)==so['labels_sha'] and sha(h/'novel_jpeg_sha.tsv')==so['jpeg_ledger_sha']
    else:assert sha(fp)==so['input_sha'] and sha(lp)==so['labels_sha']
    if panel!='previous':
        lines=[l.split('\t') for l in (h/(base+'_jpeg_sha.tsv')).read_text().splitlines()]
        assert [int(i) for i,_,_ in lines]==s['ids'] and len({hh for _,hh,_ in lines})==len(idx)
        assert all(len(hh)==64 and n.isdigit() for _,hh,n in lines)
        if panel=='novel_full':assert sum(int(n) for _,_,n in lines)==so['jpeg_bytes']
    assert me['captions']==len(cids) and me['images']==len(idx) and me['enrolled']==len(exp)
    for k,v in me['metrics'].items():
        if '_k' not in k:continue
        cutoff=int(k.split('_')[1][1:]);assert v['top'+str(cutoff)+'_all_changed']==0
        assert v['strict']==me['metrics']['bilateral']['strict']
        assert v['old_reverse_flips_vs_bilateral']==0
    r[panel]={'images':len(idx),'captions':len(cids),'requests':len(exp),'unknown':len(idx)-len(exp)}
ledger={}
for name in ("earlier_3328_jpeg_sha.tsv","cache_disjoint_jpeg_sha.tsv","novel_jpeg_sha.tsv"):
    rec=[a.split("\t") for a in (h/name).read_text().splitlines()]
    ids={int(i) for i,hh,n in rec};hashes={hh for i,hh,n in rec}
    assert len(ids)==len(rec) and len(hashes)==len(rec)
    for oo,oh in ledger.values():assert ids.isdisjoint(oo) and hashes.isdisjoint(oh)
    ledger[name]=(ids,hashes)
full=set.union(*[x[0] for x in ledger.values()]);assert full==seen
print(json.dumps(dict(disjoint_unique_jpeg_hashes=sum(len(x[1]) for x in ledger.values()),disjoint_cumulative_images=len(seen),label_join_checked=bool(opt.official_captions),panels=r),indent=2))
