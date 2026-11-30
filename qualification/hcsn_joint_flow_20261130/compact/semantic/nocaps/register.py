"""Freeze metadata-only eligibility, image IDs and supplied caption IDs; no caption-text reads."""
import argparse,collections,csv,hashlib,json,re
from pathlib import Path
from urllib.request import urlopen
H=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('work',type=Path);p.add_argument('coco_captions',type=Path);args=p.parse_args();w=args.work
h=lambda b:hashlib.sha256(b).hexdigest()
sources={'nocaps.json':('https://drive.usercontent.google.com/download?id=1zrsLhT94nazJ5h-LleHsU4AojHBqpcA0&export=download&confirm=t','2e8071fcd1fa512ce119b56c6fe6af2fc2105f25f0fffafe7032c8c9217c32f6'),'oi_metadata.csv':('https://storage.googleapis.com/openimages/2018_04/validation/validation-images-with-rotation.csv','ed93a0e121fe345effdfc7359b848dbc64a1ff6778c8c73563157cb500b33a17')}
w.mkdir(parents=True,exist_ok=True)
for name,(url,checksum) in sources.items():
    src=w/name
    if not src.exists():
        with urlopen(url,timeout=70) as res:src.write_bytes(res.read())
    assert h(src.read_bytes())==checksum
obj=json.loads((w/'nocaps.json').read_text());lookup=collections.defaultdict(list);assert len({a['id'] for a in obj['annotations']})==len(obj['annotations'])==45000
for row in obj['annotations']:lookup[row['image_id']].append(row['id'])
im=obj['images'];assert len({r['open_images_id'] for r in im})==len({r['id'] for r in im})==4500
assert set(lookup)=={r['id'] for r in im} and all(len(v)==10 for v in lookup.values())
co=args.coco_captions.read_bytes();assert h(co)=='afe3b30e403dd7f228e2373023abbd60042a6e10ec6874d3652df034d289ebb9'
def file_id(url):
    v=re.search(r'/([0-9]+)_[a-fA-F0-9]+(?:_[a-zA-Z]+)?\.(?:jpg|jpeg)',url,re.I)
    return v.group(1) if v else None
cobj=json.loads(co);cids={file_id(r['flickr_url']) for r in cobj['images']};assert len(cids)==5000 and None not in cids
with (w/'oi_metadata.csv').open() as f:credit={r['ImageID']:r for r in csv.DictReader(f)}
rows=[];skips=collections.Counter();seen=set()
for row in sorted(im,key=lambda r:r['open_images_id']):
    if row['domain']!='out-domain':continue
    oi=row['open_images_id'];m=credit.get(oi)
    if not m or m['License'].rstrip('/')!='https://creativecommons.org/licenses/by/2.0' or not (m['OriginalLandingURL'] and m['AuthorProfileURL'] and m['Author']):skips['missing_credit']+=1;continue
    fid=file_id(m['OriginalURL']);landing=re.fullmatch(r'https?://(?:www\.)?flickr\.com/photos/[^/?]+/([0-9]+)/?',m['OriginalLandingURL'],re.I)
    if not landing or not fid or fid!=landing.group(1):skips['unverified_asset']+=1;continue
    if fid in seen:skips['duplicate_photo']+=1;continue
    if fid in cids:skips['overlap_coco']+=1;continue
    seen.add(fid);rows.append((row,m,fid))
rows.sort(key=lambda a:hashlib.sha256(('hcsn-nocaps-ood-20261130:'+a[0]['open_images_id']).encode()).digest());eligible=len(rows);rows=rows[:512];assert len(rows)==512
ids=[x[0]['id'] for x in rows];req=sorted(ids,key=lambda i:hashlib.sha256(f'hepta-view-1130:{i}'.encode()).digest())[:128]
fields=('nocaps_image_id','open_images_id','flickr_photo_id','author','author_profile','original_landing','license','nocaps_image_url')
with (H/'attribution.tsv').open('w',newline='') as f:
    wr=csv.DictWriter(f,fieldnames=fields,delimiter='\t');wr.writeheader()
    for r,m,k in rows:wr.writerow(dict(nocaps_image_id=r['id'],open_images_id=r['open_images_id'],flickr_photo_id=k,author=m['Author'],author_profile=m['AuthorProfileURL'],original_landing=m['OriginalLandingURL'],license=m['License'],nocaps_image_url=r['coco_url']))
seal={'protocol':h((H/'PROTOCOL.md').read_bytes()),'sources':sources,'caption_file_info':obj['info'],'domain_counts':dict(collections.Counter(r['domain'] for r in im)),'eligible_before_sample':eligible,'excluded':dict(skips),'coco_source_asset_count':len(cids),'attribution':h((H/'attribution.tsv').read_bytes()),'ids':ids,'oi':[i[0]['open_images_id'] for i in rows],'requests':req,'supplied_caption_ids':[min(lookup[i]) for i in req]}
(H/'roster.json').write_text(json.dumps(seal,indent=2)+'\n')
print('frozen',h((H/'roster.json').read_bytes()),'eligible',eligible,'excluded',skips)
