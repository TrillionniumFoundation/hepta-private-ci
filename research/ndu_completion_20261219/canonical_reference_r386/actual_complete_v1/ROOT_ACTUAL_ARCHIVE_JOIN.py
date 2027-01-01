import json,hashlib,tarfile,gzip,io
from pathlib import Path
from fractions import Fraction
archive=Path('/tmp/r386-canonical-audit-recovered-sezosy9d/ACTUAL_COMPLETE.tar.gz')
out=Path('/workspace/scratch/282018167c22/ndu_r386_canonical_saved_audit_v1')
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
data=archive.read_bytes()
assert pin(data)=={'bytes':18088560,'sha256':'742e9463a7dd905f5120bf2627cdad810f862776297cb0bfacec0dfea7117f00'}
tarbytes=gzip.decompress(data)
assert pin(tarbytes)=={'bytes':72826880,'sha256':'e8730d0df26100e1c9d9a1dbbddb59cb7cb0841a5e05136acf1df1a87654405c'}
def frac(v):return Fraction(int(v['numerator_hex'],16),int(v['denominator_hex'],16))
with tarfile.open(fileobj=io.BytesIO(tarbytes),mode='r:') as tf:
 ms=tf.getmembers();assert len(ms)==123 and len({m.name for m in ms})==123
 by={m.name:tf.extractfile(m).read() for m in ms if m.isfile()}
 assert len(by)==123
 manifest=json.loads(by['MANIFEST.json'])
 assert pin(by['MANIFEST.json'])=={'bytes':73268,'sha256':'02190d6569381f7f5d496ee25f08f30b569869227a02db71e95780b8cfdfcb16'}
 assert len(manifest['members'])==122
 assert set(by)=={'MANIFEST.json'}|{'run/'+r['path'] for r in manifest['members']}
 for r in manifest['members']:assert pin(by['run/'+r['path']])=={k:r[k] for k in ['bytes','sha256']}
 owner=json.loads(by['run/OWNER_RESULT.private.json']);worker=json.loads(by['run/work/WORKER_RESULT.private.json'])
 assert pin(by['run/OWNER_RESULT.private.json'])=={'bytes':353672,'sha256':'e5a7c6501f0649e8bae5aa3d5d2a6f90056dfefd1d387f5e9d27c327e1017a57'}
 assert pin(by['run/work/WORKER_RESULT.private.json'])=={'bytes':482701,'sha256':'7a60c950fe1e7d8db3a202f869dfc1c3820154ccca0f0cd51d5873824b4a447f'}
 assert owner['status']==worker['status']=='PASS' and owner['normal_Q2_collection_complete'] is False
 assert [c['case_id'] for c in worker['cases']]==['T0','T1','T2']
 cases=[]
 for c in worker['cases']:
  r=c['center']['result'];e=frac(r['output_error']);coarse=frac(r['original_coarse_scale_output_error'])
  assert 0<e<coarse and frac(r['reference_scale'])==Fraction(6369051672525773,2**53)
  assert r['status']=='CONDITIONAL_CANONICAL_REFERENCE_TO_SAVED_MACHINE_BOUND'
  assert not r['old_actual_scale_equality_to_reference_asserted'] and not r['old_actual_scale_word_observed']
  assert not r['new_theta_machine_FP_bridge_proved'] and r['original_CASE_source_and_Q2_byte_acceptance_remain_external']
  for item in c['locals']:
   z=item['result'];assert z['status']=='CONDITIONAL_CANONICAL_LOCAL_INPUTS_ONLY'
   assert z['final_LOCAL_outputs_computed'] is False and z['new_checkpoint_admission'] is False
  cases.append({'case_id':c['case_id'],'kind':r['kind'],'reads':r['reads'],'valid_length':r['valid_length'],'output_error':r['output_error'],'output_error_display':format(float(e),'.16g'),'original_coarse_display':format(float(coarse),'.16g'),'local_rows':sum(x['declarations_returned'] for x in c['locals'])})
 result={'schema':'r386-root-canonical-whole-archive-actual-join-v1','status':'PASS','archive':pin(data),'tar':pin(tarbytes),'members':123,'run_members':122,'run_bytes':sum(r['bytes'] for r in manifest['members']),'original_owner':pin(by['run/OWNER_RESULT.private.json']),'original_worker':pin(by['run/work/WORKER_RESULT.private.json']),'cases':cases,'new_scientific_calls':0,'original_Q2_collection_complete':False,'new_LOCAL_outputs_computed':False,'original_actual_scale_observed':False,'new_generator_FP_bridge_proved':False,'peer_review_full_source_read':True,'peer_structural_checks':996,'scope':'Root independently read every original archive member and joined exact owner/worker identity, reference scale, conditional outcomes and arithmetic display; 996 checks belong to the separate saved-stream verifier, not new science.'}
raw=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
with (out/'ROOT_ACTUAL_ARCHIVE_JOIN.json').open('xb') as f:f.write(raw)
print(json.dumps(result,indent=2))
