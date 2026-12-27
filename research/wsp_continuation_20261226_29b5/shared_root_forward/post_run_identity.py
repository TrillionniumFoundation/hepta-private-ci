"""Read-only final file identities; no imported model or executable code."""
from pathlib import Path
import hashlib,json,sys,time

def pin(path):
 b=Path(path).read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def main():
 cpu=time.process_time();request=Path(sys.argv[1]);r=json.loads(request.read_bytes());checks={}
 def check(name,path,expected):
  actual=pin(path)
  if actual!=expected:raise ValueError('IDENTITY:'+name)
  checks[name]=actual
 for n,v in r['source_files'].items():check('shared_source/'+n,v['path'],v['identity'])
 for n in ('original_request','original_freeze','input_manifest','iid_mechanics_observations'):check(n,r[n]['path'],r[n]['identity'])
 original=json.loads(Path(r['original_request']['path']).read_bytes());freeze=json.loads(Path(r['original_freeze']['path']).read_bytes())
 for n,v in original['source_pins'].items():check('original_source/'+n,Path(original['source_root'])/n,v)
 for n,v in original['models'].items():check('model/'+n,v['path'],v['identity'])
 check('original_FENV_contract',original['fenv_contract']['path'],original['fenv_contract']['identity'])
 for n,v in freeze['numeric_profile']['binary_identities'].items():check('binary/'+Path(n).name,n,v)
 manifest=json.loads(Path(r['input_manifest']['path']).read_bytes())['files']
 for i in range(128):
  n=f'observations/{i:04d}.jsonl.gz';check('original_saved_chunk/'+n,Path(r['input_root'])/n,manifest[n])
 result={'schema':'hepta.shared-root.post-run-file-identity.v1','passed':True,'actual_checked_unix_ns':time.time_ns(),'checked_files':len(checks),'identities':checks,'CPU_seconds':time.process_time()-cpu,'new_Actor_calls':0,'new_endpoints':0,'new_worlds':0,'hostile_host_attestation':False,'not_included_in_original_child_CPU':True}
 Path(sys.argv[2]).write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps({'passed':True,'checked_files':len(checks),'CPU_seconds':result['CPU_seconds'],'output_identity':pin(sys.argv[2])}))
if __name__=='__main__':main()
