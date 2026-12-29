"""Seal a completed metadata/source peer; never imports candidate code."""
from pathlib import Path
import hashlib,json,os,zipfile
R=Path(__file__).resolve().parent
B=Path('/workspace/scratch/29c21622cfa1')
N=B/'ndu_hard_lower_paired_runner_v2'
O=B/'repo_audit_hard_lower_paired_source_peer_v1'
C=B/'repo_audit_hard_lower_paired_source_peer_v2'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(name,b):
 p=R/name;p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 assert p.read_bytes()==b
 return pin(b)
def save(name,v):return write(name,(json.dumps(v,sort_keys=True,indent=2,ensure_ascii=True)+'\n').encode())
def main():
 result=json.loads((R/'METADATA_RESULT.json').read_bytes());process=json.loads((R/'PROCESS.json').read_bytes())
 assert result['passed'] is True and process['exit_code']==0 and process['stderr']['bytes']==0
 mraw=(N/'SOURCE_MANIFEST.json').read_bytes();m=pin(mraw)
 assert m['sha256']=='aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe'
 files=json.loads(mraw)['files']
 full=('source/hl_io.py','source/hl_admission.py','source/hl_contract.py','source/hl_retention.py','source/run_arm.py','source/run_pair.py','source/finish_arm.py','executor/prepare_install.py','seal_source_only.py')
 docs=('REVISION_V2_ZH.md','PROTOCOL.json','templates/ROOT_RUN_BINDING.template.json','templates/NORMAL_REQUEST.template.json','templates/SOURCE_INSTALL_REQUEST.template.json','metadata/NORMAL_REPRESENTATION_METADATA_CHECK.json')
 delta=('ADMISSION_ZH.md','README_ZH.md','RETENTION_AND_FAILURES_ZH.md','V1_TO_V2.patch')
 save('SOURCE_READ_LIST.json',{'full_changed_executable_sources':[{'name':n,**files[n]} for n in full],'full_documents':[{'name':n,**files[n]} for n in docs],'full_delta_and_inherited_V1_semantics':[{'name':n,**files[n]} for n in delta],'remaining_members':'Identity/AST only; prior V1 semantic review retained','prior_V1_peer':{'path':str(O/'HANDOFF.json'),**pin((O/'HANDOFF.json').read_bytes())}})
 for name in ('HANDOFF.json','SOURCE_MANIFEST.json','V1_TO_V2.patch'):write('originals/V2_'+name,(N/name).read_bytes())
 write('originals/V1_PEER_HANDOFF.json',(O/'HANDOFF.json').read_bytes())
 review={'schema':'repo-audit.hard-lower-paired-v2.source-delta-review.v1','decision':'ADMIT_SOURCE_DELTA','subject':{'root':str(N),'manifest':m,'handoff':pin((N/'HANDOFF.json').read_bytes()),'source_archive':pin((N/'SOURCE_ONLY.zip').read_bytes())},'closed_source_blockers':['B01','B02'],'new_definite_blockers':[],'metadata_result':result,'metadata_process':process,'retained_V1_status':'HOLD_NOT_REWRITTEN','all_dependencies_and_scientific_protocol_unchanged':True,'inherited_success_path_counts':{'Recorder':4732,'hard_payloads':640,'lower_providers':40,'lower_inner':200,'LINEARIZE':32,'VJP':8,'native_nonstderr_callbacks':167},'future_actual_requirements':['root publication/review','create-only installation','27 external originals and locked ROG environment','actual >=12GiB free disk and fixed normal resources','root sole scientific binding/START','full actual return/archive acceptance'],'scientific_start_authorized_by_peer':False,'candidate_imports_functions_H_Git_science_target_calls':0,'fault_injection':False,'scope_limits':['Owned output tree and declared local POSIX fsync semantics','No candidate installer or numerical execution','No new reread of large historical Joint/Direct science archives','Same-start fixed-step is not equal compute or heldout qualification'],'read_list':'SOURCE_READ_LIST.json','report':'REVIEW_ZH.md'}
 save('REVIEW.json',review)
 members={p.relative_to(R).as_posix():pin(p.read_bytes()) for p in sorted(R.rglob('*')) if p.is_file()}
 save('INDEX.json',{'schema':'repo-audit.hard-lower-paired-v2.index.v1','files':members})
 members['INDEX.json']=pin((R/'INDEX.json').read_bytes())
 zp=R/'COMPLETE_PEER.zip'
 with zipfile.ZipFile(zp,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for name in sorted(members):
   i=zipfile.ZipInfo(name,(1980,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o100444<<16
   z.writestr(i,(R/name).read_bytes())
 with zp.open('rb') as f:os.fsync(f.fileno())
 with zipfile.ZipFile(zp) as z:
  assert z.namelist()==sorted(members)
  for name,wanted in members.items():assert pin(z.read(name))==wanted
 h={'schema':'repo-audit.hard-lower-paired-v2.handoff.v1','decision':'ADMIT_SOURCE_DELTA','canonical_root':str(C),'physical_root':str(R),'source_manifest_sha256':m['sha256'],'closed_blockers':['B01','B02'],'new_definite_blockers':[],'report':{'name':'REVIEW_ZH.md',**pin((R/'REVIEW_ZH.md').read_bytes())},'review':{'name':'REVIEW.json',**pin((R/'REVIEW.json').read_bytes())},'index':{'name':'INDEX.json',**pin((R/'INDEX.json').read_bytes())},'complete_archive':{'name':zp.name,'members':len(members),**pin(zp.read_bytes())},'metadata_actual':{'exit_code':process['exit_code'],'stdout_bytes':process['stdout']['bytes'],'stderr_bytes':process['stderr']['bytes'],'wall_seconds':process['wall_seconds'],**result['result']},'V1_HOLD_preserved':True,'candidate_imports_functions_H_Git_science_target_calls':0,'root_owns_publication_installation_actual_admission_START':True,'actual_results':None}
 hp=save('HANDOFF.json',h)
 for p in R.rglob('*'):
  if p.is_file():p.chmod(0o444)
 print(json.dumps({'HANDOFF':hp,'REPORT':h['report'],'REVIEW':h['review'],'ZIP':h['complete_archive']},sort_keys=True))
if __name__=='__main__':main()
