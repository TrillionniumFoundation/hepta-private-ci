"""Archive an already-completed saved-data diagnosis, without importing its worker."""
from pathlib import Path
import hashlib,json,os,resource,signal,time,zipfile
START=time.monotonic();CPU=time.process_time()
resource.setrlimit(resource.RLIMIT_CPU,(15,15));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('archive wall25')));signal.alarm(25)
ROOT=Path(__file__).parent
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(o):return (json.dumps(o,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def write(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
P=json.loads((ROOT/'PROTOCOL_FROZEN.json').read_bytes());result=json.loads((ROOT/'output/RESULT.json').read_bytes())
receipt=json.loads((ROOT/'EXECUTION_RECEIPT.json').read_bytes())
assert result['status']=='COMPLETED_READONLY_FIXED99_ATTRIBUTION' and receipt['exit_code']==0
assert result['counts']['new_solver']==result['counts']['new_Actor']==result['counts']['new_value_DP']==0
assert result['counts']['mapped_support_rows']==99
outmanifest=json.loads((ROOT/'output/OUTPUT_MANIFEST.json').read_bytes())
for item in outmanifest['files']:
    b=(ROOT/'output'/item['path']).read_bytes();assert (len(b),sha(b))==(item['bytes'],item['sha256'])
entries={};public=[]
for p in sorted(ROOT.iterdir()):
    if p.is_file() and p.suffix not in ('.zip',):entries['control/'+p.name]=p.read_bytes()
for p in sorted((ROOT/'output').rglob('*')):
    if p.is_file():entries['output/'+str(p.relative_to(ROOT/'output'))]=p.read_bytes()
for name,b in sorted(entries.items()):
    target=name[len('control/'):] if name.startswith('control/') else name
    write(ROOT/'public_result'/target,b)
    public.append({'path':target,'bytes':len(b),'sha256':sha(b)})
for category in ('inputs','envelope_inputs'):
    for role,item in P[category].items():
        path=Path(item['path']);b=path.read_bytes();assert (len(b),sha(b))==(item['bytes'],item['sha256'])
        entries['private_inputs/'+category+'/'+role+'/'+path.name]=b
manifest={'schema':'hepta.closed2272-fixed99-complete-diagnosis.v1',
 'files':[{'path':k,'bytes':len(v),'sha256':sha(v)} for k,v in sorted(entries.items())],
 'original_LP_full_evidence_Library_id':'libfile_fde3_f-a815136dcb78819193cad14d4203243d_8da960a3c0b48191a74898256d846263',
 'no_new_science_in_preservation':True}
entries['ALL_EVIDENCE_MANIFEST.json']=enc(manifest)
archive=ROOT/'Hepta_Closed2272_Fixed99_Support_and_Radius_Diagnosis_20261218.private.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for name,b in sorted(entries.items()):
        info=zipfile.ZipInfo(name,(2026,12,18,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o600<<16;z.writestr(info,b)
with zipfile.ZipFile(archive) as z:
    assert set(z.namelist())==set(entries)
    for name,b in entries.items():assert z.read(name)==b
answer={'archive':{'path':str(archive),'bytes':archive.stat().st_size,'sha256':sha(archive.read_bytes())},
 'archive_members':len(entries),'manifest_contents':len(entries)-1,
 'public_contents_before_Library_receipt':len(public),'public_directory':str(ROOT/'public_result'),
 'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START,'new_science':0}
write(ROOT/'PUBLIC_FILES_BEFORE_LIBRARY.json',enc({'files':public,'private_H_and_original_saved_inputs_excluded':True}))
write(ROOT/'COMPLETE_ARCHIVE_RECEIPT.json',enc(answer));signal.alarm(0)
print(json.dumps(answer,sort_keys=True))
