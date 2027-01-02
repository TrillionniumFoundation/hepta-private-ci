"""Read only a pinned historical archive; no imports from its members."""
import hashlib,io,json,os,resource,signal,time,zipfile
from pathlib import Path
START=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(30,35))
resource.setrlimit(resource.RLIMIT_AS,(1024*1024*1024,)*2)
signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU});signal.alarm(45)
ROOT=Path('/tmp/hepta-a77714-act-B3-original-budget-r0')
P=ROOT/'Hepta_Gaussian_Owner_43_GitHub_R1.original.zip'
OUT=ROOT/'readout';OUT.mkdir(mode=0o700)
def need(x,m):
 if not x:raise RuntimeError(m)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def dump(name,data):
 raw=data if isinstance(data,bytes) else (json.dumps(data,sort_keys=True,indent=2)+'\n').encode()
 with (OUT/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
digest=hashlib.sha256()
with P.open('rb') as f:
 for block in iter(lambda:f.read(1024*1024),b''):digest.update(block)
need(P.stat().st_size==153653731 and digest.hexdigest()=='a1fda3aa47ba05e31116a1c157bca2f50580185856038601bd51632b94e1b2d5','original whole archive')
with zipfile.ZipFile(P) as outer:
 name=next(n for n in outer.namelist() if n.endswith('/CLOSED_PRODUCTS.zip'))
 raw=outer.read(name)
need(pin(raw)=={'bytes':126830571,'sha256':'1a0ca76ceecb7e4c64efd30a870478f8788b478371261ddfe0044e8b03b9c7f3'},'original nested products')
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 names=z.namelist();need(len(names)==len(set(names))==2371,'complete unique directory')
 manifest=z.read('MANIFEST.json');m=json.loads(manifest);entries=m['members']
 need(set(entries)==set(names)-{'MANIFEST.json'},'original manifest complete')
 selected=[];excluded=[]
 for n,row in entries.items():
  need(z.getinfo(n).file_size==row['bytes'],'raw central directory equals manifest')
  if not n.startswith('native/initial/'):
   excluded.append({'path':n,'bytes':row['bytes'],'sha256':row['sha256']});continue
  b=z.read(n);need(pin(b)=={k:row[k] for k in ('bytes','sha256')},'selected whole original product plus CRC')
  selected.append({'path':n.removeprefix('native/initial/'),**pin(b)})
 report=json.loads(z.read('native/initial/build.json'))
 need(len(report['modules'])==193 and len(report['platform_components'])==2,'original193+2')
 need(pin(z.read('native/initial/build.json'))['sha256']=='6e11d3faf471b5de2ac4cc1e52e44149c0d39bd230ea54cfe619d8ee39e6b4a9','original report')
single=sum(r['bytes'] for r in selected)
rows=[{**r,'path':prefix+'/'+r['path']} for prefix in ('initial','current') for r in selected]
rows.sort(key=lambda r:r['path'])
combined=(json.dumps({'schema':'fee-act.production.original-manifest.r0','files':rows,'bytes':2*single},sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)+'\n').encode('ascii')
result={'schema':'fee-act.production.historical-B3-raw-budget.r0','status':'read-only-complete',
 'original_archive':{'bytes':P.stat().st_size,'sha256':digest.hexdigest()},'nested_archive':pin(raw),
 'original_product_manifest':pin(manifest),'selected_complete_B3_files':len(selected),'selected_raw_bytes':single,
 'excluded_products':excluded,'original_modules':193,'platform_components':2,
 'two_baseline_B3_raw_bytes':2*single,'exact_derived_combined_manifest_bytes':len(combined),
 'two_baseline_raw_plus_manifest':2*single+len(combined),
 'two_baseline_fit_raw_cap':2*single+len(combined)<=256*1024*1024,
 'raw_256MiB_headroom':256*1024*1024-2*single-len(combined),
 'future_ACT194_product_bytes_observed':False,
 'scope':'Original193+2 products fully hashed and CRC-read. The two-copy calculation is a capacity projection, not two new builds. Actual194+2 products must still satisfy both raw+manifest and ZIP256MiB, whole evidence512MiB.',
 'largest_control_reservations':{'native_archive_bytes':256*1024*1024,'four_tree_stream_bytes':64*1024*1024,'six_source_inventory_bytes':96*1024*1024,'compiler_inventory_bytes':16*1024*1024,'remaining_evidence_bytes':80*1024*1024},
 'independent_caps_not_reserved_capacity':True,'build_calls':0,'application_calls':0,'elapsed_seconds':time.monotonic()-START}
dump('ORIGINAL_PRODUCT_MANIFEST.private.json',manifest)
dump('SELECTED_B3_PRODUCT_ROWS_R0.json',{'files':selected,'bytes':single})
dump('DERIVED_TWO_BASELINE_MANIFEST_R0.json',combined)
dump('B3_RAW_BUDGET_RESULT_R0.json',result)
fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
need(time.monotonic()-START<45,'complete reader wall')
print(json.dumps({k:v for k,v in result.items() if k not in ('excluded_products','scope')},sort_keys=True))
