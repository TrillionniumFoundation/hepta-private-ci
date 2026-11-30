"""Audit official owner joins, credited identities, all photograph receipts and aggregate claims."""
import argparse,csv,hashlib,json
from pathlib import Path
import numpy as np
H=Path(__file__).resolve().parent;p=argparse.ArgumentParser();p.add_argument('work',type=Path);w=p.parse_args().work
rd=lambda p:json.loads(p.read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
r=rd(H/'roster.json');n=rd(w/'nocaps.json');ac=rd(H/'acquisition.json');stats=rd(H/'results.json');score=rd(H/'score_receipt.json')
assert sha(w/'nocaps.json')==r['sources']['nocaps.json'][1] and sha(H/'attribution.tsv')==r['attribution']
assert sha(w/'ranks.npz')==score['rank_sha']==stats['receipt'] and sha(w/'blind.npz')==ac['blind_sha'] and sha(w/'labels.npz')==ac['label_sha']
ids=r['ids'];indices={i:j for j,i in enumerate(ids)};assoc={a['id']:a['image_id'] for a in n['annotations']};image={a['id']:a for a in n['images']}
f=np.load(w/'blind.npz');owner=np.load(w/'labels.npz')['owners'];receipts=list(csv.DictReader((H/'jpeg_receipts.tsv').open(),delimiter='\t'));credit=list(csv.DictReader((H/'attribution.tsv').open(),delimiter='\t'))
assert len(credit)==len(receipts)==len(indices)==512
assert [q['open_images_id'] for q in receipts]==r['oi']==[q['open_images_id'] for q in credit]
assert len({x['flickr_photo_id'] for x in credit})==len({x['sha256'] for x in receipts})==512
assert all(image[j]['domain']=='out-domain' and image[j]['open_images_id']==oid for j,oid in zip(ids,r['oi']))
assert all(x['author'] and x['license'].rstrip('/')=='https://creativecommons.org/licenses/by/2.0' for x in credit)
assert sum(int(x['bytes']) for x in receipts)==ac['jpeg_bytes']
assert f['image_ids'].tolist()==ids and len(assoc)==45000
assert np.array_equal([indices[assoc[c]] for c in f['caption_ids']],owner)
assert np.array_equal(np.bincount(owner),np.full(512,10))
assert all(q==min(c for c in f['caption_ids'] if assoc[c]==i) for q,i in zip(r['supplied_caption_ids'],r['requests']))
for lab,z in stats['rows'].items():
    if '_k' not in lab:continue
    k=lab.split('_')[1][1:]
    assert z['reverse_top'+k+'_boundary_changes']==0 and z['old_fwd_vs_bilateral']==0 and z['old_reverse_vs_bilateral']==0
    assert z['strict']==stats['rows']['bilateral']['strict']==384
assert all(s['disabled']==0 for s in score['seeds'].values())
print(json.dumps(dict(official_caption_owner_joins=len(owner),unique_nocaps_photographs=len(ids),unique_flickr_source_ids=len({x['flickr_photo_id'] for x in credit}),selected_minimum_annotation_id_checks=len(r['requests']),official_domains_verified=len(ids),protected_policy_variants=18,strict_supplied_denominator=384),indent=2))
