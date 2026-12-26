"""Package complete saved-data science, provenance and reviews without replay."""
from pathlib import Path
import hashlib,json,time,zipfile
OUT=Path(__file__).resolve().parent
BASE=Path('/workspace/scratch/4f65de059a71/owner_inputs/bp4_joint_policy_preparation')
REV=Path('/tmp/hepta-wsp4f65-bp4-common-safe-revision-v3-20261221')
RUN=Path('/tmp/hepta-wsp4f65-bp4-common-safe-20261221/execution_v1')
REVIEW=Path('/tmp/hepta-wsp4f65-bp4-common-safe-review-v3-20261221')
ROOT=Path('/workspace/scratch/4f65de059a71')
def pin(p):
 b=p.read_bytes();return dict(path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def main():
 c0=time.process_time();w0=time.monotonic();protocol=REV/'PROTOCOL_FROZEN.json';p=json.loads(protocol.read_text())
 review=json.loads((REVIEW/'postexecution_v1/INDEPENDENT_EXECUTION_REVIEW.json').read_text())
 assert review['status']=='PASS_COMPLETE_SAVED_COMMON_SAFE_REVIEW' and review['protocol_sha256']==pin(protocol)['sha256']
 assert pin(RUN/'PARENT_RESULT.json')['sha256']==review['author_parent_sha256'] and pin(RUN/'worker/RESULT.json')['sha256']==review['author_worker_sha256']
 sources={}
 def add(q,role):
  q=Path(q);assert q.is_file();sources.setdefault(str(q),dict(path=q,roles=[]))['roles'].append(role)
 bound=list(p['all_input_pins'])+list(p['source_pins'].values())+p['control_dependency_pins']+[p['Python_binary']]
 for x in bound:
  q=Path(x['path']);current=pin(q);assert all(current[k]==x[k] for k in ('path','bytes','sha256')),str(q);add(q,'frozen_pin')
 trees=[('preparation',BASE),('revision_v3',REV),('actual_execution',RUN),('control_reviews',REVIEW),
  ('initial_control_review',ROOT/'pocket4_audit/bp4_joint_policy_protocol_review/initial_v1'),
  ('mathematical_source_review',ROOT/'research_literature/bp4_common_safe_source_review'),
  ('original_geometry_review',ROOT/'neuron_audit/joint_safe_geometry_math_review')]
 for role,folder in trees:
  for q in sorted(folder.rglob('*')):
   if q.is_file() and '__pycache__' not in q.parts:add(q,role)
 report=OUT/'Hepta_BP4_Common_Safe_Compilation_20261221_4f65_ZH.md';add(report,'report');add(Path(__file__),'assembly_source')
 entries=[]
 for name,item in sorted(sources.items()):
  q=item['path'];x=pin(q);x['archive_name']='originals/'+str(q).lstrip('/');x['roles']=sorted(set(item['roles']));entries.append(x)
 manifest=OUT/'MANIFEST.json';assert not manifest.exists();manifest.write_text(json.dumps(dict(schema='hepta.wsp.complete-saved-compiler-retention.v1',protocol=pin(protocol),frozen_pins=len(bound),all_input_pins=802,source_pins=12,control_dependency_pins=101,members=entries,new_scientific_calls=0),indent=2,ensure_ascii=False)+'\n')
 archive=OUT/'Hepta_BP4_Common_Safe_Compilation_20261221_4f65.private.zip'
 with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for x in entries:z.write(x['path'],x['archive_name'])
  z.write(manifest,'MANIFEST.json')
 with zipfile.ZipFile(archive) as z:
  assert len(z.namelist())==len(entries)+1
  for x in entries:
   raw=z.read(x['archive_name']);assert len(raw)==x['bytes'] and hashlib.sha256(raw).hexdigest()==x['sha256']
  assert z.read('MANIFEST.json')==manifest.read_bytes()
 r=dict(status='COMPLETE_ORIGINALS_AND_INPUTS_RETAINED',report=pin(report),archive=pin(archive),manifest=pin(manifest),original_files=len(entries),total_original_bytes=sum(x['bytes'] for x in entries),all_802_frozen_inputs_included=True,all_member_bytes_verified=True,CPU_seconds=time.process_time()-c0,wall_seconds=time.monotonic()-w0,new_scientific_calls=0)
 (OUT/'ASSEMBLY_RECEIPT.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
if __name__=='__main__':main()
