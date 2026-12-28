"""Package complete saved representation inputs/results and reviews, with no scientific imports."""
from pathlib import Path
import hashlib,json,os,shutil,time,zipfile
B=Path('/workspace/scratch/4f65de059a71');P=B/'owner_inputs/bp4_shared_representation_preparation';R=B/'pocket4_audit/bp4_representation_protocol_review';D=B/'bp4_representation_deliverables'
O=Path('/tmp/hepta-wsp4f65-bp4-representation-delivery-20261221');PUBLIC=O/'public'
ARCHIVE=O/'Hepta_BP4_Shared_Representation_20261221_4f65.private.zip'
PREFIX='qualification/wsp_bp4_shared_representation_20261221_4f65'
def sha(b):return hashlib.sha256(b).hexdigest()
def jbytes(x):return (json.dumps(x,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def main():
 c=time.process_time();w=time.monotonic()
 if ARCHIVE.exists()or(O/'PACKAGE_RECEIPT.json').exists():raise RuntimeError('Existing package/key: reconcile, do not replay.')
 p=json.loads((P/'PROTOCOL_FROZEN.json').read_bytes());originals={}
 def add(q):
  if q.is_symlink()or not q.is_file():raise ValueError('No active symlinks/nonfiles: '+str(q))
  q=q.resolve()
  if q.is_relative_to(B):member='workspace/'+q.relative_to(B).as_posix()
  elif q.is_relative_to(O):member='delivery/'+q.relative_to(O).as_posix()
  else:raise ValueError('Unexpected source root: '+str(q))
  originals[member]=q
 for base in [P,R,B/'neuron_audit/calibration_representation_math_review',D]:
  for q in sorted(base.rglob('*')):
   if q.is_symlink():raise ValueError('Unreviewed link: '+str(q))
   if q.is_file()and '__pycache__'not in q.parts:add(q)
 theory=B/'owner_inputs/bp4_belief_q_factorial_preparation'
 for name in ['CALIBRATION_ERROR_AND_SHARED_REPRESENTATION_ZH.md','THEORY_CLARIFICATIONS_ZH.md','POST_FACTORIAL_REPRESENTATION_PLAN_ZH.md']:add(theory/name)
 for q in sorted(O.iterdir()):
  if q.is_file()and q.suffix in ['.md','.json']:add(q)
 inputs=[]
 for x in p['all_input_pins']:
  q=Path(x['path']);a=pin(q)
  if(a['bytes'],a['sha256'])!=(x['bytes'],x['sha256']):raise ValueError('Frozen input changed: '+str(q))
  inputs.append(a);add(q)
 assert len(inputs)==563
 for x in p['source_pins'].values():
  q=Path(x['path']);a=pin(q);assert(a['bytes'],a['sha256'])==(x['bytes'],x['sha256']);add(q)
 manifest=[]
 for name,q in sorted(originals.items()):manifest.append(dict(member=name,**pin(q)))
 meta={'schema':'wsp.bp4.shared-representation.complete-private-package.v1','author_scientific_key':p['scientific_key'],'author_protocol':pin(P/'PROTOCOL_FROZEN.json'),
 'all_declared_input_pins_included':563,'original_count':len(manifest),'original_bytes':sum(x['bytes']for x in manifest),
 'scope':'Complete frozen sources and563inputs, all saved ranges and every membership map, qualifications, pre/post independent reviews, theory original and clarification.',
 'excluded':'Only regenerable __pycache__; installed interpreter/stdlib/dependency binaries and full OS not bundled. Original identities remain in protocol.',
 'scientific_reexecution':False,'Actor_DP_Q_model_native_training_solver_candidate_calls':0,'originals':manifest}
 mb=jbytes(meta);(O/'PACKAGE_MANIFEST.json').write_bytes(mb)
 scope='This package contains complete saved-data inputs, original output ranges and membership, all source/control qualification and independent reviews. No scientific or native key was replayed. Paths in PACKAGE_MANIFEST preserve original workspace identity. Inspect and verify bytes before any separately authorized new execution; never replay a consumed key. Installed interpreter/dependency binaries and OS are not bundled; frozen identity records are preserved.\n'
 with zipfile.ZipFile(ARCHIVE,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6)as z:
  for item in manifest:
   b=Path(item['path']).read_bytes();assert len(b)==item['bytes']and sha(b)==item['sha256'];z.writestr(item['member'],b)
  z.writestr('PACKAGE_MANIFEST.json',mb);z.writestr('PACKAGE_SCOPE.txt',scope)
 with zipfile.ZipFile(ARCHIVE)as z:
  assert len(z.infolist())==len(manifest)+2 and len(z.namelist())==len(set(z.namelist()))
  for item in manifest:
   b=z.read(item['member']);assert len(b)==item['bytes']and sha(b)==item['sha256']
  assert z.read('PACKAGE_MANIFEST.json')==mb
 PUBLIC.mkdir(mode=0o700)
 def pub(src,rel):
  dst=PUBLIC/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
 for q in sorted((P/'source').glob('*.py')):pub(q,Path('source')/q.name)
 for n in ['METHOD_FOR_REVIEW_ZH.md','PROTOCOL_FROZEN.json','CONTROL_SOURCE_PROVENANCE.json','entry.py.ADAPTATION.diff','run_once.py.ADAPTATION.diff']:pub(P/n,n)
 for n in ['CALIBRATION_ERROR_AND_SHARED_REPRESENTATION_ZH.md','THEORY_CLARIFICATIONS_ZH.md','POST_FACTORIAL_REPRESENTATION_PLAN_ZH.md']:pub(theory/n,Path('theory')/n)
 for rel in ['initial_review_v1/FAILURE_RECEIPT.json','initial_review_v2/INDEPENDENT_REVIEW.json','final_flag/INDEPENDENT_REVIEW.json','postexecution_v1/INDEPENDENT_EXECUTION_REVIEW.json']:pub(R/rel,Path('independent_review')/rel)
 pub(B/'neuron_audit/calibration_representation_math_review/INDEPENDENT_MATH_REVIEW_ZH.md','independent_review/INDEPENDENT_MATH_REVIEW_ZH.md')
 for n in ['review_static.py','review_static_v2.py','review_final_flag.py','review_saved_certificates.py','POSTEXECUTION_REVIEW_PLAN.json']:pub(R/n,Path('independent_review_source')/n)
 for n in ['Hepta_BP4_Shared_Representation_20261221_4f65_ZH.md','RESULT_PUBLIC.json','REPORT_RECEIPT.json']:pub(O/n,n)
 for q in sorted(D.glob('*')):
  if q.is_file():pub(q,Path('delivery_source')/q.name)
 receipt={'schema':'wsp.bp4.shared-representation.package-receipt.v1','archive':pin(ARCHIVE),'manifest':pin(O/'PACKAGE_MANIFEST.json'),'member_count':len(manifest)+2,'all_declared_input_pins_included':563,'every_archive_member_readback_SHA_verified':True,'scientific_reexecution':False,'CPU_seconds':time.process_time()-c,'wall_seconds':time.monotonic()-w}
 (O/'PACKAGE_RECEIPT.json').write_bytes(jbytes(receipt));pub(O/'PACKAGE_RECEIPT.json','PACKAGE_RECEIPT.json')
 files=[]
 for q in sorted(PUBLIC.rglob('*')):
  if q.is_file():
   b=q.read_bytes();files.append(dict(repo_path=PREFIX+'/'+q.relative_to(PUBLIC).as_posix(),git_blob_sha1=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),**pin(q)))
 (O/'EXPECTED_GIT_BLOBS.json').write_bytes(jbytes(files))
 print(json.dumps({'package':receipt,'public_files':len(files),'public_bytes':sum(x['bytes']for x in files)},ensure_ascii=False))
if __name__=='__main__':main()

