#!/usr/bin/env python3
"""Complete final032 publication from already passed source reproduction; no build/sign/phone rerun."""
import ast,hashlib,json,tarfile
from pathlib import Path
PUB=Path('/home/qq/hepta-razr-d1b5e200-product032-publication-r3')
ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
TASK=ROOT/'product032-readonly-lifecycle-r1';REL=ROOT/'release568766032-r1'
FIX=Path('/home/qq/hepta-razr-d1b5e200-readonly032-combined-r1')
C=Path('/home/qq/hepta-razr-d1b5e200-readonly032-custody-r1');E=Path('/home/qq/hepta-razr-d1b5e200-readonly032-errors-r1')
PREP=FIX/'tools/prepare_publication032_r3.py'
def need(ok,why):
 if not ok:raise RuntimeError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def load(p):return json.loads(p.read_bytes())
def encoded(x):return(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
def write(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb')as f:f.write(b)
def check(r):
 p=Path(r['path']);got=ref(p);need(all(got[k]==r[k]for k in('path','bytes','sha256')),'input differs '+str(p));return p
need(PUB.is_dir()and not(PUB/'PUBLICATION-MANIFEST.json').exists(),'frozen unfinished publication only')
buildref={'path':str(TASK/'build-r1/BUILD-RESULT.json'),'bytes':219125,'sha256':'96a5faec3b08391f974b9a28857e6404b9963b0da70007da6b1d1ed13dfd0350'}
verifyref={'path':str(TASK/'verify-r1/VERIFICATION.json'),'bytes':229700,'sha256':'9ed8f255d38b0014215c48badb392e6f14d16b3ce9fc21d89f454f441c321be4'}
signref={'path':str(REL/'sign-r1/RESULT.json'),'bytes':4178,'sha256':'325629b120aad81592f81e387b901980736344820bf144d2fcee8a575f2453cc'}
b=load(check(buildref));v=load(check(verifyref));s=load(check(signref))
need(b['passed']is True and v['passed']is True and s['passed']is True,'qualified package/sign inputs')
repro=load(PUB/'evidence/reproduction/RESULT.json')
need(repro['passed']is True and repro['byte_exact_complete_production_jar']is True
 and repro['qualified_entries_rebuilt']==15 and repro['phone_operations']==0
 and repro['compiled_jar']['bytes']==8368658 and repro['compiled_jar']['sha256']=='185f8321ce35b252e9f5163237f61330c987753ce71f7c282b68a1efc0e97378','actual readable-source reproduction required')
check(repro['compiled_jar'])
for command in repro['commands']:
 need(command['exit_code']==0,'source-rebuild command failed')
 for stream in('stdout','stderr'):check(command[stream])
inputs=load(PUB/'REPRODUCTION-INPUTS.json')
for row in inputs['sources']:check({'path':str(PUB/row['relative_path']),'bytes':row['bytes'],'sha256':row['sha256']})
for row in inputs['dependencies'].values():check(row)
mapping=load(PUB/'INSTALLATION-MAPPING.json')
need(mapping['candidate032']['apk']==s['actual_signed_apk'] and mapping['candidate032']['build']==buildref
 and mapping['candidate032']['independent_verification']==verifyref and mapping['native_and_model_payloads_unchanged']is True
 and mapping['old_owner_release_claimed']is False,'installation mapping must remain only a handoff')
direct=load(PUB/'evidence/DIRECT030-PAYLOAD-PRESERVATION.json')
need(direct['passed']is True and direct['unchanged_payloads']==51 and direct['candidate032']==s['actual_signed_apk']
 and direct['parent030']['sha256']=='ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e','installed030 direct payload evidence')
# Check authored readable replay/docs against the exact literal in the original archive-preparation source.
tree=ast.parse(PREP.read_bytes());nodes=[n for n in tree.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='TEXT'for t in n.targets)]
need(len(nodes)==1 and isinstance(nodes[0].value,ast.Call),'original publication source literal')
texts=json.loads(ast.literal_eval(nodes[0].value.args[0]))
for name,key in [('README.md','readme'),('INSTALLER-CHANGES.md','installer'),('source/rebuild032.py','rebuild')]:
 need((PUB/name).read_bytes()==texts[key].encode(),'authored source/document differs')
refs={}
def collect(value,origin):
 if isinstance(value,dict):
  if isinstance(value.get('path'),str)and value['path'].startswith('/')and type(value.get('bytes'))is int and isinstance(value.get('sha256'),str)and len(value['sha256'])==64:
   r={k:value[k]for k in('path','bytes','sha256')};refs[(r['path'],r['sha256'])]={**r,'referenced_from':origin}
  for item in value.values():collect(item,origin)
 elif isinstance(value,list):
  for item in value:collect(item,origin)
for value,origin in[(b,'actual032 observed build inputs'),(v,'actual032 observed verifier inputs'),(load(REL/'SIGNING-INPUT.json'),'actual032 signing inputs'),(mapping,'installation mapping'),(inputs,'complete readable-source rebuild inputs'),(load(FIX/'merge-r1/DELIVERY.json'),'combined donor inputs')]:collect(value,origin)
retention={'schema':'hepta.032.retained-input-references.v2','known_references':sorted(refs.values(),key=lambda r:(r['path'],r['sha256'])),
 'enumeration_scope':'direct observed inputs and explicit qualified parent references; arbitrary historical JSON data is not recursively expanded',
 'arbitrary_historical_closure_enumerated':False,
 'signed031_apk_deletion_allowed':False,'signed031_reason':'direct payload parent and qualified signature-gate input of frozen032 package contract',
 'actual030_apk_and_install_receipt_required':True,'actual031_full_jar_required':True,'candidate032_signed_apk_and_full_jar_required':True,
 'required_parent_lineage_root':str(ROOT),'required_toolchain_root':'/home/qq/hepta-razr-final-e20-20261229/app-candidate013',
 'private_material_contents_read_for_publication':False,'not_a_deletion_allowlist':True,'phone_operations':0}
write(PUB/'RETAINED-DEPENDENCIES.json',encoded(retention))
write(PUB/'source/prepare_publication032.py',PREP.read_bytes())
write(PUB/'source/finalize_publication032.py',Path(__file__).read_bytes())
completion={'schema':'hepta.032.publication-completion.v1','passed':True,
 'reason':'complete archive metadata after original arbitrary historical-reference expansion exceeded its bound',
 'source_reproduction_already_passed':ref(PUB/'evidence/reproduction/RESULT.json'),
 'original_failed_publication_job':'1a2d405af65-5600-33e4','original_source':ref(PREP),
 'finalizer':ref(Path(__file__)),'build_or_test_reruns':0,'signer_invocations':0,'phone_operations':0,'git_operations':0}
write(PUB/'evidence/PUBLICATION-COMPLETION.json',encoded(completion))
def original(relative):
 p=Path(relative);parts=p.parts
 if parts[0]=='sources':return FIX/'sources'/Path(*parts[1:])
 if relative=='source/merge032.py':return FIX/'tools/merge032.py'
 if len(parts)>2 and parts[:2]==('source','package'):
  return TASK/('source-verifier-r1'if p.name in('verify_package032.py','ReadonlyLifecycleBytecodeAudit032.java')else'source-r1')/p.name
 if len(parts)>2 and parts[:2]==('source','signing'):return TASK/'source-signing-r1'/p.name
 if len(parts)>2 and parts[:2]==('source','original-entry'):return TASK/p.name
 if relative=='source/prepare_publication032.py':return PREP
 if relative=='source/finalize_publication032.py':return Path(__file__)
 if len(parts)>2 and parts[0]=='evidence':
  domain=parts[1];suffix=Path(*parts[2:])
  if domain=='custody':return C/suffix
  if domain=='errors':return E/suffix
  if domain=='combined':return FIX/'merge-r1'/suffix
  if domain=='package':return TASK/'build-r1'/suffix
  if domain=='verification':return TASK/'verify-r1'/suffix
  if domain=='orchestration':return TASK/suffix
  if domain=='signing':return (TASK/'signing-orchestration-r1'/p.name)if parts[2]=='commands'else REL/suffix
  if domain=='reproduction'and p.name not in('invocation.json','invocation.stdout','invocation.stderr'):return PUB/'reproduction-r1'/suffix
 return None
files=[]
for base in['sources','source','evidence']:
 for path in sorted((PUB/base).rglob('*')):
  if not path.is_file():continue
  need(not path.is_symlink(),'publication symlink refused')
  relative=str(path.relative_to(PUB));r=ref(path);origin=original(relative)
  if origin:
   op=ref(origin);need(r['bytes']==op['bytes']and r['sha256']==op['sha256'],'source/evidence copy mismatch: '+relative)
  row={'relative_path':relative,'bytes':r['bytes'],'sha256':r['sha256'],
   'role':'host-fixture'if any(s in relative for s in('/tests-r4/','/flow-source-r1/','/test-r1/source/','/test-src/'))else 'source'if base in('source','sources')else'evidence',
   'recommended_git':r['bytes']<=1048576 and '/commands/'not in relative}
  if origin:row['source']=op
  files.append(row)
for name in['README.md','INSTALLER-CHANGES.md','INSTALLATION-MAPPING.json','REPRODUCTION-INPUTS.json','RETAINED-DEPENDENCIES.json']:
 r=ref(PUB/name);files.append({'relative_path':name,'bytes':r['bytes'],'sha256':r['sha256'],'role':'handoff','recommended_git':True})
manifest={'schema':'hepta.032.final-source-evidence-publication.v1','passed':True,'files':sorted(files,key=lambda r:r['relative_path']),'file_count':len(files),'source_rebuild_result':ref(PUB/'evidence/reproduction/RESULT.json'),'scope':'FUNCTIONAL_EXPLICIT_READONLY_CUSTODY_AND_ERROR_EVIDENCE','phone_qualified':False,'old_phone_owner_resolved':False,'phone_operations':0,'git_operations':0}
mp=PUB/'PUBLICATION-MANIFEST.json';write(mp,encoded(manifest))
archive=PUB.parent/'hepta032-final-source-evidence-r3.tar.xz'
with tarfile.open(archive,'x:xz')as tf:
 for path in[PUB/r['relative_path']for r in manifest['files']]+[mp]:
  info=tf.gettarinfo(str(path),arcname=str(path.relative_to(PUB)));info.uid=0;info.gid=0;info.uname='';info.gname='';info.mtime=0;info.mode=0o644
  with path.open('rb')as stream:tf.addfile(info,stream)
delivery={'schema':'hepta.032.final-source-evidence-delivery.v1','passed':True,'publication_root':str(PUB),'archive':ref(archive),'manifest':ref(mp),'file_count':len(files),'git_recommended_files':sum(bool(r['recommended_git'])for r in files),'build':buildref,'verification':verifyref,'sign_result':signref,'signed_apk':s['actual_signed_apk'],'readable_source_reproduction':ref(PUB/'evidence/reproduction/RESULT.json'),'installation_mapping':ref(PUB/'INSTALLATION-MAPPING.json'),'signed031_deletion_allowed':False,'no_phone_or_git_actions':True}
dest=PUB/'PUBLICATION-DELIVERY.json';write(dest,encoded(delivery));print(json.dumps({'passed':True,'delivery':ref(dest),'archive':delivery['archive'],'manifest':delivery['manifest'],'files':len(files),'reproduction':delivery['readable_source_reproduction'],'mapping':delivery['installation_mapping']}),flush=True)
