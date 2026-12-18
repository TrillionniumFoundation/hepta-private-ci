"""Archive actual completed bytes only. No scientific source is imported/executed."""
from pathlib import Path
import hashlib,json,os,shutil,stat,zipfile

ROOT=Path(__file__).resolve().parent
DEST=Path('/tmp/wsp601614-nullspace-complete-package-20261218-v1')
NAME='Hepta_Closed2241_Exact_Nullspace_Complete_Evidence_20261218.private.zip'
def sha(b):return hashlib.sha256(b).hexdigest()
def raw_file(p):
 s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not p.is_symlink(),str(p)
 b=p.read_bytes();t=p.stat();assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns)
 return b
def canonical(o):return (json.dumps(o,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode()
def main():
 assert not DEST.exists(),'one fresh package path'
 sources={};exclude={'COMPLETE_ARCHIVE_RECEIPT.json','COMPLETE_LIBRARY_INTENT.json','COMPLETE_LIBRARY_RECEIPT.json'}
 for p in sorted(ROOT.rglob('*')):
  if p.is_file() and p.name not in exclude:sources['case/'+str(p.relative_to(ROOT))]=p
 protocol=json.loads(raw_file(ROOT/'PROTOCOL_FROZEN.json'))
 for key,row in protocol['source_pins'].items():
  p=Path(row['path']);b=raw_file(p);assert len(b)==row['bytes'] and sha(b)==row['sha256']
  sources['original_inputs/'+key+'/'+p.name]=p
 expected=json.loads(raw_file(ROOT/'local_execution/RESULT.json'));ind=json.loads(raw_file(ROOT/'ROOT_VERIFICATION_RESULT.json'))
 assert expected['ideal_real_head_infeasible_proved'] and expected['original_R4_F32_infeasible_reverified'] and ind['passed']
 assert ind['result_sha256']==sha(raw_file(ROOT/'local_execution/RESULT.json'))
 assert ind['exact_eliminations']==ind['new_linear_system_solves']==0
 total=sum(p.stat().st_size for p in sources.values());assert shutil.disk_usage(DEST.parent).free>=64*1024*1024+total
 DEST.mkdir(mode=0o700)
 members=[]
 with zipfile.ZipFile(DEST/NAME,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for name,p in sources.items():
   b=raw_file(p);members.append({'path':name,'bytes':len(b),'sha256':sha(b)})
   info=zipfile.ZipInfo(name,(2026,12,18,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o600<<16
   z.writestr(info,b)
  manifest={'schema':'hepta.closed2241-nullspace-complete-evidence.v1','files':members,'source_inputs':protocol['source_pins'],
   'actual_exact_linear_systems':1,'independent_verification_new_linear_solves':0,'archive_generation_scientific_calls':0,
   'prior_zero_worker_disk_refusal_preserved':True,'Colab_readiness_unknown_preserved':True,'complete_original_inputs_included':True}
  mraw=canonical(manifest);info=zipfile.ZipInfo('FULL_EVIDENCE_MANIFEST.json',(2026,12,18,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o600<<16;z.writestr(info,mraw)
 archive=DEST/NAME;os.chmod(archive,0o600)
 with zipfile.ZipFile(archive) as z:
  assert len(z.infolist())==len(set(z.namelist()))==len(members)+1
  for row in members:
   b=z.read(row['path']);assert len(b)==row['bytes'] and sha(b)==row['sha256'],row['path']
  assert z.read('FULL_EVIDENCE_MANIFEST.json')==mraw
 b=archive.read_bytes();receipt={'path':str(archive),'bytes':len(b),'sha256':sha(b),'manifest_sha256':sha(mraw),'original_members':len(members),
  'total_members':len(members)+1,'all_member_sizes_and_SHA_verified':True,'complete_original_inputs':3,'new_scientific_calls':0,
  'staging_filesystem_device':archive.stat().st_dev,'original_workspace_case_retained':True}
 with (ROOT/'COMPLETE_ARCHIVE_RECEIPT.json').open('xb') as f:f.write(canonical(receipt))
 print(json.dumps(receipt,sort_keys=True))
if __name__=='__main__':main()
