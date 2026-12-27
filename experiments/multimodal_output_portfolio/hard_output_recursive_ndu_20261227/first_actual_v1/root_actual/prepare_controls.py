"""Bind one fixed actual call to the verified published source; no execution."""
from pathlib import Path
import base64,hashlib,json
B=Path(__file__).resolve().parents[1];R=Path(__file__).resolve().parent
S=B/'repo_audit_hard_ndu_executable_v1'
def raw(v):return (json.dumps(v,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(name,v):
 data=raw(v)
 with (R/name).open('xb') as f:f.write(data)
 return pin(data)

def main():
 pub=json.loads((B/'root_stage451/PUBLICATION_STATE.json').read_text());assert pub['verified'] and pub['branch_updated']
 assert pub['commit']=='44133e5c7e31363d328297cdafa218616e08c344'
 assert json.loads((B/'root_hard_ndu_executable_review_v1/ROOT_SOURCE_REVIEW.json').read_text())['passed']
 assert json.loads((B/'root_c_readonly_review_v1/ROOT_COMPACT_REVIEW.json').read_text())['passed']
 data=json.loads((S/'metadata/ROOT_INPUT_TEMPLATE.json').read_text())
 data.update(execution_authorized=True,source_commit=pub['commit']);ip=put('ROOT_INPUT_BINDING.json',data)
 statement=json.loads((S/'metadata/ROOT_PUBLICATION_TEMPLATE.json').read_text())
 statement.update(commit=pub['commit'],tree=pub['tree'],input_binding_sha256=ip['sha256'],
  source_full_readback_passed=True,prior_actual_success_accepted_by_root=True,
  original_G_failed_preserved=True,execution_authorized=True)
 pp=put('ROOT_ACTUAL_PUBLICATION.json',statement)
 request=json.loads((S/'metadata/OPERATOR_REQUEST_TEMPLATE.json').read_text())
 for k in ['do_not_launch_before_root_publication','source_only_template']:request.pop(k)
 substitutions={'ROOT_PUBLISHED_COMMIT':pub['commit'],'ROOT_PUBLICATION_SHA256':pp['sha256'],'ROOT_INPUT_SHA256':ip['sha256']}
 request['args']=[substitutions.get(x,x) for x in request['args']]
 put('NORMAL_REQUEST.original.json',request)
 base=request['cwd'];files=[]
 for name,dest in [('ROOT_INPUT_BINDING.json','ROOT_INPUT_BINDING.json'),('ROOT_ACTUAL_PUBLICATION.json','ROOT_ACTUAL_PUBLICATION.json'),('NORMAL_REQUEST.original.json','ROOT_NORMAL_REQUEST.original.json')]:
  b=(R/name).read_bytes();files.append({'local':str(R/name),'remote':base+'/'+dest,**pin(b),'data_base64':base64.b64encode(b).decode()})
 put('CONTROL_UPLOAD_PLAN.json',{'files':files,'dispatch_requires_separately_verified_remote_source_preparation':True})
 print(json.dumps({'publication':pp,'input':ip,'source_commit':pub['commit'],'fixed_native_calls':[100,20],
  'new_scientific_calls':0,'remote_source_preparation_gate':'pending direct normal/readback acceptance'}))

if __name__=='__main__':main()
