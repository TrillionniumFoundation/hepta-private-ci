"""Generate a report from already saved summaries; no scientific imports."""
from pathlib import Path
import json,hashlib,time
B=Path('/workspace/scratch/4f65de059a71');P=B/'owner_inputs/bp4_shared_representation_preparation';R=B/'pocket4_audit/bp4_representation_protocol_review';D=B/'bp4_representation_deliverables';O=Path('/tmp/hepta-wsp4f65-bp4-representation-delivery-20261221')
def pin(p):
 b=p.read_bytes();return dict(path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
c=time.process_time();w=time.monotonic();O.mkdir(mode=0o700)
s=json.loads((P/'execution_v1/worker/REPRESENTATION_RANGE_SUMMARY.json').read_bytes())['H48_exact_words'];r=json.loads((R/'postexecution_v1/INDEPENDENT_EXECUTION_REVIEW.json').read_bytes());rows=[]
for a in range(1,6):
 x=s['per_law']['independent'][str(a)];y=s['joint_two_law'][str(a)]
 rows.append('| %d | %d | %d | %.17g | %d | %.17g |'%(a,x['groups_with_legal_values'],x['conflicting_groups'],x['necessary_uniform_error_lower_bound_float_for_display'],y['conflicting_groups'],y['necessary_uniform_error_lower_bound_float_for_display']))
text=(D/'REPORT_TEMPLATE_ZH.md').read_text().replace('{{RESULT_TABLE}}','\n'.join(rows));assert '{{'not in text
name='Hepta_BP4_Shared_Representation_20261221_4f65_ZH.md';(O/name).write_text(text)
pub={k:r[k]for k in ['protocol_sha256','author_parent_sha256','author_worker_sha256','author_summary_sha256','checks','reported_author_cost','findings','scope','review_cost']};pub['schema']='wsp.bp4.shared-representation.public-result.v1';pub['independent_review']=pin(R/'postexecution_v1/INDEPENDENT_EXECUTION_REVIEW.json');save(O/'RESULT_PUBLIC.json',pub)
receipt={'report':pin(O/name),'public_result':pin(O/'RESULT_PUBLIC.json'),'CPU_seconds':time.process_time()-c,'wall_seconds':time.monotonic()-w,'scientific_reexecution':False}
save(O/'REPORT_RECEIPT.json',receipt);print(json.dumps(receipt,ensure_ascii=False))

