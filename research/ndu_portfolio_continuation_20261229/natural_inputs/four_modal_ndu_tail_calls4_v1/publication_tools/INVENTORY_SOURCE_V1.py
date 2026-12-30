import hashlib,json,pathlib,zipfile
C=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
A=C/'execution/four_modal_ndu_tail_calls4_actual_rog_v1';R=A/'public_review';B=C/'execution/four_modal_ndu_tail_calls4_bundle_v1'
S=C/'four_modal_ndu_tail_calls4_qualification_source_v1';T=C/'four_modal_ndu_tail_calls4_transport_v1_source';N=C/'natural_inputs/four_modal_ndu_tail_calls4_actual_review_v1'
P=C/'four_modal_ndu_tail_calls4_publication_preparation_v1';P.mkdir(exist_ok=False)
CAN='research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_tail_calls4_v1'
def ident(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob_sha1=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())
def fid(p):return dict(path=str(p),**ident(p.read_bytes()))
def js(p,x):
 with p.open('x') as f:json.dump(x,f,indent=2,sort_keys=True,ensure_ascii=False);f.write('\n')
bundle=json.loads((B/'SOURCE_FREEZE.json').read_text());assert len(bundle['sources'])==72
sf=R/'sources'/CAN/'SOURCE_FREEZE_V1.json';science=json.loads(sf.read_text());assert len(science['files'])==57
assert fid(sf)['sha256']=='a576d2ce9adf34d2b9163000f6be0262c7cc5df5e675b3aaa7cb9b327cb9fb7a'
parentpath=B/'private_inputs/prereq_functional_source_freeze'
parent=json.loads(parentpath.read_text());assert len(parent['files'])==40
assert fid(parentpath)['sha256']=='1f5b0bc7635cbaa351f1bd936c489d1938aebf114d2917446dfeb2a68c6fb8c5'
assert all(science['files'].get(k)==v for k,v in parent['files'].items())
public=[]
for p in sorted(R.rglob('*')):
 if p.is_file():
  assert not p.is_symlink() and p.suffix in {'.py','.md','.json','.jsonl','.log','.txt','.tsv','.patch','.diff'},str(p)
  public.append(dict(relative=str(p.relative_to(R)),lines=len(p.read_bytes().splitlines()),**fid(p)))
assert len(public)==121
for name,v in bundle['sources'].items():
 got=fid(R/'sources'/name);assert got['bytes']==v['bytes'] and got['sha256']==v['sha256'],name
zips=sorted((A/'four_modal_ndu_tail_calls4_work/private_archives').glob('*.zip'))
zp=[p for p in zips if fid(p)['sha256']=='211bd71d3500b01c8adb9244603db9e764f864039854d51fafc61472a3c1f73a'];assert len(zp)==1
with zipfile.ZipFile(zp[0]) as z:
 assert z.testzip() is None and len(z.namelist())==119 and len(set(z.namelist()))==119
 for name in z.namelist():assert z.read(name)==(R/name).read_bytes(),name
 assert {r['relative'] for r in public}==set(z.namelist())|{'ROG_RUN_RECEIPT.json','ARTIFACT_REVIEW.json'}
newsource=[]
for name in sorted(bundle['sources']):
 if name not in parent['files']:
  p=R/'sources'/name;newsource.append(dict(name=name,lines=len(p.read_bytes().splitlines()),kind='science' if name in science['files'] else 'transport',**fid(p)))
reviews=[];rm=json.loads((N/'REVIEW_MANIFEST_V1.json').read_text())
for row in rm['files']:
 p=pathlib.Path(row['path']);i=fid(p);assert i['sha256']==row['sha256'] and i['bytes']==row['bytes']
 reviews.append(dict(name=p.name,lines=len(p.read_bytes().splitlines()),**i))
meta={}
for label,root in [('source',S),('transport',T),('bundle',B),('actual',A)]:
 meta[label]=[dict(name=p.name,**fid(p)) for p in sorted(root.iterdir()) if p.is_file() and p.stat().st_size<100000 and p.suffix in {'.json','.py','.md','.patch','.log'}]
summary=dict(all_passed=True,public_file_count=len(public),public_zip_members=119,packet_sources=72,science_sources=57,inherited_sources=40,new_sources=newsource,review_sources=reviews,metadata=meta,public_zip=fid(zp[0]),no_scientific_execution=True,parent_source_freeze=fid(parentpath))
js(P/'INVENTORY_V1.json',dict(**summary,public_files=public))
print(json.dumps(dict(inventory=fid(P/'INVENTORY_V1.json'),public_files=len(public),packet_sources=72,new_sources=[dict(name=x['name'],lines=x['lines'],kind=x['kind']) for x in newsource],review_files=[dict(name=x['name'],lines=x['lines']) for x in reviews],metadata_files={k:[x['name'] for x in v] for k,v in meta.items()}),ensure_ascii=False))
