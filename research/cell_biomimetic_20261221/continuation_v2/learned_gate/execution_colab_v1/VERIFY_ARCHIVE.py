from pathlib import Path,PurePosixPath
import hashlib,json,tarfile,time,sys
if sys.flags.optimize:raise RuntimeError('assertions must be enabled')
root=Path('/home/qian-qi/hepta-cell-8250-learned-gate-colab-v1');archive=root/'learned-gate-evidence.tar.gz';out=Path(__file__).parent;dest=out/'extracted';dest.mkdir(exist_ok=False)
wall=time.perf_counter_ns();cpu=time.process_time_ns()
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
assert archive.stat().st_size==37110091 and sha(archive)=='940130b8a98c615cd94b4659e588f06da082f9f471cd107d77052525bcf69550'
actual={}
with tarfile.open(archive,'r:gz') as tar:
 for m in tar:
  p=PurePosixPath(m.name)
  if not m.isfile() or p.is_absolute() or '..' in p.parts or str(p)!=m.name or p.parts[0]!='run' or m.name in actual:raise ValueError('unsafe/duplicate archive member')
  target=dest/str(p);target.parent.mkdir(parents=True,exist_ok=True)
  h=hashlib.sha256();size=0
  with tar.extractfile(m) as source,target.open('xb') as output:
   for b in iter(lambda:source.read(1048576),b''):output.write(b);h.update(b);size+=len(b)
  assert size==m.size
  actual[m.name]={'bytes':size,'sha256':h.hexdigest()}
run=dest/'run';inner=json.loads((run/'ARCHIVE_MEMBERS.json').read_text());pins={x['path']:x for x in inner['members']}
assert len(pins)==len(inner['members']) and {'run/'+n for n in pins}|{'run/ARCHIVE_MEMBERS.json'}==set(actual)
for name,entry in pins.items():
 assert actual['run/'+name]['bytes']==entry['bytes'] and actual['run/'+name]['sha256']==entry['sha256']
source=run/'source';freeze=source/'FROZEN_SOURCE.json';assert sha(freeze)=='3ac75e5a5e873aa8111add481b5109f971f120fdaf1a88d20b48e4e4c66b7c5e'
s=json.loads(freeze.read_text());assert len(s['files'])==19
for e in s['files']:
 f=source/e['path'];assert f.stat().st_size==e['bytes'] and sha(f)==e['sha256']
assert sha(run/'INPUT_SOURCE.zip')=='1d5f590867d58601095c05f11dc6ea678383c32b564f5fd34c04118ad7b63de0'
evidence=run/'evidence_v1';manifest=evidence/'MANIFEST.json';em=json.loads(manifest.read_text());ep={x['path']:x for x in em['files']}
assert len(ep)==len(em['files']) and set(ep)|{'MANIFEST.json'}=={p.name for p in evidence.iterdir() if p.is_file()}
for name,e in ep.items():
 assert Path(name).name==name and (evidence/name).stat().st_size==e['bytes'] and sha(evidence/name)==e['sha256']
result={'status':'PASS_ORIGINAL_ARCHIVE_AND_MANIFESTS','archive_bytes':archive.stat().st_size,'archive_sha256':sha(archive),'archive_members':len(actual),'original_inner_manifest_members':len(pins),'source_files_including_freeze':20,'scientific_manifest_members':len(ep),'scientific_manifest_sha256':sha(manifest),'original_saved_verification_sha256':sha(run/'verification_v1/VERIFICATION.json'),'metrics_or_raw_observation_values_inspected':False,'new_fits':0,'new_random_data':False,'native_calls':0,'science_reexecuted':False,'wall_ns':time.perf_counter_ns()-wall,'process_cpu_ns':time.process_time_ns()-cpu,'verifier_source_sha256':sha(Path(__file__))}
(out/'ARCHIVE_MEMBER_IDENTITIES.json').write_text(json.dumps(actual,indent=2)+'\n');(out/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
