import hashlib
import json
import os
from pathlib import Path
import runpy
import sys

ROOT=Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
OUT=ROOT/'retention-r2'
INSTALLER=ROOT/'installer-final-r1/install_hcsn_candidate034_functional_final_r1.py'
BINDING=ROOT/'release568766034-r1/INSTALL-BINDING.json'
EXPECTED={'path':str(INSTALLER),'bytes':44618,'sha256':'f7abfa106499b7e93ea49880850ae9c978e56b2d138f6878f768614c78208666'}
def need(value,message):
 if not value:raise RuntimeError(message)
def ref(path):
 p=Path(path);h=hashlib.sha256();count=0
 with p.open('rb')as f:
  while True:
   chunk=f.read(1024*1024)
   if not chunk:break
   count+=len(chunk);h.update(chunk)
 return {'path':str(p),'bytes':count,'sha256':h.hexdigest()}
def encoded(value):
 return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
need(not OUT.exists(),'NEW_RETENTION_OUTPUT_REQUIRED')
need(ref(INSTALLER)==EXPECTED,'ACTUAL_FROZEN_INSTALLER_REQUIRED')
binding=json.loads(BINDING.read_text())
tools=binding['tools'];apk=binding['signed_apk']['path']
allowed=[
 [tools['java']['path'],'-cp',tools['apksigner']['path'],'com.android.apksigner.ApkSignerTool','verify','--verbose','--print-certs',apk],
 [tools['aapt2']['path'],'dump','badging',apk],
]
opened={str(INSTALLER),str(BINDING)}
process_events=[]
capture=True
def audit(event,args):
 if event=='open' and capture:
  p=args[0]
  if isinstance(p,(str,bytes,os.PathLike)):
   p=os.fsdecode(p)
   if p.startswith('/home/qq/'):
    opened.add(str(Path(p).resolve()))
 elif event in ('subprocess.Popen','os.posix_spawn','os.posix_spawnp'):
  command=list(args[1])
  need(command in allowed and os.fsdecode(args[0])==command[0],
       'RETENTION_FORBIDS_NON_SDK_READONLY_PROCESS:'+repr(command[:3]))
  process_events.append({'event':event,'argv':command})
 elif event in ('os.system','os.exec','socket.connect','socket.bind'):
  raise RuntimeError('RETENTION_FORBIDS:'+event)
sys.addaudithook(audit)
api=runpy.run_path(str(INSTALLER),run_name='retention_frozen_installer034')
validation=api['validate'](binding)
need(validation['phone_operations']==0,'HOST_VALIDATION_ONLY')
capture=False
references={}
def add(item):
 if isinstance(item,dict)and set(item)=={'path','bytes','sha256'}:
  p=Path(item['path'])
  if p.is_absolute()and str(p).startswith('/home/qq/') and p.is_file():
   actual=ref(p);need(actual==item,'REFERENCED_FILE_CHANGED:'+str(p));references[str(p)]=actual
def walk(value):
 if isinstance(value,dict):
  add(value)
  for x in value.values():walk(x)
 elif isinstance(value,list):
  for x in value:walk(x)
walk(binding)
for path in sorted(opened):
 p=Path(path)
 if p.is_file():references[path]=ref(p)
prior=ROOT/'retention-r1/BUILD-GATE-REQUIRED-HOST-FILES.json'
old=json.loads(prior.read_text())
walk(old)
references[str(prior)]=ref(prior)
for relative in [
 'controller-readygo034-r1/RESULT.json',
 'controller-business034-r1/notes-r1/RESULT.json',
 'controller-business034-r1/ctrip-r1/RESULT.json',
 'business-controller-qualification-r1/RESULT.json',
 'business-controller-qualification-r1/FRESH-SESSION-CLI.json',
 'installer-metadata-qualification-r1/RESULT.json',
 'controller-qualification-r1/RESULT.json',
 'release568766034-r1/check-only034-r1/RESULT.json',
 'installer-final-r1/SOURCE-DELTA.json',
 'accessibility-dedup-r1/PLAN.json',
]:
 p=ROOT/relative
 value=json.loads(p.read_text());walk(value);references[str(p)]=ref(p)
for relative in ['installer-preparation-r2','installer-final-r1','controller-source-r1',
                 'business-controller-source-r1','source-gate-r1']:
 for p in (ROOT/relative).rglob('*'):
  if p.is_file() and '__pycache__' not in p.parts:references[str(p)]=ref(p)
references[str(Path(__file__))]=ref(__file__)
files=[references[k]for k in sorted(references)]
groups={}
for item in files:
 p=Path(item['path']);key='/'.join(p.parts[1:5])
 g=groups.setdefault(key,{'files':0,'logical_bytes':0})
 g['files']+=1;g['logical_bytes']+=item['bytes']
OUT.mkdir()
manifest={
 'schema':'hepta.034.required-host-reproduction-and-runtime-files.v2',
 'passed':True,'source':ref(__file__),'phone_operations':0,'files_deleted':0,
 'derived_from':'Actual frozen installer validate() open audit, original gate closure, both actual business route manifests, and qualification references.',
 'host_installer_validation':validation,'readonly_sdk_process_events':process_events,
 'files':files,'file_count':len(files),'logical_bytes':sum(x['bytes']for x in files),'groups':groups,
 'closure_limits':[
  'The two Android SDK certificate/metadata processes can read runtime libraries not observed by the parent Python open audit; preserve the installed SDK/JDK and OS libraries.',
  'Future phone install and business session evidence must be added after root execution before any cleanup.',
  'Pinned historical verification inputs remain required; no historical directories are authorized for deletion by this manifest.',
  'Current operation lock and active phone session state are operational dependencies; this immutable-file manifest does not permit removing them.',
  'This stage proves HOST dependency closure, not phone installation or business success.'
 ],
}
manifest_path=OUT/'FINAL-SCHEME-REQUIRED-HOST-FILES.json'
manifest_path.write_bytes(encoded(manifest))
summary={
 'schema':'hepta.034.required-host-files-summary.v2','passed':True,'phone_operations':0,'files_deleted':0,
 'manifest':ref(manifest_path),'file_count':len(files),'logical_bytes':manifest['logical_bytes'],
 'groups':groups,'source':ref(__file__),'host_installer_validation_passed':True,
 'sdk_command_count':len([x for x in process_events if x['event']=='subprocess.Popen']),
 'future_phone_evidence_still_required':True,
}
summary_path=OUT/'SUMMARY.json';summary_path.write_bytes(encoded(summary))
print(json.dumps({'summary':ref(summary_path),'manifest':ref(manifest_path),'file_count':len(files),
                  'logical_bytes':manifest['logical_bytes'],'phone_operations':0,'files_deleted':0}))
