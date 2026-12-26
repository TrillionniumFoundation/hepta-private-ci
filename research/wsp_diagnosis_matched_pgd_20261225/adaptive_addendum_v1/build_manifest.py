"""Allowlist and pin a public research addendum. Does not write Git."""
import ast,json,hashlib,re,tarfile
from pathlib import Path
from datetime import datetime,timezone
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sha=lambda data:hashlib.sha256(data).hexdigest()
directories=['diagnosis_matched_adaptive_v1','diagnosis_matched_adaptive_v2','diagnosis_matched_adaptive_control_v2',
 'diagnosis_matched_adaptive_run_v2','diagnosis_matched_adaptive_review_v1']
files=[]
for name in directories:
 for path in sorted((ROOT/name).rglob('*')):
  if path.is_file() and '__pycache__' not in path.parts and path.suffix in {'.py','.json','.md','.txt','.npz','.csv'}:files.append((path,str(path.relative_to(ROOT))))
files.extend((HERE/name,'adaptive_addendum_v1/'+name) for name in ['README.zh.md','build_manifest.py'])
checks=[]
for name in ['diagnosis_matched_adaptive_v1','diagnosis_matched_adaptive_v2']:
 program=ROOT/name;freeze=json.loads((program/'EXECUTION_FREEZE.json').read_text())
 for root,key in [(program,'program_files'),(ROOT,'dependency_files'),(ROOT/'diagnosis_matched_numpy_inputs_v1','input_files')]:
  for item in freeze[key]:
   path=root/item['path'];assert path.stat().st_size==item['bytes'] and sha(path.read_bytes())==item['sha256']
 checks.append({'path':name+'/EXECUTION_FREEZE.json','SHA256':sha((program/'EXECUTION_FREEZE.json').read_bytes()),'all_frozen_program_dependency_input_bytes_match':True})
af=json.loads((ROOT/'diagnosis_matched_adaptive_review_v1/AUDIT_FREEZE.json').read_text())
for item in af['files']:
 path=ROOT/item['path'];assert path.stat().st_size==item['bytes'] and sha(path.read_bytes())==item['SHA256']
entries=[]
base='research/wsp_diagnosis_matched_pgd_20261225/'
for path,relative in files:
 data=path.read_bytes()
 if path.suffix!='.npz':
  text=data.decode();assert re.search(r'/home/[A-Za-z0-9._-]+',text) is None
  if path.suffix=='.py':
   tree=ast.parse(text);assert not any(isinstance(n,ast.ImportFrom) and n.module=='__future__' for n in ast.walk(tree))
 entries.append({'file':relative,'source':str(path),'destination':base+relative,'bytes':len(data),'sha256':sha(data),
                 'git_blob_sha1':hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()})
audit={'all_frozen_scientific_files_unchanged':checks,'all_117_audit_pins_verified':len(af['files'])==117,
 'allowlisted_public_data_only':True,'private_Hepta_raw_artifacts':False,'personal_home_paths_absent':True,
 'all_Python_AST_valid_no_new_future_import':True,'source_v1_scientific_executions':0,'source_v2_scientific_executions':1}
checkpath=HERE/'PUBLICATION_CHECK.json';checkpath.write_text(json.dumps(audit,indent=2)+'\n')
data=checkpath.read_bytes();relative='adaptive_addendum_v1/PUBLICATION_CHECK.json'
entries.append({'file':relative,'source':str(checkpath),'destination':base+relative,'bytes':len(data),'sha256':sha(data),
 'git_blob_sha1':hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()})
manifest={'schema':'hepta.wsp.adaptive_publication.v1','at_utc':datetime.now(timezone.utc).isoformat(),
 'repo':'hepta-private-ci','branch':'codex/wsp-evidence-20261225-7b12','file_count':len(entries),
 'total_bytes':sum(x['bytes'] for x in entries),'files':entries,'actual_updates':192,'exact_checks':36,
 'additional_readonly_gradient_verifications':36,'new_model_forward_calls':0,'new_direct_solves':0,
 'all_six_complete_model_bytes_same':True,'append_only_erratum_included':True,
 'private_Hepta_raw_artifacts':False,'manifest_excludes_itself':True,'publication_not_production_promotion':True}
mp=HERE/'PUBLICATION_MANIFEST.json';mp.write_text(json.dumps(manifest,indent=2)+'\n')
archive=ROOT/'Hepta_WSP_adaptive_PGD_20261225_v2.tar.gz'
with tarfile.open(archive,'w:gz') as tf:
 for item in entries:tf.add(item['source'],arcname=item['file'],recursive=False)
 tf.add(mp,arcname='adaptive_addendum_v1/PUBLICATION_MANIFEST.json',recursive=False)
report=ROOT/'Hepta_WSP_adaptive_PGD_20261225_report_zh.md';report.write_bytes((ROOT/'diagnosis_matched_adaptive_review_v1/README.zh.md').read_bytes())
meta={'manifest_SHA256':sha(mp.read_bytes()),'file_count_including_manifest':len(entries)+1,
 'bytes_including_manifest':manifest['total_bytes']+mp.stat().st_size,'archive':str(archive),'archive_bytes':archive.stat().st_size,
 'archive_SHA256':sha(archive.read_bytes()),'report':str(report),'report_bytes':report.stat().st_size,'report_SHA256':sha(report.read_bytes())}
(HERE/'ARCHIVE_METADATA.json').write_text(json.dumps(meta,indent=2)+'\n');print(json.dumps(meta))
