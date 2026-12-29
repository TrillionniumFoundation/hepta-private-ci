"""Bind published, independently reviewed native source to compile-only run."""
from pathlib import Path
import json,hashlib,base64
B=Path(__file__).resolve().parent
S=B/'runtime_hia_multinoise_native_reference_v1'
O=B/'root_multinoise_native_compile_actual_v1'
def load(p):return json.loads(p.read_bytes())
def enc(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def main():
 state=load(B/'root_stage468/PUBLICATION_STATE.json');assert state['verified'] and state['branch_updated']
 peer=load(B/'repo_audit_multinoise_native_reference_peer_v1/REVIEW.json')
 assert peer['status']=='NO_DEFINITE_BLOCKER_IN_REVIEWED_SOURCE_SCOPE'
 ready=load(B/'repo_audit_multinoise_native_source_preparation_v1/HANDOFF.json')
 assert ready['normal']['state']=='succeeded' and ready['normal']['exit_code']==0
 assert ready['normal']['complete'] and ready['normal']['durable'] and ready['installed_source_members']==15
 assert not ready['compile_normal_started']
 pub=load(S/'metadata/PUBLICATION.template.json')
 prefix='experiments/multimodal_output_portfolio/multinoise_native_20261227/reference_source_v1/'
 for row in pub['files']:
  raw=(S/row['name']).read_bytes();assert pin(raw)=={k:row[k] for k in ('bytes','sha256')}
  assert {k:state['files'][prefix+row['name']][k] for k in ('bytes','sha256')}==pin(raw)
 pub.update(commit=state['commit'],tree=state['tree'],publication_verified=True)
 auth=load(S/'metadata/COMPILE_AUTHORIZATION.template.json');auth['compile_only_authorized']=True
 req=load(S/'metadata/NORMAL_COMPILE.template.json');remote=req['cwd']
 values={'ROOT_ACTUAL_PUBLICATION_SHA256':pin(enc(pub))['sha256'],'ROOT_ACTUAL_AUTHORIZATION_SHA256':pin(enc(auth))['sha256'],'ROOT_ACTUAL_40HEX_COMMIT':state['commit']}
 req['args']=[values.get(x,x) for x in req['args']];assert 'ROOT_ACTUAL' not in json.dumps(req)
 O.mkdir(exist_ok=False);uploads=[]
 for name,value in [('ROOT_ACTUAL_PUBLICATION.json',pub),('ROOT_COMPILE_AUTHORIZATION.json',auth),('ROOT_COMPILE_REQUEST.original.json',req)]:
  raw=enc(value);(O/name).write_bytes(raw);uploads.append({'path':remote+'/'+name,**pin(raw),'data_base64':base64.b64encode(raw).decode()})
 (O/'NORMAL_REQUEST.actual.json').write_bytes(enc(req))
 review={'schema':'ndu.multinoise.root-compile-admission.v1','passed':True,'commit':state['commit'],'tree':state['tree'],'verified_published_source_members':15,'source_install_job':ready['normal_job_id'],'source_manifest_sha256':auth['source_manifest_sha256'],'executor_manifest_sha256':auth['executor_manifest_sha256'],'authorized_scope':'one rustc version query and two builds; no ELF execution','candidate_execution_authorized':False,'compile_START_issued':False}
 (O/'ROOT_PREPARATION_REVIEW.json').write_bytes(enc(review));(O/'UPLOAD_MANIFEST.json').write_bytes(enc([{k:v for k,v in x.items() if k!='data_base64'} for x in uploads]))
 print(json.dumps({'request':req,'uploads':uploads,'review':review}))
if __name__=='__main__':main()
