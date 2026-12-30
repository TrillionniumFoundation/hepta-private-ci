from pathlib import Path
import ast,base64,gzip,hashlib,io,json,zipfile
B=Path(__file__).resolve().parent.parent;O=B/'root_dynamic_share_execution_v1';O.mkdir(exist_ok=True)
S=B/'ndu_root/dynamic_share_forward_v1';D=B/'ndu_root/dynamic_share_forward_v1_delivery';P=B/'repo_audit/dynamic_share_saved_consumer_peer_v1'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def j(p):return json.loads(p.read_bytes())
def save(p,v):
 r=(json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
 if p.exists():assert p.read_bytes()==r
 else:p.write_bytes(r)
 return pin(r)
mfraw=(S/'SOURCE_MANIFEST.json').read_bytes();assert pin(mfraw)=={'bytes':150030,'sha256':'bfd3251a1fb672b9f5cb050958ac1d72be603da9eb8ac137340faaf9e2aa6758'}
mf=json.loads(mfraw);zr=(D/'SOURCE_ORIGINALS.zip').read_bytes();gz=(D/'SOURCE_ORIGINALS.zip.gz').read_bytes()
assert pin(zr)=={'bytes':8319381,'sha256':'c0d1c322a69952b826dec3baa3602cb4739cbd4f363fbf71b43a428bc5c43e8f'}
assert pin(gz)=={'bytes':2387922,'sha256':'464f99d008f4e3d197680fa36e8a5fab0bebe3e214d2074dfb02aa99c9dfb4ed'} and gzip.decompress(gz)==zr
with zipfile.ZipFile(io.BytesIO(zr)) as z:
 fs={n:z.read(n) for n in z.namelist()};assert len(z.infolist())==len(fs)==765 and set(fs)==set(mf['files'])|{'SOURCE_MANIFEST.json'}
 assert all(pin(fs[n])==v for n,v in mf['files'].items())
 for n,b in fs.items():
  assert b==(S/n).read_bytes()
  if n.endswith('.py'):ast.parse(b,filename=n)
installer=fs['controls/ds_install_source.py']
normals=sorted((D/'normals').glob('*.json'));assert len(normals)==16
parts=[];contracts=[];normal_pins={}
for i,p in enumerate(normals):
 n=j(p);normal_pins[p.name]=pin(p.read_bytes())
 if i<7:
  assert n['args']==['-I','-B','-u','-c',installer.decode()] and n['timeout_seconds']==780 and n['memory_max_bytes']==768<<20 and n['host']=='desktop'
  assert n['cpu_quota_percent']==100 and n['nice']==15 and n['env']=={'PYTHONDONTWRITEBYTECODE':'1'} and len(n['stdin'].encode())<=1<<20
  packet=json.loads(n['stdin']);contracts.append(packet['contract'])
  if i<6:
   assert packet['mode']=='stage'+str(i) and packet['part']['index']==i
   b=base64.b64decode(packet['part']['base64'],validate=True);assert len(b)<=512<<10;parts.append(b)
  else:assert packet['mode']=='install' and packet['part'] is None
assert all(c==contracts[0] for c in contracts) and b''.join(parts)==gz
assert [len(x) for x in parts]==[524288,524288,524288,524288,290770,0]
assert contracts[0]['source_manifest']==pin(mfraw) and contracts[0]['source_zip']==pin(zr) and contracts[0]['transport']==pin(gz)
assert [pin(x) for x in parts]==contracts[0]['parts']
ph=j(P/'_delivery/HANDOFF.json');pmraw=(P/'PEER_MANIFEST.json').read_bytes();assert pin(pmraw)=={k:ph['peer_manifest'][k] for k in ('bytes','sha256')}
pm=json.loads(pmraw);pr=(P/'_delivery/COMPLETE_PEER.zip').read_bytes();assert pin(pr)=={k:ph['complete_peer_zip'][k] for k in ('bytes','sha256')}
with zipfile.ZipFile(io.BytesIO(pr)) as z:
 ns=z.namelist();assert len(ns)==len(set(ns))==849 and set(ns)==set(pm['files'])|{'PEER_MANIFEST.json'}
 for name in ns:
  b=z.read(name);assert b==(P/name).read_bytes()
  assert pin(b)==(pin(pmraw) if name=='PEER_MANIFEST.json' else pm['files'][name])
assert ph['must_fix']==[] and ph['project_functions']==ph['project_imports']==ph['H']==ph['Git']==0
assert ph['source_manifest']==pin(mfraw) and ph['source_zip']==pin(zr)
a={'schema':'ndu.root.dynamic-share.complete-source-admission.v1','passed':True,'source_manifest':pin(mfraw),'source_zip':pin(zr),'gzip':pin(gz),'source_members':765,'payloads':764,'whole_source_SHA_CRC_EOF_and_AST_checked':True,'formal_normals':normal_pins,'parts':[pin(x) for x in parts],'root_fully_read_revised_installer':pin(installer),'independent_new_saved_peer':ph['review'],'whole_peer_archive':pin(pr),'peer_members':849,'team_full_active_semantic_review_complete':True,'source_installation_authorized':True,'new_scientific_execution_authorized':False,'new_installation_actual':None,'new_producer_actual':None,'new_saved_reader_actual':None,'new_strict_dynamic_gain':None,'old_failures_and_historical_peer_limits_preserved':True}
print(json.dumps({'root_source_admission':save(O/'ROOT_SOURCE_ADMISSION.json',a),'members':765,'peer_members':849},sort_keys=True))

